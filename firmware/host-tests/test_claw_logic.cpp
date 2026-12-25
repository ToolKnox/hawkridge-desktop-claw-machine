// Host unit tests for the desktop claw machine logic (claw_logic.h). Native g++, no board (Hawkridge, MIT licence).
// A simulated machine (steps through the same StepAxis DDA and BeamSampler the ISR runs, NC home switches at the
// spec positions, a beam, a joystick) drives the state machine through homing, games, faults and the console.
#include <stdio.h>

#include <string>
#include <vector>

#include "claw_logic.h"

using namespace claw;

static int checks = 0, failures = 0;
#define CHECK(c)                                                         \
  do {                                                                   \
    checks++;                                                            \
    if (!(c)) {                                                          \
      failures++;                                                        \
      printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #c);                \
    }                                                                    \
  } while (0)
#define CHECK_NEAR(a, b, tol) CHECK(fabs((double)(a) - (double)(b)) <= (tol))

static void printHook(void* ctx, const char* s);
static void saveHook(void* ctx, const uint8_t* b, uint16_t n);

struct Sim {
  Machine m;
  StepAxis sa[3];
  BeamSampler bs;
  uint32_t now;
  uint64_t tUs = 0;  // simulation time for the beam schedule (does not wrap)
  double phys0[3] = {0.0, 0.0, 20.0};  // physical x_c, y_c, d at step count 0
  bool up = false, down = false, left = false, right = false, btn = false;
  bool swForce[3] = {false, false, false}, swDead[3] = {false, false, false}, stall[3] = {false, false, false};
  uint64_t beamFrom = 0, beamTo = 0;  // beam broken in [beamFrom, beamTo) (us)
  std::vector<std::string> lines;
  std::vector<uint8_t> states;
  uint8_t eep[SET_BYTES];
  int saves = 0, enViolations = 0, chuteViolations = 0, crashes = 0;
  double maxRate[3] = {0, 0, 0};
  bool dirChangeStepped = false;

  explicit Sim(uint32_t t0 = 1000, bool validEeprom = true) : now(t0) {
    if (validEeprom) {
      Settings s;
      s.defaults();
      s.toBytes(eep);
    } else {
      memset(eep, 0xFF, sizeof(eep));
    }
    m.begin(eep, now, printHook, saveHook, this);
    states.push_back(m.state());
  }
  double spm(int i) const { return i == AX_W ? m.set[S_W_STEPS] : m.set[S_XY_STEPS]; }
  double phys(int i) const { return phys0[i] + sa[i].pos / spm(i); }
  bool beamBroken(uint64_t t) const { return t >= beamFrom && t < beamTo; }
  void breakBeam(uint32_t afterMs, uint32_t lengthUs) {
    beamFrom = tUs + (uint64_t)afterMs * 1000;
    beamTo = beamFrom + lengthUs;
  }
  Inputs inputs() const {
    Inputs in;
    for (int i = 0; i < 3; i++) in.steps[i] = sa[i].pos;
    in.swX = swForce[0] || (!swDead[0] && phys(0) <= X_HOME);
    in.swY = swForce[1] || (!swDead[1] && phys(1) <= Y_HOME);
    in.swZ = swForce[2] || (!swDead[2] && phys(2) <= 0.0);
    in.up = up;
    in.down = down;
    in.left = left;
    in.right = right;
    in.btn = btn;
    return in;
  }
  void tick() {
    for (uint32_t k = 0; k < TICK_MS * 1000 / ISR_PERIOD_US; k++) {
      for (int i = 0; i < 3; i++) {
        if (stall[i]) continue;
        int32_t before = sa[i].pos;
        int8_t r = sa[i].tick();
        if (r == STEP_DIR && sa[i].pos != before) dirChangeStepped = true;
      }
      bs.sample(beamBroken(tUs + k * ISR_PERIOD_US));
    }
    tUs += TICK_MS * 1000;
    now += TICK_MS;
    Inputs in = inputs();
    in.beamMaxUs = bs.takeMaxUs();
    in.beamNow = beamBroken(tUs);
    const Outputs& o = m.tick(now, in);
    for (int i = 0; i < 3; i++) {
      sa[i].setRate(o.rate[i]);
      sa[i].guard = o.guard;
      sa[i].lo = o.gLo[i];
      sa[i].hi = o.gHi[i];
      if (!o.en[i] && o.rate[i] != 0) enViolations++;
      if (fabs(o.rate[i]) > maxRate[i]) maxRate[i] = fabs(o.rate[i]);
    }
    if (states.back() != m.state()) states.push_back(m.state());
    if (m.homed()) {
      if (phys(0) < X_HOME - 1.0 || phys(0) > X_END || phys(1) < Y_HOME - 1.0 || phys(1) > Y_END ||
          phys(2) > D_MAX + 0.05)
        crashes++;
      if (footOverChute((float)phys(0), (float)phys(1)) && phys(2) > D_CHUTE + 0.1) chuteViolations++;
    }
  }
  void run(uint32_t ms) {
    for (uint32_t t = 0; t < ms; t += TICK_MS) tick();
  }
  template <class P>
  bool runUntil(P pred, uint32_t maxMs) {
    for (uint32_t t = 0; t < maxMs; t += TICK_MS) {
      if (pred()) return true;
      tick();
    }
    return pred();
  }
  bool runToState(uint8_t s, uint32_t maxMs) {
    return runUntil([&] { return m.state() == s; }, maxMs);
  }
  void press(bool& b, uint32_t ms = 60) {
    b = true;
    run(ms);
    b = false;
    run(40);
  }
  void cmd(const char* s) { m.line(s, now); }
  std::string last() const { return lines.empty() ? std::string() : lines.back(); }
  bool saw(const char* s) const {
    for (const auto& l : lines)
      if (l.find(s) != std::string::npos) return true;
    return false;
  }
  int count(const char* s) const {
    int n = 0;
    for (const auto& l : lines)
      if (l.find(s) != std::string::npos) n++;
    return n;
  }
  bool visited(uint8_t s) const {
    for (uint8_t v : states)
      if (v == s) return true;
    return false;
  }
  bool home(uint32_t maxMs = 40000) { return runToState(ST_ATTRACT, maxMs); }
};
static void printHook(void* ctx, const char* s) { ((Sim*)ctx)->lines.push_back(s); }
static void saveHook(void* ctx, const uint8_t* b, uint16_t n) {
  Sim* s = (Sim*)ctx;
  memcpy(s->eep, b, n);
  s->saves++;
}

