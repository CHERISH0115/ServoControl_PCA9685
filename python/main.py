#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PCA9685 舵机上位机控制软件 - 主程序入口

运行方式:
    python3 main.py

依赖:
    PyQt5 smbus2

硬件:
    树莓派 + PCA9685 (I2C, 默认地址 0x40, 总线 /dev/i2c-1)
"""

import sys
import os

# 确保当前目录在 import 路径中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt, QCoreApplication
from PyQt5.QtGui import QFont
from main_window import MainWindow


def main():
    # 高 DPI 支持
    QCoreApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QCoreApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    app.setApplicationName("PCA9685 舵机控制")
    app.setApplicationVersion("1.0.0")
    app.setOrganizationName("servo-ctrl")

    # 默认字体
    font = QFont()
    font.setPointSize(10)
    app.setFont(font)

    window = MainWindow()
    window.show()

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
