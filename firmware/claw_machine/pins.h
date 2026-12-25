// Desktop claw machine firmware - Arduino Mega 2560 + RAMPS 1.4 pin map (Hawkridge, MIT licence).
// Must match docs/firmware-spec.md section 2, docs/wiring.svg and cad/wiring.py PINS (checked by o3/fw/pin_check.py).
#pragma once

#define PIN_X_STEP 54
#define PIN_X_DIR 55
#define PIN_X_EN 38
#define PIN_YL_STEP 60
#define PIN_YL_DIR 61
#define PIN_YL_EN 56
#define PIN_YR_STEP 46
#define PIN_YR_DIR 48
#define PIN_YR_EN 62
#define PIN_W_STEP 26
#define PIN_W_DIR 28
#define PIN_W_EN 24
#define PIN_SW_X 3
#define PIN_SW_Y 14
#define PIN_SW_Z 18
#define PIN_BEAM 19
#define PIN_SERVO 11
#define PIN_BUZZER 6
#define PIN_JOY_UP 23
#define PIN_JOY_DOWN 25
#define PIN_JOY_LEFT 27
#define PIN_JOY_RIGHT 29
#define PIN_BTN 31
#define PIN_LED_DATA 44
#define PIN_SDA 20
#define PIN_SCL 21
#define PIN_LED 13

// RAMPS 1.4 heater / fan MOSFET gates: unused here, driven LOW at boot (MOSFETs off).
#define PIN_HEATER_D8 8
#define PIN_HEATER_D9 9
#define PIN_HEATER_D10 10