// ------------------------------------------------------------------------------------------------ pure helpers
static void test_crc_and_settings() {
  const char* v = "123456789";
  CHECK(crc16((const uint8_t*)v, 9) == 0x29B1);
  Settings s;
  s.defaults();
  CHECK(s[S_PLAY_TIME] == 30 && s[S_PLAY_SPEED] == 45 && s[S_CREDITS_MODE] == 0);
  CHECK(s[S_GRIP_ALPHA] == 4 && s[S_CARRY_ALPHA] == 8 && s[S_GRIP_HOLD] == 1200 && s[S_CLAW_DEG_S] == 120);
  CHECK(s[S_SERVO_CLOSED] == 1500 && s[S_SERVO_US_DEG] == -11.1f && s[S_X_DIR] == 0 && s[S_Y_DIR_L] == 0);
  CHECK(s[S_Y_DIR_R] == 1 && s[S_W_DIR] == 0 && s[S_W_STEPS] == 49.9f && s[S_XY_STEPS] == 80);
  CHECK(s[S_DROP_DEPTH] == 129.5f && s[S_LED_MAX] == 64 && s[S_IDLE_OFF] == 120 && s[S_SOUND] == 1);
  CHECK(s[S_JOY_SWAP] == 0 && s[S_JOY_INV_X] == 0 && s[S_JOY_INV_Y] == 0 && s[S_CMD_TIMEOUT] == 2000);
  for (int i = 0; i < S_COUNT; i++) CHECK(settingValid(i, SETDEFS[i].def));
  uint8_t b[SET_BYTES];
  CHECK(s.set(S_PLAY_TIME, 45));
  s.toBytes(b);
  Settings t;
  CHECK(t.fromBytes(b) && t[S_PLAY_TIME] == 45);
  b[5] ^= 0x01;
  CHECK(!t.fromBytes(b) && t[S_PLAY_TIME] == 30);  // CRC mismatch -> defaults
  s.toBytes(b);
  b[0] = SET_VERSION + 1;
  uint16_t c = crc16(b, 1 + 4 * S_COUNT);
  b[1 + 4 * S_COUNT] = (uint8_t)c;
  b[2 + 4 * S_COUNT] = (uint8_t)(c >> 8);
  CHECK(!t.fromBytes(b));  // version mismatch -> defaults
  // a valid CRC over an out-of-range value still loads the defaults
  s.toBytes(b);
  float bad = 500;
  memcpy(b + 1 + 4 * S_PLAY_TIME, &bad, 4);
  c = crc16(b, 1 + 4 * S_COUNT);
  b[1 + 4 * S_COUNT] = (uint8_t)c;
  b[2 + 4 * S_COUNT] = (uint8_t)(c >> 8);
  CHECK(!t.fromBytes(b) && t[S_PLAY_TIME] == 30);
  // ranges
  CHECK(!s.set(S_PLAY_TIME, 9) && s.set(S_PLAY_TIME, 10) && s.set(S_PLAY_TIME, 90) && !s.set(S_PLAY_TIME, 91));
  CHECK(!s.set(S_PLAY_TIME, 30.5f));  // integer setting
  CHECK(!s.set(S_SERVO_US_DEG, 1.5f) && !s.set(S_SERVO_US_DEG, -1.9f) && s.set(S_SERVO_US_DEG, 2));
  CHECK(s.set(S_SERVO_US_DEG, -30) && !s.set(S_SERVO_US_DEG, -31));
  CHECK(!s.set(S_GRIP_ALPHA, 20.5f) && s.set(S_GRIP_ALPHA, 0) && !s.set(S_GRIP_ALPHA, -0.1f));
  CHECK(!s.set(S_DROP_DEPTH, 130) && s.set(S_DROP_DEPTH, 129.5f));
  CHECK(!s.set(S_LED_MAX, 256) && !s.set(S_CMD_TIMEOUT, 100) && !s.set(S_PLAY_SPEED, 71));
  CHECK(!s.set(S_PLAY_SPEED, NAN));
  CHECK(Settings::find("play_time_s") == S_PLAY_TIME && Settings::find("cmd_timeout_ms") == S_CMD_TIMEOUT);
  CHECK(Settings::find("nope") == -1);
  char f[16];
  CHECK(!strcmp(fmtF(f, -11.1f, 2), "-11.10") && !strcmp(fmtF(f, 0.04f, 1), "0.0") && !strcmp(fmtF(f, 129.5f, 1), "129.5"));
  CHECK(!strcmp(fmtF(f, -0.04f, 1), "0.0") && !strcmp(fmtF(f, 7.05f, 2), "7.05") && !strcmp(fmtF(f, 30, 0), "30"));
  float x = 0;
  CHECK(parseNum("12.5", x) && x == 12.5f && parseNum("-3", x) && x == -3 && !parseNum("1x", x) && !parseNum("", x));
}

static void test_debounce_and_joystick() {
  Debounce d;
  int events = 0;
  uint32_t t = 0;
  d.update(t, false, JOY_DEB_MS);
  for (int i = 0; i < 9; i++) {  // 18 ms glitch: no event
    t += 2;
    events += d.update(t, true, JOY_DEB_MS);
  }
  t += 2;
  events += d.update(t, false, JOY_DEB_MS);
  for (int i = 0; i < 20; i++) {
    t += 2;
    events += d.update(t, false, JOY_DEB_MS);
  }
  CHECK(events == 0 && !d.stable);
  for (int i = 0; i < 10; i++) {  // bounce burst: toggles every 2 ms for 20 ms, then held
    t += 2;
    events += d.update(t, i % 2 == 0, JOY_DEB_MS);
  }
  for (int i = 0; i < 15; i++) {
    t += 2;
    events += d.update(t, true, JOY_DEB_MS);
  }
  CHECK(events == 1 && d.stable);
  Debounce first;
  CHECK(!first.update(100, true, 3) && first.stable);  // first sample: state, no event (a held button at boot)
  int8_t jx, jy;
  joyMap(true, false, false, true, false, false, false, jx, jy);
  CHECK(jx == 1 && jy == 1);  // diagonal up-right
  joyMap(false, true, true, false, false, false, false, jx, jy);
  CHECK(jx == -1 && jy == -1);
  joyMap(true, true, false, false, false, false, false, jx, jy);
  CHECK(jx == 0 && jy == 0);  // both opposite contacts: no motion
  joyMap(true, false, false, false, true, false, false, jx, jy);
  CHECK(jx == 1 && jy == 0);  // swap: up drives x
  joyMap(false, false, false, true, true, false, false, jx, jy);
  CHECK(jx == 0 && jy == 1);
  joyMap(true, false, false, true, false, true, false, jx, jy);
  CHECK(jx == -1 && jy == 1);
  joyMap(true, false, false, true, false, false, true, jx, jy);
  CHECK(jx == 1 && jy == -1);
}

