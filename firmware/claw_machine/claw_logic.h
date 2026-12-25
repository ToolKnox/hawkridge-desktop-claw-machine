// Desktop claw machine firmware - hardware-free logic (Hawkridge, MIT licence, see ../LICENSE).
// Written from docs/firmware-spec.md. Included by claw_machine.ino (Arduino Mega 2560) and by host-tests/ (g++).
// Contents: settings with CRC-16, debounce, joystick mapping, step DDA + hard guard (run by the step ISR), beam
// sampler, trapezoid planner, chute rule, homing, game state machine, console parser, servo mapping, safe-boot order.
// No Arduino headers here: the .ino maps pins, runs the ISR, the servo, the OLED, the LEDs, the buzzer and EEPROM.
#pragma once
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "config.h"

namespace claw {

// ---------------------------------------------------------------- time helpers (millis() wrap safe)
inline bool reached(uint32_t now, uint32_t deadline) { return (int32_t)(now - deadline) >= 0; }
inline bool elapsed(uint32_t now, uint32_t since, uint32_t ms) { return (uint32_t)(now - since) >= ms; }

// ---------------------------------------------------------------- CRC-16/CCITT-FALSE
inline uint16_t crc16(const uint8_t* p, uint16_t n) {
  uint16_t c = 0xFFFF;
  while (n--) {
    c ^= (uint16_t)(*p++) << 8;
    for (uint8_t i = 0; i < 8; i++) c = (c & 0x8000) ? (uint16_t)((c << 1) ^ 0x1021) : (uint16_t)(c << 1);
  }
  return c;
}

// ---------------------------------------------------------------- settings (spec 9)
enum SetId {
  S_PLAY_TIME, S_PLAY_SPEED, S_CREDITS_MODE, S_GRIP_ALPHA, S_CARRY_ALPHA, S_GRIP_HOLD, S_CLAW_DEG_S,
  S_SERVO_CLOSED, S_SERVO_US_DEG, S_X_DIR, S_Y_DIR_L, S_Y_DIR_R, S_W_DIR, S_W_STEPS, S_XY_STEPS, S_DROP_DEPTH,
  S_LED_MAX, S_IDLE_OFF, S_SOUND, S_JOY_SWAP, S_JOY_INV_X, S_JOY_INV_Y, S_CMD_TIMEOUT, S_COUNT
};
enum SetFlag : uint8_t { SF_INT = 1, SF_MECH = 2 };  // integer only; changes the step/direction frame (drivers off)
struct SetDef {
  const char* name;
  float lo, hi, def;
  uint8_t flags;
};
static const SetDef SETDEFS[S_COUNT] = {
    {"play_time_s", 10, 90, 30, SF_INT},
    {"play_speed", 10, 70, 45, 0},
    {"credits_mode", 0, 1, 0, SF_INT},
    {"grip_alpha", 0, 20, 4, 0},
    {"carry_alpha", 0, 20, 8, 0},
    {"grip_hold_ms", 200, 5000, 1200, SF_INT},
    {"claw_deg_s", 20, 360, 120, 0},
    {"servo_closed_us", 600, 2400, 1500, SF_INT},
    {"servo_us_per_deg", -30, 30, -11.1f, 0},  // |value| >= 2 (a horn needs a direction)
    {"x_dir", 0, 1, 0, SF_INT | SF_MECH},
    {"y_dir_l", 0, 1, 0, SF_INT | SF_MECH},
    {"y_dir_r", 0, 1, 1, SF_INT | SF_MECH},
    {"w_dir", 0, 1, 0, SF_INT | SF_MECH},
    {"w_steps_mm", 20, 100, 49.9f, SF_MECH},
    {"xy_steps_mm", 40, 200, 80, SF_MECH},
    {"drop_depth", 0, 129.5f, 129.5f, 0},
    {"led_max", 0, 255, 64, SF_INT},
    {"idle_off_s", 10, 3600, 120, SF_INT},
    {"sound", 0, 1, 1, SF_INT},
    {"joy_swap_xy", 0, 1, 0, SF_INT},
    {"joy_inv_x", 0, 1, 0, SF_INT},
    {"joy_inv_y", 0, 1, 0, SF_INT},
    {"cmd_timeout_ms", 200, 10000, 2000, SF_INT},
};
constexpr uint8_t SET_VERSION = 1;
constexpr uint16_t SET_BYTES = 1 + 4 * S_COUNT + 2;  // version, values, CRC-16 (little endian)

inline bool settingValid(int id, float v) {
  if (id < 0 || id >= S_COUNT) return false;
  if (!(v >= SETDEFS[id].lo && v <= SETDEFS[id].hi)) return false;  // also rejects NaN
  if ((SETDEFS[id].flags & SF_INT) && v != (float)(long)v) return false;
  if (id == S_SERVO_US_DEG && fabs(v) < 2.0f) return false;
  return true;
}

struct Settings {
  float v[S_COUNT];
  void defaults() {
    for (int i = 0; i < S_COUNT; i++) v[i] = SETDEFS[i].def;
  }
  float operator[](int i) const { return v[i]; }
  bool flag(int i) const { return v[i] != 0.0f; }
  static int find(const char* name) {
    for (int i = 0; i < S_COUNT; i++)
      if (strcmp(name, SETDEFS[i].name) == 0) return i;
    return -1;
  }
  bool set(int id, float val) {
    if (!settingValid(id, val)) return false;
    v[id] = val;
    return true;
  }
  void toBytes(uint8_t* b) const {
    b[0] = SET_VERSION;
    memcpy(b + 1, v, 4 * S_COUNT);
    uint16_t c = crc16(b, 1 + 4 * S_COUNT);
    b[1 + 4 * S_COUNT] = (uint8_t)(c & 0xFF);
    b[2 + 4 * S_COUNT] = (uint8_t)(c >> 8);
  }
  uint16_t crc() const {
    uint8_t b[SET_BYTES];
    toBytes(b);
    return crc16(b, 1 + 4 * S_COUNT);
  }
  // Returns true when the stored block is valid; otherwise loads the defaults (warning SETTINGS_DEFAULTS).
  bool fromBytes(const uint8_t* b) {
    uint16_t c = (uint16_t)b[1 + 4 * S_COUNT] | (uint16_t)((uint16_t)b[2 + 4 * S_COUNT] << 8);
    if (b[0] != SET_VERSION || crc16(b, 1 + 4 * S_COUNT) != c) {
      defaults();
      return false;
    }
    float t[S_COUNT];
    memcpy(t, b + 1, 4 * S_COUNT);
    for (int i = 0; i < S_COUNT; i++)
      if (!settingValid(i, t[i])) {
        defaults();
        return false;
      }
    memcpy(v, t, sizeof(t));
    return true;
  }
};

// ---------------------------------------------------------------- debounce (switches, joystick, button)
struct Debounce {
  bool raw = false, stable = false, init = false;
  uint32_t since = 0;
  // Returns true when the debounced state changes. The first sample sets the state without an event.
  bool update(uint32_t now, bool r, uint32_t ms) {
    if (!init) {
      init = true;
      raw = stable = r;
      since = now;
      return false;
    }
    if (r != raw) {
      raw = r;
      since = now;
      return false;
    }
    if (r != stable && elapsed(now, since, ms)) {
      stable = r;
      return true;
    }
    return false;
  }
};

// Joystick: up = +y (towards the back), right = +x; then the swap and invert settings.
inline void joyMap(bool up, bool down, bool left, bool right, bool swapXY, bool invX, bool invY, int8_t& jx,
                   int8_t& jy) {
  int8_t x = (int8_t)((right ? 1 : 0) - (left ? 1 : 0));
  int8_t y = (int8_t)((up ? 1 : 0) - (down ? 1 : 0));
  if (swapXY) {
    int8_t t = x;
    x = y;
    y = t;
  }
  jx = invX ? (int8_t)-x : x;
  jy = invY ? (int8_t)-y : y;
}

// ---------------------------------------------------------------- step DDA (runs inside the 20 kHz ISR)
// One instance per axis (the Y pair shares one). tick() returns STEP_NONE, +1/-1 (a step was made and counted) or
// STEP_DIR (direction changed: the ISR writes DIR and makes no step in this tick, so DIR leads the edge by 50 us).
constexpr int8_t STEP_NONE = 0;
constexpr int8_t STEP_DIR = 2;
struct StepAxis {
  volatile uint32_t inc = 0;
  uint32_t acc = 0;
  volatile int8_t want = 1;
  int8_t dir = 1;
  volatile int32_t pos = 0;
  volatile int32_t lo = 0, hi = 0;
  volatile bool guard = false;
  volatile uint16_t blocked = 0;
  void setRate(float stepsPerS) {  // call with interrupts off on the board
    float r = fabs(stepsPerS);
    if (r > MAX_STEP_RATE) r = MAX_STEP_RATE;
    inc = (uint32_t)(r * (4294967296.0f / (float)ISR_HZ));
    if (stepsPerS > 0) want = 1;
    else if (stepsPerS < 0) want = -1;
  }
  int8_t tick() {
    if (want != dir) {
      dir = want;
      return STEP_DIR;
    }
    if (inc == 0) return STEP_NONE;
    uint32_t old = acc;
    acc += inc;
    if (acc >= old) return STEP_NONE;
    int32_t np = pos + dir;
    if (guard && (np < lo || np > hi)) {
      if (blocked < 65535) blocked++;
      return STEP_NONE;
    }
    pos = np;
    return dir;
  }
};

// Beam sampler (ISR): longest continuous "broken" run since the last read, in ISR ticks.
struct BeamSampler {
  volatile uint16_t run = 0, maxRun = 0;
  void sample(bool broken) {
    if (broken) {
      if (run < 65535) run++;
      if (run > maxRun) maxRun = run;
    } else {
      run = 0;
    }
  }
  uint32_t takeMaxUs() {  // call with interrupts off on the board
    uint32_t r = (uint32_t)maxRun * ISR_PERIOD_US;
    maxRun = run;  // an ongoing break keeps counting into the next read
    return r;
  }
};

// ---------------------------------------------------------------- planner (spec 4)
inline float brakeCap(float dist, float a) {  // highest speed that still stops within dist (with reaction time)
  if (dist <= 0) return 0;
  float al = a * LATENCY_S;
  return -al + (float)sqrt(al * al + 2.0f * a * dist);
}
inline float trapTimeS(float dist, float v, float a) {
  dist = (float)fabs(dist);
  if (v <= 0 || a <= 0) return 0;
  if (dist <= v * v / a) return 2.0f * (float)sqrt(dist / a);
  return dist / v + v / a;
}

struct Axis {
  float spm = 80, acc = XY_ACC;
  float v = 0;  // commanded speed, mm/s
  float vWant = 0, target = 0, vMax = 0;
  float pos = 0;  // mm, refreshed from the step counter every tick
  float lo = 0, hi = 0;
  bool lim = false;
  uint8_t mode = 0;  // 0 velocity, 1 point move
  bool done = true;
  void velocity(float w) {
    mode = 0;
    vWant = w;
    done = true;
  }
  void moveTo(float t, float vm) {
    mode = 1;
    target = t;
    vMax = vm;
    done = false;
  }
  void halt() {
    mode = 0;
    vWant = 0;
    v = 0;
    done = true;
  }
  bool idle() const { return v == 0 && (mode == 0 ? vWant == 0 : done); }
  void update(float dt) {
    float ap = acc * PLAN_ACC_FACTOR;
    float want;
    if (mode == 1) {
      float d = target - pos;
      if (fabs(d) <= 0.75f / spm) {
        v = 0;
        done = true;
        return;
      }
      float mag = (float)sqrt(2.0f * ap * (float)fabs(d));
      if (mag > vMax) mag = vMax;
      if (mag < V_MIN) mag = V_MIN;
      want = d > 0 ? mag : -mag;
    } else {
      want = vWant;
    }
    if (lim) {
      if (want > 0) {
        float c = hi - pos <= 0.5f / spm ? 0.0f : brakeCap(hi - pos, ap);  // within half a step: stop
        if (want > c) want = c;
      } else if (want < 0) {
        float c = pos - lo <= 0.5f / spm ? 0.0f : brakeCap(pos - lo, ap);
        if (-want > c) want = -c;
      }
    }
    float dv = want - v, mx = acc * dt;
    if (dv > mx) dv = mx;
    if (dv < -mx) dv = -mx;
    v += dv;
    if (want == 0 && fabs(v) < 1e-3f) v = 0;
  }
};

// ---------------------------------------------------------------- chute rule (spec 3, Z_SAFE_CHUTE)
inline bool rectOverChute(float x0, float x1, float y0, float y1) {  // closed rectangles: touching counts
  return x0 <= CHUTE_X1 && x1 >= CHUTE_X0 && y0 <= CHUTE_Y1 && y1 >= CHUTE_Y0;
}
inline bool footOverChute(float xc, float yc) {
  float sx = xc + STRING_DX, sy = yc + STRING_DY;
  return rectOverChute(sx + FOOT_X0, sx + FOOT_X1, sy + FOOT_Y0, sy + FOOT_Y1);
}
inline float maxDepthAt(float xc, float yc) { return footOverChute(xc, yc) ? D_CHUTE : D_MAX; }
// A straight X/Y move from (xa, ya) to (xb, yb): does any footprint on the way touch the chute?
inline bool pathOverChute(float xa, float ya, float xb, float yb) {
  float sx0 = (xa < xb ? xa : xb) + STRING_DX, sx1 = (xa < xb ? xb : xa) + STRING_DX;
  float sy0 = (ya < yb ? ya : yb) + STRING_DY, sy1 = (ya < yb ? yb : ya) + STRING_DY;
  return rectOverChute(sx0 + FOOT_X0, sx1 + FOOT_X1, sy0 + FOOT_Y0, sy1 + FOOT_Y1);
}

// ---------------------------------------------------------------- claw servo (spec 6)
inline float clampf(float v, float lo, float hi) { return v < lo ? lo : (v > hi ? hi : v); }
inline uint16_t servoPulse(float alpha, float closedUs, float usPerDeg) {
  alpha = clampf(alpha, 0, ALPHA_OPEN);
  float us = clampf(closedUs + alpha * usPerDeg, SERVO_MIN_US, SERVO_MAX_US);
  return (uint16_t)(us + 0.5f);
}
// Safe boot order (spec 6, 11): heater gates LOW, drivers off, STEP/DIR LOW, closed pulse written, then attach.
template <class H>
void safeBoot(H& h, uint16_t closedUs) {
  h.heatersLow();
  h.driversOff();
  h.stepDirLow();
  h.servoWrite(closedUs);
  h.servoAttach();
}
// Servo attach/detach transitions: the pulse is always written before attach, so the first pulse is the wanted one.
template <class H>
void applyServo(H& h, bool& attached, bool on, uint16_t us) {
  if (on) {
    h.servoWrite(us);
    if (!attached) {
      h.servoAttach();
      attached = true;
    }
  } else if (attached) {
    h.servoDetach();
    attached = false;
  }
}

// ---------------------------------------------------------------- LED frame pacing (spec 10)
inline bool ledFrameDue(uint32_t now, uint32_t last, bool moving) {
  return elapsed(now, last, moving ? LED_FRAME_MOVING_MS : LED_FRAME_IDLE_MS);
}

// ---------------------------------------------------------------- sounds
struct Note {
  uint16_t hz, ms;
};
static const Note MEL_COUNTDOWN[] = {{880, 120}, {0, 880}, {880, 120}, {0, 880}, {880, 120}, {0, 880}, {1760, 300}};
static const Note MEL_WIN[] = {{1047, 150}, {1319, 150}, {1568, 150}, {2093, 400}, {0, 200}, {1568, 150},
                               {2093, 600}};
static const Note MEL_LOSE[] = {{392, 250}, {330, 250}, {262, 500}};
static const Note MEL_FAULT[] = {{220, 200}, {0, 150}, {220, 200}, {0, 150}, {220, 200}};
static const Note MEL_DENY[] = {{196, 150}};
struct Melody {
  const Note* n = nullptr;
  uint8_t len = 0, i = 0;
  uint32_t t0 = 0;
  bool on = false;
  void start(const Note* notes, uint8_t count, uint32_t now) {
    n = notes;
    len = count;
    i = 0;
    t0 = now;
    on = count > 0;
  }
  uint16_t tick(uint32_t now) {
    while (on) {
      if (!elapsed(now, t0, n[i].ms)) return n[i].hz;
      t0 += n[i].ms;
      if (++i >= len) on = false;
    }
    return 0;
  }
};
#define CLAW_MEL(m) (m), (uint8_t)(sizeof(m) / sizeof((m)[0]))

// ---------------------------------------------------------------- machine
enum State : uint8_t {
  ST_BOOT, ST_HOMING, ST_ATTRACT, ST_READY, ST_PLAY, ST_DROP_OPEN, ST_DROP_DOWN, ST_GRAB, ST_LIFT, ST_CARRY,
  ST_RELEASE, ST_CHECK, ST_WIN, ST_LOSE, ST_FAULT, ST_CONSOLE, ST_COUNT
};
static const char* const STATE_NAMES[ST_COUNT] = {"BOOT", "HOMING", "ATTRACT", "READY", "PLAY", "DROP_OPEN",
                                                  "DROP_DOWN", "GRAB", "LIFT", "CARRY", "RELEASE", "CHECK",
                                                  "WIN", "LOSE", "FAULT", "CONSOLE"};
enum Fault : uint8_t {
  F_NONE, F_Z_HOME_TIMEOUT, F_X_HOME_TIMEOUT, F_Y_HOME_TIMEOUT, F_SWITCH_STUCK, F_UNEXPECTED_SWITCH, F_Z_LOST,
  F_STATE_TIMEOUT, F_STOPPED, F_COUNT
};
static const char* const FAULT_NAMES[F_COUNT] = {"NONE", "Z_HOME_TIMEOUT", "X_HOME_TIMEOUT", "Y_HOME_TIMEOUT",
                                                 "SWITCH_STUCK", "UNEXPECTED_SWITCH", "Z_LOST", "STATE_TIMEOUT",
                                                 "STOPPED"};
enum AxisId : uint8_t { AX_X, AX_Y, AX_W };
enum LedMode : uint8_t { LED_OFF, LED_ATTRACT, LED_PLAY, LED_WIN, LED_FAULT, LED_TEST, LED_BUSY };
enum Screen : uint8_t { SCR_BOOT, SCR_HOMING, SCR_ATTRACT, SCR_READY, SCR_PLAY, SCR_GAME, SCR_WIN, SCR_LOSE,
                        SCR_FAULT, SCR_CONSOLE };

struct Inputs {
  int32_t steps[3] = {0, 0, 0};  // step counters (X, Y pair, winch) from the ISR, machine frame
  bool swX = false, swY = false, swZ = false;  // true = pressed (pin HIGH: NC switch opened or wire open)
  bool beamNow = false;                        // true = beam broken now
  uint32_t beamMaxUs = 0;                      // longest break since the last tick (BeamSampler)
  bool up = false, down = false, left = false, right = false, btn = false;  // true = pushed
};

struct Outputs {
  float rate[3] = {0, 0, 0};  // steps/s, machine frame (+x, +y, +d = string out)
  bool en[3] = {false, false, false};
  bool dirInv[4] = {false, false, false, false};  // X, YL, YR, W (settings)
  bool guard = false;
  int32_t gLo[3] = {0, 0, 0}, gHi[3] = {0, 0, 0};
  bool servoOn = false;
  uint16_t servoUs = 1500;
  uint16_t toneHz = 0;
  uint8_t led = LED_OFF, ledMax = 64;
  bool boardLed = false;
  uint8_t screen = SCR_BOOT;
  int16_t scrA = 0, scrB = 0;
};

typedef void (*PrintFn)(void* ctx, const char* line);
typedef void (*SaveFn)(void* ctx, const uint8_t* bytes, uint16_t n);

// Fixed-point text for floats (AVR printf has no %f).
inline char* fmtF(char* buf, float v, uint8_t dec) {
  long scale = 1;
  for (uint8_t i = 0; i < dec; i++) scale *= 10;
  bool neg = v < 0;
  long t = (long)((neg ? -v : v) * (float)scale + 0.5f);
  char* p = buf;
  if (neg && t) *p++ = '-';
  p += sprintf(p, "%ld", t / scale);
  if (dec) {
    *p++ = '.';
    long f = t % scale;
    for (long s = scale / 10; s >= 1; s /= 10) {
      *p++ = (char)('0' + (f / s) % 10);
    }
    *p = 0;
  }
  return buf;
}
inline bool parseNum(const char* s, float& out) {
  if (!s || !*s) return false;
  char* e = nullptr;
  double d = strtod(s, &e);
  if (!e || *e != 0 || !(d == d) || d > 1e6 || d < -1e6) return false;
  out = (float)d;
  return true;
}

class Machine {
 public:
  Settings set;
  bool settingsDefaulted = false;
  Axis ax[3];

