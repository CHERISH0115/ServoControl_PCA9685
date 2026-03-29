#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PWM 示波器波形显示组件"""

import math
import collections
from PyQt5.QtWidgets import QWidget, QSizePolicy
from PyQt5.QtCore import Qt, QTimer, QRectF, QPointF
from PyQt5.QtGui import (
    QPainter, QPen, QBrush, QColor, QFont,
    QLinearGradient, QPainterPath
)


class OscilloscopeWidget(QWidget):
    """
    PWM 示波器波形显示

    实时模拟 PWM 波形，显示：
      - 脉宽 (μs)
      - 占空比 (%)
      - 周期 (ms)
      - 频率 (Hz)
      - 波形历史轨迹（带余晖效果）
    """

    # ── 颜色主题 (Catppuccin Mocha 风格) ────────────────────────────────
    C_BG         = QColor("#0b0e1a")
    C_GRID       = QColor("#1a1f35")
    C_GRID_MAJOR = QColor("#22284a")
    C_AXIS       = QColor("#2d3563")
    C_WAVE       = QColor("#00d4aa")
    C_WAVE_FILL  = QColor(50, 212, 170, 30)
    C_GLOW       = QColor(0, 212, 170, 60)
    C_PULSE_MARK = QColor("#f38ba8")
    C_PERIOD_MRK = QColor("#89b4fa")
    C_TEXT       = QColor("#cdd6f4")
    C_TEXT_DIM   = QColor("#585b70")
    C_LABEL_BG   = QColor(20, 24, 40, 200)
    C_NEUTRAL    = QColor("#fab387")
    C_ACCENT     = QColor("#00d4aa")

    # 历史轨迹缓冲点数
    HISTORY_LEN  = 512

    def __init__(self, parent=None):
        super().__init__(parent)
        self._freq_hz   = 50.0      # PWM 频率
        self._pulse_us  = 1500.0    # 当前脉宽
        self._min_pulse = 500.0
        self._max_pulse = 2500.0
        self._neutral   = 1500.0

        # 时间轴：显示 N 个完整周期
        self._cycles_shown = 3

        # 余晖历史：每帧记录 (pulse_us, alpha_factor)
        self._history: collections.deque = collections.deque(maxlen=self.HISTORY_LEN)
        self._history.append(self._pulse_us)

        # 动画相位（用于滚动效果）
        self._phase = 0.0

        self.setMinimumSize(300, 110)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(140)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)   # ~30 fps

    # ── 公开接口 ──────────────────────────────────────────────────────────

    def set_pwm(self, pulse_us: float, freq_hz: float,
                min_pulse: float = 500.0, max_pulse: float = 2500.0,
                neutral: float = 1500.0):
        """更新 PWM 参数"""
        self._pulse_us  = max(min_pulse, min(max_pulse, pulse_us))
        self._freq_hz   = max(1.0, freq_hz)
        self._min_pulse = min_pulse
        self._max_pulse = max_pulse
        self._neutral   = neutral
        self._history.append(self._pulse_us)

    def set_cycles(self, n: int):
        """设置显示周期数 (1~6)"""
        self._cycles_shown = max(1, min(6, n))

    # ── 内部 ──────────────────────────────────────────────────────────────

    def _tick(self):
        self._phase += 0.04
        if self._phase > math.pi * 2:
            self._phase -= math.pi * 2
        self.update()

    # ── 绘制 ──────────────────────────────────────────────────────────────

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        W, H = self.width(), self.height()

        # 右侧留出信息面板宽度
        INFO_W  = 130
        PLOT_W  = W - INFO_W - 2
        PAD_T   = 14
        PAD_B   = 18
        PAD_L   = 8
        PLOT_H  = H - PAD_T - PAD_B

        # ── 背景 ──────────────────────────────────────────────────────────
        p.fillRect(self.rect(), self.C_BG)

        # 绘图区边框
        p.setPen(QPen(self.C_AXIS, 1))
        p.drawRect(PAD_L, PAD_T, PLOT_W, PLOT_H)

        # ── 网格 ──────────────────────────────────────────────────────────
        self._draw_grid(p, PAD_L, PAD_T, PLOT_W, PLOT_H)

        # ── 波形 ──────────────────────────────────────────────────────────
        self._draw_waveform(p, PAD_L, PAD_T, PLOT_W, PLOT_H)

        # ── 标注 ──────────────────────────────────────────────────────────
        self._draw_annotations(p, PAD_L, PAD_T, PLOT_W, PLOT_H)

        # ── 时间轴标签 ─────────────────────────────────────────────────────
        self._draw_time_axis(p, PAD_L, PAD_T + PLOT_H, PLOT_W)

        # ── 信息面板 ──────────────────────────────────────────────────────
        self._draw_info_panel(p, PLOT_W + PAD_L + 4, 0, INFO_W, H)

        p.end()

    def _draw_grid(self, p, x0, y0, w, h):
        """绘制网格线"""
        # 水平网格（HIGH/LOW 各一条）
        p.setPen(QPen(self.C_GRID_MAJOR, 1, Qt.DashLine))
        # 高电平线 (y = y0 + h*0.15)
        yh = y0 + int(h * 0.15)
        yl = y0 + int(h * 0.85)
        p.drawLine(x0, yh, x0 + w, yh)
        p.drawLine(x0, yl, x0 + w, yl)

        # 垂直网格：每个周期一格
        p.setPen(QPen(self.C_GRID, 1, Qt.DotLine))
        for i in range(1, self._cycles_shown):
            gx = x0 + int(w * i / self._cycles_shown)
            p.drawLine(gx, y0, gx, y0 + h)

        # 中线（neutral 位置）
        p.setPen(QPen(self.C_NEUTRAL, 1, Qt.DotLine))
        period_us = 1_000_000.0 / self._freq_hz
        neutral_ratio = (self._neutral - self._min_pulse) / max(
            1, self._max_pulse - self._min_pulse)
        # 在波形的脉冲区显示 neutral 脉宽标记
        # 这里只画一条横向参考线在信息区左侧

    def _draw_waveform(self, p, x0, y0, w, h):
        """绘制 PWM 方波波形（带余晖）"""
        period_us   = 1_000_000.0 / self._freq_hz
        total_us    = period_us * self._cycles_shown
        pulse_us    = self._pulse_us

        y_high = y0 + int(h * 0.12)   # 高电平 y 坐标
        y_low  = y0 + int(h * 0.88)   # 低电平 y 坐标
        y_mid  = (y_high + y_low) // 2

        def us_to_x(us: float) -> float:
            return x0 + (us / total_us) * w

        # ── 余晖效果：绘制历史轨迹（渐隐）────────────────────────────────
        hist = list(self._history)
        n_hist = len(hist)
        GHOST_FRAMES = min(6, n_hist - 1)
        for gi in range(GHOST_FRAMES, 0, -1):
            idx = n_hist - 1 - gi
            if idx < 0:
                continue
            ghost_pulse = hist[idx]
            alpha = int(255 * (1 - gi / (GHOST_FRAMES + 1)) * 0.18)
            ghost_color = QColor(0, 212, 170, alpha)
            p.setPen(QPen(ghost_color, 1))
            self._draw_single_wave(p, x0, y0, w, h, ghost_pulse,
                                   period_us, total_us, y_high, y_low, fill=False)

        # ── 填充区（脉冲高电平面积）──────────────────────────────────────
        fill_path = QPainterPath()
        px_end = us_to_x(pulse_us)
        fill_path.moveTo(x0, y_low)
        fill_path.lineTo(x0, y_high)
        fill_path.lineTo(min(px_end, x0 + w), y_high)
        fill_path.lineTo(min(px_end, x0 + w), y_low)
        fill_path.closeSubpath()
        # 重复 cycles_shown 个周期
        for c in range(self._cycles_shown):
            off = c * period_us
            fill_path2 = QPainterPath()
            fx0 = us_to_x(off)
            fx1 = us_to_x(off + pulse_us)
            fill_path2.moveTo(fx0, y_low)
            fill_path2.lineTo(fx0, y_high)
            fill_path2.lineTo(min(fx1, x0 + w), y_high)
            fill_path2.lineTo(min(fx1, x0 + w), y_low)
            fill_path2.closeSubpath()
            p.fillPath(fill_path2, QBrush(self.C_WAVE_FILL))

        # ── 主波形线 ─────────────────────────────────────────────────────
        pen_main = QPen(self.C_WAVE, 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        p.setPen(pen_main)
        self._draw_single_wave(p, x0, y0, w, h, pulse_us,
                               period_us, total_us, y_high, y_low, fill=False)

        # ── 发光轮廓（辉光模拟）──────────────────────────────────────────
        pen_glow = QPen(self.C_GLOW, 5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        p.setPen(pen_glow)
        self._draw_single_wave(p, x0, y0, w, h, pulse_us,
                               period_us, total_us, y_high, y_low, fill=False)
        # draw main on top again
        p.setPen(pen_main)
        self._draw_single_wave(p, x0, y0, w, h, pulse_us,
                               period_us, total_us, y_high, y_low, fill=False)

    def _draw_single_wave(self, p, x0, y0, w, h, pulse_us,
                          period_us, total_us, y_high, y_low, fill=False):
        """绘制连续 N 个周期的方波路径"""
        path = QPainterPath()
        first = True

        for c in range(self._cycles_shown + 1):
            t_start = c * period_us
            t_end   = t_start + pulse_us
            t_next  = (c + 1) * period_us

            xs = x0 + (t_start / total_us) * w
            xe = x0 + (t_end   / total_us) * w
            xn = x0 + (t_next  / total_us) * w

            if xs > x0 + w:
                break

            xe = min(xe, x0 + w)
            xn = min(xn, x0 + w)

            if first:
                path.moveTo(xs, y_low)
                first = False

            # Rising edge
            path.lineTo(xs, y_low)
            path.lineTo(xs, y_high)
            # High plateau
            path.lineTo(xe, y_high)
            # Falling edge
            path.lineTo(xe, y_low)
            # Low plateau
            path.lineTo(xn, y_low)

        p.drawPath(path)

    def _draw_annotations(self, p, x0, y0, w, h):
        """绘制脉宽、周期标注箭头"""
        period_us = 1_000_000.0 / self._freq_hz
        total_us  = self._cycles_shown * period_us
        pulse_us  = self._pulse_us

        y_high = y0 + int(h * 0.12)
        y_low  = y0 + int(h * 0.88)
        y_ann  = y0 + int(h * 0.50)   # 标注线 y 位置

        def us_to_x(us): return x0 + (us / total_us) * w

        # ── 脉宽标注（第1个周期）─────────────────────────────────────────
        ax0 = us_to_x(0)
        ax1 = us_to_x(pulse_us)
        if ax1 - ax0 > 8:
            p.setPen(QPen(self.C_PULSE_MARK, 1))
            # 双箭头横线
            p.drawLine(QPointF(ax0, y_ann), QPointF(ax1, y_ann))
            # 左竖线
            p.drawLine(QPointF(ax0, y_high + 2), QPointF(ax0, y_ann + 4))
            # 右竖线
            p.drawLine(QPointF(ax1, y_high + 2), QPointF(ax1, y_ann + 4))
            # 箭头头
            self._arrow_head(p, ax0, y_ann, +1)
            self._arrow_head(p, ax1, y_ann, -1)
            # 标签
            mid_x = (ax0 + ax1) / 2
            p.setFont(QFont("Monospace", 6, QFont.Bold))
            p.setPen(QPen(self.C_PULSE_MARK))
            lbl = f"{pulse_us:.0f}μs"
            p.drawText(QRectF(mid_x - 22, y_ann - 14, 44, 12),
                       Qt.AlignCenter, lbl)

        # ── 周期标注（第1个周期）─────────────────────────────────────────
        bx0 = us_to_x(0)
        bx1 = us_to_x(period_us)
        if bx1 - bx0 > 16 and bx1 <= x0 + w:
            y_per = y_ann + 14
            p.setPen(QPen(self.C_PERIOD_MRK, 1))
            p.drawLine(QPointF(bx0, y_per), QPointF(bx1, y_per))
            p.drawLine(QPointF(bx0, y_low - 2), QPointF(bx0, y_per - 4))
            p.drawLine(QPointF(bx1, y_low - 2), QPointF(bx1, y_per - 4))
            self._arrow_head(p, bx0, y_per, +1)
            self._arrow_head(p, bx1, y_per, -1)
            mid_x = (bx0 + bx1) / 2
            p.setFont(QFont("Monospace", 6))
            p.setPen(QPen(self.C_PERIOD_MRK))
            p.drawText(QRectF(mid_x - 24, y_per - 13, 48, 12),
                       Qt.AlignCenter, f"{period_us/1000:.1f}ms")

    def _arrow_head(self, p, x, y, direction):
        """绘制小箭头  direction: +1=向右, -1=向左"""
        size = 4
        path = QPainterPath()
        path.moveTo(x + direction * size, y - size // 2)
        path.lineTo(x, y)
        path.lineTo(x + direction * size, y + size // 2)
        p.drawPath(path)

    def _draw_time_axis(self, p, x0, y_base, w):
        """绘制时间轴刻度标签"""
        period_us = 1_000_000.0 / self._freq_hz
        total_us  = self._cycles_shown * period_us
        p.setFont(QFont("Monospace", 6))
        p.setPen(QPen(self.C_TEXT_DIM))
        for i in range(self._cycles_shown + 1):
            us  = i * period_us
            x   = x0 + int((us / total_us) * w)
            lbl = f"{us/1000:.1f}"
            p.drawText(QRectF(x - 16, y_base + 2, 32, 12), Qt.AlignCenter, lbl)
        p.drawText(QRectF(x0 + w - 20, y_base + 2, 24, 12), Qt.AlignRight, "ms")

    def _draw_info_panel(self, p, x0, y0, w, h):
        """右侧信息面板：显示所有 PWM 参数"""
        period_us = 1_000_000.0 / self._freq_hz
        pulse_us  = self._pulse_us
        duty      = pulse_us / period_us * 100.0
        period_ms = period_us / 1000.0

        bg_rect = QRectF(x0, y0 + 2, w - 2, h - 4)
        p.fillRect(bg_rect.toRect(), self.C_LABEL_BG)
        p.setPen(QPen(self.C_AXIS, 1))
        p.drawRect(bg_rect)

        rows = [
            ("FREQ",   f"{self._freq_hz:.1f} Hz",       self.C_TEXT),
            ("PERIOD", f"{period_ms:.2f} ms",            self.C_PERIOD_MRK),
            ("PULSE",  f"{pulse_us:.0f} us",             self.C_PULSE_MARK),
            ("DUTY",   f"{duty:.2f} %",                  self.C_ACCENT),
            ("MIN",    f"{self._min_pulse:.0f} us",       self.C_TEXT_DIM),
            ("MAX",    f"{self._max_pulse:.0f} us",       self.C_TEXT_DIM),
            ("NEUT",   f"{self._neutral:.0f} us",         self.C_NEUTRAL),
        ]

        row_h = (h - 18) / len(rows)
        for i, (label, value, color) in enumerate(rows):
            ry = y0 + 4 + i * row_h
            p.setFont(QFont("Monospace", 6))
            p.setPen(QPen(self.C_TEXT_DIM))
            p.drawText(QRectF(x0 + 4, ry, 36, row_h),
                       Qt.AlignVCenter | Qt.AlignLeft, label)
            p.setFont(QFont("Monospace", 7, QFont.Bold))
            p.setPen(QPen(color))
            p.drawText(QRectF(x0 + 38, ry, w - 44, row_h),
                       Qt.AlignVCenter | Qt.AlignLeft, value)

        # 占空比进度条
        bar_y = y0 + h - 12
        bar_x = x0 + 4
        bar_w = w - 10
        bar_h = 5
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(self.C_AXIS))
        p.drawRoundedRect(QRectF(bar_x, bar_y, bar_w, bar_h), 2, 2)
        fill_w = bar_w * min(1.0, duty / 100.0)
        grad = QLinearGradient(bar_x, 0, bar_x + bar_w, 0)
        grad.setColorAt(0.0, self.C_ACCENT)
        grad.setColorAt(1.0, QColor("#0077ff"))
        p.setBrush(QBrush(grad))
        p.drawRoundedRect(QRectF(bar_x, bar_y, fill_w, bar_h), 2, 2)
 