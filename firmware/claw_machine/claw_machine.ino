// Desktop claw machine firmware for Arduino Mega 2560 + RAMPS 1.4 (Hawkridge, MIT licence, see ../LICENSE).
// Designed by Hawkridge. Written from docs/firmware-spec.md. This file only maps pins and runs the step interrupt,
// the claw servo, the OLED, the LED strip, the buzzer and EEPROM. Every decision is made in claw_logic.h, which the
// host tests (../host-tests) exercise without a board.
//
// Timers: Timer0 millis(), Timer1 the 20 kHz step interrupt (CTC on OCR1A, interrupt on COMPC: the Servo library
// owns the TIMER1_COMPA vector and FastLED 3.10 the TIMER1_COMPB vector on the Mega), Timer2 tone(), Timer5 the
// Servo library (one servo).
#include <EEPROM.h>
#include <FastLED.h>
#include <Servo.h>
#include <U8g2lib.h>
#include <Wire.h>

#include "claw_logic.h"
#include "pins.h"

using namespace claw;

static Machine machine;
static Servo clawServo;
static bool servoAttached = false;
static U8G2_SSD1306_128X64_NONAME_1_HW_I2C oled(U8G2_R0, U8X8_PIN_NONE);
static CRGB leds[LED_COUNT];

// ---------------------------------------------------------------- step interrupt
struct PinReg {
  volatile uint8_t* out;
  uint8_t mask;
};
static PinReg regOf(uint8_t pin) {
  PinReg r;
  r.out = portOutputRegister(digitalPinToPort(pin));
  r.mask = digitalPinToBitMask(pin);
  return r;
}
static StepAxis sx, sy, sw;  // X, Y pair, winch
static BeamSampler beam;
static PinReg rXs, rXd, rYLs, rYLd, rYRs, rYRd, rWs, rWd;
static volatile uint8_t* beamIn;
static uint8_t beamMask;
static volatile bool invX, invYL, invYR, invW;

static inline void pinSet(const PinReg& r, bool hi) {
  if (hi) *r.out |= r.mask;
  else *r.out &= (uint8_t)~r.mask;
}

ISR(TIMER1_COMPC_vect) {
  int8_t a = sx.tick(), b = sy.tick(), c = sw.tick();
  if (a == STEP_DIR) pinSet(rXd, (sx.dir > 0) != invX);
  if (b == STEP_DIR) {
    pinSet(rYLd, (sy.dir > 0) != invYL);
    pinSet(rYRd, (sy.dir > 0) != invYR);
  }
  if (c == STEP_DIR) pinSet(rWd, (sw.dir > 0) != invW);
  bool stepX = a == 1 || a == -1, stepY = b == 1 || b == -1, stepW = c == 1 || c == -1;
  if (stepX || stepY || stepW) {
    if (stepX) pinSet(rXs, true);
    if (stepY) {  // both Y drivers get the same edge in the same tick
      pinSet(rYLs, true);
      pinSet(rYRs, true);
    }
    if (stepW) pinSet(rWs, true);
    delayMicroseconds(2);  // STEP high >= 2 us (A4988 needs 1 us)
    pinSet(rXs, false);
    pinSet(rYLs, false);
    pinSet(rYRs, false);
    pinSet(rWs, false);
  }
  beam.sample((*beamIn & beamMask) != 0);  // HIGH = beam broken
}

static void startStepTimer() {
  noInterrupts();
  TCCR1A = 0;  // normal port operation (D11/D12/D13 stay plain GPIO: servo, LED)
  TCCR1B = 0;
  TCNT1 = 0;
  OCR1A = (F_CPU / 8 / ISR_HZ) - 1;  // 99: 2 MHz / 100 = 20 kHz
  OCR1C = OCR1A / 2;
  TCCR1B = _BV(WGM12) | _BV(CS11);  // CTC on OCR1A, prescaler 8
  TIFR1 = _BV(OCF1C);
  TIMSK1 = _BV(OCIE1C);
  interrupts();
}