static void test_step_core_and_beam() {
  StepAxis a;
  a.setRate(1000);
  int dirTicks = 0;
  for (uint32_t k = 0; k < ISR_HZ; k++)
    if (a.tick() == STEP_DIR) dirTicks++;
  CHECK(dirTicks == 0 && a.pos >= 999 && a.pos <= 1000);
  a.setRate(-500);
  int32_t p0 = a.pos;
  CHECK(a.tick() == STEP_DIR && a.pos == p0);  // direction change: no step in this tick
  for (uint32_t k = 1; k < ISR_HZ; k++) a.tick();
  CHECK(a.pos <= p0 - 499 && a.pos >= p0 - 500);
  StepAxis g;
  g.guard = true;
  g.lo = -10;
  g.hi = 25;
  g.setRate(MAX_STEP_RATE);
  for (int k = 0; k < 2000; k++) g.tick();
  CHECK(g.pos == 25 && g.blocked > 0);
  g.setRate(-MAX_STEP_RATE);
  for (int k = 0; k < 4000; k++) g.tick();
  CHECK(g.pos == -10);
  StepAxis z;
  z.setRate(0);
  for (int k = 0; k < 100; k++) z.tick();
  CHECK(z.pos == 0);
  StepAxis hi;
  hi.setRate(1e6f);  // clamped below the ISR rate
  for (uint32_t k = 0; k < ISR_HZ; k++) hi.tick();
  CHECK(hi.pos > 18900 && hi.pos <= 19000);

  BeamSampler bs;
  for (int k = 0; k < 99; k++) bs.sample(true);
  bs.sample(false);
  CHECK(bs.takeMaxUs() == 4950);  // 4.95 ms break: below the 5 ms window
  for (int k = 0; k < 100; k++) bs.sample(true);
  bs.sample(false);
  CHECK(bs.takeMaxUs() == 5000);
  CHECK(bs.takeMaxUs() == 0);
  for (int k = 0; k < 60; k++) bs.sample(true);
  CHECK(bs.takeMaxUs() == 3000);
  for (int k = 0; k < 60; k++) bs.sample(true);  // the same break continues into the next read
  CHECK(bs.takeMaxUs() == 6000);
}

static void test_planner() {
  Axis a;
  a.spm = 80;
  a.acc = XY_ACC;
  a.velocity(XY_VMAX);
  float dt = TICK_MS * 0.001f, prev = 0, maxDv = 0, maxV = 0;
  for (int i = 0; i < 300; i++) {
    a.update(dt);
    a.pos += a.v * dt;
    if (fabs(a.v - prev) > maxDv) maxDv = (float)fabs(a.v - prev);
    if (a.v > maxV) maxV = a.v;
    prev = a.v;
  }
  CHECK(maxDv <= XY_ACC * dt + 1e-4f);
  CHECK(maxV == XY_VMAX && a.v == XY_VMAX);
  // soft limit from full speed: stops inside, close to the limit
  Axis b;
  b.spm = 80;
  b.acc = XY_ACC;
  b.lim = true;
  b.lo = X_MIN;
  b.hi = X_MAX;
  b.pos = 0;
  b.v = XY_VMAX;
  b.velocity(XY_VMAX);
  float maxPos = -1000;
  maxDv = 0;
  prev = b.v;
  for (int i = 0; i < 2000; i++) {
    b.update(dt);
    b.pos += b.v * dt;
    if (b.pos > maxPos) maxPos = b.pos;
    if (fabs(b.v - prev) > maxDv) maxDv = (float)fabs(b.v - prev);
    prev = b.v;
  }
  CHECK(maxPos <= X_MAX && maxPos > X_MAX - 2.0f && b.v == 0);
  CHECK(maxDv <= XY_ACC * dt + 1e-4f);
  // the other end
  b.velocity(-XY_VMAX);
  float minPos = 1000;
  for (int i = 0; i < 4000; i++) {
    b.update(dt);
    b.pos += b.v * dt;
    if (b.pos < minPos) minPos = b.pos;
  }
  CHECK(minPos >= X_MIN && minPos < X_MIN + 2.0f);
  // point move: arrives within one step, never above its speed
  Axis c;
  c.spm = 49.9f;
  c.acc = W_ACC;
  c.moveTo(100, W_VDOWN);
  maxV = 0;
  for (int i = 0; i < 3000 && !c.done; i++) {
    c.update(dt);
    c.pos += c.v * dt;
    if (c.v > maxV) maxV = c.v;
  }
  CHECK(c.done && fabs(c.pos - 100) <= 1.0f / 49.9f && maxV <= W_VDOWN);
  CHECK_NEAR(trapTimeS(100, 40, 300), 100.0 / 40 + 40.0 / 300, 1e-4);
  CHECK_NEAR(trapTimeS(1, 40, 300), 2 * sqrt(1.0 / 300), 1e-4);
  CHECK(brakeCap(0, 320) == 0 && brakeCap(-1, 320) == 0 && brakeCap(10, 320) > 0);
}

static void test_chute_rule() {
  // x edge of the opening: footprint min x = x_c + 10 - 60 meets -58 at x_c = -8; y edge at y_c = -39
  CHECK(footOverChute(-9, -40) && footOverChute(-8, -39));
  CHECK(!footOverChute(-7, -40) && !footOverChute(-9, -38));
  CHECK(footOverChute(-223, -40) && !footOverChute(-225, -40));   // far x edge (outside the travel)
  CHECK(footOverChute(-9, -177) && !footOverChute(-9, -179));     // far y edge
  CHECK(maxDepthAt(X_MIN, Y_MIN) == D_CHUTE && maxDepthAt(0, 0) == D_MAX && maxDepthAt(-7, -40) == D_MAX);
  // drop position: string 22 mm inside the chute's x edge and 26 mm inside its y edge
  CHECK_NEAR(CHUTE_X1 - (X_MIN + STRING_DX), 22.0, 0.5);
  CHECK_NEAR(CHUTE_Y1 - (Y_MIN + STRING_DY), 26.0, 0.5);
  CHECK(pathOverChute(0, 0, X_MIN, Y_MIN) && !pathOverChute(0, 0, 50, 50) && pathOverChute(50, -60, -20, -60));
  CHECK(!pathOverChute(-7, 80, -7, -40));
}

