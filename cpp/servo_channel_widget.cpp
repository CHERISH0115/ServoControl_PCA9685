#include "servo_channel_widget.h"
#include <QVBoxLayout>
#include <QHBoxLayout>
#include <QGridLayout>
#include <QStyle>
#include <QTimer>
#include <cmath>

ServoChannelWidget::ServoChannelWidget(int channel, QWidget* parent)
    : QWidget(parent), channel_(channel)
{
    setObjectName("ServoChannelWidget");
    initUi();
    applyType(ServoType::SERVO_180);
}

QLabel* ServoChannelWidget::makeLabel(const QString& text) {
    auto* l = new QLabel(text);
    l->setAlignment(Qt::AlignRight | Qt::AlignVCenter);
    l->setObjectName("fieldLabel");
    return l;
}

ServoConfig ServoChannelWidget::buildConfig() const {
    ServoConfig c;
    c.type           = comboType_->currentData().value<ServoType>();
    c.minPulseUs     = spinMin_->value();
    c.maxPulseUs     = spinMax_->value();
    c.neutralPulseUs = spinNeutral_->value();
    c.pwmFreqHz      = spinFreq_->value();
    return c;
}

void ServoChannelWidget::refreshOsc(double pulse) {
    osc_->setPwm(pulse, config_.pwmFreqHz,
                  config_.minPulseUs, config_.maxPulseUs, config_.neutralPulseUs);
}

