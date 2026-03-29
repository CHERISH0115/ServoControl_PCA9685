#include "main_window.h"
#include <QVBoxLayout>
#include <QHBoxLayout>
#include <QToolBar>
#include <QStatusBar>
#include <QScrollArea>
#include <QLabel>
#include <QSpinBox>
#include <QPushButton>
#include <QProgressBar>
#include <QMessageBox>
#include <QPointer>
#include <vector>
#include <algorithm>

MainWindow::MainWindow(QWidget* parent) : QMainWindow(parent) {
    setWindowTitle("PCA9685 \u8236\u673a\u4e0a\u4f4d\u673a\u63a7\u5236\u8f6f\u4ef6");
    resize(1280, 820);
    initUi();
    applyStylesheet();
}

MainWindow::~MainWindow() {}

void MainWindow::initUi() {
    // ── Toolbar ───────────────────────────────────────────────────────
    auto* tb = new QToolBar("\u4e3b\u5de5\u5177\u680f");
    tb->setObjectName("mainToolbar");
    tb->setMovable(false);
    addToolBar(tb);

    tb->addWidget(new QLabel("  I2C\u5730\u5740: 0x"));
    spinAddr_ = new QSpinBox;
    spinAddr_->setRange(0x03, 0x77);
    spinAddr_->setValue(0x40);
    spinAddr_->setDisplayIntegerBase(16);
    tb->addWidget(spinAddr_);

    tb->addWidget(new QLabel("  \u603b\u7ebf:"));
    spinBus_ = new QSpinBox;
    spinBus_->setRange(0, 10);
    spinBus_->setValue(1);
    tb->addWidget(spinBus_);

    tb->addWidget(new QLabel("  PWM Hz:"));
    spinGlobalFreq_ = new QSpinBox;
    spinGlobalFreq_->setRange(24, 400);
    spinGlobalFreq_->setValue(50);
    tb->addWidget(spinGlobalFreq_);

    tb->addSeparator();

    btnConnect_ = new QPushButton(" \u8fde\u63a5");
    btnConnect_->setObjectName("btnConnect");
    btnConnect_->setCheckable(true);
    connect(btnConnect_, &QPushButton::clicked, this, &MainWindow::onToggleConnect);
    tb->addWidget(btnConnect_);

    tb->addSeparator();

    btnStopAll_    = new QPushButton("Stop All");
    btnCenterAll_  = new QPushButton("Center All");
    btnReleaseAll_ = new QPushButton("Release All");
    btnStopAll_->setObjectName("btnStopAll");
    btnCenterAll_->setObjectName("btnCenterAll");
    btnReleaseAll_->setObjectName("btnReleaseAll");
    connect(btnStopAll_,    &QPushButton::clicked, this, &MainWindow::onStopAll);
    connect(btnCenterAll_,  &QPushButton::clicked, this, &MainWindow::onCenterAll);
    connect(btnReleaseAll_, &QPushButton::clicked, this, &MainWindow::onReleaseAll);
    tb->addWidget(btnStopAll_);
    tb->addWidget(btnCenterAll_);
    tb->addWidget(btnReleaseAll_);

    tb->addSeparator();

    tb->addWidget(new QLabel("  \u663e\u793a\u901a\u9053\u6570:"));
    spinChCount_ = new QSpinBox;
    spinChCount_->setRange(1, 16);
    spinChCount_->setValue(4);
    connect(spinChCount_, QOverload<int>::of(&QSpinBox::valueChanged),
            this, &MainWindow::onRebuildChannels);
    tb->addWidget(spinChCount_);

    tb->addSeparator();
    lblConnStatus_ = new QLabel("  \u26ab \u672a\u8fde\u63a5");
    lblConnStatus_->setObjectName("lblConnDisconnected");
    tb->addWidget(lblConnStatus_);

    // ── Central widget ────────────────────────────────────────────────
    auto* central = new QWidget;
    setCentralWidget(central);
    auto* mainLayout = new QVBoxLayout(central);
    mainLayout->setContentsMargins(6, 6, 6, 6);
    mainLayout->setSpacing(4);

    scroll_ = new QScrollArea;
    scroll_->setWidgetResizable(true);
    scroll_->setObjectName("channelScroll");
    scrollContent_ = new QWidget;
    channelsLayout_ = new QHBoxLayout(scrollContent_);
    channelsLayout_->setSpacing(6);
    channelsLayout_->setContentsMargins(4, 4, 4, 4);
    channelsLayout_->addStretch();
    scroll_->setWidget(scrollContent_);
    mainLayout->addWidget(scroll_);

    setStatusBar(new QStatusBar);
    statusBar()->showMessage("\u5c31\u7eea - \u8bf7\u5148\u8fde\u63a5\u8bbe\u5907");

    onRebuildChannels(spinChCount_->value());
}

