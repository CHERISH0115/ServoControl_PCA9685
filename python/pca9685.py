#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PCA9685 PWM 控制器底层驱动
通过 I2C 与 PCA9685 芯片通信，控制 16 路 PWM 输出
"""

import time
import smbus2


# PCA9685 寄存器地址
PCA9685_ADDRESS    = 0x40   # 默认 I2C 地址
MODE1              = 0x00
MODE2              = 0x01
SUBADR1            = 0x02
SUBADR2            = 0x03
SUBADR3            = 0x04
PRESCALE           = 0xFE
LED0_ON_L          = 0x06
LED0_ON_H          = 0x07
LED0_OFF_L         = 0x08
LED0_OFF_H         = 0x09
ALL_LED_ON_L       = 0xFA
ALL_LED_ON_H       = 0xFB
ALL_LED_OFF_L      = 0xFC
ALL_LED_OFF_H      = 0xFD

# MODE1 位
RESTART            = 0x80
SLEEP              = 0x10
ALLCALL            = 0x01
AI                 = 0x20   # 自动递增

# MODE2 位
OUTDRV             = 0x04


class PCA9685Error(Exception):
    """PCA9685 驱动异常"""
    pass


class PCA9685:
    """
    PCA9685 16路 PWM 驱动控制器
    支持树莓派 I2C 接口
    """

    def __init__(self, address: int = PCA9685_ADDRESS, bus: int = 1):
        """
        初始化 PCA9685

        :param address: I2C 设备地址 (默认 0x40)
        :param bus: I2C 总线编号 (树莓派通常为 1)
        """
        self.address = address
        self.bus_num = bus
        self._bus = None
        self._freq = 50  # 默认 50Hz
        self._connect()

    def _connect(self):
        """建立 I2C 连接"""
        try:
            self._bus = smbus2.SMBus(self.bus_num)
            self._init_device()
        except FileNotFoundError:
            raise PCA9685Error(
                f"找不到 I2C 总线 {self.bus_num}，请确认已启用 I2C 接口。"
                "运行: sudo raspi-config -> Interfacing Options -> I2C -> Enable"
            )
        except OSError as e:
            raise PCA9685Error(
                f"无法连接 PCA9685 (地址 0x{self.address:02X})：{e}。"
                "请检查接线和 I2C 地址"
            )

    def _init_device(self):
        """初始化芯片寄存器"""
        self._write_byte(MODE1, 0x00)  # 复位到正常模式
        time.sleep(0.005)
        self._write_byte(MODE2, OUTDRV)  # 图腾柱输出
        self._write_byte(MODE1, ALLCALL)
        time.sleep(0.005)
        mode1 = self._read_byte(MODE1)
        mode1 &= ~SLEEP  # 唤醒
        self._write_byte(MODE1, mode1)
        time.sleep(0.005)

    def _write_byte(self, reg: int, value: int):
        """写单字节到寄存器"""
        try:
            self._bus.write_byte_data(self.address, reg, value)
        except OSError as e:
            raise PCA9685Error(f"I2C 写入失败 reg=0x{reg:02X}: {e}")

    def _read_byte(self, reg: int) -> int:
        """从寄存器读单字节"""
        try:
            return self._bus.read_byte_data(self.address, reg)
        except OSError as e:
            raise PCA9685Error(f"I2C 读取失败 reg=0x{reg:02X}: {e}")

    def set_pwm_freq(self, freq_hz: float):
        """
        设置 PWM 频率

        :param freq_hz: 目标频率 (24 ~ 1526 Hz)，舵机通常使用 50Hz
        """
        if not (24 <= freq_hz <= 1526):
            raise ValueError(f"频率超出范围 (24~1526 Hz)，当前: {freq_hz}")

        self._freq = freq_hz
        # 计算预分频值: prescale = round(osc_clock / (4096 * freq)) - 1
        # PCA9685 内部振荡器约 25MHz
        prescale_val = round(25_000_000.0 / (4096.0 * freq_hz)) - 1
        prescale_val = max(3, min(255, prescale_val))

        # 必须先进入 SLEEP 模式才能写 PRESCALE
        old_mode = self._read_byte(MODE1)
        new_mode = (old_mode & 0x7F) | SLEEP
        self._write_byte(MODE1, new_mode)
        self._write_byte(PRESCALE, prescale_val)
        self._write_byte(MODE1, old_mode)
        time.sleep(0.005)
        self._write_byte(MODE1, old_mode | RESTART | AI)

    def get_pwm_freq(self) -> float:
        """返回当前设置的 PWM 频率"""
        return self._freq

    def set_pwm(self, channel: int, on: int, off: int):
        """
        设置指定通道的 PWM on/off 计数值 (0~4095)

        :param channel: 通道编号 (0~15)
        :param on:  PWM 上升沿计数
        :param off: PWM 下降沿计数
        """
        if not (0 <= channel <= 15):
            raise ValueError(f"通道编号超出范围 (0~15): {channel}")
        if not (0 <= on <= 4095) or not (0 <= off <= 4095):
            raise ValueError(f"计数值超出范围 (0~4095): on={on}, off={off}")

        reg_base = LED0_ON_L + 4 * channel
        self._write_byte(reg_base,     on  & 0xFF)
        self._write_byte(reg_base + 1, on  >> 8)
        self._write_byte(reg_base + 2, off & 0xFF)
        self._write_byte(reg_base + 3, off >> 8)

    def set_pulse_width(self, channel: int, pulse_us: float):
        """
        直接设置脉冲宽度（微秒）

        :param channel:   通道 (0~15)
        :param pulse_us:  脉宽（微秒）
        """
        period_us = 1_000_000.0 / self._freq
        off_count = round((pulse_us / period_us) * 4096)
        off_count = max(0, min(4095, off_count))
        self.set_pwm(channel, 0, off_count)

    def set_all_pwm(self, on: int, off: int):
        """设置全部 16 个通道为相同 PWM 值"""
        self._write_byte(ALL_LED_ON_L,  on  & 0xFF)
        self._write_byte(ALL_LED_ON_H,  on  >> 8)
        self._write_byte(ALL_LED_OFF_L, off & 0xFF)
        self._write_byte(ALL_LED_OFF_H, off >> 8)

    def reset_channel(self, channel: int):
        """复位指定通道（关闭输出）"""
        self.set_pwm(channel, 0, 0)

    def reset_all(self):
        """复位全部通道"""
        self.set_all_pwm(0, 0)

    def close(self):
        """释放 I2C 总线"""
        if self._bus:
            try:
                self.reset_all()
            except Exception:
                pass
            self._bus.close()
            self._bus = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def __del__(self):
        self.close()

    def scan_i2c(self) -> list:
        """扫描 I2C 总线上的设备地址列表"""
        found = []
        for addr in range(0x03, 0x78):
            try:
                self._bus.read_byte(addr)
                found.append(addr)
            except OSError:
                pass
        return found