void ServoChannelWidget::initUi() {
    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(6,6,6,6); root->setSpacing(4);

    auto* titleBar = new QWidget; titleBar->setObjectName("chTitleBar");
    auto* tbL = new QHBoxLayout(titleBar);
    tbL->setContentsMargins(4,2,4,2); tbL->setSpacing(6);
    lblTitle_  = new QLabel(QString("CH %1").arg(channel_,2,10,QChar('0')));
    lblTitle_->setObjectName("chTitle");
    lblStatus_ = new QLabel("● IDLE");
    lblStatus_->setObjectName("chStatusIdle");
    comboType_ = new QComboBox;
    comboType_->addItem("180°", QVariant::fromValue(ServoType::SERVO_180));
    comboType_->addItem("360°", QVariant::fromValue(ServoType::SERVO_360));
    comboType_->setFixedWidth(68);
    connect(comboType_, QOverload<int>::of(&QComboBox::currentIndexChanged),
            this, &ServoChannelWidget::onTypeChanged);
    tbL->addWidget(lblTitle_); tbL->addWidget(comboType_);
    tbL->addStretch(); tbL->addWidget(lblStatus_);
    root->addWidget(titleBar);

    dial_ = new GaugeDial; dial_->setFixedHeight(155); root->addWidget(dial_);
    osc_  = new OscilloscopeWidget; osc_->setFixedHeight(120); root->addWidget(osc_);

    auto* cfgG = new QGroupBox("Pulse Config"); cfgG->setObjectName("cfgGroup");
    auto* cgl  = new QGridLayout(cfgG);
    cgl->setSpacing(3); cgl->setContentsMargins(5,6,5,5);
    cgl->setColumnStretch(1,1); cgl->setColumnStretch(3,1);
    auto mkSpin = [](double lo,double hi,double val,double step){
        auto* s=new QDoubleSpinBox; s->setRange(lo,hi); s->setValue(val);
        s->setSingleStep(step); s->setDecimals(0); return s;
    };
    spinMin_     = mkSpin(400,1490,500,10);
    spinNeutral_ = mkSpin(900,2100,1500,10);
    spinMax_     = mkSpin(1510,3000,2500,10);
    spinFreq_    = mkSpin(24,400,50,1);
    cgl->addWidget(makeLabel("MIN:"),0,0); cgl->addWidget(spinMin_,0,1);
    cgl->addWidget(makeLabel("MID:"),0,2); cgl->addWidget(spinNeutral_,0,3);
    cgl->addWidget(makeLabel("MAX:"),1,0); cgl->addWidget(spinMax_,1,1);
    cgl->addWidget(makeLabel("Hz:"), 1,2); cgl->addWidget(spinFreq_,1,3);
    for (auto* s : {spinMin_,spinNeutral_,spinMax_,spinFreq_})
        connect(s,QOverload<double>::of(&QDoubleSpinBox::valueChanged),
                this,&ServoChannelWidget::onConfigEdited);
    root->addWidget(cfgG);

    auto* ctrlG = new QGroupBox("Motion Control"); ctrlG->setObjectName("ctrlGroup");
    auto* ctl   = new QVBoxLayout(ctrlG);
    ctl->setSpacing(4); ctl->setContentsMargins(5,6,5,5);

    frame180_ = new QFrame;
    auto* f180 = new QGridLayout(frame180_);
    f180->setContentsMargins(0,0,0,0); f180->setSpacing(3);
    f180->setColumnStretch(1,1); f180->setColumnStretch(3,1);
    spinAngle_ = new QDoubleSpinBox;
    spinAngle_->setRange(0,180); spinAngle_->setValue(90);
    spinAngle_->setSingleStep(0.5); spinAngle_->setDecimals(1); spinAngle_->setSuffix("°");
    connect(spinAngle_,QOverload<double>::of(&QDoubleSpinBox::valueChanged),
            this,&ServoChannelWidget::onAngleSpin);
    spinSpd180_ = new QDoubleSpinBox;
    spinSpd180_->setRange(0,720); spinSpd180_->setValue(0); spinSpd180_->setSingleStep(5);
    spinSpd180_->setSuffix("°/s"); spinSpd180_->setSpecialValueText("Max");
    sliderAngle_ = new QSlider(Qt::Horizontal);
    sliderAngle_->setRange(0,1800); sliderAngle_->setValue(900);
    sliderAngle_->setTickPosition(QSlider::TicksBelow); sliderAngle_->setTickInterval(300);
    connect(sliderAngle_,&QSlider::valueChanged,this,&ServoChannelWidget::onAngleSlider);
    f180->addWidget(makeLabel("Angle:"),0,0); f180->addWidget(spinAngle_,0,1);
    f180->addWidget(makeLabel("Speed:"),0,2); f180->addWidget(spinSpd180_,0,3);
    f180->addWidget(new QLabel("0°"),1,0); f180->addWidget(sliderAngle_,1,1,1,2);
    f180->addWidget(new QLabel("180°"),1,3);
    ctl->addWidget(frame180_);

    frame360_ = new QFrame;
    auto* f360 = new QGridLayout(frame360_);
    f360->setContentsMargins(0,0,0,0); f360->setSpacing(3); f360->setColumnStretch(1,1);
    spinSpd360_ = new QDoubleSpinBox;
    spinSpd360_->setRange(-100,100); spinSpd360_->setValue(0);
    spinSpd360_->setSingleStep(1); spinSpd360_->setDecimals(1); spinSpd360_->setSuffix("%");
    connect(spinSpd360_,QOverload<double>::of(&QDoubleSpinBox::valueChanged),
            this,&ServoChannelWidget::onSpeedSpin);
    sliderSpd_ = new QSlider(Qt::Horizontal);
    sliderSpd_->setRange(-1000,1000); sliderSpd_->setValue(0);
    sliderSpd_->setTickPosition(QSlider::TicksBelow); sliderSpd_->setTickInterval(250);
    connect(sliderSpd_,&QSlider::valueChanged,this,&ServoChannelWidget::onSpeedSlider);
    f360->addWidget(makeLabel("Speed:"),0,0); f360->addWidget(spinSpd360_,0,1);
    f360->addWidget(new QLabel("-100%"),1,0); f360->addWidget(sliderSpd_,1,1,1,2);
    f360->addWidget(new QLabel("+100%"),1,3);
    ctl->addWidget(frame360_);

    auto* pr = new QHBoxLayout; pr->setSpacing(4);
    pr->addWidget(makeLabel("Pulse:"));
    spinPulse_ = new QDoubleSpinBox;
    spinPulse_->setRange(400,3000); spinPulse_->setValue(1500);
    spinPulse_->setSingleStep(1); spinPulse_->setDecimals(0); spinPulse_->setSuffix("us");
    pr->addWidget(spinPulse_,1);
    btnSendPulse_ = new QPushButton("Send"); btnSendPulse_->setObjectName("btnSend");
    btnSendPulse_->setFixedWidth(44);
    connect(btnSendPulse_,&QPushButton::clicked,this,&ServoChannelWidget::onSendPulse);
    pr->addWidget(btnSendPulse_);
    ctl->addLayout(pr);
    root->addWidget(ctrlG);

    auto* br = new QHBoxLayout; br->setSpacing(4);
    btnCenter_  = new QPushButton("Center"); btnCenter_->setObjectName("btnCenter");
    btnStop_    = new QPushButton("Stop"); btnStop_->setObjectName("btnStop");
    btnRelease_ = new QPushButton("Release"); btnRelease_->setObjectName("btnRelease");
    btnTest_    = new QPushButton("Test"); btnTest_->setObjectName("btnTest");
    connect(btnCenter_,  &QPushButton::clicked,[this]{ emit centerCommand(channel_); });
    connect(btnStop_,    &QPushButton::clicked,[this]{ emit stopCommand(channel_); });
    connect(btnRelease_, &QPushButton::clicked,[this]{ emit releaseCommand(channel_); });
    connect(btnTest_,    &QPushButton::clicked,this,&ServoChannelWidget::onSelfTestClicked);
    br->addWidget(btnCenter_); br->addWidget(btnStop_);
    br->addWidget(btnRelease_); br->addWidget(btnTest_);
    root->addLayout(br);

    testBar_ = new QProgressBar;
    testBar_->setRange(0,100); testBar_->setValue(0); testBar_->setFixedHeight(14);
    testBar_->setTextVisible(true); testBar_->setFormat("Ready");
    testBar_->setObjectName("testProgressIdle");
    root->addWidget(testBar_);
}

