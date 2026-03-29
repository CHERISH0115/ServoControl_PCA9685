#pragma once
#include <QWidget>
#include <QColor>
#include <QTimer>
#include <deque>
#include "servo_controller.h"

class OscilloscopeWidget : public QWidget {
    Q_OBJECT
public:
    explicit OscilloscopeWidget(QWidget* parent = nullptr);
    void setPwm(double pulseUs, double freqHz,
                double minPulse = 500, double maxPulse = 2500,
                double neutral  = 1500);

protected:
    void paintEvent(QPaintEvent*) override;

private:
    void drawGrid(QPainter&, int x0, int y0, int w, int h);
    void drawWaveform(QPainter&, int x0, int y0, int w, int h);
    void drawSingleWave(QPainter&, int x0, int y0, int w, int h,
                        double pulse, double periodUs, double totalUs,
                        int yHigh, int yLow);
    void drawAnnotations(QPainter&, int x0, int y0, int w, int h);
    void drawTimeAxis(QPainter&, int x0, int yBase, int w);
    void drawInfoPanel(QPainter&, int x0, int y0, int w, int h);
    void drawArrowHead(QPainter&, double x, double y, int dir);

    double freqHz_   = 50.0;
    double pulseUs_  = 1500.0;
    double minPulse_ = 500.0;
    double maxPulse_ = 2500.0;
    double neutral_  = 1500.0;
    int    cycles_   = 3;
    double phase_    = 0.0;
    std::deque<double> history_;
    static constexpr int HISTORY_LEN = 512;

    static const QColor C_BG, C_GRID, C_GRID_MAJOR, C_AXIS;
    static const QColor C_WAVE, C_WAVE_FILL, C_GLOW;
    static const QColor C_PULSE_MARK, C_PERIOD_MRK;
    static const QColor C_TEXT, C_TEXT_DIM, C_LABEL_BG;
    static const QColor C_NEUTRAL, C_ACCENT;
};
