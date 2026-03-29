#include "oscilloscope_widget.h"
#include <QPainter>
#include <QPainterPath>
#include <QLinearGradient>
#include <QFont>
#include <cmath>

const QColor OscilloscopeWidget::C_BG         = QColor("#0b0e1a");
const QColor OscilloscopeWidget::C_GRID       = QColor("#1a1f35");
const QColor OscilloscopeWidget::C_GRID_MAJOR = QColor("#22284a");
const QColor OscilloscopeWidget::C_AXIS       = QColor("#2d3563");
const QColor OscilloscopeWidget::C_WAVE       = QColor("#00d4aa");
const QColor OscilloscopeWidget::C_WAVE_FILL  = QColor(50,212,170,30);
const QColor OscilloscopeWidget::C_GLOW       = QColor(0,212,170,60);
const QColor OscilloscopeWidget::C_PULSE_MARK = QColor("#f38ba8");
const QColor OscilloscopeWidget::C_PERIOD_MRK = QColor("#89b4fa");
const QColor OscilloscopeWidget::C_TEXT       = QColor("#cdd6f4");
const QColor OscilloscopeWidget::C_TEXT_DIM   = QColor("#585b70");
const QColor OscilloscopeWidget::C_LABEL_BG   = QColor(20,24,40,200);
const QColor OscilloscopeWidget::C_NEUTRAL    = QColor("#fab387");
const QColor OscilloscopeWidget::C_ACCENT     = QColor("#00d4aa");

OscilloscopeWidget::OscilloscopeWidget(QWidget* parent) : QWidget(parent) {
    setFixedHeight(120);
    setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
    history_.push_back(pulseUs_);
    auto* t = new QTimer(this);
    connect(t, &QTimer::timeout, this, [this]() {
        phase_ += 0.04;
        if (phase_ > 2*M_PI) phase_ -= 2*M_PI;
        update();
    });
    t->start(33);
}

void OscilloscopeWidget::setPwm(double pulse, double freq,
                                 double mn, double mx, double neu) {
    pulseUs_  = std::clamp(pulse, mn, mx);
    freqHz_   = std::max(1.0, freq);
    minPulse_ = mn; maxPulse_ = mx; neutral_ = neu;
    if ((int)history_.size() >= HISTORY_LEN) history_.pop_front();
    history_.push_back(pulseUs_);
    update();
}

void OscilloscopeWidget::paintEvent(QPaintEvent* event) {
    if (!isVisible()) return;
    QPainter p(this);
    p.setRenderHint(QPainter::Antialiasing);
    int W = width(), H = height();
    const int INFO_W = 130, PAD_T = 14, PAD_B = 18, PAD_L = 8;
    int PLOT_W = W - INFO_W - 2;
    int PLOT_H = H - PAD_T - PAD_B;
    p.fillRect(rect(), C_BG);
    p.setPen(QPen(C_AXIS, 1));
    p.drawRect(PAD_L, PAD_T, PLOT_W, PLOT_H);
    drawGrid(p, PAD_L, PAD_T, PLOT_W, PLOT_H);
    drawWaveform(p, PAD_L, PAD_T, PLOT_W, PLOT_H);
    drawAnnotations(p, PAD_L, PAD_T, PLOT_W, PLOT_H);
    drawTimeAxis(p, PAD_L, PAD_T + PLOT_H, PLOT_W);
    drawInfoPanel(p, PLOT_W + PAD_L + 4, 0, INFO_W, H);
    p.end();
}

void OscilloscopeWidget::drawGrid(QPainter& p, int x0, int y0, int w, int h) {
    int yh = y0 + h*15/100, yl = y0 + h*85/100;
    p.setPen(QPen(C_GRID_MAJOR, 1, Qt::DashLine));
    p.drawLine(x0, yh, x0+w, yh);
    p.drawLine(x0, yl, x0+w, yl);
    p.setPen(QPen(C_GRID, 1, Qt::DotLine));
    for (int i = 1; i < cycles_; ++i)
        p.drawLine(x0+w*i/cycles_, y0, x0+w*i/cycles_, y0+h);
}