struct Rec {
  std::string log;
  void heatersLow() { log += "heaters,"; }
  void driversOff() { log += "drivers,"; }
  void stepDirLow() { log += "stepdir,"; }
  void servoWrite(uint16_t us) { log += "write" + std::to_string(us) + ","; }
  void servoAttach() { log += "attach,"; }
  void servoDetach() { log += "detach,"; }
};

static void test_servo() {
  CHECK(servoPulse(0, 1500, -11.1f) == 1500);
  uint16_t open = servoPulse(ALPHA_OPEN, 1500, -11.1f);
  CHECK(open >= 1000 && open <= 1001);
  CHECK(servoPulse(60, 1500, -11.1f) == open && servoPulse(-5, 1500, -11.1f) == 1500);
  CHECK(servoPulse(4, 1500, -11.1f) == 1456);
  CHECK(servoPulse(45, 2400, 30) == 2400 && servoPulse(45, 600, -30) == 600 && servoPulse(0, 2400, 30) == 2400);
  Rec r;
  safeBoot(r, 1500);
  CHECK(r.log == "heaters,drivers,stepdir,write1500,attach,");
  Rec s;
  bool att = false;
  applyServo(s, att, true, 1234);
  applyServo(s, att, true, 1300);
  applyServo(s, att, false, 1300);
  applyServo(s, att, false, 1300);
  applyServo(s, att, true, 1500);
  CHECK(s.log == "write1234,attach,write1300,detach,write1500,attach,");
  CHECK(ledFrameDue(1040, 1000, false) && !ledFrameDue(1039, 1000, false));
  CHECK(!ledFrameDue(1200, 1000, true) && ledFrameDue(1250, 1000, true));
  CHECK(ledFrameDue(0x10, 0xFFFFFFE0u, false));  // wrap
}

// ------------------------------------------------------------------------------------------------ machine tests
static void test_boot_and_homing() {
  Sim s;
  s.run(900);  // BOOT: nothing moves, drivers off, servo attached at the closed pulse
  CHECK(s.m.state() == ST_BOOT);
  const Outputs& o = s.m.out();
  CHECK(!o.en[0] && !o.en[1] && !o.en[2] && o.rate[0] == 0 && o.rate[1] == 0 && o.rate[2] == 0);
  CHECK(o.servoOn && o.servoUs == 1500 && !o.guard);
  CHECK(s.sa[0].pos == 0 && s.sa[1].pos == 0 && s.sa[2].pos == 0);
  // homing order: Z first, then X, then Y
  bool xMovedBeforeZ = false, yMovedBeforeX = false, xSeen = false, ySeen = false;
  bool ok = s.runUntil(
      [&] {
        if (!xSeen && s.sa[0].pos != 0) {  // the first X step: Z must already sit on its switch
          xSeen = true;
          xMovedBeforeZ = s.phys(2) > 0.05;
        }
        if (!ySeen && s.sa[1].pos != 0) {  // the first Y step: X must already sit on its switch
          ySeen = true;
          yMovedBeforeX = s.phys(0) > X_HOME + 0.05;
        }
        return s.m.state() == ST_ATTRACT;
      },
      40000);
  CHECK(xSeen && ySeen);
  CHECK(ok && s.m.homed() && s.saw("ok homed"));
  CHECK(!xMovedBeforeZ && !yMovedBeforeX);
  CHECK_NEAR(s.m.x(), X_MIN, 0.02);
  CHECK_NEAR(s.m.y(), Y_MIN, 0.02);
  CHECK(fabs(s.m.d()) < 0.03);
  CHECK_NEAR(s.phys(0), X_MIN, 0.1);  // machine position == physical position after homing
  CHECK_NEAR(s.phys(1), Y_MIN, 0.1);
  CHECK(fabs(s.phys(2)) < 0.1);
  CHECK(s.m.out().guard && s.m.out().en[0] && s.m.out().en[1] && s.m.out().en[2]);
  CHECK(fabs((s.m.out().gHi[AX_X] - s.sa[0].pos) - (X_MAX + GUARD_MM - s.m.x()) * 80.0) <= 1.0);
  CHECK(fabs((s.m.out().gLo[AX_W] - s.sa[2].pos) - (-LIFT_EXTRA - GUARD_MM - s.m.d()) * 49.9) <= 1.0);
  CHECK(s.maxRate[0] <= HOME_XY_FAST * 80 + 1 && s.maxRate[2] <= HOME_Z_FAST * 49.9 + 1);
  CHECK(s.enViolations == 0 && !s.dirChangeStepped);
  CHECK(s.m.out().led == LED_ATTRACT && s.m.out().screen == SCR_ATTRACT);
}

static void test_homing_switch_already_pressed() {
  Sim s;
  s.phys0[0] = -90.8;  // the carriage sits on the X switch at power-on
  bool movedAway = false;
  bool ok = s.runUntil(
      [&] {
        if (s.sa[0].pos > 300) movedAway = true;  // > 3.75 mm towards +x
        return s.m.state() == ST_ATTRACT;
      },
      40000);
  CHECK(ok && movedAway && s.m.homed());
  CHECK_NEAR(s.phys(0), X_MIN, 0.1);
  Sim z;
  z.phys0[2] = -0.5;  // claw hat already on the Z switch
  CHECK(z.home() && fabs(z.phys(2)) < 0.1);
}

static void test_homing_faults() {
  for (int a = 0; a < 3; a++) {  // stuck switch (or an open NC wire) on each axis
    Sim s;
    s.swForce[a] = true;
    CHECK(s.runToState(ST_FAULT, 40000));
    CHECK(s.m.fault() == F_SWITCH_STUCK && s.saw("fault SWITCH_STUCK"));
    CHECK(!s.m.out().en[0] && !s.m.out().en[1] && !s.m.out().en[2] && !s.m.out().servoOn);
  }
  const uint8_t codes[3] = {F_X_HOME_TIMEOUT, F_Y_HOME_TIMEOUT, F_Z_HOME_TIMEOUT};
  const double travel[3] = {HOME_X_TRAVEL, HOME_Y_TRAVEL, HOME_Z_TRAVEL};
  for (int a = 0; a < 3; a++) {  // switch never closes: fault after the spec travel
    Sim s;
    s.swDead[a] = true;
    double start = s.phys(a);
    CHECK(s.runToState(ST_FAULT, 60000));
    CHECK(s.m.fault() == codes[a]);
    double moved = start - s.phys(a);
    CHECK(moved >= travel[a] - 1.0 && moved <= travel[a] + 1.0);
    CHECK(s.m.out().rate[a] == 0 && !s.m.out().en[a]);
  }
  // FAULT -> `home` retries
  Sim r;
  r.swDead[0] = true;
  CHECK(r.runToState(ST_FAULT, 60000));
  r.swDead[0] = false;
  r.phys0[0] += 120;  // put the carriage back in range
  r.cmd("home");
  CHECK(r.last() == "ok homing" && r.m.state() == ST_HOMING);
  CHECK(r.home() && r.m.homed());
}

