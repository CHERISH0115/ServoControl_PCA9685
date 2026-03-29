#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
舵机控制层
封装 180° 和 360° 舵机的控制逻辑，基于 PCA9685 驱动
"""

import time
import threading
from enum import Enum
from dataclasses import dataclass
from typing import Optional, Callable
from pca9685 import PCA9685, PCA9685Error


class ServoType(Enum):
    """舵机类型"""
    SERVO_180 = "180°定位舵机"
    SERVO_360 = "360°连续旋转舵机"


@dataclass
class ServoConfig:
    """
    舵机配置参数

    180° 舵机:
        min_pulse_us  -> 0°    (典型 500μs)
        max_pulse_us  -> 180°  (典型 2500μs)
        neutral_pulse -> 90°   (典型 1500μs)

    360° 舵机:
        neutral_pulse -> 停止  (典型 1500μs)
        min_pulse_us  -> 全速顺时针 (典型 500μs)
        max_pulse_us  -> 全速逆时针 (典型 2500μs)
    """
    servo_type:       ServoType = ServoType.SERVO_180
    min_pulse_us:     float     = 500.0
    max_pulse_us:     float     = 2500.0
    neutral_pulse_us: float     = 1500.0
    pwm_freq_hz:      float     = 50.0
    min_angle:        float     = 0.0
    max_angle:        float     = 180.0
    dead_band_us:     float     = 20.0
    # 平滑运动: 最大速度 °/s，0 = 不限速
    max_speed_deg_s:  float     = 0.0


class ServoChannel:
    """单通道舵机控制器"""

    SMOOTH_INTERVAL = 0.02   # 平滑步进间隔 (秒)

    def __init__(self,
                 pca: PCA9685,
                 channel: int,
                 config: Optional[ServoConfig] = None):
        self._pca     = pca
        self._channel = channel
        self._config  = config or ServoConfig()
        self._current_pulse_us: float = self._config.neutral_pulse_us
        self._current_angle:    float = 90.0
        self._current_speed:    float = 0.0
        self._lock = threading.Lock()

        self._smooth_thread: Optional[threading.Thread] = None
        self._smooth_stop   = threading.Event()

        self._on_angle_changed: Optional[Callable[[float], None]] = None
        self._on_speed_changed: Optional[Callable[[float], None]] = None
        self._on_pulse_changed: Optional[Callable[[float], None]] = None

        self._apply_pulse(self._current_pulse_us)

    # ── 属性 ──────────────────────────────────────────────────────────────

    @property
    def channel(self) -> int:
        return self._channel

    @property
    def config(self) -> ServoConfig:
        return self._config

    @property
    def servo_type(self) -> ServoType:
        return self._config.servo_type

    @property
    def current_angle(self) -> float:
        return self._current_angle

    @property
    def current_speed(self) -> float:
        return self._current_speed

    @property
    def current_pulse_us(self) -> float:
        return self._current_pulse_us

    # ── 配置 ──────────────────────────────────────────────────────────────

    def set_config(self, config: ServoConfig):
        """更新舵机配置（频率由 ServoController 统一管理，此处只更新通道配置）"""
        self._stop_smooth()
        with self._lock:
            self._config = config

    def set_callbacks(self,
                      on_angle: Optional[Callable] = None,
                      on_speed: Optional[Callable] = None,
                      on_pulse: Optional[Callable] = None):
        """注册状态变更回调 (在后台线程调用，UI 需用 Qt 信号桥接)"""
        self._on_angle_changed = on_angle
        self._on_speed_changed = on_speed
        self._on_pulse_changed = on_pulse

    # ── 内部工具 ──────────────────────────────────────────────────────────

    def _apply_pulse(self, pulse_us: float):
        """发送脉宽到硬件，更新内部状态"""
        cfg = self._config
        pulse_us = max(cfg.min_pulse_us, min(cfg.max_pulse_us, pulse_us))
        self._current_pulse_us = pulse_us
        self._pca.set_pulse_width(self._channel, pulse_us)
        if self._on_pulse_changed:
            self._on_pulse_changed(pulse_us)

    def _pulse_to_angle(self, pulse_us: float) -> float:
        cfg = self._config
        span = cfg.max_pulse_us - cfg.min_pulse_us
        if span == 0:
            return cfg.min_angle
        ratio = (pulse_us - cfg.min_pulse_us) / span
        return cfg.min_angle + ratio * (cfg.max_angle - cfg.min_angle)

    def _angle_to_pulse(self, angle: float) -> float:
        cfg = self._config
        angle = max(cfg.min_angle, min(cfg.max_angle, angle))
        span  = cfg.max_angle - cfg.min_angle
        if span == 0:
            return cfg.min_pulse_us
        ratio = (angle - cfg.min_angle) / span
        return cfg.min_pulse_us + ratio * (cfg.max_pulse_us - cfg.min_pulse_us)

    def _speed_to_pulse(self, speed_pct: float) -> float:
        """
        速度百分比 → 脉宽（360° 舵机）
        speed_pct: -100 (全速逆时针) ~ 0 (停) ~ +100 (全速顺时针)
        """
        cfg = self._config
        speed_pct = max(-100.0, min(100.0, speed_pct))
        neutral   = cfg.neutral_pulse_us
        dead      = cfg.dead_band_us
        if abs(speed_pct) < 1e-3:
            return neutral
        if speed_pct > 0:
            # 顺时针: neutral+dead → max_pulse
            ratio = speed_pct / 100.0
            return neutral + dead + ratio * (cfg.max_pulse_us - neutral - dead)
        else:
            # 逆时针: neutral-dead → min_pulse
            ratio = abs(speed_pct) / 100.0
            return neutral - dead - ratio * (neutral - dead - cfg.min_pulse_us)

    def _pulse_to_speed(self, pulse_us: float) -> float:
        """脉宽 → 速度百分比（360° 舵机）"""
        cfg  = self._config
        n    = cfg.neutral_pulse_us
        dead = cfg.dead_band_us
        if abs(pulse_us - n) <= dead:
            return 0.0
        if pulse_us > n:
            span = cfg.max_pulse_us - n - dead
            return min(100.0, (pulse_us - n - dead) / span * 100.0)
        else:
            span = n - dead - cfg.min_pulse_us
            return max(-100.0, -(n - dead - pulse_us) / span * 100.0)

    # ── 平滑运动 ──────────────────────────────────────────────────────────

    def _stop_smooth(self):
        """停止当前平滑运动线程"""
        if self._smooth_thread and self._smooth_thread.is_alive():
            self._smooth_stop.set()
            self._smooth_thread.join(timeout=1.0)
        self._smooth_stop.clear()

    def _smooth_move(self, target_pulse: float, speed_deg_s: float):
        """平滑运动线程函数（仅 180° 舵机）"""
        dt      = self.SMOOTH_INTERVAL
        deg_per_step = speed_deg_s * dt
        cfg = self._config
        pulse_per_deg = (cfg.max_pulse_us - cfg.min_pulse_us) / (cfg.max_angle - cfg.min_angle)
        pulse_step = deg_per_step * pulse_per_deg

        while not self._smooth_stop.is_set():
            with self._lock:
                current = self._current_pulse_us
                diff    = target_pulse - current
                if abs(diff) <= pulse_step:
                    self._apply_pulse(target_pulse)
                    angle = self._pulse_to_angle(target_pulse)
                    self._current_angle = angle
                    if self._on_angle_changed:
                        self._on_angle_changed(angle)
                    break
                step = pulse_step if diff > 0 else -pulse_step
                new_pulse = current + step
                self._apply_pulse(new_pulse)
                angle = self._pulse_to_angle(new_pulse)
                self._current_angle = angle
                if self._on_angle_changed:
                    self._on_angle_changed(angle)
            time.sleep(dt)

    # ── 公开控制接口 ──────────────────────────────────────────────────────

    def set_angle(self, angle: float, speed_deg_s: float = 0.0):
        """
        180° 舵机: 设置目标角度

        :param angle:       目标角度 (°)
        :param speed_deg_s: 运动速度 (°/s)，0 = 最快
        """
        if self._config.servo_type != ServoType.SERVO_180:
            # 类型不匹配时静默返回
            return

        self._stop_smooth()
        target_pulse = self._angle_to_pulse(angle)

        effective_speed = speed_deg_s if speed_deg_s > 0 else self._config.max_speed_deg_s
        if effective_speed > 0:
            self._smooth_thread = threading.Thread(
                target=self._smooth_move,
                args=(target_pulse, effective_speed),
                daemon=True
            )
            self._smooth_thread.start()
        else:
            with self._lock:
                self._apply_pulse(target_pulse)
                self._current_angle = self._pulse_to_angle(target_pulse)
            if self._on_angle_changed:
                self._on_angle_changed(self._current_angle)

    def set_speed(self, speed_pct: float):
        """
        360° 舵机: 设置旋转速度

        :param speed_pct: -100 (全速逆时针) ~ 0 (停止) ~ +100 (全速顺时针)
        如果通道当前配置为 180° 类型，自动忽略（不抛异常），由调用方保证类型正确。
        """
        if self._config.servo_type != ServoType.SERVO_360:
            # 类型不匹配时静默返回，避免因配置竞态导致崩溃
            return

        self._stop_smooth()
        pulse = self._speed_to_pulse(speed_pct)
        with self._lock:
            self._apply_pulse(pulse)
            self._current_speed = speed_pct
        if self._on_speed_changed:
            self._on_speed_changed(speed_pct)

    def set_pulse_us(self, pulse_us: float):
        """直接设置脉宽（微秒），精确控制"""
        self._stop_smooth()
        with self._lock:
            self._apply_pulse(pulse_us)
            if self._config.servo_type == ServoType.SERVO_180:
                self._current_angle = self._pulse_to_angle(pulse_us)
                if self._on_angle_changed:
                    self._on_angle_changed(self._current_angle)
            else:
                self._current_speed = self._pulse_to_speed(pulse_us)
                if self._on_speed_changed:
                    self._on_speed_changed(self._current_speed)

    def stop(self):
        """停止运动（360° 舵机发送中性脉宽，180° 舵机停在当前位置）"""
        self._stop_smooth()
        with self._lock:
            if self._config.servo_type == ServoType.SERVO_360:
                self._apply_pulse(self._config.neutral_pulse_us)
                self._current_speed = 0.0
                if self._on_speed_changed:
                    self._on_speed_changed(0.0)

    def center(self):
        """归零/居中（180° → 90°，360° → 停止）"""
        if self._config.servo_type == ServoType.SERVO_180:
            self.set_angle(90.0)
        else:
            self.stop()

    def release(self):
        """断电释放（脉宽置 0）"""
        self._stop_smooth()
        with self._lock:
            self._pca.reset_channel(self._channel)

    # ── 自检 ──────────────────────────────────────────────────────────────

    def self_test(
        self,
        on_progress: Optional[Callable[[float, str], None]] = None,
        on_done:     Optional[Callable[[bool, str], None]]  = None,
    ):
        """
        全角度自检，在后台线程运行，不阻塞 UI。

        180° 舵机:
            0° -> 90° -> 180° -> 90° -> 回中
        360° 舵机:
            顺时针 25% -> 50% -> 100% -> 停止 ->
            逆时针 25% -> 50% -> 100% -> 停止 -> 停止

        on_progress(percent 0-100, status_text): 进度回调
        on_done(success, message): 完成回调
        """
        self._stop_smooth()
        t = threading.Thread(
            target=self._run_self_test,
            args=(on_progress, on_done),
            daemon=True,
        )
        t.start()

    def _run_self_test(
        self,
        on_progress: Optional[Callable[[float, str], None]],
        on_done:     Optional[Callable[[bool, str], None]],
    ):
        """自检线程主体"""
        def report(pct, msg):
            if on_progress:
                on_progress(pct, msg)

        try:
            cfg = self._config
            if cfg.servo_type == ServoType.SERVO_180:
                # 步骤: 0°, 45°, 90°, 135°, 180°, 90°
                steps = [
                    (0,   "→ 0°",    10),
                    (45,  "→ 45°",   25),
                    (90,  "→ 90°",   40),
                    (135, "→ 135°",  60),
                    (180, "→ 180°",  75),
                    (135, "← 135°",  82),
                    (90,  "← 90°",   90),
                    (45,  "← 45°",   95),
                    (0,   "← 0°",    98),
                    (90,  "归中 90°", 100),
                ]
                report(0, "自检开始")
                for angle, label, pct in steps:
                    self._stop_smooth()
                    pulse = self._angle_to_pulse(angle)
                    with self._lock:
                        self._apply_pulse(pulse)
                        self._current_angle = angle
                        if self._on_angle_changed:
                            self._on_angle_changed(angle)
                    report(pct, label)
                    time.sleep(0.55)

            else:  # SERVO_360
                # 顺时针: 25% -> 50% -> 100%, 各转 0.8s
                # 停止, 逆时针: -25% -> -50% -> -100%, 各转 0.8s
                # 停止
                cw_steps  = [25, 50, 100]
                ccw_steps = [-25, -50, -100]
                total = len(cw_steps) + len(ccw_steps) + 2  # +2 stop points
                idx = 0

                report(0, "自检开始")

                for spd in cw_steps:
                    idx += 1
                    pulse = self._speed_to_pulse(spd)
                    with self._lock:
                        self._apply_pulse(pulse)
                        self._current_speed = spd
                        if self._on_speed_changed:
                            self._on_speed_changed(float(spd))
                    report(idx / total * 45, f"顺时针 {spd}%")
                    time.sleep(0.8)

                # 停止
                idx += 1
                pulse = self._speed_to_pulse(0)
                with self._lock:
                    self._apply_pulse(pulse)
                    self._current_speed = 0.0
                    if self._on_speed_changed:
                        self._on_speed_changed(0.0)
                report(50, "停止")
                time.sleep(0.4)

                for spd in ccw_steps:
                    idx += 1
                    pulse = self._speed_to_pulse(spd)
                    with self._lock:
                        self._apply_pulse(pulse)
                        self._current_speed = float(spd)
                        if self._on_speed_changed:
                            self._on_speed_changed(float(spd))
                    report(50 + idx / total * 45, f"逆时针 {abs(spd)}%")
                    time.sleep(0.8)

                # 最终停止
                pulse = self._speed_to_pulse(0)
                with self._lock:
                    self._apply_pulse(pulse)
                    self._current_speed = 0.0
                    if self._on_speed_changed:
                        self._on_speed_changed(0.0)
                report(100, "停止")

            if on_done:
                on_done(True, "自检完成 ✓")

        except Exception as e:
            if on_done:
                on_done(False, f"自检失败: {e}")


class ServoController:
    """多通道舵机管理器，管理最多 16 路舵机"""

    MAX_CHANNELS = 16

    def __init__(self, i2c_address: int = 0x40, i2c_bus: int = 1, freq_hz: float = 50.0):
        self._pca = PCA9685(address=i2c_address, bus=i2c_bus)
        self._global_freq = freq_hz
        self._pca.set_pwm_freq(freq_hz)
        self._channels: dict[int, ServoChannel] = {}

    def get_channel(self, channel: int,
                    config: Optional[ServoConfig] = None) -> ServoChannel:
        """
        获取（或创建）指定通道的舵机控制器

        :param channel: 通道 (0~15)
        :param config:  新建时使用的配置，已存在则忽略
        """
        if channel not in self._channels:
            self._channels[channel] = ServoChannel(self._pca, channel, config)
        return self._channels[channel]

    def reconfigure_channel(self, channel: int, config: ServoConfig) -> ServoChannel:
        """重新配置指定通道（仅在全局频率变化时才重设 PWM 频率）"""
        ch = self.get_channel(channel, config)
        # 只有频率真正变化时才调用 set_pwm_freq，避免打断其他通道
        if abs(config.pwm_freq_hz - self._global_freq) > 0.5:
            self._global_freq = config.pwm_freq_hz
            self._pca.set_pwm_freq(config.pwm_freq_hz)
        # 更新通道配置（不重复设置频率）
        old_freq = config.pwm_freq_hz
        ch._config = config  # 直接更新，跳过 set_config 内部的 set_pwm_freq
        return ch

    def stop_all(self):
        """停止所有通道"""
        for ch in self._channels.values():
            ch.stop()

    def center_all(self):
        """所有通道居中"""
        for ch in self._channels.values():
            ch.center()

    def release_all(self):
        """释放所有通道"""
        self._pca.reset_all()

    @property
    def pca(self) -> PCA9685:
        return self._pca

    def close(self):
        self._pca.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