  void begin(const uint8_t* eepromBytes, uint32_t now, PrintFn p = nullptr, SaveFn s = nullptr,
             void* ctx = nullptr) {
    print_ = p;
    save_ = s;
    ctx_ = ctx;
    settingsDefaulted = !set.fromBytes(eepromBytes);
    for (int i = 0; i < 3; i++) {
      ax[i] = Axis();
      org_[i] = 0;
    }
    ax[AX_W].acc = W_ACC;
    applySpm();
    state_ = ST_BOOT;
    stateT0_ = now;
    lastTick_ = now;
    first_ = true;
    homed_ = false;
    fault_ = F_NONE;
    en_[0] = en_[1] = en_[2] = false;
    servoOn_ = true;  // .ino safeBoot() attached it with the closed pulse
    alpha_ = alphaTarget_ = 0;
    credits_ = 0;
    prizes_ = 0;
    beamEvents_ = 0;
    live_ = 0;
    ledOverride_ = 0;
    deadlineOn_ = false;
  }

  // ---- accessors for the .ino and the tests
  uint8_t state() const { return state_; }
  uint8_t fault() const { return fault_; }
  bool homed() const { return homed_; }
  uint16_t prizes() const { return prizes_; }
  uint16_t beamEvents() const { return beamEvents_; }
  uint8_t credits() const { return credits_; }
  float alpha() const { return alpha_; }
  float x() const { return ax[AX_X].pos; }
  float y() const { return ax[AX_Y].pos; }
  float d() const { return ax[AX_W].pos; }
  bool won() const { return won_; }
  const Outputs& out() const { return out_; }
  bool anyMoving() const { return !(ax[0].v == 0 && ax[1].v == 0 && ax[2].v == 0); }
  uint32_t cycleCapMs() const { return (uint32_t)set[S_PLAY_TIME] * 1000UL + CYCLE_EXTRA_MS; }