static Sim* homedSim(uint32_t t0 = 1000) {
  Sim* s = new Sim(t0);
  s->home();
  return s;
}

static void test_win_game() {
  Sim& s = *homedSim();
  s.press(s.btn);
  CHECK(s.m.state() == ST_READY);
  CHECK(s.m.out().toneHz != 0 || s.m.out().screen == SCR_READY);
  CHECK(s.runToState(ST_PLAY, 3200));
  CHECK(s.m.out().screen == SCR_PLAY && s.m.out().scrA == 30);
  s.up = s.right = true;
  bool diagEqual = true;
  for (int i = 0; i < 1000; i++) {
    s.tick();
    if (fabs(s.m.out().rate[0] - s.m.out().rate[1]) > 1e-3) diagEqual = false;
  }
  CHECK(diagEqual);
  CHECK(s.maxRate[0] <= 45 * 80 + 1 && s.maxRate[0] >= 45 * 80 - 1);  // play_speed
  s.up = s.right = false;
  s.run(400);
  float px = s.m.x(), py = s.m.y();
  CHECK(px > 0 && py > 0 && !footOverChute(px, py));
  s.press(s.btn);
  CHECK(s.m.state() == ST_DROP_OPEN || s.m.state() == ST_DROP_DOWN);
  // the claw opens at the rate limit
  float prevA = s.m.alpha(), maxStep = 0;
  CHECK(s.runUntil(
      [&] {
        float d = (float)fabs(s.m.alpha() - prevA);
        if (d > maxStep) maxStep = d;
        prevA = s.m.alpha();
        return s.m.state() == ST_GRAB;
      },
      10000));
  CHECK(maxStep <= 120 * 0.002f + 1e-4f);
  CHECK(s.m.d() > D_MAX - 0.05f && s.m.d() <= D_MAX + 0.02f);  // full depth away from the chute
  CHECK(s.runUntil([&] { return s.m.state() == ST_GRAB && s.m.alpha() == 4.0f; }, 2000));
  CHECK(s.m.out().servoUs == 1456);  // grip_alpha 4 deg
  uint32_t gripAt = s.now;
  CHECK(s.runToState(ST_LIFT, 3000));
  CHECK(s.now - gripAt >= 1200 && s.now - gripAt <= 1210);  // grip_hold_ms
  CHECK(s.runToState(ST_CARRY, 10000));
  printf("info: lift re-zero at physical d = %.3f mm (switch at 0, 30 mm/s + 3 ms debounce)\n", s.phys(2));
  CHECK(s.phys(2) < 0.0 && s.phys(2) > -0.3 && s.m.d() == 0);  // Z switch re-zeroed the depth
  CHECK(s.runUntil([&] { return s.m.alpha() == 8.0f; }, 1000));  // carry_alpha
  CHECK(s.m.state() == ST_CARRY);
  CHECK(s.runToState(ST_RELEASE, 10000));
  CHECK_NEAR(s.m.x(), X_MIN, 0.02);
  CHECK_NEAR(s.m.y(), Y_MIN, 0.02);
  s.breakBeam(500, 40000);     // prize falls through the beam (40 ms)
  CHECK(s.runToState(ST_CHECK, 5000));
  CHECK(s.runToState(ST_WIN, 5000));
  CHECK(s.m.prizes() == 1 && s.m.out().led == LED_WIN && s.m.out().screen == SCR_WIN);
  CHECK(s.runToState(ST_ATTRACT, 5000));
  const uint8_t order[] = {ST_READY, ST_PLAY, ST_DROP_OPEN, ST_DROP_DOWN, ST_GRAB, ST_LIFT, ST_CARRY,
                           ST_RELEASE, ST_CHECK, ST_WIN, ST_ATTRACT};
  size_t k = 0;
  for (uint8_t st : s.states)
    if (k < sizeof(order) && st == order[k]) k++;
  CHECK(k == sizeof(order));
  CHECK(s.crashes == 0 && s.chuteViolations == 0 && s.enViolations == 0 && !s.dirChangeStepped);
  delete &s;
}

static void test_lose_on_timer_over_chute() {
  Sim& s = *homedSim();
  s.cmd("set play_time_s 10");
  CHECK(s.last() == "ok play_time_s 10");
  s.press(s.btn);
  CHECK(s.runToState(ST_PLAY, 3200));
  uint32_t t0 = s.now;
  CHECK(s.runToState(ST_DROP_OPEN, 11000));  // timer end starts the drop without the button
  CHECK(s.now - t0 >= 10000 && s.now - t0 <= 10004);
  CHECK(s.runToState(ST_GRAB, 10000));
  CHECK(s.m.d() > D_CHUTE - 0.05f && s.m.d() <= D_CHUTE + 0.02f);  // chute rule at the home corner
  CHECK(s.runToState(ST_LOSE, 20000));
  CHECK(s.m.prizes() == 0);
  CHECK(s.runToState(ST_ATTRACT, 3000));
  CHECK(s.chuteViolations == 0 && s.crashes == 0);
  delete &s;
}

static void test_drop_at_chute_edge() {
  // move to 1 mm outside / inside the chute footprint edge in the console, then play a game from there
  for (int inside = 0; inside < 2; inside++) {
    Sim& s = *homedSim();
    s.cmd("bench");
    s.cmd(inside ? "move -9 -40" : "move -7 -40");
    CHECK(s.runUntil(
        [&] {
          if ((s.now % 500) == 0) s.cmd("status");  // keep-alive against the lost-command stop
          return s.m.ax[AX_X].idle() && s.m.ax[AX_Y].idle();
        },
        5000));
    CHECK_NEAR(s.m.x(), inside ? -9 : -7, 0.02);
    CHECK_NEAR(s.m.y(), -40, 0.02);
    s.cmd("zdown 200");
    CHECK(s.last() == (inside ? std::string("ok zdown 40.5 clamped") : std::string("ok zdown 129.5 clamped")));
    s.run(300);
    s.cmd("zdown 0");
    s.run(300);
    delete &s;
  }
}

