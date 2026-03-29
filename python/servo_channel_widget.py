#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""单通道舵机控制 Widget"""

import math
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QSlider, QDoubleSpinBox, QComboBox,
    QPushButton, QGroupBox, QFrame, QSizePolicy, QProgressBar
)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QRectF, QPointF
from PyQt5.QtGui import (
    QPainter, QPen, QBrush, QColor, QFont, QConicalGradient
)
from servo_controller import ServoType, ServoConfig
from oscilloscope_widget import OscilloscopeWidget


class GaugeDial(QWidget):
    """可视化仪表盘"""
    C_BG     = QColor("#0f111a")
    C_TRACK  = QColor("#252a40")
    C_ACCENT = QColor("#00d4aa")
    C_NEG    = QColor("#ff4757")
    C_TEXT   = QColor("#cdd6f4")
    C_DIM    = QColor("#45475a")
    C_NEEDLE = QColor("#f38ba8")

    def __init__(self, parent=None):
        super().__init__(parent)
        self._type  = ServoType.SERVO_180
        self._angle = 90.0
        self._speed = 0.0
        self._pulse = 1500.0
        self._da    = 90.0
        self._ds    = 0.0
        self.setMinimumSize(180, 180)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        t = QTimer(self)
        t.timeout.connect(self._tick)
        t.start(16)

    def set_type(self, t):  self._type = t;  self.update()
    def set_angle(self, a): self._angle = a
    def set_speed(self, s): self._speed = s
    def set_pulse(self, p): self._pulse = p

    def _tick(self):
        ch = False
        da = self._angle - self._da
        if abs(da) > 0.3:  self._da += da * 0.15; ch = True
        else:              self._da  = self._angle
        ds = self._speed - self._ds
        if abs(ds) > 0.3:  self._ds += ds * 0.15; ch = True
        else:              self._ds  = self._speed
        if ch: self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        r = min(w, h) * 0.44
        p.fillRect(self.rect(), self.C_BG)
        if self._type == ServoType.SERVO_180:
            self._draw_180(p, cx, cy, r)
        else:
            self._draw_360(p, cx, cy, r)
        p.end()

    def _draw_180(self, p, cx, cy, r):
        cy_off = cy + r * 0.18
        rect = QRectF(cx - r, cy_off - r, r * 2, r * 2)
        p.setPen(QPen(self.C_TRACK, 7, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(rect, 0, 180 * 16)
        grad = QConicalGradient(cx, cy_off, 180)
        grad.setColorAt(0.0, self.C_ACCENT)
        grad.setColorAt(1.0, QColor("#0077ff"))
        p.setPen(QPen(QBrush(grad), 7, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(rect, 180 * 16, -int(self._da * 16))
        font_sm = QFont("Monospace", 6)
        for deg in range(0, 181, 30):
            rad = math.radians(180 - deg)
            cr, sr = math.cos(rad), math.sin(rad)
            p.setPen(QPen(self.C_DIM, 1))
            p.drawLine(QPointF(cx+(r-13)*cr, cy_off-(r-13)*sr),
                       QPointF(cx+r*cr,      cy_off-r*sr))
            p.setFont(font_sm)
            p.drawText(QRectF(cx+(r-27)*cr-14, cy_off-(r-27)*sr-8, 28, 16),
                       Qt.AlignCenter, str(deg))
        nr = math.radians(180 - self._da)
        p.setPen(QPen(self.C_NEEDLE, 2, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(cx, cy_off),
                   QPointF(cx+(r-8)*math.cos(nr), cy_off-(r-8)*math.sin(nr)))
        p.setBrush(QBrush(self.C_ACCENT)); p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(cx, cy_off), 5, 5)
        p.setPen(QPen(self.C_TEXT))
        p.setFont(QFont("Monospace", 15, QFont.Bold))
        p.drawText(QRectF(cx-45, cy_off+8, 90, 26), Qt.AlignCenter, f"{self._da:.1f}°")
        p.setFont(QFont("Monospace", 7)); p.setPen(QPen(self.C_DIM))
        p.drawText(QRectF(cx-45, cy_off+34, 90, 16), Qt.AlignCenter, f"{self._pulse:.0f} μs")

    def _draw_360(self, p, cx, cy, r):
        rect = QRectF(cx - r, cy - r, r * 2, r * 2)
        p.setPen(QPen(self.C_TRACK, 7, Qt.SolidLine, Qt.RoundCap))
        # Track: from +135° (top-left) clockwise 270° to -135° (top-right)
        # Qt startAngle: 90+135=225°, span: -270° (clockwise)
        p.drawArc(rect, int((90 + 135) * 16), int(-270 * 16))
        spd = self._ds
        if abs(spd) > 0.5:
            color = self.C_ACCENT if spd > 0 else self.C_NEG
            p.setPen(QPen(color, 7, Qt.SolidLine, Qt.RoundCap))
            # Qt: startAngle at 12-o'clock (90°*16), span proportional to speed
            # Track goes from -135° to +135° (270° total) mapped to -100%..+100%
            # Positive speed -> clockwise (negative Qt span)
            start_qt = 90 * 16  # 12-o'clock
            span_qt  = int(-spd / 100.0 * 135 * 16)
            p.drawArc(rect, start_qt, span_qt)
        font_sm = QFont("Monospace", 6)
        for i, label in enumerate(["-100","-50","0","+50","+100"]):
            # Map i=0 -> -100% (top-left, 225°), i=4 -> +100% (top-right, -45°)
            # In math coords: 90+135=225° for i=0, stepping -67.5° each
            ang = math.radians(90 + 135 - i * 67.5)
            cr, sr = math.cos(ang), math.sin(ang)
            p.setPen(QPen(self.C_DIM, 1))
            p.drawLine(QPointF(cx+(r-13)*cr, cy-(r-13)*sr),
                       QPointF(cx+r*cr,      cy-r*sr))
            p.setFont(font_sm)
            p.drawText(QRectF(cx+(r-27)*cr-14, cy-(r-27)*sr-8, 28, 16),
                       Qt.AlignCenter, label)
        # Needle: 0% -> 90° (12-o'clock), +100% -> 90-135=-45° (clockwise), -100% -> 90+135=225°
        n_ang = math.radians(90 - spd / 100.0 * 135)
        p.setPen(QPen(self.C_NEEDLE, 2, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(cx, cy),
                   QPointF(cx + (r-8)*math.cos(n_ang), cy - (r-8)*math.sin(n_ang)))
        p.setBrush(QBrush(self.C_ACCENT)); p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(cx, cy), 5, 5)
        p.setPen(QPen(self.C_TEXT))
        p.setFont(QFont("Monospace", 15, QFont.Bold))
        sign = "+" if spd >= 0 else ""
        p.drawText(QRectF(cx-45, cy-13, 90, 26), Qt.AlignCenter, f"{sign}{spd:.1f}%")
        p.setFont(QFont("Monospace", 7)); p.setPen(QPen(self.C_DIM))
        p.drawText(QRectF(cx-45, cy+13, 90, 16), Qt.AlignCenter, f"{self._pulse:.0f} μs")


class ServoChannelWidget(QWidget):
    """单通道舵机完整控制面板"""
    config_changed  = pyqtSignal(int, object)
    angle_command   = pyqtSignal(int, float, float)
    speed_command   = pyqtSignal(int, float)
    pulse_command   = pyqtSignal(int, float)
    stop_command    = pyqtSignal(int)
    center_command  = pyqtSignal(int)
    release_command = pyqtSignal(int)
    self_test_command = pyqtSignal(int)

    def __init__(self, channel: int = 0, parent=None):
        super().__init__(parent)
        self._channel  = channel
        self._config   = ServoConfig()
        self._updating = False
        self._init_ui()
        self._apply_type(ServoType.SERVO_180)

    @property
    def channel(self): return self._channel

    def _init_ui(self):
        self.setObjectName("ServoChannelWidget")
        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(4)

        # ── 标题栏 ────────────────────────────────────────────────────────
        title_bar = QWidget()
        title_bar.setObjectName("chTitleBar")
        tb_layout = QHBoxLayout(title_bar)
        tb_layout.setContentsMargins(4, 2, 4, 2)
        tb_layout.setSpacing(6)

        self._lbl_title = QLabel(f"CH {self._channel:02d}")
        self._lbl_title.setObjectName("chTitle")
        self._lbl_status = QLabel("● IDLE")
        self._lbl_status.setObjectName("chStatusIdle")

        self._combo_type = QComboBox()
        self._combo_type.addItem("180°", ServoType.SERVO_180)
        self._combo_type.addItem("360°", ServoType.SERVO_360)
        self._combo_type.setFixedWidth(68)
        self._combo_type.currentIndexChanged.connect(self._on_type_changed)

        tb_layout.addWidget(self._lbl_title)
        tb_layout.addWidget(self._combo_type)
        tb_layout.addStretch()
        tb_layout.addWidget(self._lbl_status)
        root.addWidget(title_bar)

        # ── 仪表盘 + 示波器 上下排列，高度固定 ───────────────────────────
        self._dial = GaugeDial()
        self._dial.setFixedHeight(155)
        root.addWidget(self._dial)

        self._osc = OscilloscopeWidget()
        self._osc.setFixedHeight(120)
        root.addWidget(self._osc)

        # ── 配置区（紧凑单行）────────────────────────────────────────────
        cfg_g = QGroupBox("脉宽配置")
        cfg_g.setObjectName("cfgGroup")
        cgl = QGridLayout(cfg_g)
        cgl.setSpacing(3)
        cgl.setContentsMargins(5, 6, 5, 5)
        cgl.setColumnStretch(1, 1)
        cgl.setColumnStretch(3, 1)

        cgl.addWidget(self._make_label("MIN:"), 0, 0)
        self._spin_min = QDoubleSpinBox()
        self._spin_min.setRange(400, 1490); self._spin_min.setValue(500)
        self._spin_min.setSingleStep(10); self._spin_min.setDecimals(0)
        self._spin_min.valueChanged.connect(self._on_config_edited)
        cgl.addWidget(self._spin_min, 0, 1)

        cgl.addWidget(self._make_label("MID:"), 0, 2)
        self._spin_neutral = QDoubleSpinBox()
        self._spin_neutral.setRange(900, 2100); self._spin_neutral.setValue(1500)
        self._spin_neutral.setSingleStep(10); self._spin_neutral.setDecimals(0)
        self._spin_neutral.valueChanged.connect(self._on_config_edited)
        cgl.addWidget(self._spin_neutral, 0, 3)

        cgl.addWidget(self._make_label("MAX:"), 1, 0)
        self._spin_max = QDoubleSpinBox()
        self._spin_max.setRange(1510, 3000); self._spin_max.setValue(2500)
        self._spin_max.setSingleStep(10); self._spin_max.setDecimals(0)
        self._spin_max.valueChanged.connect(self._on_config_edited)
        cgl.addWidget(self._spin_max, 1, 1)

        cgl.addWidget(self._make_label("Hz:"), 1, 2)
        self._spin_freq = QDoubleSpinBox()
        self._spin_freq.setRange(24, 400); self._spin_freq.setValue(50)
        self._spin_freq.setSingleStep(1); self._spin_freq.setDecimals(0)
        self._spin_freq.valueChanged.connect(self._on_config_edited)
        cgl.addWidget(self._spin_freq, 1, 3)
        root.addWidget(cfg_g)

        # ── 控制区 ────────────────────────────────────────────────────────
        ctrl_g = QGroupBox("运动控制")
        ctrl_g.setObjectName("ctrlGroup")
        ctl = QVBoxLayout(ctrl_g)
        ctl.setSpacing(4); ctl.setContentsMargins(5, 6, 5, 5)

        # 180° frame
        self._frame_180 = QFrame()
        f180 = QGridLayout(self._frame_180)
        f180.setContentsMargins(0, 0, 0, 0); f180.setSpacing(3)
        f180.setColumnStretch(1, 1); f180.setColumnStretch(3, 1)

        f180.addWidget(self._make_label("角度:"), 0, 0)
        self._spin_angle = QDoubleSpinBox()
        self._spin_angle.setRange(0, 180); self._spin_angle.setValue(90)
        self._spin_angle.setSingleStep(0.5); self._spin_angle.setDecimals(1)
        self._spin_angle.setSuffix("°")
        self._spin_angle.valueChanged.connect(self._on_angle_spin)
        f180.addWidget(self._spin_angle, 0, 1)

        f180.addWidget(self._make_label("速度:"), 0, 2)
        self._spin_spd180 = QDoubleSpinBox()
        self._spin_spd180.setRange(0, 720); self._spin_spd180.setValue(0)
        self._spin_spd180.setSingleStep(5); self._spin_spd180.setSuffix("°/s")
        self._spin_spd180.setSpecialValueText("最快")
        f180.addWidget(self._spin_spd180, 0, 3)

        self._slider_angle = QSlider(Qt.Horizontal)
        self._slider_angle.setRange(0, 1800); self._slider_angle.setValue(900)
        self._slider_angle.setTickPosition(QSlider.TicksBelow)
        self._slider_angle.setTickInterval(300)
        self._slider_angle.valueChanged.connect(self._on_angle_slider)
        f180.addWidget(QLabel("0°"), 1, 0)
        f180.addWidget(self._slider_angle, 1, 1, 1, 2)
        f180.addWidget(QLabel("180°"), 1, 3)
        ctl.addWidget(self._frame_180)

        # 360° frame
        self._frame_360 = QFrame()
        f360 = QGridLayout(self._frame_360)
        f360.setContentsMargins(0, 0, 0, 0); f360.setSpacing(3)
        f360.setColumnStretch(1, 1)

        f360.addWidget(self._make_label("速度:"), 0, 0)
        self._spin_spd360 = QDoubleSpinBox()
        self._spin_spd360.setRange(-100, 100); self._spin_spd360.setValue(0)
        self._spin_spd360.setSingleStep(1); self._spin_spd360.setDecimals(1)
        self._spin_spd360.setSuffix("%")
        self._spin_spd360.valueChanged.connect(self._on_speed_spin)
        f360.addWidget(self._spin_spd360, 0, 1)

        self._slider_spd = QSlider(Qt.Horizontal)
        self._slider_spd.setRange(-1000, 1000); self._slider_spd.setValue(0)
        self._slider_spd.setTickPosition(QSlider.TicksBelow)
        self._slider_spd.setTickInterval(250)
        self._slider_spd.valueChanged.connect(self._on_speed_slider)
        f360.addWidget(QLabel("-100%"), 1, 0)
        f360.addWidget(self._slider_spd, 1, 1, 1, 2)
        f360.addWidget(QLabel("+100%"), 1, 3)
        ctl.addWidget(self._frame_360)

        # 直接脉宽
        pr = QHBoxLayout()
        pr.setSpacing(4)
        pr.addWidget(self._make_label("脉宽:"))
        self._spin_pulse = QDoubleSpinBox()
        self._spin_pulse.setRange(400, 3000); self._spin_pulse.setValue(1500)
        self._spin_pulse.setSingleStep(1); self._spin_pulse.setDecimals(0)
        self._spin_pulse.setSuffix("μs")
        pr.addWidget(self._spin_pulse, 1)
        self._btn_send_pulse = QPushButton("发送")
        self._btn_send_pulse.setObjectName("btnSend")
        self._btn_send_pulse.setFixedWidth(44)
        self._btn_send_pulse.clicked.connect(self._on_send_pulse)
        pr.addWidget(self._btn_send_pulse)
        ctl.addLayout(pr)
        root.addWidget(ctrl_g)

        # ── 操作按钮 ──────────────────────────────────────────────────────
        br = QHBoxLayout()
        br.setSpacing(4)
        self._btn_center  = QPushButton("居中")
        self._btn_stop    = QPushButton("停止")
        self._btn_release = QPushButton("释放")
        self._btn_test    = QPushButton("自检")
        for b, n in [
            (self._btn_center,  "btnCenter"),
            (self._btn_stop,    "btnStop"),
            (self._btn_release, "btnRelease"),
            (self._btn_test,    "btnTest"),
        ]:
            b.setObjectName(n)
        self._btn_center.clicked.connect(lambda: self.center_command.emit(self._channel))
        self._btn_stop.clicked.connect(lambda: self.stop_command.emit(self._channel))
        self._btn_release.clicked.connect(lambda: self.release_command.emit(self._channel))
        self._btn_test.clicked.connect(self._on_self_test_clicked)
        br.addWidget(self._btn_center)
        br.addWidget(self._btn_stop)
        br.addWidget(self._btn_release)
        br.addWidget(self._btn_test)
        root.addLayout(br)

        # ── 自检进度条 ────────────────────────────────────────────────────
        self._test_bar = QProgressBar()
        self._test_bar.setRange(0, 100)
        self._test_bar.setValue(0)
        self._test_bar.setFixedHeight(14)
        self._test_bar.setTextVisible(True)
        self._test_bar.setFormat("待机")
        self._test_bar.setObjectName("testProgressIdle")
        root.addWidget(self._test_bar)

    @staticmethod
    def _make_label(text: str) -> QLabel:
        """统一样式的对齐标签"""
        lbl = QLabel(text)
        lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        lbl.setObjectName("fieldLabel")
        return lbl

    # ── Type switch ───────────────────────────────────────────────────────
    def _apply_type(self, t: ServoType):
        is_180 = (t == ServoType.SERVO_180)
        self._frame_180.setVisible(is_180)
        self._frame_360.setVisible(not is_180)
        self._dial.set_type(t)

    def _on_type_changed(self, idx):
        t = self._combo_type.itemData(idx)
        self._config.servo_type = t
        self._apply_type(t)
        self.config_changed.emit(self._channel, self._build_config())

    # ── Config ────────────────────────────────────────────────────────────
    def _build_config(self) -> ServoConfig:
        return ServoConfig(
            servo_type=self._config.servo_type,
            min_pulse_us=self._spin_min.value(),
            max_pulse_us=self._spin_max.value(),
            neutral_pulse_us=self._spin_neutral.value(),
            pwm_freq_hz=self._spin_freq.value(),
        )

    def _on_config_edited(self):
        self._config = self._build_config()
        self.config_changed.emit(self._channel, self._config)
        self._refresh_osc(self._spin_pulse.value())

    # ── 180° angle controls ───────────────────────────────────────────────
    def _on_angle_spin(self, val):
        if self._updating: return
        try:
            self._updating = True
            self._slider_angle.setValue(int(val * 10))
        finally:
            self._updating = False
        self._dial.set_angle(val)
        self._update_pulse_from_angle(val)
        self.angle_command.emit(self._channel, val, self._spin_spd180.value())
        self._set_status_active()

    def _on_angle_slider(self, raw):
        if self._updating: return
        try:
            self._updating = True
            val = raw / 10.0
            self._spin_angle.setValue(val)
        finally:
            self._updating = False
        self._dial.set_angle(val)
        self._update_pulse_from_angle(val)
        self.angle_command.emit(self._channel, val, self._spin_spd180.value())
        self._set_status_active()

    def _update_pulse_from_angle(self, angle):
        cfg = self._config
        span = cfg.max_angle - cfg.min_angle
        if span == 0: return
        ratio = (angle - cfg.min_angle) / span
        pulse = cfg.min_pulse_us + ratio * (cfg.max_pulse_us - cfg.min_pulse_us)
        self._spin_pulse.blockSignals(True)
        self._spin_pulse.setValue(pulse)
        self._spin_pulse.blockSignals(False)
        self._dial.set_pulse(pulse)
        self._refresh_osc(pulse)

    # ── 360° speed controls ───────────────────────────────────────────────
    def _on_speed_spin(self, val):
        if self._updating: return
        try:
            self._updating = True
            self._slider_spd.setValue(int(val * 10))
        finally:
            self._updating = False
        self._dial.set_speed(val)
        self._update_pulse_from_speed(val)
        self.speed_command.emit(self._channel, val)
        self._set_status_active()

    def _on_speed_slider(self, raw):
        if self._updating: return
        try:
            self._updating = True
            val = raw / 10.0
            self._spin_spd360.setValue(val)
        finally:
            self._updating = False
        self._dial.set_speed(val)
        self._update_pulse_from_speed(val)
        self.speed_command.emit(self._channel, val)
        self._set_status_active()

    def _update_pulse_from_speed(self, spd):
        cfg = self._config
        n, dead = cfg.neutral_pulse_us, cfg.dead_band_us
        if abs(spd) < 1e-3:
            pulse = n
        elif spd > 0:
            pulse = n + dead + (spd / 100.0) * (cfg.max_pulse_us - n - dead)
        else:
            pulse = n - dead - (abs(spd) / 100.0) * (n - dead - cfg.min_pulse_us)
        self._spin_pulse.blockSignals(True)
        self._spin_pulse.setValue(pulse)
        self._spin_pulse.blockSignals(False)
        self._dial.set_pulse(pulse)
        self._refresh_osc(pulse)

    # ── Pulse direct ──────────────────────────────────────────────────────
    def _on_pulse_spin(self, val):
        self._dial.set_pulse(val)

    def _on_send_pulse(self):
        val = self._spin_pulse.value()
        self.pulse_command.emit(self._channel, val)
        self._dial.set_pulse(val)
        self._refresh_osc(val)
        self._set_status_active()

    # ── Status helpers ────────────────────────────────────────────────────
    def _set_status_active(self):
        self._lbl_status.setText("● ACTIVE")
        self._lbl_status.setObjectName("chStatusActive")
        self._lbl_status.style().unpolish(self._lbl_status)
        self._lbl_status.style().polish(self._lbl_status)

    def set_status_idle(self):
        self._lbl_status.setText("● IDLE")
        self._lbl_status.setObjectName("chStatusIdle")
        self._lbl_status.style().unpolish(self._lbl_status)
        self._lbl_status.style().polish(self._lbl_status)

    # ── External feedback (called from controller thread via signal) ───────
    def update_angle(self, angle: float):
        """由硬件反馈更新显示（不触发命令信号）"""
        self._dial.set_angle(angle)
        self._updating = True
        self._spin_angle.setValue(angle)
        self._slider_angle.setValue(int(angle * 10))
        self._updating = False

    def update_speed(self, speed: float):
        self._dial.set_speed(speed)
        self._updating = True
        self._spin_spd360.setValue(speed)
        self._slider_spd.setValue(int(speed * 10))
        self._updating = False

    def update_pulse(self, pulse: float):
        self._dial.set_pulse(pulse)
        self._spin_pulse.blockSignals(True)
        self._spin_pulse.setValue(pulse)
        self._spin_pulse.blockSignals(False)
        self._refresh_osc(pulse)

    def _refresh_osc(self, pulse: float):
        """刷新示波器显示"""
        cfg = self._config
        self._osc.set_pwm(
            pulse_us=pulse,
            freq_hz=cfg.pwm_freq_hz,
            min_pulse=cfg.min_pulse_us,
            max_pulse=cfg.max_pulse_us,
            neutral=cfg.neutral_pulse_us,
        )

    def _on_config_edited_osc(self):
        """配置变更时同步更新示波器参数"""
        self._refresh_osc(self._spin_pulse.value())

    # ── 自检 ──────────────────────────────────────────────────────────────

    def _on_self_test_clicked(self):
        """点击自检按钮"""
        self._btn_test.setEnabled(False)
        self._btn_test.setText("自检中")
        self._test_bar.setValue(0)
        self._test_bar.setFormat("自检中...")
        self._test_bar.setObjectName("testProgressRunning")
        self._test_bar.style().unpolish(self._test_bar)
        self._test_bar.style().polish(self._test_bar)
        self.self_test_command.emit(self._channel)

    def update_self_test_progress(self, pct: float, msg: str, pulse: float = 0.0):
        """由主窗口通过信号调用，更新进度条 + 仪表盘 + 示波器"""
        self._test_bar.setValue(int(pct))
        t = self._combo_type.currentData()
        prefix = "180°" if t == ServoType.SERVO_180 else "360°"
        self._test_bar.setFormat(f"{prefix} {msg}  {int(pct)}%")

        # 同步刷新仪表盘
        if pulse > 0:
            cfg = self._config
            if t == ServoType.SERVO_180:
                span = cfg.max_pulse_us - cfg.min_pulse_us
                if span > 0:
                    ratio = (pulse - cfg.min_pulse_us) / span
                    angle = cfg.min_angle + ratio * (cfg.max_angle - cfg.min_angle)
                    self._dial.set_angle(angle)
            else:
                n, dead = cfg.neutral_pulse_us, cfg.dead_band_us
                if abs(pulse - n) <= dead:
                    spd = 0.0
                elif pulse > n:
                    span = cfg.max_pulse_us - n - dead
                    spd  = min(100.0, (pulse - n - dead) / span * 100.0) if span > 0 else 0.0
                else:
                    span = n - dead - cfg.min_pulse_us
                    spd  = max(-100.0, -(n - dead - pulse) / span * 100.0) if span > 0 else 0.0
                self._dial.set_speed(spd)
            self._dial.set_pulse(pulse)
            # 刷新示波器
            self._refresh_osc(pulse)

    def update_self_test_done(self, ok: bool, msg: str):
        """自检完成回调"""
        self._btn_test.setEnabled(True)
        self._btn_test.setText("自检")
        if ok:
            self._test_bar.setValue(100)
            self._test_bar.setFormat(f"✓ {msg}")
            self._test_bar.setObjectName("testProgressOk")
        else:
            self._test_bar.setFormat(f"✗ {msg}")
            self._test_bar.setObjectName("testProgressFail")
        self._test_bar.style().unpolish(self._test_bar)
        self._test_bar.style().polish(self._test_bar)