void MainWindow::applyStylesheet() {
    // 简化版样式表
    setStyleSheet(R"(
        QMainWindow { background: #0f111a; }
        QToolBar { background: #171a2e; border-bottom: 1px solid #2d3154; }
        QLabel { color: #cdd6f4; }
        QPushButton { border: 1px solid #45475a; color: #cdd6f4; padding: 4px 8px; border-radius: 4px; }
        QPushButton:hover { background: #313553; }
        QPushButton#btnConnect { border-color: #a6e3a1; color: #a6e3a1; }
        QPushButton#btnConnect:checked { background: #a6e3a1; color: #0f111a; }
        QProgressBar { border: 1px solid #2d3154; background: #13151f; }
        QProgressBar::chunk { background: #f9e2af; }
    )");
}

void MainWindow::onToggleConnect() {
    if (btnConnect_->isChecked()) {
        try {
            ctrl_ = std::make_unique<ServoController>(
                spinAddr_->value(), spinBus_->value(), spinGlobalFreq_->value());
            btnConnect_->setText(" \u65ad\u5f00");
            lblConnStatus_->setText("  \u26ab \u5df2\u8fde\u63a5");
            lblConnStatus_->setObjectName("lblConnConnected");
            statusBar()->showMessage("\u5df2\u8fde\u63a5 PCA9685");
        } catch (const std::exception& e) {
            QMessageBox::critical(this, "\u8fde\u63a5\u5931\u8d25", e.what());
            btnConnect_->setChecked(false);
        }
    } else {
        ctrl_.reset();
        btnConnect_->setText(" \u8fde\u63a5");
        lblConnStatus_->setText("  \u26ab \u672a\u8fde\u63a5");
        lblConnStatus_->setObjectName("lblConnDisconnected");
        statusBar()->showMessage("\u5df2\u65ad\u5f00");
    }
    lblConnStatus_->style()->unpolish(lblConnStatus_);
    lblConnStatus_->style()->polish(lblConnStatus_);
}

void MainWindow::onRebuildChannels(int count) {
    while (channelsLayout_->count() > 1) {
        auto* item = channelsLayout_->takeAt(0);
        if (item->widget()) item->widget()->deleteLater();
    }
    channelWidgets_.clear();

    for (int i = 0; i < count; ++i) {
        auto* w = new ServoChannelWidget(i);
        channelWidgets_[i] = w;
        connect(w, &ServoChannelWidget::configChanged,
                this, &MainWindow::onChannelConfigChanged);
        connect(w, &ServoChannelWidget::angleCommand,
                this, &MainWindow::onChannelAngleCommand);
        connect(w, &ServoChannelWidget::speedCommand,
                this, &MainWindow::onChannelSpeedCommand);
        connect(w, &ServoChannelWidget::pulseCommand,
                this, &MainWindow::onChannelPulseCommand);
        connect(w, &ServoChannelWidget::stopCommand,
                this, &MainWindow::onChannelStopCommand);
        connect(w, &ServoChannelWidget::centerCommand,
                this, &MainWindow::onChannelCenterCommand);
        connect(w, &ServoChannelWidget::releaseCommand,
                this, &MainWindow::onChannelReleaseCommand);
        connect(w, &ServoChannelWidget::selfTestCommand,
                this, &MainWindow::onChannelSelfTestCommand);
        w->setMinimumWidth(260);
        w->setMaximumWidth(320);
        channelsLayout_->insertWidget(channelsLayout_->count() - 1, w);
    }
}

void MainWindow::onChannelConfigChanged(int ch, ServoConfig cfg) {
    if (!ctrl_) return;
    try {
        ctrl_->reconfigureChannel(ch, cfg);
    } catch (const std::exception& e) {
        statusBar()->showMessage(QString("CH%1 \u914d\u7f6e\u5931\u8d25: %2")
                                 .arg(ch).arg(e.what()));
    }
}

void MainWindow::onChannelAngleCommand(int ch, double angle, double speed) {
    if (!ctrl_) return;
    try {
        ctrl_->getChannel(ch)->setAngle(angle, speed);
    } catch (const std::exception& e) {
        statusBar()->showMessage(QString("CH%1 \u8bbe\u7f6e\u89d2\u5ea6\u5931\u8d25").arg(ch));
    }
}

void MainWindow::onChannelSpeedCommand(int ch, double speed) {
    if (!ctrl_) return;
    try {
        ctrl_->getChannel(ch)->setSpeed(speed);
    } catch (const std::exception& e) {
        statusBar()->showMessage(QString("CH%1 \u8bbe\u7f6e\u901f\u5ea6\u5931\u8d25").arg(ch));
    }
}

void MainWindow::onChannelPulseCommand(int ch, double pulse) {
    if (!ctrl_) return;
    try {
        ctrl_->getChannel(ch)->setPulseUs(pulse);
    } catch (const std::exception& e) {
        statusBar()->showMessage(QString("CH%1 \u8bbe\u7f6e\u8109\u5bbd\u5931\u8d25").arg(ch));
    }
}

void MainWindow::onChannelStopCommand(int ch) {
    if (!ctrl_) return;
    ctrl_->getChannel(ch)->stop();
}

void MainWindow::onChannelCenterCommand(int ch) {
    if (!ctrl_) return;
    ctrl_->getChannel(ch)->center();
}

void MainWindow::onChannelReleaseCommand(int ch) {
    if (!ctrl_) return;
    ctrl_->getChannel(ch)->release();
}

void MainWindow::onChannelSelfTestCommand(int ch) {
    if (!ctrl_) return;
    auto* chan = ctrl_->getChannel(ch);
    chan->selfTest(
        [this, ch, chan](double pct, const std::string& msg) {
            onSelfTestProgress(ch, pct, QString::fromStdString(msg), chan->currentPulse());
        },
        [this, ch](bool ok, const std::string& msg) {
            onSelfTestDone(ch, ok, QString::fromStdString(msg));
        }
    );
}

void MainWindow::onSelfTestProgress(int ch, double pct, const QString& msg, double pulse) {
    auto it = channelWidgets_.find(ch);
    if (it != channelWidgets_.end()) {
        QPointer<ServoChannelWidget> w = it->second;
        QMetaObject::invokeMethod(this, [this, w, pct, msg, pulse]() {
            if (w) w->updateSelfTestProgress(pct, msg, pulse);
        }, Qt::QueuedConnection);
    }
}

void MainWindow::onSelfTestDone(int ch, bool ok, const QString& msg) {
    auto it = channelWidgets_.find(ch);
    if (it != channelWidgets_.end()) {
        QPointer<ServoChannelWidget> w = it->second;
        QMetaObject::invokeMethod(this, [this, w, ok, msg]() {
            if (w) w->updateSelfTestDone(ok, msg);
        }, Qt::QueuedConnection);
    }
}

void MainWindow::onStopAll()    { if (ctrl_) ctrl_->stopAll(); }
void MainWindow::onCenterAll()  { if (ctrl_) ctrl_->centerAll(); }
void MainWindow::onReleaseAll() { if (ctrl_) ctrl_->releaseAll(); }