void ServoChannelWidget::applyType(ServoType t) {
    bool is180 = (t == ServoType::SERVO_180);
    frame180_->setVisible(is180);
    frame360_->setVisible(!is180);
    dial_->setType(t);
}
void ServoChannelWidget::onTypeChanged(int) {
    config_ = buildConfig();
    applyType(config_.type);
    emit configChanged(channel_, config_);
}
void ServoChannelWidget::onConfigEdited() {
    config_ = buildConfig();
    emit configChanged(channel_, config_);
    refreshOsc(spinPulse_->value());
}
void ServoChannelWidget::updatePulseFromAngle(double angle) {
    double span = config_.maxAngle - config_.minAngle;
    if (span == 0) return;
    double pulse = config_.minPulseUs + (angle-config_.minAngle)/span*(config_.maxPulseUs-config_.minPulseUs);
    spinPulse_->blockSignals(true); spinPulse_->setValue(pulse); spinPulse_->blockSignals(false);
    dial_->setPulse(pulse); refreshOsc(pulse);
}
void ServoChannelWidget::updatePulseFromSpeed(double spd) {
    double n=config_.neutralPulseUs, d=config_.deadBandUs;
    double pulse = std::abs(spd)<1e-3 ? n : spd>0 ? n+d+(spd/100.0)*(config_.maxPulseUs-n-d) : n-d-(std::abs(spd)/100.0)*(n-d-config_.minPulseUs);
    spinPulse_->blockSignals(true); spinPulse_->setValue(pulse); spinPulse_->blockSignals(false);
    dial_->setPulse(pulse); refreshOsc(pulse);
}
void ServoChannelWidget::onAngleSpin(double val) {
    if (updating_) return;
    updating_=true; sliderAngle_->setValue((int)(val*10)); updating_=false;
    dial_->setAngle(val); updatePulseFromAngle(val);
    emit angleCommand(channel_, val, spinSpd180_->value()); setStatusActive();
}
void ServoChannelWidget::onAngleSlider(int raw) {
    if (updating_) return;
    double val=raw/10.0;
    updating_=true; spinAngle_->setValue(val); updating_=false;
    dial_->setAngle(val); updatePulseFromAngle(val);
    emit angleCommand(channel_, val, spinSpd180_->value()); setStatusActive();
}
void ServoChannelWidget::onSpeedSpin(double val) {
    if (updating_) return;
    updating_=true; sliderSpd_->setValue((int)(val*10)); updating_=false;
    dial_->setSpeed(val); updatePulseFromSpeed(val);
    emit speedCommand(channel_, val); setStatusActive();
}
void ServoChannelWidget::onSpeedSlider(int raw) {
    if (updating_) return;
    double val=raw/10.0;
    updating_=true; spinSpd360_->setValue(val); updating_=false;
    dial_->setSpeed(val); updatePulseFromSpeed(val);
    emit speedCommand(channel_, val); setStatusActive();
}
void ServoChannelWidget::onSendPulse() {
    double val=spinPulse_->value();
    emit pulseCommand(channel_,val);
    dial_->setPulse(val); refreshOsc(val); setStatusActive();
}
void ServoChannelWidget::onSelfTestClicked() {
    btnTest_->setEnabled(false); btnTest_->setText("Testing");
    testBar_->setValue(0); testBar_->setFormat("Testing...");
    testBar_->setObjectName("testProgressRunning");
    testBar_->style()->unpolish(testBar_); testBar_->style()->polish(testBar_);
    emit selfTestCommand(channel_);
}
void ServoChannelWidget::setStatusActive() {
    lblStatus_->setText("● ACTIVE"); lblStatus_->setObjectName("chStatusActive");
    lblStatus_->style()->unpolish(lblStatus_); lblStatus_->style()->polish(lblStatus_);
}
void ServoChannelWidget::updateAngle(double a) {
    dial_->setAngle(a);
    updating_=true; spinAngle_->setValue(a); sliderAngle_->setValue((int)(a*10)); updating_=false;
}
void ServoChannelWidget::updateSpeed(double s) {
    dial_->setSpeed(s);
    updating_=true; spinSpd360_->setValue(s); sliderSpd_->setValue((int)(s*10)); updating_=false;
}
void ServoChannelWidget::updatePulse(double p) {
    dial_->setPulse(p);
    spinPulse_->blockSignals(true); spinPulse_->setValue(p); spinPulse_->blockSignals(false);
    refreshOsc(p);
}
void ServoChannelWidget::updateSelfTestProgress(double pct, const QString& msg, double pulse) {
    testBar_->setValue((int)pct);
    ServoType t = comboType_->currentData().value<ServoType>();
    QString prefix = (t == ServoType::SERVO_180) ? "180°" : "360°";
    testBar_->setFormat(QString("%1 %2  %3%").arg(prefix, msg).arg((int)pct));
    
    if (pulse > 0) {
        // 只更新数据，不触发绘制
        if (t == ServoType::SERVO_180) {
            double span = config_.maxPulseUs - config_.minPulseUs;
            if (span > 0) {
                double ratio = (pulse - config_.minPulseUs) / span;
                double angle = config_.minAngle + ratio * (config_.maxAngle - config_.minAngle);
                dial_->setAngle(angle);
            }
        } else {
            double n=config_.neutralPulseUs, d=config_.deadBandUs;
            double spd = std::abs(pulse-n)<=d ? 0.0 : pulse>n ? std::min(100.0,(pulse-n-d)/(config_.maxPulseUs-n-d)*100.0) : std::max(-100.0,-(n-d-pulse)/(n-d-config_.minPulseUs)*100.0);
            dial_->setSpeed(spd);
        }
        dial_->setPulse(pulse);
        // 延迟更新示波器，避免并发绘制
        QTimer::singleShot(0, this, [this, pulse]() {
            osc_->setPwm(pulse, config_.pwmFreqHz,
                          config_.minPulseUs, config_.maxPulseUs, config_.neutralPulseUs);
        });
    }
}
void ServoChannelWidget::updateSelfTestDone(bool ok, const QString& msg) {
    btnTest_->setEnabled(true); btnTest_->setText("Test");
    if (ok) {
        testBar_->setValue(100);
        testBar_->setFormat(QString("OK: %1").arg(msg));
        testBar_->setObjectName("testProgressOk");
    } else {
        testBar_->setFormat(QString("FAIL: %1").arg(msg));
        testBar_->setObjectName("testProgressFail");
    }
    testBar_->style()->unpolish(testBar_); testBar_->style()->polish(testBar_);
}