// ---------------------------------------------------------------- hardware hooks for the tested templates
struct Hal {
  void heatersLow() {
    const uint8_t h[3] = {PIN_HEATER_D8, PIN_HEATER_D9, PIN_HEATER_D10};
    for (uint8_t i = 0; i < 3; i++) {
      digitalWrite(h[i], LOW);
      pinMode(h[i], OUTPUT);
    }
  }
  void driversOff() {
    const uint8_t e[4] = {PIN_X_EN, PIN_YL_EN, PIN_YR_EN, PIN_W_EN};
    for (uint8_t i = 0; i < 4; i++) {
      digitalWrite(e[i], HIGH);  // EN HIGH = driver off
      pinMode(e[i], OUTPUT);
    }
  }
  void stepDirLow() {
    const uint8_t p[8] = {PIN_X_STEP, PIN_X_DIR, PIN_YL_STEP, PIN_YL_DIR,
                          PIN_YR_STEP, PIN_YR_DIR, PIN_W_STEP, PIN_W_DIR};
    for (uint8_t i = 0; i < 8; i++) {
      digitalWrite(p[i], LOW);
      pinMode(p[i], OUTPUT);
    }
  }
  void servoWrite(uint16_t us) { clawServo.writeMicroseconds(us); }
  void servoAttach() { clawServo.attach(PIN_SERVO, SERVO_MIN_US, SERVO_MAX_US); }
  void servoDetach() { clawServo.detach(); }
};
static Hal hal;

static void printLine(void*, const char* s) { Serial.println(s); }
static void saveSettings(void*, const uint8_t* b, uint16_t n) {
  for (uint16_t i = 0; i < n; i++) EEPROM.update(i, b[i]);
}

// ---------------------------------------------------------------- OLED (page buffer, one page per loop pass)
static bool oledBusy = false;
static uint8_t oledScr = 255;
static int16_t oledA = -32768, oledB = -32768;
static uint32_t oledLast = 0;
static uint8_t drawScr;
static int16_t drawA, drawB;

static void drawCentered(const char* s, int y) {
  int w = oled.getStrWidth(s);
  oled.drawStr((128 - w) / 2, y, s);
}
static void drawPage() {
  char b[24];
  switch (drawScr) {
    case SCR_BOOT:
      oled.setFont(u8g2_font_6x10_tf);
      drawCentered("CLAW MACHINE", 24);
      drawCentered("fw " CLAW_FW_VERSION, 40);
      if (drawA) drawCentered("send home on USB", 58);  // fresh board: no auto-home
      break;
    case SCR_HOMING:
      oled.setFont(u8g2_font_6x10_tf);
      drawCentered("HOMING...", 36);
      break;
    case SCR_ATTRACT:
      oled.setFont(u8g2_font_9x15B_tf);
      drawCentered("PRESS START", 26);
      oled.setFont(u8g2_font_6x10_tf);
      snprintf(b, sizeof(b), "prizes %d", drawA);
      drawCentered(b, 46);
      if (drawB >= 0) {
        snprintf(b, sizeof(b), "credits %d", drawB);
        drawCentered(b, 60);
      }
      break;
    case SCR_READY:
    case SCR_PLAY:
      oled.setFont(u8g2_font_logisoso42_tn);
      snprintf(b, sizeof(b), "%d", drawA);
      drawCentered(b, 54);
      break;
    case SCR_WIN:
      oled.setFont(u8g2_font_9x15B_tf);
      drawCentered("YOU WIN!", 30);
      oled.setFont(u8g2_font_6x10_tf);
      snprintf(b, sizeof(b), "prizes %d", drawA);
      drawCentered(b, 50);
      break;
    case SCR_LOSE:
      oled.setFont(u8g2_font_9x15B_tf);
      drawCentered("TRY AGAIN", 36);
      break;
    case SCR_FAULT:
      oled.setFont(u8g2_font_6x10_tf);
      drawCentered("FAULT", 20);
      drawCentered(FAULT_NAMES[drawA < F_COUNT ? drawA : 0], 38);
      drawCentered("send home or power", 56);
      break;
    case SCR_CONSOLE:
      oled.setFont(u8g2_font_6x10_tf);
      drawCentered("BENCH MODE", 36);
      break;
    default:
      oled.setFont(u8g2_font_6x10_tf);
      drawCentered(STATE_NAMES[drawA < ST_COUNT ? drawA : 0], 36);
      break;
  }
}

