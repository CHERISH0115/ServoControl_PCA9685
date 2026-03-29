#include "gauge_dial.h"
#include <QPainter>
#include <QPainterPath>
#include <QConicalGradient>
#include <QFont>
#include <cmath>

const QColor GaugeDial::C_BG     = QColor("#0f111a");
const QColor GaugeDial::C_TRACK  = QColor("#252a40");
const QColor GaugeDial::C_ACCENT = QColor("#00d4aa");
const QColor GaugeDial::C_NEG    = QColor("#ff4757");
const QColor GaugeDial::C_TEXT   = QColor("#cdd6f4");
const QColor GaugeDial::C_DIM    = QColor("#45475a");
const QColor GaugeDial::C_NEEDLE = QColor("#f38ba8");

GaugeDial::GaugeDial(QWidget* parent) : QWidget(parent) {
    setMinimumSize(180, 155);
    setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
    auto* t = new QTimer(this);
    connect(t, &QTimer::timeout, this, [this]() {
        bool ch = false;
        double da = angle_ - da_;
        if (std::abs(da) > 0.3) { da_ += da * 0.15; ch = true; } else da_ = angle_;
        double ds = speed_ - ds_;
        if (std::abs(ds) > 0.3) { ds_ += ds * 0.15; ch = true; } else ds_ = speed_;
        if (ch) update();
    });
    t->start(16);
}

void GaugeDial::setType(ServoType t)  { type_  = t; update(); }
void GaugeDial::setAngle(double a)    { angle_ = a; }
void GaugeDial::setSpeed(double s)    { speed_ = s; }
void GaugeDial::setPulse(double p)    { pulse_ = p; }

void GaugeDial::paintEvent(QPaintEvent* event) {
    if (!isVisible()) return;
    QPainter p(this);
    p.setRenderHint(QPainter::Antialiasing);
    double cx = width() / 2.0, cy = height() / 2.0;
    double r  = std::min(width(), height()) * 0.44;
    p.fillRect(rect(), C_BG);
    if (type_ == ServoType::SERVO_180) draw180(p, cx, cy, r);
    else                               draw360(p, cx, cy, r);
    p.end();
}

void GaugeDial::draw180(QPainter& p, double cx, double cy, double r) {
    double cyOff = cy + r * 0.18;
    QRectF rect(cx - r, cyOff - r, r * 2, r * 2);

    p.setPen(QPen(C_TRACK, 7, Qt::SolidLine, Qt::RoundCap));
    p.drawArc(rect, 0, 180 * 16);

    QConicalGradient grad(cx, cyOff, 180);
    grad.setColorAt(0.0, C_ACCENT);
    grad.setColorAt(1.0, QColor("#0077ff"));
    p.setPen(QPen(QBrush(grad), 7, Qt::SolidLine, Qt::RoundCap));
    p.drawArc(rect, 180 * 16, -static_cast<int>(da_ * 16));

    QFont fontSm("Monospace", 6);
    for (int deg = 0; deg <= 180; deg += 30) {
        double rad = M_PI - deg * M_PI / 180.0;
        double cr = std::cos(rad), sr = std::sin(rad);
        p.setPen(QPen(C_DIM, 1));
        p.drawLine(QPointF(cx+(r-13)*cr, cyOff-(r-13)*sr),
                   QPointF(cx+r*cr,      cyOff-r*sr));
        p.setFont(fontSm);
        p.drawText(QRectF(cx+(r-27)*cr-14, cyOff-(r-27)*sr-8, 28, 16),
                   Qt::AlignCenter, QString::number(deg));
    }

    double nr = M_PI - da_ * M_PI / 180.0;
    p.setPen(QPen(C_NEEDLE, 2, Qt::SolidLine, Qt::RoundCap));
    p.drawLine(QPointF(cx, cyOff),
               QPointF(cx+(r-8)*std::cos(nr), cyOff-(r-8)*std::sin(nr)));
    p.setBrush(QBrush(C_ACCENT)); p.setPen(Qt::NoPen);
    p.drawEllipse(QPointF(cx, cyOff), 5.0, 5.0);

    p.setPen(QPen(C_TEXT));
    p.setFont(QFont("Monospace", 15, QFont::Bold));
    p.drawText(QRectF(cx-45, cyOff+8, 90, 26), Qt::AlignCenter,
               QString("%1°").arg(da_, 0, 'f', 1));
    p.setFont(QFont("Monospace", 7)); p.setPen(QPen(C_DIM));
    p.drawText(QRectF(cx-45, cyOff+34, 90, 16), Qt::AlignCenter,
               QString("%1 us").arg((int)pulse_));
}

void GaugeDial::draw360(QPainter& p, double cx, double cy, double r) {
    QRectF rect(cx - r, cy - r, r * 2, r * 2);
    p.setPen(QPen(C_TRACK, 7, Qt::SolidLine, Qt::RoundCap));
    p.drawArc(rect, (90+135)*16, -270*16);

    double spd = ds_;
    if (std::abs(spd) > 0.5) {
        QColor color = spd > 0 ? C_ACCENT : C_NEG;
        p.setPen(QPen(color, 7, Qt::SolidLine, Qt::RoundCap));
        p.drawArc(rect, 90*16, -static_cast<int>(spd/100.0*135*16));
    }

    QFont fontSm("Monospace", 6);
    const char* labels[] = {"-100","-50","0","+50","+100"};
    for (int i = 0; i < 5; ++i) {
        double ang = (90+135 - i*67.5) * M_PI / 180.0;
        double cr = std::cos(ang), sr = std::sin(ang);
        p.setPen(QPen(C_DIM, 1));
        p.drawLine(QPointF(cx+(r-13)*cr, cy-(r-13)*sr),
                   QPointF(cx+r*cr,      cy-r*sr));
        p.setFont(fontSm);
        p.drawText(QRectF(cx+(r-27)*cr-14, cy-(r-27)*sr-8, 28, 16),
                   Qt::AlignCenter, labels[i]);
    }

    double nAng = (90.0 - spd/100.0*135.0) * M_PI / 180.0;
    p.setPen(QPen(C_NEEDLE, 2, Qt::SolidLine, Qt::RoundCap));
    p.drawLine(QPointF(cx, cy),
               QPointF(cx+(r-8)*std::cos(nAng), cy-(r-8)*std::sin(nAng)));
    p.setBrush(QBrush(C_ACCENT)); p.setPen(Qt::NoPen);
    p.drawEllipse(QPointF(cx, cy), 5.0, 5.0);

    p.setPen(QPen(C_TEXT));
    p.setFont(QFont("Monospace", 15, QFont::Bold));
    QString spdStr = QString("%1%2%").arg(spd >= 0 ? "+" : "").arg(spd, 0, 'f', 1);
    p.drawText(QRectF(cx-45, cy-13, 90, 26), Qt::AlignCenter, spdStr);
    p.setFont(QFont("Monospace", 7)); p.setPen(QPen(C_DIM));
    p.drawText(QRectF(cx-45, cy+13, 90, 16), Qt::AlignCenter,
               QString("%1 us").arg((int)pulse_));
}
