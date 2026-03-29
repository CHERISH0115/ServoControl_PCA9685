# ServoControl - PCA9685 舵机上位机控制软件

一个功能完整的 PCA9685 PWM 舵机驱动板上位机控制软件，支持 Python 和 C++ 两个版本，提供实时仪表盘、PWM 示波器和自检功能。

## ✨ 特性

### 核心功能
- **多舵机支持**：最多 16 路独立舵机控制
- **双舵机类型**：180° 定位舵机 + 360° 连续旋转舵机
- **实时反馈**：仪表盘指针动画 + PWM 示波器波形显示
- **自检功能**：单通道全角度/全速度自动扫描
- **平滑运动**：可配置速度的平滑过渡控制

### UI 组件
- **仪表盘（GaugeDial）**
  - 180° 舵机：半圆弧指针显示 0~180°
  - 360° 舵机：圆形速度表显示 -100% ~ +100%
  - 16ms 帧率平滑动画

- **PWM 示波器（OscilloscopeWidget）**
  - 实时波形显示（可调 1~6 个周期）
  - 余晖效果（历史轨迹渐隐）
  - 脉宽和周期标注
  - 右侧信息面板（FREQ、PERIOD、PULSE、DUTY、MIN、MAX、NEUT）
  - 占空比进度条

### 硬件支持
- **PCA9685 I2C 驱动**
  - 直接操作 `/dev/i2c-*` 设备（Python + C++）
  - 支持 I2C 地址和总线号配置
  - PWM 频率范围 24~1526 Hz

## 🚀 快速开始

### 系统要求
- 树莓派 OS (Bookworm) 或其他 Linux 系统
- Python 3.8+ 或 C++17 编译器
- Qt5 开发库（C++ 版本）

### Python 版本（推荐开发）
```bash
cd servo_test/python
pip install -r requirements.txt
./run.sh
```

### C++ 版本（编译型，性能更优）
```bash
cd servo_test/cpp
chmod +x build.sh
./build.sh
```

## 📊 项目结构

```
servo_test/
├── python/                     # Python + PyQt5 版本
│   ├── main.py                 # 程序入口
│   ├── main_window.py          # 主窗口（687 行）
│   ├── servo_channel_widget.py # 单通道控制面板（592 行）
│   ├── oscilloscope_widget.py  # PWM 示波器组件（384 行）
│   ├── servo_controller.py     # 舵机控制逻辑（491 行）
│   ├── pca9685.py              # I2C 驱动层（208 行）
│   ├── requirements.txt
│   └── run.sh
│
└── cpp/                        # C++ + Qt5 版本
    ├── CMakeLists.txt
    ├── main.cpp
    ├── pca9685.h / .cpp
    ├── servo_controller.h / .cpp
    ├── gauge_dial.h / .cpp
    ├── oscilloscope_widget.h / .cpp
    ├── servo_channel_widget.h / .cpp
    ├── main_window.h / .cpp
    ├── build.sh
    └── README.md
```

## 🎨 UI 设计

- **配色方案**：Catppuccin Mocha（深色主题）
- **字体**：Monospace（等宽字体）
- **布局**：紧凑单列（标题 → 仪表盘 → 示波器 → 配置 → 控制 → 按钮 → 进度条）
- **响应式**：通道卡片宽度 260~320px，可横向滚动

## 📈 性能对比

| 指标 | Python | C++ |
|------|--------|-----|
| 启动时间 | ~1.5s | ~0.5s |
| 内存占用 | ~50MB | ~30MB |
| UI 响应延迟 | <50ms | <30ms |
| I2C 通信 | 相同 | 相同 |

## 🔧 技术栈

| 层级 | Python | C++ |
|------|--------|-----|
| UI 框架 | PyQt5 | Qt5 |
| 硬件驱动 | smbus2 | Linux ioctl |
| 并发 | threading.Thread | std::thread |
| 构建 | pip | CMake |

## 🛠️ 故障排查

### I2C 连接失败
```bash
# 检查 I2C 设备
i2cdetect -y 1

# 启用 I2C 接口
sudo raspi-config
# Interface Options → I2C → Enable
```

### Python 依赖缺失
```bash
cd python
pip install -r requirements.txt
```

### C++ 编译失败
```bash
# 安装 Qt5 开发库
sudo apt install qt5-qmake qt5-default libqt5gui5 libqt5core5a

# 清理构建目录重新编译
rm -rf cpp/build
cd cpp && ./build.sh
```

## 📝 功能清单

✅ **已实现**
- [x] PCA9685 I2C 驱动（Python + C++）
- [x] 180° 定位舵机控制
- [x] 360° 连续旋转舵机控制
- [x] 仪表盘实时显示（指针动画）
- [x] PWM 示波器波形显示
- [x] 单通道自检（全角度/全速度扫描）
- [x] 脉宽配置管理
- [x] 平滑运动控制
- [x] 多通道独立管理（最多 16 路）
- [x] 实时状态反馈

## 💡 使用场景

- **机器人项目**：多舵机协调控制
- **教学演示**：PWM 信号可视化学习
- **硬件调试**：舵机参数快速测试
- **自动化系统**：舵机驱动板上位机

## 📄 许可证

MIT License

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

## 📧 联系方式

如有问题或建议，欢迎通过 GitHub Issues 联系。

---

**项目创建日期**：2026-03-29  
**开发环境**：树莓派 OS (Bookworm) + Python 3.11 + Qt5  
**代码行数**：~3,800 行