static void test_credits_and_attract_beam() {
  Sim& s = *homedSim();
  s.cmd("set credits_mode 1");
  s.press(s.btn);
  CHECK(s.m.state() == ST_ATTRACT);  // no credit: denied
  CHECK(s.m.out().scrB == 0);
  s.cmd("credit 0");
  CHECK(s.last() == "err range 1..99");
  s.cmd("credit 1");
  CHECK(s.last() == "ok credits 1");
  s.press(s.btn);
  CHECK(s.m.state() == ST_READY && s.m.credits() == 0);
  delete &s;
  Sim& b = *homedSim();
  b.breakBeam(10, 20000);  // hand in the chute while nobody plays
  b.run(200);
  CHECK(b.m.beamEvents() == 1 && b.m.prizes() == 0 && b.m.state() == ST_ATTRACT);
  b.breakBeam(10, 3000);  // 3 ms glitch: not an event
  b.run(200);
  CHECK(b.m.beamEvents() == 1);
  b.breakBeam(10, 5000);  // exactly 5 ms: counted
  b.run(200);
  CHECK(b.m.beamEvents() == 2);
  delete &b;
}

static void test_short_beam_glitch_is_no_win() {
  Sim& s = *homedSim();
  s.press(s.btn);
  CHECK(s.runToState(ST_RELEASE, 60000));
  s.breakBeam(200, 4900);
  CHECK(s.runUntil([&] { return s.m.state() == ST_WIN || s.m.state() == ST_LOSE; }, 6000));
  CHECK(s.m.state() == ST_LOSE);
  delete &s;
  Sim& w = *homedSim();
  w.press(w.btn);
  CHECK(w.runToState(ST_RELEASE, 60000));
  w.breakBeam(2950, 30000);  // starts inside the 3000 ms window from the start of RELEASE
  CHECK(w.runUntil([&] { return w.m.state() == ST_WIN || w.m.state() == ST_LOSE; }, 6000));
  CHECK(w.m.state() == ST_WIN);
  delete &w;
  Sim& l = *homedSim();
  l.press(l.btn);
  CHECK(l.runToState(ST_RELEASE, 60000));
  l.breakBeam(3010, 30000);  // after the window
  CHECK(l.runUntil([&] { return l.m.state() == ST_WIN || l.m.state() == ST_LOSE; }, 6000));
  CHECK(l.m.state() == ST_LOSE);
  delete &l;
}

static void test_runtime_faults() {
  {  // lost steps: X carriage physically 150 mm further left than the machine thinks -> X switch mid-play
    Sim& s = *homedSim();
    s.press(s.btn);
    CHECK(s.runToState(ST_PLAY, 3200));
    s.right = true;
    s.run(1500);
    s.right = false;
    s.run(300);
    s.phys0[0] -= 150;
    s.run(100);
    CHECK(s.m.state() == ST_FAULT && s.m.fault() == F_UNEXPECTED_SWITCH);
    CHECK(!s.m.out().en[0] && !s.m.out().en[1] && !s.m.out().en[2] && !s.m.out().servoOn);
    CHECK(s.m.out().led == LED_FAULT && s.m.out().screen == SCR_FAULT);
    delete &s;
  }
  {  // Z switch pressed while the claw is low
    Sim& s = *homedSim();
    s.press(s.btn);
    CHECK(s.runToState(ST_GRAB, 60000));
    s.swForce[2] = true;
    s.run(50);
    CHECK(s.m.fault() == F_UNEXPECTED_SWITCH);
    delete &s;
  }
  {  // lift without the Z switch: Z_LOST after 5 mm past d = 0
    Sim& s = *homedSim();
    s.press(s.btn);
    CHECK(s.runToState(ST_LIFT, 60000));
    s.swDead[2] = true;
    CHECK(s.runToState(ST_FAULT, 10000));
    CHECK(s.m.fault() == F_Z_LOST);
    CHECK(s.phys(2) < -4.5 && s.phys(2) > -5.5);
    delete &s;
  }
  {  // winch driver dead during the drop: STATE_TIMEOUT
    Sim& s = *homedSim();
    s.press(s.btn);
    CHECK(s.runToState(ST_DROP_DOWN, 60000));
    s.stall[2] = true;
    uint32_t t0 = s.now;
    CHECK(s.runToState(ST_FAULT, 20000));
    CHECK(s.m.fault() == F_STATE_TIMEOUT);
    uint32_t limit = (uint32_t)(2000 * trapTimeS(D_CHUTE, W_VDOWN, W_ACC)) + 1000;
    CHECK(s.now - t0 >= limit && s.now - t0 <= limit + 10);
    delete &s;
  }
  {  // X/Y driver dead during the carry
    Sim& s = *homedSim();
    s.press(s.btn);
    CHECK(s.runToState(ST_PLAY, 3200));
    s.up = true;
    s.run(800);
    s.up = false;
    s.press(s.btn);
    CHECK(s.runToState(ST_CARRY, 30000));
    s.stall[1] = true;
    CHECK(s.runToState(ST_FAULT, 20000));
    CHECK(s.m.fault() == F_STATE_TIMEOUT);
    delete &s;
  }
  Sim c;
  CHECK(c.m.cycleCapMs() == 70000);
}

static void test_idle_off_and_rehome() {
  Sim& s = *homedSim();
  s.run(119000);
  CHECK(s.m.out().en[0] && s.m.out().en[1]);
  s.run(2000);
  CHECK(!s.m.out().en[0] && !s.m.out().en[1] && s.m.out().en[2]);  // winch stays enabled (R5)
  s.cmd("bench");
  CHECK(s.last() == "err carriages were off: home first");
  s.phys0[0] += 5;  // somebody pushed the gantry while it was unpowered
  s.press(s.btn);
  CHECK(s.m.state() == ST_HOMING);
  CHECK(s.runToState(ST_READY, 40000));
  CHECK_NEAR(s.phys(0), X_MIN, 0.1);
  delete &s;
}