  // ---------------------------------------------------------------- tick (every TICK_MS)
  const Outputs& tick(uint32_t now, const Inputs& in) {
    float dt = first_ ? 0.0f : (float)(uint32_t)(now - lastTick_) * 0.001f;
    if (dt > 0.05f) dt = 0.05f;
    lastTick_ = now;
    now_ = now;
    in_ = in;
    if (first_) {
      first_ = false;
      if (settingsDefaulted) say("warn SETTINGS_DEFAULTS (no auto-home: send home)");
    }
    for (int i = 0; i < 3; i++) ax[i].pos = posOf(i, in.steps[i]);

    // inputs
    sw_[0].update(now, in.swX, SW_DEB_MS);
    sw_[1].update(now, in.swY, SW_DEB_MS);
    sw_[2].update(now, in.swZ, SW_DEB_MS);
    joy_[0].update(now, in.up, JOY_DEB_MS);
    joy_[1].update(now, in.down, JOY_DEB_MS);
    joy_[2].update(now, in.left, JOY_DEB_MS);
    joy_[3].update(now, in.right, JOY_DEB_MS);
    bool btnEdge = joy_[4].update(now, in.btn, JOY_DEB_MS);
    btnPress_ = btnEdge && joy_[4].stable;
    joyMap(joy_[0].stable, joy_[1].stable, joy_[2].stable, joy_[3].stable, set.flag(S_JOY_SWAP),
           set.flag(S_JOY_INV_X), set.flag(S_JOY_INV_Y), jx_, jy_);
    beamEvent_ = false;
    if (in.beamMaxUs >= BEAM_BREAK_US) {
      if (!beamLatched_) beamEvent_ = true;
      beamLatched_ = true;
    } else if (!in.beamNow) {
      beamLatched_ = false;
    }

    checkUnexpectedSwitch();
    if (deadlineOn_ && reached(now, deadline_)) {
      if (state_ == ST_HOMING) homeFault();
      else fault(F_STATE_TIMEOUT);
    }
    if (isGame() && elapsed(now, gameT0_, cycleCapMs())) fault(F_STATE_TIMEOUT);

    runState(now);
    consoleWatch(now);

    // servo rate limit
    float step = set[S_CLAW_DEG_S] * dt;
    if (alpha_ < alphaTarget_) alpha_ = (alphaTarget_ - alpha_ <= step) ? alphaTarget_ : alpha_ + step;
    else if (alpha_ > alphaTarget_) alpha_ = (alpha_ - alphaTarget_ <= step) ? alphaTarget_ : alpha_ - step;

    // planner
    for (int i = 0; i < 3; i++) {
      if (!en_[i]) ax[i].halt();
      ax[i].update(dt);
    }
    if (ax[AX_X].v != 0 || ax[AX_Y].v != 0) lastMotion_ = now;

    fillOutputs(now);
    liveOutput(now);
    return out_;
  }

