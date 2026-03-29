#include "servo_controller.h"
#include <cmath>
#include <algorithm>
#include <chrono>
#include <sstream>

// ── ServoChannel ──────────────────────────────────────────────────────────

ServoChannel::ServoChannel(PCA9685* pca, int channel, ServoConfig cfg)
    : pca_(pca), channel_(channel), config_(cfg),
      currentPulseUs_(cfg.neutralPulseUs)
{
    applyPulse(currentPulseUs_);
}

ServoChannel::~ServoChannel() { stopSmooth(); }

void ServoChannel::setConfig(const ServoConfig& cfg) {
    stopSmooth();
    std::lock_guard<std::mutex> lk(lock_);
    config_ = cfg;
}

void ServoChannel::setCallbacks(
    std::function<void(double)> onAngle,
    std::function<void(double)> onSpeed,
    std::function<void(double)> onPulse)
{
    onAngleChanged_ = onAngle;
    onSpeedChanged_ = onSpeed;
    onPulseChanged_ = onPulse;
}

void ServoChannel::applyPulse(double pulse) {
    const auto& c = config_;
    pulse = std::clamp(pulse, c.minPulseUs, c.maxPulseUs);
    currentPulseUs_ = pulse;
    pca_->setPulseWidth(channel_, pulse);
    if (onPulseChanged_) onPulseChanged_(pulse);
}

double ServoChannel::pulseToAngle(double pulse) const {
    const auto& c = config_;
    double span = c.maxPulseUs - c.minPulseUs;
    if (span == 0) return c.minAngle;
    return c.minAngle + (pulse - c.minPulseUs) / span * (c.maxAngle - c.minAngle);
}

double ServoChannel::angleToPulse(double angle) const {
    const auto& c = config_;
    angle = std::clamp(angle, c.minAngle, c.maxAngle);
    double span = c.maxAngle - c.minAngle;
    if (span == 0) return c.minPulseUs;
    return c.minPulseUs + (angle - c.minAngle) / span * (c.maxPulseUs - c.minPulseUs);
}

double ServoChannel::speedToPulse(double spd) const {
    const auto& c = config_;
    spd = std::clamp(spd, -100.0, 100.0);
    double n    = c.neutralPulseUs;
    double dead = c.deadBandUs;
    if (std::abs(spd) < 1e-3) return n;
    if (spd > 0)
        return n + dead + (spd / 100.0) * (c.maxPulseUs - n - dead);
    else
        return n - dead - (std::abs(spd) / 100.0) * (n - dead - c.minPulseUs);
}

double ServoChannel::pulseToSpeed(double pulse) const {
    const auto& c = config_;
    double n    = c.neutralPulseUs;
    double dead = c.deadBandUs;
    if (std::abs(pulse - n) <= dead) return 0.0;
    if (pulse > n) {
        double span = c.maxPulseUs - n - dead;
        return span > 0 ? std::min(100.0, (pulse - n - dead) / span * 100.0) : 0.0;
    } else {
        double span = n - dead - c.minPulseUs;
        return span > 0 ? std::max(-100.0, -(n - dead - pulse) / span * 100.0) : 0.0;
    }
}

void ServoChannel::stopSmooth() {
    smoothStop_.store(true);
    if (smoothThread_.joinable()) smoothThread_.join();
    smoothStop_.store(false);
}

void ServoChannel::smoothMove(double targetPulse, double speedDegS) {
    const double dt = 0.02;
    const auto& c  = config_;
    double pulsePer = (c.maxPulseUs - c.minPulseUs) / (c.maxAngle - c.minAngle);
    double step     = speedDegS * dt * pulsePer;

    while (!smoothStop_.load()) {
        std::lock_guard<std::mutex> lk(lock_);
        double diff = targetPulse - currentPulseUs_;
        if (std::abs(diff) <= step) {
            applyPulse(targetPulse);
            currentAngle_ = pulseToAngle(targetPulse);
            if (onAngleChanged_) onAngleChanged_(currentAngle_);
            break;
        }
        double newPulse = currentPulseUs_ + (diff > 0 ? step : -step);
        applyPulse(newPulse);
        currentAngle_ = pulseToAngle(newPulse);
        if (onAngleChanged_) onAngleChanged_(currentAngle_);
        std::this_thread::sleep_for(std::chrono::milliseconds(20));
    }
}

void ServoChannel::setAngle(double angle, double speedDegS) {
    if (config_.type != ServoType::SERVO_180) return;
    stopSmooth();
    double target = angleToPulse(angle);
    double effSpd = speedDegS > 0 ? speedDegS : config_.maxSpeedDegS;
    if (effSpd > 0) {
        smoothThread_ = std::thread(&ServoChannel::smoothMove, this, target, effSpd);
    } else {
        std::lock_guard<std::mutex> lk(lock_);
        applyPulse(target);
        currentAngle_ = pulseToAngle(target);
        if (onAngleChanged_) onAngleChanged_(currentAngle_);
    }
}

void ServoChannel::setSpeed(double speedPct) {
    if (config_.type != ServoType::SERVO_360) return;
    stopSmooth();
    double pulse = speedToPulse(speedPct);
    std::lock_guard<std::mutex> lk(lock_);
    applyPulse(pulse);
    currentSpeed_ = speedPct;
    if (onSpeedChanged_) onSpeedChanged_(speedPct);
}

void ServoChannel::setPulseUs(double pulseUs) {
    stopSmooth();
    std::lock_guard<std::mutex> lk(lock_);
    applyPulse(pulseUs);
    if (config_.type == ServoType::SERVO_180) {
        currentAngle_ = pulseToAngle(pulseUs);
        if (onAngleChanged_) onAngleChanged_(currentAngle_);
    } else {
        currentSpeed_ = pulseToSpeed(pulseUs);
        if (onSpeedChanged_) onSpeedChanged_(currentSpeed_);
    }
}