// ---------------------------------------------------------------- LEDs (patterns only; the mode comes from the logic)
static uint32_t ledLast = 0;
static void renderLeds(const Outputs& o, uint32_t now) {
  FastLED.setBrightness(o.ledMax);
  uint8_t t8 = (uint8_t)(now / 8);
  switch (o.led) {
    case LED_ATTRACT:
      fill_rainbow(leds, LED_COUNT, t8, 255 / LED_COUNT);
      break;
    case LED_PLAY:
      fill_solid(leds, LED_COUNT, CHSV(160, 255, (uint8_t)(128 + (sin8(t8 * 2) >> 1))));
      break;
    case LED_WIN:
      fill_solid(leds, LED_COUNT, ((now / 125) & 1) ? CRGB::Gold : CRGB::Black);
      break;
    case LED_FAULT:
      fill_solid(leds, LED_COUNT, ((now / 250) & 1) ? CRGB::Red : CRGB::Black);
      break;
    case LED_TEST: {
      static const CRGB seq[4] = {CRGB::Red, CRGB::Green, CRGB::Blue, CRGB::White};
      fill_solid(leds, LED_COUNT, seq[(now / 500) & 3]);
      break;
    }
    case LED_BUSY:
      fill_solid(leds, LED_COUNT, CRGB(40, 40, 40));
      break;
    default:
      fill_solid(leds, LED_COUNT, CRGB::Black);
      break;
  }
  FastLED.show();  // ~0.8 ms with interrupts off: paced by ledFrameDue()
}

// ---------------------------------------------------------------- setup / loop
static char lineBuf[CMD_LINE_LEN + 2];
static uint8_t lineLen = 0;
static uint32_t lastTick = 0;
static uint16_t lastTone = 0;

void setup() {
  // Safe defaults first: heater gates LOW, drivers off, STEP/DIR LOW, closed claw pulse, then attach.
  uint8_t eep[SET_BYTES];
  for (uint16_t i = 0; i < SET_BYTES; i++) eep[i] = EEPROM.read(i);
  Settings boot;
  boot.fromBytes(eep);
  safeBoot(hal, servoPulse(0, boot[S_SERVO_CLOSED], boot[S_SERVO_US_DEG]));
  servoAttached = true;

  const uint8_t inputs[9] = {PIN_SW_X, PIN_SW_Y, PIN_SW_Z, PIN_BEAM, PIN_JOY_UP, PIN_JOY_DOWN,
                             PIN_JOY_LEFT, PIN_JOY_RIGHT, PIN_BTN};
  for (uint8_t i = 0; i < 9; i++) pinMode(inputs[i], INPUT_PULLUP);
  pinMode(PIN_LED, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  digitalWrite(PIN_BUZZER, LOW);

  Serial.begin(115200);
  machine.begin(eep, millis(), printLine, saveSettings, nullptr);

  rXs = regOf(PIN_X_STEP);
  rXd = regOf(PIN_X_DIR);
  rYLs = regOf(PIN_YL_STEP);
  rYLd = regOf(PIN_YL_DIR);
  rYRs = regOf(PIN_YR_STEP);
  rYRd = regOf(PIN_YR_DIR);
  rWs = regOf(PIN_W_STEP);
  rWd = regOf(PIN_W_DIR);
  beamIn = portInputRegister(digitalPinToPort(PIN_BEAM));
  beamMask = digitalPinToBitMask(PIN_BEAM);

  FastLED.addLeds<WS2812B, PIN_LED_DATA, GRB>(leds, LED_COUNT);
  FastLED.setBrightness(0);
  FastLED.clear(true);

  oled.setBusClock(400000);
  oled.begin();
  Wire.setWireTimeout(3000, true);  // a missing OLED must not hang the loop

  startStepTimer();
  Serial.println(F("ok desktop-claw-machine fw " CLAW_FW_VERSION " (help for commands)"));
  lastTick = millis();
}

static void readSerial(uint32_t now) {
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\n') {
      lineBuf[lineLen] = 0;  // a line longer than CMD_LINE_LEN keeps CMD_LINE_LEN + 1 chars: "err line too long"
      machine.line(lineBuf, now);
      lineLen = 0;
    } else if (lineLen < CMD_LINE_LEN + 1) {
      lineBuf[lineLen++] = c;
    }
  }
}