  // ---------------------------------------------------------------- console (spec 8)
  void line(const char* raw, uint32_t now) {
    char b[CMD_LINE_LEN + 2];
    size_t n = strlen(raw);
    while (n && (raw[n - 1] == '\r' || raw[n - 1] == '\n' || raw[n - 1] == ' ')) n--;
    if (n > CMD_LINE_LEN) {
      say("err line too long");
      return;
    }
    for (size_t i = 0; i < n; i++) {
      char c = raw[i];
      b[i] = (c >= 'A' && c <= 'Z') ? (char)(c - 'A' + 'a') : c;
    }
    b[n] = 0;
    char* tok[5] = {nullptr, nullptr, nullptr, nullptr, nullptr};
    int nt = 0;
    char* p = b;
    while (*p && nt < 5) {
      while (*p == ' ' || *p == '\t' || *p == '\r') *p++ = 0;
      if (!*p) break;
      tok[nt++] = p;
      while (*p && *p != ' ' && *p != '\t' && *p != '\r') p++;
    }
    while (*p == ' ' || *p == '\t' || *p == '\r') p++;
    if (*p) {
      say("err too many arguments");
      return;
    }
    if (nt == 0) return;
    lastCmd_ = now;
    command(tok, nt, now);
  }

 private:
  PrintFn print_ = nullptr;
  SaveFn save_ = nullptr;
  void* ctx_ = nullptr;
  Inputs in_;
  Outputs out_;
  int32_t org_[3] = {0, 0, 0};
  uint8_t state_ = ST_BOOT, fault_ = F_NONE;
  uint32_t stateT0_ = 0, lastTick_ = 0, now_ = 0, gameT0_ = 0, playEnd_ = 0, subT_ = 0, relT0_ = 0;
  uint32_t deadline_ = 0, lastMotion_ = 0, lastCmd_ = 0, liveUntil_ = 0, liveNext_ = 0, rawUntil_ = 0;
  bool deadlineOn_ = false, first_ = true, homed_ = false, en_[3] = {false, false, false};
  bool servoOn_ = true, xyOff_ = false, readyAfterHome_ = false, beamLatched_ = false, beamEvent_ = false;
  bool won_ = false, btnPress_ = false, conMove_ = false, conZup_ = false;
  uint8_t sub_ = 0, hIdx_ = 0, hPhase_ = 0, live_ = 0, ledOverride_ = 0, credits_ = 0;
  uint16_t prizes_ = 0, beamEvents_ = 0, rawUs_ = 0;
  float alpha_ = 0, alphaTarget_ = 0, hRef_ = 0;
  int8_t jx_ = 0, jy_ = 0;
  Debounce sw_[3], joy_[5];
  Melody mel_;

  void say(const char* s) {
    if (print_) print_(ctx_, s);
  }
  void applySpm() {
    ax[AX_X].spm = ax[AX_Y].spm = set[S_XY_STEPS];
    ax[AX_W].spm = set[S_W_STEPS];
  }
  float homeVal(int i) const { return i == AX_X ? X_HOME : (i == AX_Y ? Y_HOME : 0.0f); }
  float posOf(int i, int32_t steps) const { return homeVal(i) + (float)(steps - org_[i]) / ax[i].spm; }
  int32_t stepsOf(int i, float mm) const {
    float s = (mm - homeVal(i)) * ax[i].spm;
    return org_[i] + (int32_t)(s < 0 ? s - 0.5f : s + 0.5f);
  }
  bool swPressed(int i) const { return sw_[i == AX_X ? 0 : (i == AX_Y ? 1 : 2)].stable; }
  bool isGame() const { return state_ >= ST_READY && state_ <= ST_CHECK; }
  void setDeadline(uint32_t now, float plannedS) {
    deadline_ = now + (uint32_t)(plannedS * 2000.0f) + 1000UL;
    deadlineOn_ = true;
  }
  void enter(uint8_t s, uint32_t now) {
    state_ = s;
    stateT0_ = now;
    sub_ = 0;
    deadlineOn_ = false;
  }
  void enable(bool on) {
    en_[0] = en_[1] = en_[2] = on;
    if (on) xyOff_ = false;
  }
  void beep(const Note* n, uint8_t len) {
    if (set.flag(S_SOUND)) mel_.start(n, len, now_);
  }