void ServoChannel::stop() {
    stopSmooth();
    std::lock_guard<std::mutex> lk(lock_);
    if (config_.type == ServoType::SERVO_360) {
        applyPulse(config_.neutralPulseUs);
        currentSpeed_ = 0.0;
        if (onSpeedChanged_) onSpeedChanged_(0.0);
    }
}

void ServoChannel::center() {
    if (config_.type == ServoType::SERVO_180) setAngle(90.0);
    else stop();
}

void ServoChannel::release() {
    stopSmooth();
    std::lock_guard<std::mutex> lk(lock_);
    pca_->resetChannel(channel_);
}

void ServoChannel::runSelfTest(
    std::function<void(double, const std::string&)> onProgress,
    std::function<void(bool,  const std::string&)>  onDone)
{
    auto rep = [&](double pct, const std::string& msg) {
        if (onProgress) onProgress(pct, msg);
    };
    try {
        if (config_.type == ServoType::SERVO_180) {
            struct Step { double angle; const char* label; double pct; };
            Step steps[] = {
                {  0,  "→ 0°",    10}, { 45, "→ 45°",  25},
                { 90,  "→ 90°",   40}, {135, "→ 135°", 60},
                {180,  "→ 180°",  75}, {135, "← 135°", 82},
                { 90,  "← 90°",   90}, { 45, "← 45°",  95},
                {  0,  "← 0°",    98}, { 90, "归中 90°",100},
            };
            rep(0, "自检开始");
            for (auto& s : steps) {
                if (smoothStop_.load()) break;
                double pulse = angleToPulse(s.angle);
                { std::lock_guard<std::mutex> lk(lock_);
                  applyPulse(pulse); currentAngle_ = s.angle;
                  if (onAngleChanged_) onAngleChanged_(s.angle); }
                rep(s.pct, s.label);
                std::this_thread::sleep_for(std::chrono::milliseconds(550));
            }
        } else {
            int cw[]  = {25, 50, 100};
            int ccw[] = {-25, -50, -100};
            int total = 8;
            int idx   = 0;
            rep(0, "自检开始");
            for (int spd : cw) {
                ++idx;
                double pulse = speedToPulse(spd);
                { std::lock_guard<std::mutex> lk(lock_);
                  applyPulse(pulse); currentSpeed_ = spd;
                  if (onSpeedChanged_) onSpeedChanged_((double)spd); }
                rep(idx * 1.0 / total * 45, "顺时针 " + std::to_string(spd) + "%");
                std::this_thread::sleep_for(std::chrono::milliseconds(800));
            }
            ++idx;
            { std::lock_guard<std::mutex> lk(lock_);
              applyPulse(config_.neutralPulseUs); currentSpeed_ = 0;
              if (onSpeedChanged_) onSpeedChanged_(0.0); }
            rep(50, "停止");
            std::this_thread::sleep_for(std::chrono::milliseconds(400));
            for (int spd : ccw) {
                ++idx;
                double pulse = speedToPulse(spd);
                { std::lock_guard<std::mutex> lk(lock_);
                  applyPulse(pulse); currentSpeed_ = spd;
                  if (onSpeedChanged_) onSpeedChanged_((double)spd); }
                rep(50 + idx * 1.0 / total * 45, "逆时针 " + std::to_string(-spd) + "%");
                std::this_thread::sleep_for(std::chrono::milliseconds(800));
            }
            { std::lock_guard<std::mutex> lk(lock_);
              applyPulse(config_.neutralPulseUs); currentSpeed_ = 0;
              if (onSpeedChanged_) onSpeedChanged_(0.0); }
            rep(100, "停止");
        }
        if (onDone) onDone(true, "自检完成 ✓");
    } catch (const std::exception& e) {
        if (onDone) onDone(false, std::string("自检失败: ") + e.what());
    }
}

void ServoChannel::selfTest(
    std::function<void(double, const std::string&)> onProgress,
    std::function<void(bool,  const std::string&)>  onDone)
{
    stopSmooth();
    // 使用 shared_ptr 确保回调时对象仍然存在
    auto self = std::make_shared<std::function<void()>>([this, onProgress, onDone]() {
        runSelfTest(onProgress, onDone);
    });
    smoothThread_ = std::thread([self]() { (*self)(); });
}

// ── ServoController ──────────────────────────────────────────────────────

ServoController::ServoController(uint8_t i2cAddr, int i2cBus, double freqHz)
    : pca_(std::make_unique<PCA9685>(i2cAddr, i2cBus)), globalFreq_(freqHz)
{
    pca_->setPwmFreq(freqHz);
}

ServoController::~ServoController() {}

ServoChannel* ServoController::getChannel(int ch, ServoConfig cfg) {
    auto it = channels_.find(ch);
    if (it == channels_.end()) {
        channels_[ch] = std::make_unique<ServoChannel>(pca_.get(), ch, cfg);
    }
    return channels_[ch].get();
}

ServoChannel* ServoController::reconfigureChannel(int ch, const ServoConfig& cfg) {
    auto* chan = getChannel(ch, cfg);
    if (std::abs(cfg.pwmFreqHz - globalFreq_) > 0.5) {
        globalFreq_ = cfg.pwmFreqHz;
        pca_->setPwmFreq(cfg.pwmFreqHz);
    }
    chan->setConfig(cfg);
    return chan;
}

void ServoController::stopAll()    { for (auto& p : channels_) p.second->stop(); }
void ServoController::centerAll()  { for (auto& p : channels_) p.second->center(); }
void ServoController::releaseAll() { pca_->resetAll(); }
