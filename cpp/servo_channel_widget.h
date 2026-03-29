#pragma once
#include <QWidget>
#include <QGroupBox>
#include <QSlider>
#include <QDoubleSpinBox>
#include <QComboBox>
#include <QLabel>
#include <QPushButton>
#include <QProgressBar>
#include <QFrame>
#include "servo_controller.h"
#include "gauge_dial.h"
#include "oscilloscope_widget.h"

class ServoChannelWidget : public QWidget {
    Q_OBJECT
public:
    explicit ServoChannelWidget(int channel, QWidget* parent = nullptr);
    int channel() const { return channel_; }

    void updateAngle(double angle);
    void updateSpeed(double speed);
    void updatePulse(double pulse);
    void updateSelfTestProgress(double pct, const QString& msg, double pulse = 0);
    void updateSelfTestDone(bool ok, const QString& msg);

signals:
    void configChanged(int ch, ServoConfig cfg);
    void angleCommand(int ch, double angle, double speed);
    void speedCommand(int ch, double speed);
    void pulseCommand(int ch, double pulse);
    void stopCommand(int ch);
    void centerCommand(int ch);
    void releaseCommand(int ch);
    void selfTestCommand(int ch);

private slots:
    void onTypeChanged(int idx);
    void onConfigEdited();
    void onAngleSpin(double val);
    void onAngleSlider(int raw);
    void onSpeedSpin(double val);
    void onSpeedSlider(int raw);
    void onSendPulse();
    void onSelfTestClicked();

private:
    void initUi();
    void applyType(ServoType t);
    ServoConfig buildConfig() const;
    void refreshOsc(double pulse);
    void updatePulseFromAngle(double angle);
    void updatePulseFromSpeed(double spd);
    static QLabel* makeLabel(const QString& text);
    void setStatusActive();

    int         channel_;
    ServoConfig config_;
    bool        updating_ = false;

    GaugeDial*          dial_;
    OscilloscopeWidget* osc_;
    QLabel*             lblTitle_;
    QLabel*             lblStatus_;
    QComboBox*          comboType_;
    QDoubleSpinBox*     spinMin_;
    QDoubleSpinBox*     spinMax_;
    QDoubleSpinBox*     spinNeutral_;
    QDoubleSpinBox*     spinFreq_;
    QFrame*             frame180_;
    QFrame*             frame360_;
    QDoubleSpinBox*     spinAngle_;
    QDoubleSpinBox*     spinSpd180_;
    QSlider*            sliderAngle_;
    QDoubleSpinBox*     spinSpd360_;
    QSlider*            sliderSpd_;
    QDoubleSpinBox*     spinPulse_;
    QPushButton*        btnSendPulse_;
    QPushButton*        btnCenter_;
    QPushButton*        btnStop_;
    QPushButton*        btnRelease_;
    QPushButton*        btnTest_;
    QProgressBar*       testBar_;
};