  // ---- faults (spec 5, 11)
  void fault(uint8_t f) {
    for (int i = 0; i < 3; i++) ax[i].halt();
    enable(false);
    servoOn_ = false;
    fault_ = f;
    conMove_ = conZup_ = false;
    readyAfterHome_ = false;
    enter(ST_FAULT, now_);
    mel_.start(CLAW_MEL(MEL_FAULT), now_);  // fault beeps ignore the sound setting
    char b[40];
    snprintf(b, sizeof(b), "fault %s", FAULT_NAMES[f]);
    say(b);
  }
  void homeFault() {
    uint8_t a = hIdx_ < 3 ? HOME_ORDER[hIdx_] : (uint8_t)AX_X;
    fault(a == AX_W ? F_Z_HOME_TIMEOUT : (a == AX_X ? F_X_HOME_TIMEOUT : F_Y_HOME_TIMEOUT));
  }
  void checkUnexpectedSwitch() {
    if (!homed_ || state_ == ST_HOMING || state_ == ST_FAULT || state_ == ST_BOOT) return;
    if (swPressed(AX_X) && ax[AX_X].pos > X_HOME + UNEXP_MARGIN) fault(F_UNEXPECTED_SWITCH);
    else if (swPressed(AX_Y) && ax[AX_Y].pos > Y_HOME + UNEXP_MARGIN) fault(F_UNEXPECTED_SWITCH);
    else if (swPressed(AX_W) && ax[AX_W].pos > UNEXP_MARGIN && state_ != ST_LIFT && !conZup_)
      fault(F_UNEXPECTED_SWITCH);
  }

  // ---- homing (spec 5): Z, then X, then Y, then park at the soft-limit corner
  enum HomePhase : uint8_t { HP_START, HP_PRE, HP_FAST, HP_BACK, HP_SLOW, HP_PARK };
  static constexpr uint8_t HOME_ORDER[3] = {AX_W, AX_X, AX_Y};
  void startHoming(uint32_t now) {
    enter(ST_HOMING, now);
    homed_ = false;
    fault_ = F_NONE;
    conMove_ = conZup_ = false;
    applySpm();
    for (int i = 0; i < 3; i++) {
      ax[i].halt();
      ax[i].lim = false;
      org_[i] = in_.steps[i];
      ax[i].pos = posOf(i, in_.steps[i]);
    }
    enable(true);
    servoOn_ = true;
    alpha_ = alphaTarget_ = 0;  // re-attach at the closed pose
    hIdx_ = 0;
    hPhase_ = HP_START;
  }
  void homingTick(uint32_t now) {
    if (hIdx_ >= 3) {
      if (hPhase_ != HP_PARK) {
        hPhase_ = HP_PARK;
        ax[AX_X].moveTo(X_MIN, HOME_XY_FAST);
        ax[AX_Y].moveTo(Y_MIN, HOME_XY_FAST);
        setDeadline(now, 1.0f);
      } else if (ax[AX_X].done && ax[AX_Y].done) {
        homed_ = true;
        setLimits();
        say("ok homed");
        lastMotion_ = now;
        if (readyAfterHome_) {
          readyAfterHome_ = false;
          enterReady(now);
        } else {
          enterAttract(now);
        }
      }
      return;
    }
    uint8_t a = HOME_ORDER[hIdx_];
    Axis& A = ax[a];
    bool sw = swPressed(a);
    float fast = a == AX_W ? HOME_Z_FAST : HOME_XY_FAST;
    float slow = a == AX_W ? HOME_Z_SLOW : HOME_XY_SLOW;
    float travel = a == AX_W ? HOME_Z_TRAVEL : (a == AX_X ? HOME_X_TRAVEL : HOME_Y_TRAVEL);
    switch (hPhase_) {
      case HP_START:
        hRef_ = A.pos;
        if (sw) {  // already pressed: back off 8 mm away from the switch first
          A.moveTo(A.pos + HOME_STUCK_BACKOFF, fast);
          hPhase_ = HP_PRE;
          setDeadline(now, trapTimeS(HOME_STUCK_BACKOFF, fast, A.acc));
        } else {
          A.velocity(-fast);
          hPhase_ = HP_FAST;
          setDeadline(now, travel / fast * 0.75f);  // 1.5 x the full travel time + 1 s
        }
        break;
      case HP_PRE:
        if (A.done) {
          if (sw) {
            fault(F_SWITCH_STUCK);
            return;
          }
          hRef_ = A.pos;
          A.velocity(-fast);
          hPhase_ = HP_FAST;
          setDeadline(now, travel / fast * 0.75f);
        }
        break;
      case HP_FAST:
        if (sw) {
          A.halt();
          A.moveTo(A.pos + HOME_BACKOFF, fast);
          hPhase_ = HP_BACK;
          setDeadline(now, trapTimeS(HOME_BACKOFF, fast, A.acc));
        } else if (hRef_ - A.pos > travel) {
          homeFault();
        }
        break;
      case HP_BACK:
        if (A.done) {
          if (sw) {
            fault(F_SWITCH_STUCK);
            return;
          }
          hRef_ = A.pos;
          A.velocity(-slow);
          hPhase_ = HP_SLOW;
          setDeadline(now, HOME_SLOW_TRAVEL / slow * 0.75f);
        }
        break;
      case HP_SLOW:
        if (sw) {
          A.halt();
          org_[a] = in_.steps[a];
          A.pos = homeVal(a);
          hIdx_++;
          hPhase_ = HP_START;
          deadlineOn_ = false;
        } else if (hRef_ - A.pos > HOME_SLOW_TRAVEL) {
          homeFault();
        }
        break;
      default:
        break;
    }
  }
  void setLimits() {
    ax[AX_X].lo = X_MIN;
    ax[AX_X].hi = X_MAX;
    ax[AX_Y].lo = Y_MIN;
    ax[AX_Y].hi = Y_MAX;
    ax[AX_X].lim = ax[AX_Y].lim = true;
    ax[AX_W].lo = -LIFT_EXTRA;
    ax[AX_W].hi = D_MAX;
    ax[AX_W].lim = true;
  }

