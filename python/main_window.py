#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""主窗口 - 多通道舵机上位机"""

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QScrollArea,
    QLabel, QPushButton, QSpinBox, QComboBox, QStatusBar,
    QGroupBox, QMessageBox, QAction, QToolBar, QSplitter,
    QCheckBox, QFrame
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QObject, QTimer
from PyQt5.QtGui import QIcon, QFont, QColor, QPalette
from servo_controller import ServoController, ServoConfig, ServoType, PCA9685Error
from servo_channel_widget import ServoChannelWidget


# ── Worker bridge (runs controller calls in a thread) ─────────────────────────
class ServoWorker(QObject):
    """在后台线程中执行舵机硬件操作，避免阻塞 UI"""
    error_occurred = pyqtSignal(str)
    connected      = pyqtSignal()
    disconnected   = pyqtSignal()
    self_test_progress = pyqtSignal(int, float, str, float)  # ch, pct, msg, pulse_us
    self_test_done     = pyqtSignal(int, bool, str)    # ch, ok, msg

    def __init__(self):
        super().__init__()
        self._ctrl: ServoController | None = None

    def connect(self, address: int, bus: int, freq: float):
        try:
            if self._ctrl:
                self._ctrl.close()
            self._ctrl = ServoController(i2c_address=address, i2c_bus=bus, freq_hz=freq)
            self.connected.emit()
        except Exception as e:
            self._ctrl = None
            self.error_occurred.emit(str(e))

    def disconnect(self):
        if self._ctrl:
            try:
                self._ctrl.release_all()
                self._ctrl.close()
            except Exception:
                pass
            self._ctrl = None
        self.disconnected.emit()

    def set_config(self, ch: int, cfg: ServoConfig):
        if not self._ctrl: return
        try:
            self._ctrl.reconfigure_channel(ch, cfg)
        except Exception as e:
            self.error_occurred.emit(f"CH{ch} 配置失败: {e}")

    def set_angle(self, ch: int, angle: float, speed: float):
        if not self._ctrl: return
        try:
            self._ctrl.get_channel(ch).set_angle(angle, speed)
        except Exception as e:
            self.error_occurred.emit(f"CH{ch} 角度失败: {e}")

    def set_speed(self, ch: int, speed: float):
        if not self._ctrl: return
        try:
            self._ctrl.get_channel(ch).set_speed(speed)
        except Exception as e:
            self.error_occurred.emit(f"CH{ch} 速度失败: {e}")

    def set_pulse(self, ch: int, pulse: float):
        if not self._ctrl: return
        try:
            self._ctrl.get_channel(ch).set_pulse_us(pulse)
        except Exception as e:
            self.error_occurred.emit(f"CH{ch} 脉宽失败: {e}")

    def do_stop(self, ch: int):
        if not self._ctrl: return
        try:
            self._ctrl.get_channel(ch).stop()
        except Exception as e:
            self.error_occurred.emit(f"CH{ch} 停止失败: {e}")

    def do_center(self, ch: int):
        if not self._ctrl: return
        try:
            self._ctrl.get_channel(ch).center()
        except Exception as e:
            self.error_occurred.emit(f"CH{ch} 居中失败: {e}")

    def do_release(self, ch: int):
        if not self._ctrl: return
        try:
            self._ctrl.get_channel(ch).release()
        except Exception as e:
            self.error_occurred.emit(f"CH{ch} 释放失败: {e}")

    def do_self_test(self, ch: int):
        if not self._ctrl: return
        try:
            channel = self._ctrl.get_channel(ch)
            def on_prog(pct, msg):
                pulse = channel.current_pulse_us
                self.self_test_progress.emit(ch, pct, msg, pulse)
            channel.self_test(
                on_progress=on_prog,
                on_done=lambda ok, msg: self.self_test_done.emit(ch, ok, msg),
            )
        except Exception as e:
            self.error_occurred.emit(f"CH{ch} 自检失败: {e}")

    def stop_all(self):
        if not self._ctrl: return
        try:
            self._ctrl.stop_all()
        except Exception as e:
            self.error_occurred.emit(f"全部停止失败: {e}")

    def center_all(self):
        if not self._ctrl: return
        try:
            self._ctrl.center_all()
        except Exception as e:
            self.error_occurred.emit(f"全部居中失败: {e}")

    def release_all(self):
        if not self._ctrl: return
        try:
            self._ctrl.release_all()
        except Exception as e:
            self.error_occurred.emit(f"全部释放失败: {e}")

    @property
    def is_connected(self) -> bool:
        return self._ctrl is not None


