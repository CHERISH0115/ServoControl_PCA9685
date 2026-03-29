#include "pca9685.h"
#include <fcntl.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <linux/i2c-dev.h>
#include <cmath>
#include <cstring>
#include <thread>
#include <chrono>
#include <sstream>

PCA9685::PCA9685(uint8_t address, int bus)
    : address_(address), busNum_(bus)
{
    std::string devPath = "/dev/i2c-" + std::to_string(bus);
    fd_ = ::open(devPath.c_str(), O_RDWR);
    if (fd_ < 0)
        throw PCA9685Error("无法打开 I2C 设备 " + devPath +
                           "，请确认已启用 I2C 接口");
    if (::ioctl(fd_, I2C_SLAVE, address_) < 0)
        throw PCA9685Error("无法设置 I2C 从地址 0x" +
                           std::to_string(address_));
    initDevice();
}

PCA9685::~PCA9685() { close(); }

void PCA9685::close() {
    if (fd_ >= 0) {
        try { resetAll(); } catch (...) {}
        ::close(fd_);
        fd_ = -1;
    }
}

void PCA9685::writeByte(uint8_t reg, uint8_t value) {
    uint8_t buf[2] = {reg, value};
    if (::write(fd_, buf, 2) != 2) {
        std::ostringstream ss;
        ss << "I2C 写入失败 reg=0x" << std::hex << (int)reg;
        throw PCA9685Error(ss.str());
    }
}

uint8_t PCA9685::readByte(uint8_t reg) {
    if (::write(fd_, &reg, 1) != 1)
        throw PCA9685Error("I2C 寄存器定位失败");
    uint8_t val = 0;
    if (::read(fd_, &val, 1) != 1)
        throw PCA9685Error("I2C 读取失败");
    return val;
}

void PCA9685::initDevice() {
    writeByte(PCA9685_MODE1, 0x00);
    std::this_thread::sleep_for(std::chrono::milliseconds(5));
    writeByte(PCA9685_MODE2, PCA9685_OUTDRV);
    writeByte(PCA9685_MODE1, PCA9685_ALLCALL);
    std::this_thread::sleep_for(std::chrono::milliseconds(5));
    uint8_t mode1 = readByte(PCA9685_MODE1);
    mode1 &= ~PCA9685_SLEEP;
    writeByte(PCA9685_MODE1, mode1);
    std::this_thread::sleep_for(std::chrono::milliseconds(5));
}

void PCA9685::setPwmFreq(double freqHz) {
    if (freqHz < 24 || freqHz > 1526)
        throw PCA9685Error("频率超出范围 (24~1526 Hz)");
    freq_ = freqHz;
    int prescale = static_cast<int>(std::round(25000000.0 / (4096.0 * freqHz))) - 1;
    if (prescale < 3)  prescale = 3;
    if (prescale > 255) prescale = 255;
    uint8_t oldMode = readByte(PCA9685_MODE1);
    uint8_t newMode = (oldMode & 0x7F) | PCA9685_SLEEP;
    writeByte(PCA9685_MODE1, newMode);
    writeByte(PCA9685_PRESCALE, static_cast<uint8_t>(prescale));
    writeByte(PCA9685_MODE1, oldMode);
    std::this_thread::sleep_for(std::chrono::milliseconds(5));
    writeByte(PCA9685_MODE1, oldMode | PCA9685_RESTART | PCA9685_AI);
}

void PCA9685::setPwm(int channel, int on, int off) {
    if (channel < 0 || channel > 15)
        throw PCA9685Error("通道编号超出范围: " + std::to_string(channel));
    uint8_t reg = PCA9685_LED0_ON_L + 4 * channel;
    writeByte(reg,     on  & 0xFF);
    writeByte(reg + 1, on  >> 8);
    writeByte(reg + 2, off & 0xFF);
    writeByte(reg + 3, off >> 8);
}

void PCA9685::setPulseWidth(int channel, double pulseUs) {
    double periodUs = 1000000.0 / freq_;
    int offCount = static_cast<int>(std::round((pulseUs / periodUs) * 4096));
    if (offCount < 0)    offCount = 0;
    if (offCount > 4095) offCount = 4095;
    setPwm(channel, 0, offCount);
}

void PCA9685::setAllPwm(int on, int off) {
    writeByte(PCA9685_ALL_ON_L,     on  & 0xFF);
    writeByte(PCA9685_ALL_ON_L + 1, on  >> 8);
    writeByte(PCA9685_ALL_ON_L + 2, off & 0xFF);
    writeByte(PCA9685_ALL_ON_L + 3, off >> 8);
}

void PCA9685::resetChannel(int channel) { setPwm(channel, 0, 0); }
void PCA9685::resetAll()               { setAllPwm(0, 0); }