  // ---- game (spec 7)
  void enterAttract(uint32_t now) {
    enter(ST_ATTRACT, now);
    lastMotion_ = now;
    alphaTarget_ = 0;
  }
  void enterReady(uint32_t now) {
    enter(ST_READY, now);
    gameT0_ = now;
    won_ = false;
    beep(CLAW_MEL(MEL_COUNTDOWN));
  }
  void runState(uint32_t now) {
    switch (state_) {
      case ST_BOOT:
        // A fresh board (no valid settings yet) does not move by itself: the builder sends `home` after the
        // first-start checks (directions unknown). Once settings are saved, the machine homes at every power-on.
        if (elapsed(now, stateT0_, BOOT_DELAY_MS) && !settingsDefaulted) startHoming(now);
        break;
      case ST_HOMING:
        homingTick(now);
        break;
      case ST_ATTRACT:
        if (beamEvent_) beamEvents_++;
        if (!xyOff_ && ax[AX_X].v == 0 && ax[AX_Y].v == 0 &&
            elapsed(now, lastMotion_, (uint32_t)set[S_IDLE_OFF] * 1000UL)) {
          en_[AX_X] = en_[AX_Y] = false;  // the winch stays enabled (spec 4, risk R5)
          xyOff_ = true;
        }
        if (btnPress_) {
          if (set.flag(S_CREDITS_MODE) && credits_ == 0) {
            beep(CLAW_MEL(MEL_DENY));
            break;
          }
          if (set.flag(S_CREDITS_MODE)) credits_--;
          if (xyOff_) {  // carriages were unpowered: home again before the game
            readyAfterHome_ = true;
            startHoming(now);
          } else {
            enterReady(now);
          }
        }
        break;
      case ST_READY:
        if (elapsed(now, stateT0_, COUNTDOWN_MS)) {
          enter(ST_PLAY, now);
          playEnd_ = now + (uint32_t)set[S_PLAY_TIME] * 1000UL;
        }
        break;
      case ST_PLAY: {
        float sp = set[S_PLAY_SPEED];
        ax[AX_X].velocity(jx_ * sp);
        ax[AX_Y].velocity(jy_ * sp);
        if (btnPress_ || reached(now, playEnd_)) {
          float tStop = ((float)fabs(ax[AX_X].v) > (float)fabs(ax[AX_Y].v) ? (float)fabs(ax[AX_X].v)
                                                                           : (float)fabs(ax[AX_Y].v)) / XY_ACC;
          float tOpen = (ALPHA_OPEN - alpha_) / set[S_CLAW_DEG_S];
          enter(ST_DROP_OPEN, now);
          ax[AX_X].velocity(0);
          ax[AX_Y].velocity(0);
          alphaTarget_ = ALPHA_OPEN;
          setDeadline(now, tStop > tOpen ? tStop : tOpen);
        }
        break;
      }
      case ST_DROP_OPEN:
        if (ax[AX_X].v == 0 && ax[AX_Y].v == 0 && alpha_ == ALPHA_OPEN) {
          float depth = set[S_DROP_DEPTH];
          float mx = maxDepthAt(ax[AX_X].pos, ax[AX_Y].pos);
          if (depth > mx) depth = mx;
          enter(ST_DROP_DOWN, now);
          ax[AX_W].moveTo(depth, W_VDOWN);
          setDeadline(now, trapTimeS(depth - ax[AX_W].pos, W_VDOWN, W_ACC));
        }
        break;
      case ST_DROP_DOWN:
        if (ax[AX_W].done) {
          enter(ST_GRAB, now);
          alphaTarget_ = set[S_GRIP_ALPHA];
          setDeadline(now, (alpha_ - alphaTarget_) / set[S_CLAW_DEG_S] + set[S_GRIP_HOLD] * 0.001f);
        }
        break;
      case ST_GRAB:
        if (sub_ == 0 && alpha_ == alphaTarget_) {
          sub_ = 1;
          subT_ = now;
        }
        if (sub_ == 1 && elapsed(now, subT_, (uint32_t)set[S_GRIP_HOLD])) {
          enter(ST_LIFT, now);
          ax[AX_W].moveTo(-LIFT_EXTRA, W_VUP);
          setDeadline(now, trapTimeS(ax[AX_W].pos + LIFT_EXTRA, W_VUP, W_ACC));
        }
        break;
      case ST_LIFT:
        if (swPressed(AX_W)) {  // the Z switch ends the lift and re-zeroes the depth
          ax[AX_W].halt();
          org_[AX_W] = in_.steps[AX_W];
          ax[AX_W].pos = 0;  // lift: depth re-zeroed at the switch
          enter(ST_CARRY, now);
          alphaTarget_ = set[S_CARRY_ALPHA];
          ax[AX_X].moveTo(X_MIN, CARRY_SPEED);
          ax[AX_Y].moveTo(Y_MIN, CARRY_SPEED);
          float tx = trapTimeS(ax[AX_X].pos - X_MIN, CARRY_SPEED, XY_ACC);
          float ty = trapTimeS(ax[AX_Y].pos - Y_MIN, CARRY_SPEED, XY_ACC);
          float ta = (float)fabs(alpha_ - alphaTarget_) / set[S_CLAW_DEG_S];
          setDeadline(now, tx > ty ? (tx > ta ? tx : ta) : (ty > ta ? ty : ta));
        } else if (ax[AX_W].done) {
          fault(F_Z_LOST);  // lift reached d = -5 without the switch
        }
        break;
      case ST_CARRY:
        if (ax[AX_X].done && ax[AX_Y].done && alpha_ == alphaTarget_) {
          enter(ST_RELEASE, now);
          relT0_ = now;
          won_ = false;
          alphaTarget_ = ALPHA_OPEN;
          setDeadline(now, 2.0f * ALPHA_OPEN / set[S_CLAW_DEG_S] + RELEASE_WAIT_MS * 0.001f);
        }
        break;
      case ST_RELEASE:
        if (beamEvent_) won_ = true;  // beam watched from the start of RELEASE
        if (sub_ == 0 && alpha_ == ALPHA_OPEN) {
          sub_ = 1;
          subT_ = now;
        }
        if (sub_ == 1 && elapsed(now, subT_, RELEASE_WAIT_MS)) {
          sub_ = 2;
          alphaTarget_ = 0;
        }
        if (sub_ == 2 && alpha_ == 0) enter(ST_CHECK, now);
        break;
      case ST_CHECK:
        if (beamEvent_) won_ = true;  // ... until CHECK_WINDOW_MS after it
        if (elapsed(now, relT0_, CHECK_WINDOW_MS)) {
          if (won_) {
            prizes_++;
            enter(ST_WIN, now);
            beep(CLAW_MEL(MEL_WIN));
          } else {
            enter(ST_LOSE, now);
            beep(CLAW_MEL(MEL_LOSE));
          }
        }
        break;
      case ST_WIN:
        if (elapsed(now, stateT0_, WIN_MS)) enterAttract(now);
        break;
      case ST_LOSE:
        if (elapsed(now, stateT0_, LOSE_MS)) enterAttract(now);
        break;
      case ST_CONSOLE:
        consoleMotionTick(now);
        break;
      default:
        break;
    }
  }

  // ---- console motion (CONSOLE state)
  void consoleMotionTick(uint32_t now) {
    if (conZup_) {
      if (swPressed(AX_W)) {
        ax[AX_W].halt();
        org_[AX_W] = in_.steps[AX_W];
        ax[AX_W].pos = 0;
        conZup_ = false;
        say("ok zup done");
      } else if (ax[AX_W].done) {
        fault(F_Z_LOST);
        return;
      }
    }
    if (conMove_ && ax[0].idle() && ax[1].idle() && ax[2].idle() && !conZup_) {
      conMove_ = false;
      deadlineOn_ = false;
    }
    (void)now;
  }
  void consoleWatch(uint32_t now) {
    if (state_ == ST_CONSOLE && (conMove_ || conZup_) &&
        elapsed(now, lastCmd_, (uint32_t)set[S_CMD_TIMEOUT])) {  // lost-command stop
      for (int i = 0; i < 3; i++) ax[i].velocity(0);
      conMove_ = conZup_ = false;
      deadlineOn_ = false;
      say("stopped no command");
    }
    if (rawUs_ && reached(now, rawUntil_)) rawUs_ = 0;
  }

