#pragma once
#include <cstdint>
#include <string>
#include <stdexcept>

// PCA9685 寄存器
constexpr uint8_t PCA9685_MODE1      = 0x00;
constexpr uint8_t PCA9685_MODE2      = 0x01;
constexpr uint8_t PCA9685_PRESCALE   = 0xFE;
constexpr uint8_t PCA9685_LED0_ON_L  = 0x06;
constexpr uint8_t PCA9685_ALL_ON_L   = 0xFA;
constexpr uint8_t PCA9685_RESTART    = 0x80;
constexpr uint8_t PCA9685_SLEEP      = 0x10;
constexpr uint8_t PCA9685_ALLCALL    = 0x01;
constexpr uint8_t PCA9685_AI         = 0x20;
constexpr uint8_t PCA9685_OUTDRV     = 0x04;

class PCA9685Error : public std::runtime_error {
public:
    explicit PCA9685Error(const std::string& msg) : std::runtime_error(msg) {}
};

class PCA9685 {
public:
    explicit PCA9685(uint8_t address = 0x40, int bus = 1);
    ~PCA9685();

    void setPwmFreq(double freqHz);
    double getPwmFreq() const { return freq_; }
    void setPwm(int channel, int on, int off);
    void setPulseWidth(int channel, double pulseUs);
    void setAllPwm(int on, int off);
    void resetChannel(int channel);
    void resetAll();
    void close();

private:
    void writeByte(uint8_t reg, uint8_t value);
    uint8_t readByte(uint8_t reg);
    void initDevice();

    int      fd_      = -1;
    uint8_t  address_ = 0x40;
    int      busNum_  = 1;
    double   freq_    = 50.0;
};