void OscilloscopeWidget::drawSingleWave(
    QPainter& p, int x0, int, int w, int,
    double pulse, double periodUs, double totalUs, int yHigh, int yLow)
{
    auto usToX = [&](double us){ return (double)x0 + us/totalUs*w; };
    QPainterPath path; bool first = true;
    for (int c = 0; c < cycles_+1; ++c) {
        double xs = usToX(c*periodUs);
        double xe = std::min(usToX(c*periodUs+pulse), (double)(x0+w));
        double xn = std::min(usToX((c+1)*periodUs),   (double)(x0+w));
        if (xs > x0+w) break;
        if (first) { path.moveTo(xs, yLow); first = false; }
        path.lineTo(xs,yLow); path.lineTo(xs,yHigh);
        path.lineTo(xe,yHigh); path.lineTo(xe,yLow); path.lineTo(xn,yLow);
    }
    p.drawPath(path);
}

void OscilloscopeWidget::drawWaveform(QPainter& p, int x0, int y0, int w, int h) {
    double periodUs = 1000000.0/freqHz_, totalUs = periodUs*cycles_;
    int yHigh = y0+h*12/100, yLow = y0+h*88/100;
    auto usToX = [&](double us){ return (double)x0 + us/totalUs*w; };

    int n = (int)history_.size(), ghosts = std::min(6, n-1);
    for (int gi = ghosts; gi > 0; --gi) {
        int idx = n-1-gi; if (idx<0) continue;
        int alpha = (int)(255*(1.0-gi/(ghosts+1.0))*0.18);
        p.setPen(QPen(QColor(0,212,170,alpha), 1));
        drawSingleWave(p,x0,y0,w,h,history_[idx],periodUs,totalUs,yHigh,yLow);
    }
    for (int c = 0; c < cycles_; ++c) {
        double fx0=usToX(c*periodUs), fx1=std::min(usToX(c*periodUs+pulseUs_),(double)(x0+w));
        QPainterPath fp;
        fp.moveTo(fx0,yLow); fp.lineTo(fx0,yHigh); fp.lineTo(fx1,yHigh);
        fp.lineTo(fx1,yLow); fp.closeSubpath();
        p.fillPath(fp, QBrush(C_WAVE_FILL));
    }
    p.setPen(QPen(C_GLOW, 5, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin));
    drawSingleWave(p,x0,y0,w,h,pulseUs_,periodUs,totalUs,yHigh,yLow);
    p.setPen(QPen(C_WAVE, 2, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin));
    drawSingleWave(p,x0,y0,w,h,pulseUs_,periodUs,totalUs,yHigh,yLow);
}

void OscilloscopeWidget::drawArrowHead(QPainter& p, double x, double y, int dir) {
    QPainterPath path;
    path.moveTo(x+dir*4, y-2); path.lineTo(x,y); path.lineTo(x+dir*4, y+2);
    p.drawPath(path);
}

void OscilloscopeWidget::drawAnnotations(QPainter& p, int x0, int y0, int w, int h) {
    double periodUs = 1000000.0/freqHz_, totalUs = periodUs*cycles_;
    int yHigh = y0+h*12/100, yLow = y0+h*88/100, yAnn = y0+h/2;
    auto usToX = [&](double us){ return (double)x0 + us/totalUs*w; };

    double ax0=usToX(0), ax1=usToX(pulseUs_);
    if (ax1-ax0 > 8) {
        p.setPen(QPen(C_PULSE_MARK,1));
        p.drawLine(QPointF(ax0,yAnn),QPointF(ax1,yAnn));
        p.drawLine(QPointF(ax0,yHigh+2),QPointF(ax0,yAnn+4));
        p.drawLine(QPointF(ax1,yHigh+2),QPointF(ax1,yAnn+4));
        drawArrowHead(p,ax0,yAnn,+1); drawArrowHead(p,ax1,yAnn,-1);
        p.setFont(QFont("Monospace",6,QFont::Bold)); p.setPen(QPen(C_PULSE_MARK));
        p.drawText(QRectF((ax0+ax1)/2-22,yAnn-14,44,12),Qt::AlignCenter,
                   QString("%1us").arg((int)pulseUs_));
    }
    double bx0=usToX(0), bx1=usToX(periodUs);
    if (bx1-bx0>16 && bx1<=x0+w) {
        int yPer = yAnn+14;
        p.setPen(QPen(C_PERIOD_MRK,1));
        p.drawLine(QPointF(bx0,yPer),QPointF(bx1,yPer));
        p.drawLine(QPointF(bx0,yLow-2),QPointF(bx0,yPer-4));
        p.drawLine(QPointF(bx1,yLow-2),QPointF(bx1,yPer-4));
        drawArrowHead(p,bx0,yPer,+1); drawArrowHead(p,bx1,yPer,-1);
        p.setFont(QFont("Monospace",6)); p.setPen(QPen(C_PERIOD_MRK));
        p.drawText(QRectF((bx0+bx1)/2-24,yPer-13,48,12),Qt::AlignCenter,
                   QString("%1ms").arg(periodUs/1000.0,0,'f',1));
    }
}