  void fillOutputs(uint32_t now) {
    Outputs& o = out_;
    for (int i = 0; i < 3; i++) {
      o.en[i] = en_[i];
      o.rate[i] = en_[i] ? ax[i].v * ax[i].spm : 0.0f;
    }
    o.dirInv[0] = set.flag(S_X_DIR);
    o.dirInv[1] = set.flag(S_Y_DIR_L);
    o.dirInv[2] = set.flag(S_Y_DIR_R);
    o.dirInv[3] = set.flag(S_W_DIR);
    o.guard = homed_;
    if (homed_) {
      o.gLo[AX_X] = stepsOf(AX_X, X_MIN - GUARD_MM);
      o.gHi[AX_X] = stepsOf(AX_X, X_MAX + GUARD_MM);
      o.gLo[AX_Y] = stepsOf(AX_Y, Y_MIN - GUARD_MM);
      o.gHi[AX_Y] = stepsOf(AX_Y, Y_MAX + GUARD_MM);
      o.gLo[AX_W] = stepsOf(AX_W, -LIFT_EXTRA - GUARD_MM);
      o.gHi[AX_W] = stepsOf(AX_W, D_MAX + GUARD_MM);
    }
    o.servoOn = servoOn_;
    o.servoUs = rawUs_ ? rawUs_ : servoPulse(alpha_, set[S_SERVO_CLOSED], set[S_SERVO_US_DEG]);
    uint16_t hz = mel_.tick(now);
    o.toneHz = hz;
    o.ledMax = (uint8_t)set[S_LED_MAX];
    uint8_t led;
    switch (state_) {
      case ST_ATTRACT: led = LED_ATTRACT; break;
      case ST_READY: case ST_PLAY: led = LED_PLAY; break;
      case ST_WIN: led = LED_WIN; break;
      case ST_FAULT: led = LED_FAULT; break;
      case ST_BOOT: led = LED_OFF; break;
      default: led = LED_BUSY; break;
    }
    if (ledOverride_ == 1) led = LED_OFF;
    else if (ledOverride_ == 2) led = LED_TEST;
    o.led = led;
    o.boardLed = state_ == ST_FAULT ? ((now / 100) & 1) : ((now / 500) & 1);
    o.scrA = 0;
    o.scrB = 0;
    switch (state_) {
      case ST_BOOT: o.screen = SCR_BOOT; o.scrA = settingsDefaulted ? 1 : 0; break;
      case ST_HOMING: o.screen = SCR_HOMING; break;
      case ST_ATTRACT:
        o.screen = SCR_ATTRACT;
        o.scrA = (int16_t)prizes_;
        o.scrB = set.flag(S_CREDITS_MODE) ? (int16_t)credits_ : -1;
        break;
      case ST_READY:
        o.screen = SCR_READY;
        o.scrA = (int16_t)((COUNTDOWN_MS - (uint32_t)(now - stateT0_) + 999) / 1000);
        break;
      case ST_PLAY:
        o.screen = SCR_PLAY;
        o.scrA = reached(now, playEnd_) ? 0 : (int16_t)(((uint32_t)(playEnd_ - now) + 999) / 1000);
        break;
      case ST_WIN: o.screen = SCR_WIN; o.scrA = (int16_t)prizes_; break;
      case ST_LOSE: o.screen = SCR_LOSE; break;
      case ST_FAULT: o.screen = SCR_FAULT; o.scrA = fault_; break;
      case ST_CONSOLE: o.screen = SCR_CONSOLE; break;
      default: o.screen = SCR_GAME; o.scrA = state_; break;
    }
  }

  void liveOutput(uint32_t now) {
    if (!live_) return;
    if (reached(now, liveUntil_)) {
      live_ = 0;
      say("ok live end");
      return;
    }
    if (!reached(now, liveNext_)) return;
    liveNext_ = now + LIVE_PERIOD_MS;
    char b[72];
    if (live_ == 1)
      snprintf(b, sizeof(b), "beam broken=%d events=%u", in_.beamNow ? 1 : 0, (unsigned)beamEvents_);
    else
      snprintf(b, sizeof(b), "joy x=%d y=%d up=%d down=%d left=%d right=%d btn=%d", jx_, jy_, joy_[0].stable,
               joy_[1].stable, joy_[2].stable, joy_[3].stable, joy_[4].stable);
    say(b);
  }

  // ---------------------------------------------------------------- command handling
  bool needConsole() {
    if (state_ == ST_CONSOLE) return true;
    say("err bench first");
    return false;
  }
  bool settingsEditable(bool mech) {
    if (mech) {
      if (state_ == ST_FAULT || state_ == ST_BOOT) return true;
      say("err stop first");
      return false;
    }
    if (state_ == ST_ATTRACT || state_ == ST_CONSOLE || state_ == ST_FAULT || state_ == ST_BOOT) return true;
    say("err busy");
    return false;
  }
  void startConsoleXY(float tx, float ty, bool clamped) {
    float x0 = ax[AX_X].pos, y0 = ax[AX_Y].pos;
    if (ax[AX_W].pos > D_CHUTE + 0.05f && pathOverChute(x0, y0, tx, ty)) {
      say("err claw low over chute: zup first");
      return;
    }
    ax[AX_X].moveTo(tx, CARRY_SPEED);
    ax[AX_Y].moveTo(ty, CARRY_SPEED);
    conMove_ = true;
    float t1 = trapTimeS(tx - x0, CARRY_SPEED, XY_ACC), t2 = trapTimeS(ty - y0, CARRY_SPEED, XY_ACC);
    setDeadline(now_, t1 > t2 ? t1 : t2);
    char b[80], f1[24], f2[24];
    snprintf(b, sizeof(b), "ok move %s %s%s", fmtF(f1, tx, 1), fmtF(f2, ty, 1), clamped ? " clamped" : "");
    say(b);
  }
  void startConsoleDepth(float dd) {
    bool clamped = false;
    if (dd < 0) {
      dd = 0;
      clamped = true;
    }
    float mx = maxDepthAt(ax[AX_X].pos, ax[AX_Y].pos);
    if (dd > mx) {
      dd = mx;
      clamped = true;
    }
    float v = dd > ax[AX_W].pos ? W_VDOWN : W_VUP;
    ax[AX_W].moveTo(dd, v);
    conMove_ = true;
    conZup_ = false;
    setDeadline(now_, trapTimeS(dd - ax[AX_W].pos, v, W_ACC));
    char b[64], f1[24];
    snprintf(b, sizeof(b), "ok zdown %s%s", fmtF(f1, dd, 1), clamped ? " clamped" : "");
    say(b);
  }

