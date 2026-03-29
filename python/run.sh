#!/bin/bash
# PCA9685 舵机上位机启动脚本
# 自动检测 Wayland/X11 显示环境

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# 自动查找 Wayland socket
if [ -z "$WAYLAND_DISPLAY" ]; then
    UID_VAL=$(id -u)
    if [ -S "/run/user/${UID_VAL}/wayland-0" ]; then
        export WAYLAND_DISPLAY=wayland-0
        export XDG_RUNTIME_DIR=/run/user/${UID_VAL}
        export QT_QPA_PLATFORM=wayland
        echo "[INFO] 使用 Wayland 显示: wayland-0"
    elif [ -n "$DISPLAY" ]; then
        export QT_QPA_PLATFORM=xcb
        echo "[INFO] 使用 X11 显示: $DISPLAY"
    else
        echo "[ERROR] 未找到可用的显示环境 (Wayland/X11)"
        echo "请在桌面环境的终端中运行此脚本"
        exit 1
    fi
fi

exec python3 main.py "$@"