void OscilloscopeWidget::drawTimeAxis(QPainter& p, int x0, int yBase, int w) {
    double periodUs=1000000.0/freqHz_, totalUs=periodUs*cycles_;
    p.setFont(QFont("Monospace",6)); p.setPen(QPen(C_TEXT_DIM));
    for (int i=0; i<=cycles_; ++i) {
        double us=i*periodUs;
        int x=x0+(int)(us/totalUs*w);
        p.drawText(QRectF(x-16,yBase+2,32,12),Qt::AlignCenter,
                   QString("%1").arg(us/1000.0,0,'f',1));
    }
    p.drawText(QRectF(x0+w-20,yBase+2,24,12),Qt::AlignRight,"ms");
}

void OscilloscopeWidget::drawInfoPanel(QPainter& p, int x0, int y0, int w, int h) {
    double periodUs=1000000.0/freqHz_;
    double duty=pulseUs_/periodUs*100.0;
    p.fillRect(QRect(x0,y0+2,w-2,h-4), C_LABEL_BG);
    p.setPen(QPen(C_AXIS,1));
    p.drawRect(x0,y0+2,w-2,h-4);

    struct Row { const char* label; QString value; QColor color; };
    Row rows[] = {
        {"FREQ",  QString("%1 Hz").arg(freqHz_,0,'f',1),            C_TEXT},
        {"PERIOD",QString("%1 ms").arg(periodUs/1000.0,0,'f',2),    C_PERIOD_MRK},
        {"PULSE", QString("%1 us").arg((int)pulseUs_),              C_PULSE_MARK},
        {"DUTY",  QString("%1 %").arg(duty,0,'f',2),               C_ACCENT},
        {"MIN",   QString("%1 us").arg((int)minPulse_),            C_TEXT_DIM},
        {"MAX",   QString("%1 us").arg((int)maxPulse_),            C_TEXT_DIM},
        {"NEUT",  QString("%1 us").arg((int)neutral_),            C_NEUTRAL},
    };
    int nRows = 7;
    double rowH = (h-18.0)/nRows;
    for (int i=0; i<nRows; ++i) {
        double ry = y0+4+i*rowH;
        p.setFont(QFont("Monospace",6)); p.setPen(QPen(C_TEXT_DIM));
        p.drawText(QRectF(x0+4,ry,36,rowH),Qt::AlignVCenter|Qt::AlignLeft,rows[i].label);
        p.setFont(QFont("Monospace",7,QFont::Bold)); p.setPen(QPen(rows[i].color));
        p.drawText(QRectF(x0+38,ry,w-44,rowH),Qt::AlignVCenter|Qt::AlignLeft,rows[i].value);
    }
    int barY=y0+h-12, barX=x0+4, barW=w-10, barH=5;
    p.setPen(Qt::NoPen); p.setBrush(QBrush(C_AXIS));
    p.drawRoundedRect(QRectF(barX,barY,barW,barH),2,2);
    QLinearGradient grad(barX,0,barX+barW,0);
    grad.setColorAt(0,C_ACCENT); grad.setColorAt(1,QColor("#0077ff"));
    p.setBrush(QBrush(grad));
    p.drawRoundedRect(QRectF(barX,barY,barW*std::min(1.0,duty/100.0),barH),2,2);
}