static void test_joystick_settings_in_play() {
  Sim& s = *homedSim();
  s.cmd("set joy_swap_xy 1");
  s.cmd("set joy_inv_y 1");
  s.press(s.btn);
  CHECK(s.runToState(ST_PLAY, 3200));
  s.up = true;  // swapped: up drives +x
  s.run(500);
  CHECK(s.m.out().rate[0] > 0 && s.m.out().rate[1] == 0);
  s.up = false;
  s.right = true;  // swapped + inverted y: right drives -y (y already at its soft limit: no motion)
  s.run(300);
  CHECK(s.m.out().rate[1] == 0 && s.m.y() >= Y_MIN - 0.01f);
  s.right = false;
  s.left = true;  // -> +y
  s.run(300);
  CHECK(s.m.out().rate[1] > 0);
  s.left = false;
  s.run(1000);
  CHECK(s.crashes == 0);
  delete &s;
}

static void test_soft_limits_in_play() {
  Sim& s = *homedSim();
  s.press(s.btn);
  CHECK(s.runToState(ST_PLAY, 3200));
  s.right = s.up = true;
  s.run(6000);  // hold into the far corner
  CHECK(s.m.x() <= X_MAX + 0.001f && s.m.x() > X_MAX - 0.5f);
  CHECK(s.m.y() <= Y_MAX + 0.001f && s.m.y() > Y_MAX - 0.5f);
  CHECK(s.phys(0) <= X_MAX + GUARD_MM && s.phys(1) <= Y_MAX + GUARD_MM);
  s.right = s.up = false;
  s.left = s.down = true;
  s.run(8000);
  CHECK(s.m.x() >= X_MIN - 0.001f && s.m.y() >= Y_MIN - 0.001f);
  CHECK(s.crashes == 0 && s.m.state() == ST_PLAY);
  delete &s;
}

static void test_console() {
  Sim& s = *homedSim();
  s.cmd("move 0 0");
  CHECK(s.last() == "err bench first");
  s.cmd("help");
  CHECK(s.count("ok commands") == 1 && s.saw("ok servo <us>"));
  s.cmd("ver");
  CHECK(s.last() == "ok desktop-claw-machine fw " CLAW_FW_VERSION);
  s.cmd("BENCH\r\n");
  CHECK(s.last() == "ok bench" && s.m.state() == ST_CONSOLE);
  s.cmd("STATUS\r");
  CHECK(s.last().rfind("ok state=CONSOLE homed=1 x=-89.8 y=-86.5 d=0.0 claw=0.0", 0) == 0);
  s.cmd("move 200 0");
  CHECK(s.last() == "ok move 93.5 0.0 clamped");
  for (int i = 0; i < 12; i++) {  // keep-alive while it runs
    s.run(500);
    s.cmd("status");
  }
  CHECK_NEAR(s.m.x(), X_MAX, 0.02);
  CHECK(s.phys(0) <= X_MAX + GUARD_MM);
  // lost-command stop
  s.cmd("move -80 0");
  s.run(2100);
  CHECK(s.saw("stopped no command"));
  s.run(500);
  CHECK(s.m.ax[AX_X].v == 0 && s.m.x() > -40);
  s.cmd("move 20 20");
  s.run(400);
  s.cmd("status");
  s.run(1900);
  s.cmd("status");
  s.run(1500);
  s.cmd("status");
  CHECK(s.m.x() > 19.9f && s.m.x() < 20.1f);
  s.cmd("zdown 200");
  CHECK(s.last() == "ok zdown 129.5 clamped");
  for (int i = 0; i < 10; i++) {
    s.run(500);
    s.cmd("status");
  }
  CHECK_NEAR(s.m.d(), D_MAX, 0.03);
  s.cmd("move -89.8 -86.5");
  CHECK(s.last() == "err claw low over chute: zup first");
  s.cmd("zup");
  CHECK(s.last() == "ok zup");
  for (int i = 0; i < 12 && !s.saw("ok zup done"); i++) {
    s.run(500);
    s.cmd("status");
  }
  CHECK(s.saw("ok zup done") && s.m.d() == 0);
  s.cmd("move -89.8 -86.5");
  for (int i = 0; i < 8; i++) {
    s.run(500);
    s.cmd("status");
  }
  s.cmd("zdown 100");
  CHECK(s.last() == "ok zdown 40.5 clamped");
  s.cmd("jog w -500");
  CHECK(s.last() == "ok zdown 0.0 clamped");
  s.cmd("jog x 5");
  CHECK(s.last() == "ok move -84.8 -86.5");
  s.cmd("jog y -5");
  CHECK(s.last() == "ok move -84.8 -86.5 clamped");
  s.cmd("jog q 5");
  CHECK(s.last() == "err axis must be x, y or w");
  s.cmd("jog x abc");
  CHECK(s.last() == "err bad number");
  s.cmd("move 1");
  CHECK(s.last() == "err wrong argument count");
  s.cmd("move 1 2 3 4 5 6");
  CHECK(s.last() == "err too many arguments");
  s.cmd("claw 50");
  CHECK(s.last() == "err range 0..45");
  s.cmd("claw 45");
  CHECK(s.last() == "ok claw 45.0");
  s.run(500);
  CHECK(s.m.alpha() == 45.0f);
  s.cmd("claw 0");
  s.cmd("servo 500");
  CHECK(s.last() == "err range 600..2400");
  s.cmd("servo 1200.5");
  CHECK(s.last() == "err bad number");
  s.cmd("servo 1200");
  CHECK(s.last() == "ok servo 1200 for 2 s");
  s.run(1990);
  CHECK(s.m.out().servoUs == 1200);
  s.run(20);
  CHECK(s.m.out().servoUs == 1500);
  s.cmd(std::string(49, 'a').c_str());
  CHECK(s.last() == "err line too long");
  s.cmd("fly");
  CHECK(s.last() == "err unknown command (help)");
  s.cmd("get play_time_s");
  CHECK(s.last() == "ok play_time_s 30");
  s.cmd("get servo_us_per_deg");
  CHECK(s.last() == "ok servo_us_per_deg -11.10");
  s.cmd("set play_time_s 5");
  CHECK(s.last() == "err range 10.0..90.0");
  s.cmd("set play_time_s 20");
  CHECK(s.last() == "ok play_time_s 20");
  s.cmd("set play_time_s x");
  CHECK(s.last() == "err bad number");
  s.cmd("set nothing 1");
  CHECK(s.last() == "err unknown setting");
  s.cmd("set x_dir 1");
  CHECK(s.last() == "err stop first" && s.m.set[S_X_DIR] == 0);
  s.cmd("defaults");
  CHECK(s.last() == "err stop first");
  s.cmd("save");
  CHECK(s.saves == 1 && s.last().rfind("ok saved crc=", 0) == 0);
  Settings re;
  CHECK(re.fromBytes(s.eep) && re[S_PLAY_TIME] == 20);
  s.cmd("led test");
  s.run(4);
  CHECK(s.m.out().led == LED_TEST);
  s.cmd("led off");
  s.run(4);
  CHECK(s.m.out().led == LED_OFF);
  s.cmd("led attract");
  s.run(4);
  CHECK(s.m.out().led == LED_BUSY);  // bench mode pattern
  s.cmd("led blink");
  CHECK(s.last() == "err led test, off or attract");
  s.cmd("credit 5");
  CHECK(s.last() == "ok credits 5");
  s.cmd("credit 99");
  CHECK(s.last() == "ok credits 99");
  s.cmd("beam");
  CHECK(s.last() == "ok beam 10 s");
  s.breakBeam(1000, 600000);
  s.run(10100);
  int n = s.count("beam broken=");
  CHECK(n >= 39 && n <= 41 && s.saw("beam broken=1") && s.saw("ok live end"));
  s.cmd("joy");
  s.up = true;
  s.run(1000);
  s.up = false;
  s.run(9100);
  CHECK(s.saw("joy x=0 y=1 up=1") && s.count("joy x=") >= 39);
  s.cmd("exit");
  CHECK(s.last() == "ok homing");
  CHECK(s.runToState(ST_ATTRACT, 40000));
  s.cmd("stop");
  CHECK(s.m.state() == ST_FAULT && s.m.fault() == F_STOPPED && s.last() == "ok stopped");
  s.run(4);
  CHECK(!s.m.out().en[0] && !s.m.out().en[2] && !s.m.out().servoOn && s.m.out().toneHz != 0);
  s.cmd("bench");
  CHECK(s.last() == "err home first");
  s.cmd("set x_dir 1");
  CHECK(s.last() == "ok x_dir 1" && !s.m.homed());
  s.run(4);
  CHECK(s.m.out().dirInv[0]);
  s.cmd("defaults");
  CHECK(s.last() == "ok defaults loaded (not saved)" && s.m.set[S_X_DIR] == 0 && s.m.set[S_PLAY_TIME] == 30);
  s.cmd("home");
  CHECK(s.m.state() == ST_HOMING);
  s.run(4);
  CHECK(s.m.out().servoOn && s.m.out().servoUs == 1500);
  CHECK(s.runToState(ST_ATTRACT, 40000));
  CHECK(s.crashes == 0 && s.chuteViolations == 0 && s.enViolations == 0);
  // a console move whose X driver has died: time limit (planned x 2 + 1 s) -> STATE_TIMEOUT
  s.cmd("bench");
  s.stall[0] = true;
  s.cmd("move 0 -86.5");
  uint32_t t0 = s.now;
  CHECK(s.runUntil(
      [&] {
        if ((s.now % 500) == 0) s.cmd("status");
        return s.m.state() == ST_FAULT;
      },
      20000));
  uint32_t lim = (uint32_t)(2000 * trapTimeS(89.8f, CARRY_SPEED, XY_ACC)) + 1000;
  CHECK(s.m.fault() == F_STATE_TIMEOUT && s.now - t0 >= lim && s.now - t0 <= lim + 10);
  delete &s;
}