static void apply(const Outputs& o) {
  noInterrupts();
  invX = o.dirInv[0];
  invYL = o.dirInv[1];
  invYR = o.dirInv[2];
  invW = o.dirInv[3];
  StepAxis* s[3] = {&sx, &sy, &sw};
  for (uint8_t i = 0; i < 3; i++) {
    s[i]->setRate(o.rate[i]);
    s[i]->guard = o.guard;
    s[i]->lo = o.gLo[i];
    s[i]->hi = o.gHi[i];
  }
  interrupts();
  digitalWrite(PIN_X_EN, o.en[AX_X] ? LOW : HIGH);
  digitalWrite(PIN_YL_EN, o.en[AX_Y] ? LOW : HIGH);  // the Y pair always switches together
  digitalWrite(PIN_YR_EN, o.en[AX_Y] ? LOW : HIGH);
  digitalWrite(PIN_W_EN, o.en[AX_W] ? LOW : HIGH);
  applyServo(hal, servoAttached, o.servoOn, o.servoUs);
  if (o.toneHz != lastTone) {
    if (o.toneHz) tone(PIN_BUZZER, o.toneHz);
    else noTone(PIN_BUZZER);
    lastTone = o.toneHz;
  }
  digitalWrite(PIN_LED, o.boardLed ? HIGH : LOW);
}

void loop() {
  uint32_t now = millis();
  readSerial(now);
  if ((uint32_t)(now - lastTick) >= TICK_MS) {
    lastTick = now;
    Inputs in;
    noInterrupts();
    in.steps[AX_X] = sx.pos;
    in.steps[AX_Y] = sy.pos;
    in.steps[AX_W] = sw.pos;
    in.beamMaxUs = beam.takeMaxUs();
    interrupts();
    in.swX = digitalRead(PIN_SW_X) == HIGH;  // NC switch: HIGH = pressed or wire open
    in.swY = digitalRead(PIN_SW_Y) == HIGH;
    in.swZ = digitalRead(PIN_SW_Z) == HIGH;
    in.beamNow = digitalRead(PIN_BEAM) == HIGH;  // open collector: LOW = beam seen
    in.up = digitalRead(PIN_JOY_UP) == LOW;
    in.down = digitalRead(PIN_JOY_DOWN) == LOW;
    in.left = digitalRead(PIN_JOY_LEFT) == LOW;
    in.right = digitalRead(PIN_JOY_RIGHT) == LOW;
    in.btn = digitalRead(PIN_BTN) == LOW;
    apply(machine.tick(now, in));
    return;
  }
  const Outputs& o = machine.out();
  if (oledBusy) {  // one 128 x 8 page per pass (~3 ms), never from the ISR
    drawPage();
    if (!oled.nextPage()) oledBusy = false;
    return;
  }
  if (ledFrameDue(now, ledLast, machine.anyMoving())) {
    ledLast = now;
    renderLeds(o, now);
    return;
  }
  if ((o.screen != oledScr || o.scrA != oledA || o.scrB != oledB) && elapsed(now, oledLast, OLED_MIN_MS)) {
    oledScr = drawScr = o.screen;
    oledA = drawA = o.scrA;
    oledB = drawB = o.scrB;
    oledLast = now;
    oled.firstPage();
    oledBusy = true;
  }
}
