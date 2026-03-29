#!/bin/bash
# C++ 项目编译和运行脚本

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BUILD_DIR="$SCRIPT_DIR/build"

# 创建构建目录
mkdir -p "$BUILD_DIR"
cd "$BUILD_DIR"

# 编译
echo "[INFO] 编译 C++ 项目..."
cmake ..
make -j$(nproc)

# 运行
echo "[INFO] 启动应用..."
export WAYLAND_DISPLAY=wayland-0
export XDG_RUNTIME_DIR=/run/user/1000
export QT_QPA_PLATFORM=wayland
./servo_control
