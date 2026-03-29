#pragma once
#include <QMainWindow>
#include <QToolBar>
#include <QScrollArea>
#include <QProgressBar>
#include <QLabel>
#include <QSpinBox>
#include <QPushButton>
#include <QHBoxLayout>
#include <QVBoxLayout>
#include <memory>
#include <unordered_map>
#include "servo_controller.h"
#include "servo_channel_widget.h"

class MainWindow : public QMainWindow {
    Q_OBJECT
public:
    explicit MainWindow(QWidget* parent = nullptr);
    ~MainWindow();

private slots:
    void onToggleConnect();
    void onRebuildChannels(int count);
    void onChannelConfigChanged(int ch, ServoConfig cfg);
    void onChannelAngleCommand(int ch, double angle, double speed);
    void onChannelSpeedCommand(int ch, double speed);
    void onChannelPulseCommand(int ch, double pulse);
    void onChannelStopCommand(int ch);
    void onChannelCenterCommand(int ch);
    void onChannelReleaseCommand(int ch);
    void onChannelSelfTestCommand(int ch);
    void onSelfTestProgress(int ch, double pct, const QString& msg, double pulse);
    void onSelfTestDone(int ch, bool ok, const QString& msg);
    void onStopAll();
    void onCenterAll();
    void onReleaseAll();

private:
    void initUi();
    void applyStylesheet();

    std::unique_ptr<ServoController> ctrl_;
    std::unordered_map<int, ServoChannelWidget*> channelWidgets_;

    QSpinBox*    spinAddr_;
    QSpinBox*    spinBus_;
    QSpinBox*    spinGlobalFreq_;
    QPushButton* btnConnect_;
    QPushButton* btnStopAll_;
    QPushButton* btnCenterAll_;
    QPushButton* btnReleaseAll_;
    QSpinBox*    spinChCount_;
    QLabel*      lblConnStatus_;
    QScrollArea* scroll_;
    QWidget*     scrollContent_;
    QHBoxLayout* channelsLayout_;
};