static void test_console_busy_and_settings_warning() {
  Sim w(1000, false);  // blank EEPROM
  w.run(10);
  CHECK(w.m.settingsDefaulted && w.saw("warn SETTINGS_DEFAULTS (no auto-home: send home)"));
  w.run(5000);  // a fresh board does not home by itself
  CHECK(w.m.state() == ST_BOOT && !w.m.out().en[0] && !w.m.out().en[2] && w.sa[2].pos == 0);
  CHECK(w.m.out().screen == SCR_BOOT && w.m.out().scrA == 1);
  w.cmd("set w_dir 1");  // direction settings are editable before the first home
  CHECK(w.last() == "ok w_dir 1");
  w.cmd("set w_dir 0");
  w.cmd("home");
  CHECK(w.last() == "ok homing");
  CHECK(w.home());
  w.cmd("status");
  CHECK(w.last().find("warn=SETTINGS_DEFAULTS") != std::string::npos);
  w.press(w.btn);
  CHECK(w.runToState(ST_PLAY, 3200));
  w.cmd("set play_time_s 20");
  CHECK(w.last() == "err busy");
  w.cmd("bench");
  CHECK(w.last() == "err busy");
  w.cmd("claw 10");
  CHECK(w.last() == "err bench first");
  w.right = true;
  w.run(300);
  w.cmd("help");
  CHECK(w.last() == "err busy");  // long replies are refused while an axis moves
  w.right = false;
}

static void test_sound_setting() {
  Sim& s = *homedSim();
  s.cmd("set sound 0");
  s.press(s.btn);
  bool anyTone = false;
  for (int i = 0; i < 1500; i++) {
    s.tick();
    if (s.m.out().toneHz) anyTone = true;
  }
  CHECK(!anyTone);
  s.cmd("stop");
  s.run(4);
  CHECK(s.m.out().toneHz != 0);  // fault beeps ignore the sound setting
  delete &s;
}

static void test_millis_wrap() {
  Sim& s = *homedSim(0xFFFFFFFFu - 30000u);  // homing ends shortly before the wrap; the game crosses it
  CHECK(s.m.homed());
  s.press(s.btn);
  CHECK(s.runToState(ST_PLAY, 3200));
  uint32_t t0 = s.now;
  s.breakBeam(0, 0);
  CHECK(s.runToState(ST_RELEASE, 80000));
  s.breakBeam(300, 30000);
  CHECK(s.runToState(ST_WIN, 6000));
  CHECK(s.now < t0);  // wrapped
  CHECK(s.runToState(ST_ATTRACT, 6000));
  delete &s;
}

int main() {
  test_crc_and_settings();
  test_debounce_and_joystick();
  test_step_core_and_beam();
  test_planner();
  test_chute_rule();
  test_servo();
  test_boot_and_homing();
  test_homing_switch_already_pressed();
  test_homing_faults();
  test_win_game();
  test_lose_on_timer_over_chute();
  test_drop_at_chute_edge();
  test_credits_and_attract_beam();
  test_short_beam_glitch_is_no_win();
  test_runtime_faults();
  test_idle_off_and_rehome();
  test_joystick_settings_in_play();
  test_soft_limits_in_play();
  test_console();
  test_console_busy_and_settings_warning();
  test_sound_setting();
  test_millis_wrap();
  printf("%d checks, %d failed\n", checks, failures);
  return failures ? 1 : 0;
}