  void command(char** t, int n, uint32_t now) {
    const char* c = t[0];
    char b[240];
    float a1 = 0, a2 = 0;
#define ARGS(k)                    \
  if (n != (k) + 1) {              \
    say("err wrong argument count"); \
    return;                        \
  }
    if (!strcmp(c, "help")) {
      ARGS(0);
      if (anyMoving()) {
        say("err busy");
        return;
      }
      say("ok commands: help status home stop bench exit move <x> <y> jog <x|y|w> <mm> zdown <mm> zup claw <deg>");
      say("ok servo <us> beam joy led <test|off|attract> credit <n> get <name> set <name> <value> save defaults ver");
    } else if (!strcmp(c, "ver")) {
      ARGS(0);
      say("ok desktop-claw-machine fw " CLAW_FW_VERSION);
    } else if (!strcmp(c, "status")) {
      ARGS(0);
      char fx[24], fy[24], fd[24], fa[24];
      snprintf(b, sizeof(b),
               "ok state=%s homed=%d x=%s y=%s d=%s claw=%s sw=%d%d%d beam=%d credits=%u prizes=%u "
               "beam_events=%u crc=%04X fault=%s%s",
               STATE_NAMES[state_], homed_ ? 1 : 0, fmtF(fx, ax[AX_X].pos, 1), fmtF(fy, ax[AX_Y].pos, 1),
               fmtF(fd, ax[AX_W].pos, 1), fmtF(fa, alpha_, 1), sw_[0].stable, sw_[1].stable, sw_[2].stable,
               in_.beamNow ? 1 : 0, (unsigned)credits_, (unsigned)prizes_, (unsigned)beamEvents_,
               (unsigned)set.crc(), FAULT_NAMES[fault_], settingsDefaulted ? " warn=SETTINGS_DEFAULTS" : "");
      say(b);
    } else if (!strcmp(c, "home")) {
      ARGS(0);
      readyAfterHome_ = false;
      startHoming(now);
      say("ok homing");
    } else if (!strcmp(c, "stop")) {
      ARGS(0);
      fault(F_STOPPED);
      say("ok stopped");
    } else if (!strcmp(c, "bench")) {
      ARGS(0);
      if (state_ == ST_CONSOLE) {
        say("ok bench");
      } else if (state_ == ST_ATTRACT && xyOff_) {
        say("err carriages were off: home first");
      } else if (state_ == ST_ATTRACT) {
        enter(ST_CONSOLE, now);
        enable(true);
        conMove_ = conZup_ = false;
        say("ok bench");
      } else if (state_ == ST_FAULT || state_ == ST_BOOT || !homed_) {
        say("err home first");
      } else {
        say("err busy");
      }
    } else if (!strcmp(c, "exit")) {
      ARGS(0);
      if (!needConsole()) return;
      startHoming(now);  // positions are re-checked before the game continues
      say("ok homing");
    } else if (!strcmp(c, "move")) {
      ARGS(2);
      if (!needConsole()) return;
      if (!parseNum(t[1], a1) || !parseNum(t[2], a2)) {
        say("err bad number");
        return;
      }
      float tx = clampf(a1, X_MIN, X_MAX), ty = clampf(a2, Y_MIN, Y_MAX);
      startConsoleXY(tx, ty, tx != a1 || ty != a2);
    } else if (!strcmp(c, "jog")) {
      ARGS(2);
      if (!needConsole()) return;
      if (!parseNum(t[2], a1)) {
        say("err bad number");
        return;
      }
      if (!strcmp(t[1], "x") || !strcmp(t[1], "y")) {
        bool isX = t[1][0] == 'x';
        float tx = ax[AX_X].mode == 1 && !ax[AX_X].done ? ax[AX_X].target : ax[AX_X].pos;
        float ty = ax[AX_Y].mode == 1 && !ax[AX_Y].done ? ax[AX_Y].target : ax[AX_Y].pos;
        if (isX) tx += a1;
        else ty += a1;
        float cx = clampf(tx, X_MIN, X_MAX), cy = clampf(ty, Y_MIN, Y_MAX);
        startConsoleXY(cx, cy, cx != tx || cy != ty);
      } else if (!strcmp(t[1], "w")) {
        startConsoleDepth(ax[AX_W].pos + a1);
      } else {
        say("err axis must be x, y or w");
      }
    } else if (!strcmp(c, "zdown")) {
      ARGS(1);
      if (!needConsole()) return;
      if (!parseNum(t[1], a1)) {
        say("err bad number");
        return;
      }
      startConsoleDepth(a1);
    } else if (!strcmp(c, "zup")) {
      ARGS(0);
      if (!needConsole()) return;
      ax[AX_W].moveTo(-LIFT_EXTRA, W_VUP);
      conMove_ = true;
      conZup_ = true;
      setDeadline(now, trapTimeS(ax[AX_W].pos + LIFT_EXTRA, W_VUP, W_ACC));
      say("ok zup");
    } else if (!strcmp(c, "claw")) {
      ARGS(1);
      if (!needConsole()) return;
      if (!parseNum(t[1], a1)) {
        say("err bad number");
        return;
      }
      if (a1 < 0 || a1 > ALPHA_OPEN) {
        say("err range 0..45");
        return;
      }
      alphaTarget_ = a1;
      char f1[24];
      snprintf(b, sizeof(b), "ok claw %s", fmtF(f1, a1, 1));
      say(b);
    } else if (!strcmp(c, "servo")) {
      ARGS(1);
      if (!needConsole()) return;
      if (!parseNum(t[1], a1) || a1 != (float)(long)a1) {
        say("err bad number");
        return;
      }
      if (a1 < SERVO_MIN_US || a1 > SERVO_MAX_US) {
        say("err range 600..2400");
        return;
      }
      rawUs_ = (uint16_t)a1;
      rawUntil_ = now + SERVO_RAW_HOLD_MS;
      snprintf(b, sizeof(b), "ok servo %u for 2 s", (unsigned)rawUs_);
      say(b);
    } else if (!strcmp(c, "beam") || !strcmp(c, "joy")) {
      ARGS(0);
      live_ = c[0] == 'b' ? 1 : 2;
      liveUntil_ = now + LIVE_MS;
      liveNext_ = now;
      say(live_ == 1 ? "ok beam 10 s" : "ok joy 10 s");
    } else if (!strcmp(c, "led")) {
      ARGS(1);
      if (!strcmp(t[1], "test")) ledOverride_ = 2;
      else if (!strcmp(t[1], "off")) ledOverride_ = 1;
      else if (!strcmp(t[1], "attract")) ledOverride_ = 0;
      else {
        say("err led test, off or attract");
        return;
      }
      snprintf(b, sizeof(b), "ok led %s", t[1]);
      say(b);
    } else if (!strcmp(c, "credit")) {
      ARGS(1);
      if (!parseNum(t[1], a1) || a1 != (float)(long)a1 || a1 < 1 || a1 > 99) {
        say("err range 1..99");
        return;
      }
      long cr = (long)credits_ + (long)a1;
      credits_ = (uint8_t)(cr > 99 ? 99 : cr);
      snprintf(b, sizeof(b), "ok credits %u", (unsigned)credits_);
      say(b);
    } else if (!strcmp(c, "get")) {
      ARGS(1);
      int id = Settings::find(t[1]);
      if (id < 0) {
        say("err unknown setting");
        return;
      }
      char f1[24];
      snprintf(b, sizeof(b), "ok %s %s", SETDEFS[id].name, fmtF(f1, set[id], (SETDEFS[id].flags & SF_INT) ? 0 : 2));
      say(b);
    } else if (!strcmp(c, "set")) {
      ARGS(2);
      int id = Settings::find(t[1]);
      if (id < 0) {
        say("err unknown setting");
        return;
      }
      if (!parseNum(t[2], a1)) {
        say("err bad number");
        return;
      }
      if (!settingsEditable(SETDEFS[id].flags & SF_MECH)) return;
      if (!set.set(id, a1)) {
        char f1[24], f2[24];
        snprintf(b, sizeof(b), "err range %s..%s", fmtF(f1, SETDEFS[id].lo, 1), fmtF(f2, SETDEFS[id].hi, 1));
        say(b);
        return;
      }
      if (SETDEFS[id].flags & SF_MECH) {
        homed_ = false;  // step or direction frame changed: positions are no longer known
        applySpm();
      }
      char f1[24];
      snprintf(b, sizeof(b), "ok %s %s", SETDEFS[id].name, fmtF(f1, set[id], (SETDEFS[id].flags & SF_INT) ? 0 : 2));
      say(b);
    } else if (!strcmp(c, "save")) {
      ARGS(0);
      uint8_t bytes[SET_BYTES];
      set.toBytes(bytes);
      if (save_) save_(ctx_, bytes, SET_BYTES);
      settingsDefaulted = false;
      snprintf(b, sizeof(b), "ok saved crc=%04X", (unsigned)set.crc());
      say(b);
    } else if (!strcmp(c, "defaults")) {
      ARGS(0);
      if (!settingsEditable(true)) return;
      set.defaults();
      homed_ = false;
      applySpm();
      say("ok defaults loaded (not saved)");
    } else {
      say("err unknown command (help)");
    }
#undef ARGS
  }
};
constexpr uint8_t Machine::HOME_ORDER[3];

}  // namespace claw
