#pragma once
#include <QWidget>
#include <QColor>
#include <QTimer>
#include "servo_controller.h"

class GaugeDial : public QWidget {
    Q_OBJECT
public:
    explicit GaugeDial(QWidget* parent = nullptr);
    void setType(ServoType t);
    void setAngle(double a);
    void setSpeed(double s);
    void setPulse(double p);

protected:
    void paintEvent(QPaintEvent*) override;

private:
    void draw180(QPainter&, double cx, double cy, double r);
    void draw360(QPainter&, double cx, double cy, double r);

    ServoType type_  = ServoType::SERVO_180;
    double angle_    = 90.0;
    double speed_    = 0.0;
    double pulse_    = 1500.0;
    double da_       = 90.0;
    double ds_       = 0.0;

    static const QColor C_BG, C_TRACK, C_ACCENT, C_NEG;
    static const QColor C_TEXT, C_DIM, C_NEEDLE;
};