# ── Main Window ───────────────────────────────────────────────────────────────
class MainWindow(QMainWindow):
    # Signals to worker (cross-thread safe)
    sig_connect     = pyqtSignal(int, int, float)
    sig_disconnect  = pyqtSignal()
    sig_set_config  = pyqtSignal(int, object)
    sig_set_angle   = pyqtSignal(int, float, float)
    sig_set_speed   = pyqtSignal(int, float)
    sig_set_pulse   = pyqtSignal(int, float)
    sig_stop        = pyqtSignal(int)
    sig_center      = pyqtSignal(int)
    sig_release     = pyqtSignal(int)
    sig_stop_all    = pyqtSignal()
    sig_center_all  = pyqtSignal()
    sig_release_all = pyqtSignal()
    sig_self_test   = pyqtSignal(int)

    # 全部自检状态跟踪
    _test_all_total   = 0
    _test_all_done    = 0
    _test_all_running = False

    def __init__(self):
        super().__init__()
        self._channel_widgets: dict[int, ServoChannelWidget] = {}
        self._worker = ServoWorker()
        self._thread = QThread()
        self._worker.moveToThread(self._thread)
        self._thread.start()
        self._wire_worker()
        self._init_ui()
        self._apply_stylesheet()

    # ── Worker wiring ─────────────────────────────────────────────────────
    def _wire_worker(self):
        w = self._worker
        self.sig_connect.connect(w.connect)
        self.sig_disconnect.connect(w.disconnect)
        self.sig_set_config.connect(w.set_config)
        self.sig_set_angle.connect(w.set_angle)
        self.sig_set_speed.connect(w.set_speed)
        self.sig_set_pulse.connect(w.set_pulse)
        self.sig_stop.connect(w.do_stop)
        self.sig_center.connect(w.do_center)
        self.sig_release.connect(w.do_release)
        self.sig_stop_all.connect(w.stop_all)
        self.sig_center_all.connect(w.center_all)
        self.sig_release_all.connect(w.release_all)
        self.sig_self_test.connect(w.do_self_test)
        w.error_occurred.connect(self._on_worker_error)
        w.connected.connect(self._on_connected)
        w.disconnected.connect(self._on_disconnected)
        w.self_test_progress.connect(self._on_self_test_progress)
        w.self_test_done.connect(self._on_self_test_done)

    # ── UI Build ──────────────────────────────────────────────────────────
    def _init_ui(self):
        self.setWindowTitle("PCA9685 舵机上位机控制软件")
        self.resize(1280, 820)

        # ── Toolbar ───────────────────────────────────────────────────────
        tb = QToolBar("主工具栏")
        tb.setObjectName("mainToolbar")
        tb.setMovable(False)
        self.addToolBar(tb)

        # I2C address
        tb.addWidget(QLabel("  I2C地址: 0x"))
        self._spin_addr = QSpinBox()
        self._spin_addr.setRange(0x03, 0x77)
        self._spin_addr.setValue(0x40)
        self._spin_addr.setDisplayIntegerBase(16)
        self._spin_addr.setPrefix("")
        tb.addWidget(self._spin_addr)

        # I2C bus
        tb.addWidget(QLabel("  总线:"))
        self._spin_bus = QSpinBox()
        self._spin_bus.setRange(0, 10)
        self._spin_bus.setValue(1)
        tb.addWidget(self._spin_bus)

        # PWM freq
        tb.addWidget(QLabel("  PWM Hz:"))
        self._spin_global_freq = QSpinBox()
        self._spin_global_freq.setRange(24, 400)
        self._spin_global_freq.setValue(50)
        tb.addWidget(self._spin_global_freq)

        tb.addSeparator()

        self._btn_connect = QPushButton(" 连接")
        self._btn_connect.setObjectName("btnConnect")
        self._btn_connect.setCheckable(True)
        self._btn_connect.clicked.connect(self._on_toggle_connect)
        tb.addWidget(self._btn_connect)

        tb.addSeparator()

        self._btn_stop_all    = QPushButton("全部停止")
        self._btn_center_all  = QPushButton("全部居中")
        self._btn_release_all = QPushButton("全部释放")
        self._btn_stop_all.setObjectName("btnStopAll")
        self._btn_center_all.setObjectName("btnCenterAll")
        self._btn_release_all.setObjectName("btnReleaseAll")
        self._btn_stop_all.clicked.connect(lambda: self.sig_stop_all.emit())
        self._btn_center_all.clicked.connect(lambda: self.sig_center_all.emit())
        self._btn_release_all.clicked.connect(lambda: self.sig_release_all.emit())
        tb.addWidget(self._btn_stop_all)
        tb.addWidget(self._btn_center_all)
        tb.addWidget(self._btn_release_all)

        tb.addSeparator()

        self._btn_test_all = QPushButton("全部自检")
        self._btn_test_all.setObjectName("btnTestAll")
        self._btn_test_all.clicked.connect(self._on_test_all)
        tb.addWidget(self._btn_test_all)

        tb.addSeparator()

        # Channel count selector
        tb.addWidget(QLabel("  显示通道数:"))
        self._spin_ch_count = QSpinBox()
        self._spin_ch_count.setRange(1, 16)
        self._spin_ch_count.setValue(4)
        self._spin_ch_count.valueChanged.connect(self._rebuild_channels)
        tb.addWidget(self._spin_ch_count)

        tb.addSeparator()
        self._lbl_conn_status = QLabel("  ⬤ 未连接")
        self._lbl_conn_status.setObjectName("lblConnDisconnected")
        tb.addWidget(self._lbl_conn_status)

        # ── Central widget ────────────────────────────────────────────────
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.setSpacing(4)

        # 全部自检总进度条
        from PyQt5.QtWidgets import QProgressBar
        self._all_test_bar = QProgressBar()
        self._all_test_bar.setRange(0, 100)
        self._all_test_bar.setValue(0)
        self._all_test_bar.setFixedHeight(16)
        self._all_test_bar.setTextVisible(True)
        self._all_test_bar.setFormat("全部自检: 待机")
        self._all_test_bar.setObjectName("allTestProgressIdle")
        self._all_test_bar.setVisible(False)
        main_layout.addWidget(self._all_test_bar)

        # Scroll area for channel widgets
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setObjectName("channelScroll")
        self._scroll_content = QWidget()
        self._channels_layout = QHBoxLayout(self._scroll_content)
        self._channels_layout.setSpacing(6)
        self._channels_layout.setContentsMargins(4, 4, 4, 4)
        self._channels_layout.addStretch()
        self._scroll.setWidget(self._scroll_content)
        main_layout.addWidget(self._scroll)

        # Status bar
        self._status = QStatusBar()
        self._status.setObjectName("mainStatus")
        self.setStatusBar(self._status)
        self._status.showMessage("就绪 - 请先连接设备")

        # Build initial channels
        self._rebuild_channels(self._spin_ch_count.value())

    def _rebuild_channels(self, count: int):
        """重建通道 Widget 列表"""
        # Remove old
        while self._channels_layout.count() > 1:  # keep the stretch
            item = self._channels_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._channel_widgets.clear()

        for ch in range(count):
            w = ServoChannelWidget(channel=ch)
            w.setMinimumWidth(260)
            w.setMaximumWidth(320)
            self._connect_channel_widget(w)
            self._channels_layout.insertWidget(ch, w)
            self._channel_widgets[ch] = w

    def _connect_channel_widget(self, w: ServoChannelWidget):
        ch = w.channel
        w.config_changed.connect(lambda c, cfg: self.sig_set_config.emit(c, cfg))
        w.angle_command.connect(lambda c, a, s: self.sig_set_angle.emit(c, a, s))
        w.speed_command.connect(lambda c, s: self.sig_set_speed.emit(c, s))
        w.pulse_command.connect(lambda c, p: self.sig_set_pulse.emit(c, p))
        w.stop_command.connect(lambda c: self.sig_stop.emit(c))
        w.center_command.connect(lambda c: self.sig_center.emit(c))
        w.release_command.connect(lambda c: self.sig_release.emit(c))
        w.self_test_command.connect(lambda c: self.sig_self_test.emit(c))

    # ── Connect / Disconnect ──────────────────────────────────────────────
    def _on_toggle_connect(self, checked: bool):
        if checked:
            addr = self._spin_addr.value()
            bus  = self._spin_bus.value()
            freq = float(self._spin_global_freq.value())
            self._btn_connect.setEnabled(False)
            self._btn_connect.setText(" 连接中...")
            self.sig_connect.emit(addr, bus, freq)
        else:
            self.sig_disconnect.emit()

    def _on_connected(self):
        self._btn_connect.setEnabled(True)
        self._btn_connect.setChecked(True)
        self._btn_connect.setText(" 断开")
        self._btn_connect.setObjectName("btnDisconnect")
        self._btn_connect.style().unpolish(self._btn_connect)
        self._btn_connect.style().polish(self._btn_connect)
        self._lbl_conn_status.setText("  ⬤ 已连接")
        self._lbl_conn_status.setObjectName("lblConnConnected")
        self._lbl_conn_status.style().unpolish(self._lbl_conn_status)
        self._lbl_conn_status.style().polish(self._lbl_conn_status)
        self._status.showMessage(
            f"已连接 PCA9685  地址=0x{self._spin_addr.value():02X}  "
            f"总线=/dev/i2c-{self._spin_bus.value()}  "
            f"PWM={self._spin_global_freq.value()} Hz"
        )

    def _on_disconnected(self):
        self._btn_connect.setEnabled(True)
        self._btn_connect.setChecked(False)
        self._btn_connect.setText(" 连接")
        self._btn_connect.setObjectName("btnConnect")
        self._btn_connect.style().unpolish(self._btn_connect)
        self._btn_connect.style().polish(self._btn_connect)
        self._lbl_conn_status.setText("  ⬤ 未连接")
        self._lbl_conn_status.setObjectName("lblConnDisconnected")
        self._lbl_conn_status.style().unpolish(self._lbl_conn_status)
        self._lbl_conn_status.style().polish(self._lbl_conn_status)
        self._status.showMessage("已断开连接")

    def _on_worker_error(self, msg: str):
        self._btn_connect.setEnabled(True)
        self._btn_connect.setChecked(False)
        self._btn_connect.setText(" 连接")
        self._btn_connect.setObjectName("btnConnect")
        self._btn_connect.style().unpolish(self._btn_connect)
        self._btn_connect.style().polish(self._btn_connect)
        self._lbl_conn_status.setText("  ⬤ 错误")
        self._lbl_conn_status.setObjectName("lblConnDisconnected")
        self._lbl_conn_status.style().unpolish(self._lbl_conn_status)
        self._lbl_conn_status.style().polish(self._lbl_conn_status)
        self._status.showMessage(f"错误: {msg}")
        QMessageBox.critical(self, "设备错误", msg)

    # ── Stylesheet ─────────────────────────────────────────────────────────
    def _apply_stylesheet(self):
        self.setStyleSheet("""
/* ── Global ── */
QWidget {
    background-color: #1a1d2e;
    color: #cdd6f4;
    font-family: 'Noto Sans CJK SC', 'WenQuanYi Micro Hei', 'Monospace';
    font-size: 12px;
}
QMainWindow, QScrollArea, QScrollArea > QWidget > QWidget {
    background-color: #13151f;
}

/* ── Toolbar ── */
QToolBar#mainToolbar {
    background: #0f111a;
    border-bottom: 1px solid #2d3154;
    padding: 4px 6px;
    spacing: 4px;
}
QToolBar#mainToolbar QLabel {
    color: #89b4fa;
    font-size: 11px;
}

/* ── SpinBox / ComboBox ── */
QSpinBox, QDoubleSpinBox, QComboBox {
    background: #24273a;
    border: 1px solid #363a54;
    border-radius: 4px;
    padding: 2px 6px;
    color: #cdd6f4;
    min-width: 68px;
}
QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border-color: #00d4aa;
}
QComboBox QAbstractItemView {
    background: #24273a;
    selection-background-color: #313553;
    border: 1px solid #363a54;
}

/* ── GroupBox ── */
QGroupBox {
    border: 1px solid #2d3154;
    border-radius: 6px;
    margin-top: 10px;
    padding-top: 6px;
    font-weight: bold;
    color: #89b4fa;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 4px;
}

/* ── Channel Widget ── */
QWidget#ServoChannelWidget {
    background: #1e2235;
    border: 1px solid #2d3154;
    border-radius: 8px;
}
QLabel#chTitle {
    font-size: 16px;
    font-weight: bold;
    color: #00d4aa;
    font-family: 'Monospace';
}
QLabel#chStatusIdle    { color: #45475a; font-size: 11px; }
QLabel#chStatusActive  { color: #a6e3a1; font-size: 11px; }

/* ── Sliders ── */
QSlider::groove:horizontal {
    height: 4px;
    background: #313553;
    border-radius: 2px;
}
QSlider::handle:horizontal {
    background: #00d4aa;
    border: none;
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
}
QSlider::sub-page:horizontal {
    background: #00d4aa;
    border-radius: 2px;
}

/* ── Buttons ── */
QPushButton {
    background: #313553;
    border: 1px solid #45476a;
    border-radius: 5px;
    padding: 4px 12px;
    color: #cdd6f4;
    min-width: 56px;
}
QPushButton:hover  { background: #3d4166; border-color: #00d4aa; }
QPushButton:pressed { background: #00d4aa; color: #0f111a; }

QPushButton#btnConnect {
    background: #1e4a3a;
    border-color: #00d4aa;
    color: #00d4aa;
    font-weight: bold;
    padding: 4px 16px;
}
QPushButton#btnConnect:hover { background: #00d4aa; color: #0f111a; }

QPushButton#btnDisconnect {
    background: #4a1e1e;
    border-color: #ff6b6b;
    color: #ff6b6b;
    font-weight: bold;
    padding: 4px 16px;
}
QPushButton#btnDisconnect:hover { background: #ff6b6b; color: #0f111a; }

QPushButton#btnStopAll {
    background: #4a2a1a;
    border-color: #ff6b35;
    color: #ff6b35;
    font-weight: bold;
}
QPushButton#btnStopAll:hover { background: #ff6b35; color: #0f111a; }

QPushButton#btnCenterAll { border-color: #89b4fa; color: #89b4fa; }
QPushButton#btnCenterAll:hover { background: #89b4fa; color: #0f111a; }

QPushButton#btnReleaseAll { border-color: #cba6f7; color: #cba6f7; }
QPushButton#btnReleaseAll:hover { background: #cba6f7; color: #0f111a; }

QPushButton#btnCenter  { border-color: #89b4fa; color: #89b4fa; }
QPushButton#btnCenter:hover  { background: #89b4fa; color: #0f111a; }
QPushButton#btnStop    { border-color: #ff6b35; color: #ff6b35; }
QPushButton#btnStop:hover    { background: #ff6b35; color: #0f111a; }
QPushButton#btnRelease { border-color: #cba6f7; color: #cba6f7; }
QPushButton#btnRelease:hover { background: #cba6f7; color: #0f111a; }
QPushButton#btnSend    { border-color: #a6e3a1; color: #a6e3a1; }
QPushButton#btnSend:hover    { background: #a6e3a1; color: #0f111a; }

QPushButton#btnTest { border-color: #f9e2af; color: #f9e2af; }
QPushButton#btnTest:hover { background: #f9e2af; color: #0f111a; }
QPushButton#btnTest:disabled { border-color: #45475a; color: #45475a; }

QPushButton#btnTestAll { border-color: #f9e2af; color: #f9e2af; font-weight: bold; padding: 4px 14px; }
QPushButton#btnTestAll:hover { background: #f9e2af; color: #0f111a; }
QPushButton#btnTestAll:disabled { border-color: #45475a; color: #45475a; }

/* ── All-test progress bar ── */
QProgressBar#allTestProgressIdle::chunk   { background: #313553; }
QProgressBar#allTestProgressRunning::chunk { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #f9e2af, stop:1 #fab387); }
QProgressBar#allTestProgressOk::chunk     { background: #a6e3a1; }
QProgressBar#allTestProgressFail::chunk   { background: #f38ba8; }

/* ── Self-test progress bar ── */
QProgressBar {
    border: 1px solid #2d3154;
    border-radius: 3px;
    background: #13151f;
    text-align: center;
    font-family: 'Monospace';
    font-size: 9px;
    color: #cdd6f4;
}
QProgressBar#testProgressIdle::chunk   { background: #313553; }
QProgressBar#testProgressRunning::chunk { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #f9e2af, stop:1 #fab387); }
QProgressBar#testProgressOk::chunk     { background: #a6e3a1; }
QProgressBar#testProgressFail::chunk   { background: #f38ba8; }

/* ── Status bar ── */
QStatusBar#mainStatus {
    background: #0f111a;
    color: #6c7086;
    border-top: 1px solid #2d3154;
}

/* ── Connection label ── */
QLabel#lblConnDisconnected { color: #f38ba8; font-weight: bold; }
QLabel#lblConnConnected    { color: #a6e3a1; font-weight: bold; }

QLabel#fieldLabel {
    color: #89b4fa;
    font-size: 11px;
    min-width: 32px;
}

/* ── Channel title bar ── */
QWidget#chTitleBar {
    background: #171a2e;
    border-bottom: 1px solid #2d3154;
    border-radius: 6px 6px 0 0;
}

/* ── Oscilloscope ── */
OscilloscopeWidget {
    border: 1px solid #2d3154;
    border-radius: 4px;
    background: #0b0e1a;
}

/* ── Scroll bar ── */
QScrollBar:horizontal {
    background: #13151f;
    height: 8px;
    margin: 0;
}
QScrollBar::handle:horizontal {
    background: #313553;
    border-radius: 4px;
    min-width: 30px;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
        """)

    def _on_self_test_progress(self, ch: int, pct: float, msg: str, pulse: float):
        w = self._channel_widgets.get(ch)
        if w:
            w.update_self_test_progress(pct, msg, pulse)
        # 更新全部自检总进度
        if self._test_all_running and self._test_all_total > 0:
            done_base = self._test_all_done
            total_pct = (done_base + pct / 100.0) / self._test_all_total * 100.0
            self._all_test_bar.setValue(int(total_pct))
            self._all_test_bar.setFormat(
                f"全部自检: CH{ch:02d} {msg}  ({self._test_all_done}/{self._test_all_total})  {int(total_pct)}%"
            )

    def _on_self_test_done(self, ch: int, ok: bool, msg: str):
        w = self._channel_widgets.get(ch)
        if w:
            w.update_self_test_done(ok, msg)
        status = "完成" if ok else "失败"
        self._status.showMessage(f"CH{ch:02d} 自检{status}: {msg}")

        # 全部自检：启动下一个通道
        if self._test_all_running:
            self._test_all_done += 1
            channels = sorted(self._channel_widgets.keys())
            if self._test_all_done < len(channels):
                next_ch = channels[self._test_all_done]
                self.sig_self_test.emit(next_ch)
            else:
                # 全部完成
                self._test_all_running = False
                self._btn_test_all.setEnabled(True)
                self._btn_test_all.setText("全部自检")
                self._all_test_bar.setValue(100)
                self._all_test_bar.setObjectName("allTestProgressOk")
                self._all_test_bar.setFormat(
                    f"全部自检完成 ✓  共 {self._test_all_total} 个通道"
                )
                self._all_test_bar.style().unpolish(self._all_test_bar)
                self._all_test_bar.style().polish(self._all_test_bar)
                self._status.showMessage(
                    f"全部 {self._test_all_total} 个通道自检完成"
                )

    def _on_test_all(self):
        """全部自检：逐通道顺序执行"""
        channels = sorted(self._channel_widgets.keys())
        if not channels:
            return
        self._test_all_total   = len(channels)
        self._test_all_done    = 0
        self._test_all_running = True
        self._btn_test_all.setEnabled(False)
        self._btn_test_all.setText("自检中...")
        self._all_test_bar.setVisible(True)
        self._all_test_bar.setValue(0)
        self._all_test_bar.setObjectName("allTestProgressRunning")
        self._all_test_bar.setFormat(
            f"全部自检: 启动  (0/{self._test_all_total})"
        )
        self._all_test_bar.style().unpolish(self._all_test_bar)
        self._all_test_bar.style().polish(self._all_test_bar)
        # 启动第一个通道
        self.sig_self_test.emit(channels[0])

    # ── Window close ──────────────────────────────────────────────────────
    def closeEvent(self, event):
        self.sig_disconnect.emit()
        self._thread.quit()
        self._thread.wait(3000)
        event.accept()
