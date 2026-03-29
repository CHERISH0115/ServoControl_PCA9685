cmake_minimum_required(VERSION 3.16)
project(servo_control VERSION 1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_AUTOMOC ON)
set(CMAKE_AUTORCC ON)
set(CMAKE_AUTOUIC ON)

find_package(Qt5 REQUIRED COMPONENTS Widgets)

set(SOURCES
    main.cpp
    pca9685.cpp
    servo_controller.cpp
    oscilloscope_widget.cpp
    gauge_dial.cpp
    servo_channel_widget.cpp
    main_window.cpp
)

set(HEADERS
    pca9685.h
    servo_controller.h
    oscilloscope_widget.h
    gauge_dial.h
    servo_channel_widget.h
    main_window.h
)

add_executable(servo_control ${SOURCES} ${HEADERS})

target_link_libraries(servo_control PRIVATE Qt5::Widgets)

# Install
install(TARGETS servo_control DESTINATION bin)
