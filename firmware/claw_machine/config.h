// Desktop claw machine firmware - fixed machine numbers (Hawkridge, MIT licence, see ../LICENSE).
// Every number comes from docs/firmware-spec.md (sections 3-11), which takes them from cad/params.py.
// Builder-tunable values are settings (claw_logic.h, SETDEFS), not constants.
#pragma once
#include <stdint.h>

namespace claw {

#define CLAW_FW_VERSION "1.0.0"

// Step interrupt and planner
constexpr uint32_t ISR_HZ = 20000;          // Timer1 compare interrupt, 50 us
constexpr uint32_t ISR_PERIOD_US = 50;
constexpr uint32_t TICK_MS = 2;             // planner / state machine period
constexpr float MAX_STEP_RATE = 19000.0f;   // steps/s, below the ISR rate

// Frame and travel (spec 3): x right, y back, carriage centres in mm
constexpr float X_HOME = -90.3f;            // X home switch
constexpr float X_END = 94.0f;              // right travel end (soft limit before the margin)
constexpr float Y_HOME = -87.0f;            // Y home switch
constexpr float Y_END = 88.0f;
constexpr float SOFT_MARGIN = 0.5f;         // soft limits keep 0.5 mm inside both ends
constexpr float X_MIN = X_HOME + SOFT_MARGIN;   // -89.8
constexpr float X_MAX = X_END - SOFT_MARGIN;    //  93.5
constexpr float Y_MIN = Y_HOME + SOFT_MARGIN;   // -86.5
constexpr float Y_MAX = Y_END - SOFT_MARGIN;    //  87.5
constexpr float GUARD_MM = 0.3f;            // step-ISR hard guard beyond the soft limits

// Claw string and the chute rule (spec 3)
constexpr float STRING_DX = 10.0f;          // string hangs at (x_c + 10, y_c + 3)
constexpr float STRING_DY = 3.0f;
constexpr float D_MAX = 129.5f;             // deepest claw depth over the play floor (zhat 127.0)
constexpr float D_CHUTE = 40.5f;            // deepest depth while the open claw is over the chute (zhat 216.0)
constexpr float FOOT_X0 = -60.0f, FOOT_X1 = 66.0f;   // CLAW_FOOT around the string
constexpr float FOOT_Y0 = -22.0f, FOOT_Y1 = 27.0f;
constexpr float CHUTE_X0 = -148.0f, CHUTE_X1 = -58.0f;   // chute opening
constexpr float CHUTE_Y0 = -148.0f, CHUTE_Y1 = -58.0f;

// Motion (spec 4)
constexpr float XY_ACC = 400.0f;            // mm/s2
constexpr float XY_VMAX = 70.0f;            // mm/s
constexpr float W_ACC = 300.0f;
constexpr float W_VDOWN = 40.0f;
constexpr float W_VUP = 30.0f;
constexpr float CARRY_SPEED = 40.0f;        // CARRY and console moves
constexpr float PLAN_ACC_FACTOR = 0.8f;     // braking curves plan with 80 % of the accel limit
constexpr float LATENCY_S = 0.012f;         // planner reaction allowance (OLED page, serial print)
constexpr float V_MIN = 1.0f;               // creep speed at the end of a point move

// Homing (spec 5)
constexpr float HOME_Z_FAST = 15.0f, HOME_Z_SLOW = 3.0f;
constexpr float HOME_XY_FAST = 25.0f, HOME_XY_SLOW = 4.0f;
constexpr float HOME_BACKOFF = 3.0f;
constexpr float HOME_STUCK_BACKOFF = 8.0f;
constexpr float HOME_Z_TRAVEL = 160.0f, HOME_X_TRAVEL = 200.0f, HOME_Y_TRAVEL = 190.0f;
constexpr float HOME_SLOW_TRAVEL = HOME_BACKOFF + 3.0f;   // slow re-approach must find the switch within 6 mm
constexpr float UNEXP_MARGIN = 2.0f;        // a switch pressed further than this from home = lost steps
constexpr float LIFT_EXTRA = 5.0f;          // LIFT goes up to 5 mm past d = 0 looking for SW_Z
constexpr uint32_t SW_DEB_MS = 3;           // home switches
constexpr uint32_t JOY_DEB_MS = 20;         // joystick and button
constexpr uint32_t BOOT_DELAY_MS = 1000;    // BOOT -> HOMING

// Claw servo (spec 6)
constexpr float ALPHA_OPEN = 45.0f;
constexpr uint16_t SERVO_MIN_US = 600, SERVO_MAX_US = 2400;
constexpr uint32_t SERVO_RAW_HOLD_MS = 2000;

// Game (spec 7)
constexpr uint32_t COUNTDOWN_MS = 3000;
constexpr uint32_t RELEASE_WAIT_MS = 800;
constexpr uint32_t CHECK_WINDOW_MS = 3000;
constexpr uint32_t BEAM_BREAK_US = 5000;
constexpr uint32_t WIN_MS = 4000;
constexpr uint32_t LOSE_MS = 1500;
constexpr uint32_t CYCLE_EXTRA_MS = 40000;  // whole game cap = play_time_s + 40 s

// Console (spec 8)
constexpr uint8_t CMD_LINE_LEN = 48;        // longest accepted line (not LINE_MAX: newlib defines that)
constexpr uint32_t LIVE_MS = 10000;         // `beam` / `joy` live output
constexpr uint32_t LIVE_PERIOD_MS = 250;

// LEDs and OLED (spec 10)
constexpr uint8_t LED_COUNT = 26;
constexpr uint32_t LED_FRAME_IDLE_MS = 40;
constexpr uint32_t LED_FRAME_MOVING_MS = 250;   // WS2812 frames block interrupts for ~0.8 ms
constexpr uint32_t OLED_MIN_MS = 100;

}  // namespace claw
