#pragma once
#include "pca9685.h"
#include <functional>
#include <memory>
#include <mutex>
#include <thread>
#include <atomic>
#include <unordered_map>
#include <QMetaType>

enum class ServoType { SERVO_180, SERVO_360 };
Q_DECLARE_METATYPE(ServoType)

struct ServoConfig {
    ServoType type          = ServoType::SERVO_180;
    double    minPulseUs    = 500.0;
    double    maxPulseUs    = 2500.0;
    double    neutralPulseUs= 1500.0;
    double    pwmFreqHz     = 50.0;
    double    minAngle      = 0.0;
    double    maxAngle      = 180.0;
    double    deadBandUs    = 20.0;
    double    maxSpeedDegS  = 0.0;
};

class ServoChannel {
public:
    ServoChannel(PCA9685* pca, int channel, ServoConfig cfg = {});
    ~ServoChannel();

    int          channel()       const { return channel_; }
    ServoConfig  config()        const { return config_; }
    ServoType    servoType()     const { return config_.type; }
    double       currentAngle()  const { return currentAngle_; }
    double       currentSpeed()  const { return currentSpeed_; }
    double       currentPulse()  const { return currentPulseUs_; }

    void setConfig(const ServoConfig& cfg);
    void setCallbacks(
        std::function<void(double)> onAngle = nullptr,
        std::function<void(double)> onSpeed = nullptr,
        std::function<void(double)> onPulse = nullptr
    );

    void setAngle(double angle, double speedDegS = 0.0);
    void setSpeed(double speedPct);
    void setPulseUs(double pulseUs);
    void stop();
    void center();
    void release();

    // 自检：在后台线程执行
    void selfTest(
        std::function<void(double, const std::string&)> onProgress = nullptr,
        std::function<void(bool,  const std::string&)>  onDone     = nullptr
    );

private:
    double pulseToAngle(double pulse) const;
    double angleToPulse(double angle) const;
    double speedToPulse(double speed) const;
    double pulseToSpeed(double pulse) const;
    void   applyPulse(double pulse);
    void   stopSmooth();
    void   smoothMove(double targetPulse, double speedDegS);
    void   runSelfTest(
        std::function<void(double, const std::string&)> onProgress,
        std::function<void(bool,  const std::string&)>  onDone
    );

    PCA9685*    pca_;
    int         channel_;
    ServoConfig config_;
    double      currentPulseUs_;
    double      currentAngle_  = 90.0;
    double      currentSpeed_  = 0.0;
    std::mutex  lock_;

    std::thread      smoothThread_;
    std::atomic_bool smoothStop_{false};

    std::function<void(double)> onAngleChanged_;
    std::function<void(double)> onSpeedChanged_;
    std::function<void(double)> onPulseChanged_;
};

class ServoController {
public:
    explicit ServoController(uint8_t i2cAddr = 0x40, int i2cBus = 1, double freqHz = 50.0);
    ~ServoController();

    ServoChannel* getChannel(int ch, ServoConfig cfg = {});
    ServoChannel* reconfigureChannel(int ch, const ServoConfig& cfg);
    void stopAll();
    void centerAll();
    void releaseAll();
    PCA9685* pca() { return pca_.get(); }
    double globalFreq() const { return globalFreq_; }

private:
    std::unique_ptr<PCA9685> pca_;
    std::unordered_map<int, std::unique_ptr<ServoChannel>> channels_;
    double globalFreq_;
};
