# Desktop claw machine: firmware specification

Written with the design, before the firmware. The firmware is our own code (MIT); nothing is taken
from the comparable builds in SCOUT.md. Numbers come from `cad/params.py` (same values as the CAD and the geometry
check); `cad/wiring.py` is the single source of the pin map and checks this file's pin table.

## 1. Board, toolchain, libraries

- Board: Arduino Mega 2560 (R3 or a compatible clone with the 16U2 or CH340 USB chip) under a RAMPS 1.4 shield
  (S2, S3). FQBN `arduino:avr:mega` (cpu `atmega2560`), core `arduino:avr` 1.8.8 from the persistent toolchain
  `/media/tool/ssd-data/toolchains/arduino-cli` (pitfall 86).
- Libraries (pin the versions in the compile log and the workflow): `U8g2` (BSD-2-Clause) for the SSD1306 OLED in
  page-buffer mode (`U8G2_SSD1306_128X64_NONAME_1_HW_I2C`, RAM matters), `FastLED` (MIT) for the WS2812B strip, the
  Arduino `Servo` library (LGPL-2.1; core 1.8.8 does not bundle it) for the claw servo. No AccelStepper (GPL): step
  generation is our own. Pinned by the firmware card: U8g2 2.36.19, FastLED 3.10.10, Servo 1.3.0.
- Logic in a hardware-free header (`claw_logic.h`: game state machine, motion planner, soft limits and the chute
  rule, homing state machine, joystick/button debounce, command parser, settings with CRC) included by the `.ino` and
  by `host-tests/` (native build with `g++`, no board). The `.ino` only does pins, the step ISR, the servo, the OLED,
  the LEDs and EEPROM.

## 2. Pin map (matches docs/wiring.svg and the build guide)

| Pin | Signal | Module | Notes |
|---|---|---|---|
| D54 | `X_STEP` | X motor driver (RAMPS X socket) | step pulse >= 2 us high (A4988 min 1 us, S12) |
| D55 | `X_DIR` | X motor driver | setting `x_dir` inverts |
| D38 | `X_EN` | X motor driver | LOW = enabled; HIGH at boot |
| D60 | `YL_STEP` | Y motor left-rear driver (RAMPS Y socket) | same pulse as `YR_STEP` |
| D61 | `YL_DIR` | Y motor left-rear driver | setting `y_dir_l` |
| D56 | `YL_EN` | Y motor left-rear driver | LOW = enabled |
| D46 | `YR_STEP` | Y motor right-front driver (RAMPS Z socket) | pulsed in the same ISR tick as `YL_STEP` |
| D48 | `YR_DIR` | Y motor right-front driver | setting `y_dir_r` (default inverted against `y_dir_l`) |
| D62 | `YR_EN` | Y motor right-front driver | LOW = enabled; always switched together with `YL_EN` |
| D26 | `W_STEP` | Winch motor driver (RAMPS E0 socket) | |
| D28 | `W_DIR` | Winch motor driver | setting `w_dir`; positive = string out (claw down) |
| D24 | `W_EN` | Winch motor driver | LOW = enabled |
| D3 | `SW_X` | X home switch (endstop X-) | INPUT_PULLUP, NC wiring: HIGH = pressed or wire open |
| D14 | `SW_Y` | Y home switch (endstop Y-) | same |
| D18 | `SW_Z` | Z home switch (endstop Z-, claw up) | same |
| D19 | `BEAM` | Prize beam receiver (endstop Z+) | INPUT_PULLUP, open collector: LOW = beam seen, HIGH = broken |
| D11 | `SERVO` | Claw servo signal (SERVOS header) | servo power from the 5 V lever connector, not the header |
| D6 | `BUZZER` | Passive buzzer (SERVOS header signal pin) | `tone()` |
| D23 | `JOY_UP` | Joystick (AUX-4) | INPUT_PULLUP, LOW = pushed; up = towards the back (+y) |
| D25 | `JOY_DOWN` | Joystick (AUX-4) | towards the player (-y) |
| D27 | `JOY_LEFT` | Joystick (AUX-4) | -x |
| D29 | `JOY_RIGHT` | Joystick (AUX-4) | +x |
| D31 | `BTN` | Drop button (AUX-4) | INPUT_PULLUP, LOW = pressed |
| D44 | `LED_DATA` | LED strip DIN (AUX-2), 330 ohm series resistor | 26 pixels (2 x 13), GRB |
| D20 | `SDA` | OLED (RAMPS I2C header) | SSD1306 address 0x3C, 400 kHz |
| D21 | `SCL` | OLED (RAMPS I2C header) | |
| D13 | `LED` | on-board LED | heartbeat, fault blink |

Pin numbers: RepRap wiki pin defines and the RAMPS 1.4 connector diagram (S2). The RAMPS heater outputs D8/D9/D10 are
not used and must be driven LOW at boot (MOSFETs off). E1 socket stays empty.

## 3. Machine numbers (from cad/params.py)

- Frame: x right, y back (away from the player), z up, origin on the table under the cabinet centre.
- Travel of the carriage centres: `x_c` -90.3 (X home switch) .. 94.0 (soft limit); `y_c` -87.0 (Y home switch) ..
  88.0 (soft limit). Firmware soft limits keep 0.5 mm inside both ends after homing (`x_c` -89.8 .. 93.5, `y_c` -86.5
  .. 87.5). The string hangs at (`x_c` + 10, `y_c` + 3).
- X and Y: GT2 belt on 20-tooth pulleys = 40 mm per motor turn; 200 full steps x 16 microsteps -> 80 steps/mm.
- Winch: 20 mm spool core, braided line about 0.3-0.5 mm -> 64.1 mm per turn on the first layer -> 49.9 steps/mm
  (setting `w_steps_mm`; at most about 2.1 turns are paid out, so the line stays on one layer).
- Claw height = hat top `zhat`: home 256.5 (Z switch pressed by the hat), lowest over the play floor 127.0
  (`CLAW_LOW_TOP`: tips 6 mm above the bottom rails), lowest while any part of the open claw is over the prize chute
  216.0 (`CHUTE_CLEAR_TOP`). Firmware tracks depth `d = 256.5 - zhat` in mm (0 at the switch, 129.5 max).
- Chute rule `Z_SAFE_CHUTE`: the open claw's footprint around the string is x -60 .. +66, y -22 .. +27 mm
  (`CLAW_FOOT`, checked by `cad/checks/geometry_check.py`). The chute opening is x -148 .. -58, y -148 .. -58. While
  the footprint rectangle overlaps the opening, `d` is capped at 40.5 mm (zhat 216). The game never lowers the claw
  there; a console `zdown` there is clamped and reports `clamped`.
- Prize drop position = home corner (`x_c` -90.3, `y_c` -87.0, string at -80.3, -84.0): over the chute opening, 22 mm
  inside its x edge and 26 mm inside its y edge.

## 4. Motion

- Step generation: Timer1 compare ISR at 20 kHz (50 us). Each axis (X, Y pair, W) has a 32-bit DDA accumulator fed by
  a velocity in steps/s from the planner; one step per overflow, STEP high for 2 us, DIR set at least 1 us before
  the edge (A4988 setup 200 ns, S12). The planner runs in `loop()` every 2 ms and changes velocities with a
  trapezoid: X/Y accel 400 mm/s2, max 70 mm/s (5600 steps/s); winch accel 300 mm/s2, max 40 mm/s down, 30 mm/s up.
- Joystick play: constant speed `play_speed` (default 45 mm/s) per pushed direction, diagonals allowed (both axes at
  the same speed), deceleration to stop when released; soft limits decelerate early enough to stop inside them.
- Y pair: both Y drivers get the same step edges in the same ISR tick; their EN pins switch together. A homing or
  limit fault on Y disables both.
- Enable policy: all EN HIGH (off) at boot. X/Y/W enabled by `home`. X/Y disabled after `idle_off_s` (default 120 s)
  without motion in ATTRACT; the winch stays enabled while the claw hangs at home (a disabled winch may let the claw
  sink, see docs/risks.md R5) and is disabled only on a fault or `stop`.

## 5. Homing (state machine, all steps time-limited)

1. Winch up at 15 mm/s until `SW_Z` reads pressed; fail `Z_HOME_TIMEOUT` after 160 mm of travel. Back off 3 mm, re-approach
   at 3 mm/s, set `d = 0`.
2. X towards -x at 25 mm/s until `SW_X`; fail after 200 mm. Back off 3 mm, re-approach at 4 mm/s, set `x_c = -90.3`.
3. Y towards -y at 25 mm/s until `SW_Y`; fail after 190 mm. Same back-off, set `y_c = -87.0`.
4. If a switch already reads pressed at the start of its step, back off 8 mm first; if it still reads pressed, fail
   `SWITCH_STUCK` (also what an open NC wire gives).
Faults disable all drivers, show the fault code on the OLED, blink D13 and beep 3 times; `home` retries.
A switch that becomes pressed during play (outside homing) is a fault `UNEXPECTED_SWITCH` (lost steps) -> stop + re-home.

## 6. Claw servo

- Angle model: `alpha` = finger opening 0 (closed, 3 mm tip gap) .. 45 deg (open) = servo travel 0 .. 45 deg from the
  closed pose. Servo pulse = `servo_closed_us` + alpha * `servo_us_per_deg` (defaults 1500 us, -11.1 us/deg so open
  = 1000 us; the sign depends on which way the horn was fitted; settings, calibrated with `servo` in the guide).
  Pulses are clamped to 600-2400 us; alpha is clamped to 0..45.
- Grip strength: the close command drives to `grip_alpha` (default 4 deg: fingers stop on the prize before that, the
  servo keeps pushing) then after `grip_hold_ms` (default 1200) eases to `carry_alpha` (default 8 deg, lighter push,
  "weak claw" feel). Both settings 0..20.
- Safe boot: write the closed pulse with `Servo::write()` before `attach()` (the library keeps the value), so the first
  pulse is the closed pose. The servo is detached (no pulses) in FAULT and after `stop`.
- Rate limit: alpha moves at most `claw_deg_s` (default 120 deg/s) so the fingers do not slam.

## 7. Game

States: `BOOT -> HOMING -> ATTRACT -> READY -> PLAY -> DROP_OPEN -> DROP_DOWN -> GRAB -> LIFT -> CARRY -> RELEASE ->
CHECK -> (WIN | LOSE) -> ATTRACT`, plus `FAULT` and `CONSOLE` (bench mode, see 8).

- ATTRACT: claw at home, rainbow chase on the LEDs, OLED "PRESS START". Button press -> READY (if `credits_mode` is on,
  only with credits > 0; credits are added by the console `credit` command, no coin acceptor in this design).
- READY: 3 s countdown beeps, then PLAY with the timer `play_time_s` (default 30, range 10-90).
- PLAY: joystick moves X/Y; OLED shows the remaining time big; LEDs pulse. The button or the timer end -> DROP_OPEN.
- DROP_OPEN: stop X/Y (decelerate), open to 45 deg (rate-limited). DROP_DOWN: lower to `drop_depth` (default the
  maximum allowed at this position: 129.5 mm, or 40.5 over the chute per the chute rule). GRAB: close to
  `grip_alpha`, wait `grip_hold_ms`. LIFT: winch up to `d = 0` (`SW_Z` pressed ends the move early; reaching d = 0
  without the switch -> continue up to 5 mm more, then fault `Z_LOST`). CARRY: ease to `carry_alpha`, move X/Y to the
  drop position (home corner) at 40 mm/s.
- RELEASE: open to 45 deg, wait 800 ms, close to 0. CHECK: watch `BEAM` for 3000 ms from the start of RELEASE; a break
  of >= 5 ms (debounced) = WIN. WIN: LED flash + jingle 4 s, prize counter +1. LOSE: short sad tone. Both -> ATTRACT.
- Timeouts: every motion state has a timeout of (planned time x 2 + 1 s); a timeout is a fault. The whole game cycle
  has a hard cap of `play_time_s` + 40 s.
- The beam is also watched in ATTRACT: a break there (hand in the chute) only counts as `beam_events` (no prize).

## 8. Console (USB serial 115200 8N1, line-based, case-insensitive, `\n` or `\r\n`)

`help`, `status` (state, positions, switches, beam, settings CRC), `home`, `stop` (all drivers off, servo detached,
state FAULT `STOPPED` until `home`), `bench` (enter CONSOLE: game paused, drivers on), `exit`,
`move <x_c> <y_c>` (absolute, clamped to soft limits; CONSOLE only), `jog <axis> <mm>` (x, y, w; CONSOLE only),
`zdown <mm>` (depth from home, chute rule applied), `zup`, `claw <deg>` (0..45), `servo <us>` (raw 600-2400 for horn
fitting, CONSOLE only, held for 2 s then back to the alpha pulse), `beam` (live beam state for 10 s), `joy` (live
joystick/button state for 10 s), `led <test|off|attract>`, `credit <n>`, `get <name>`, `set <name> <value>`, `save`,
`defaults`, `ver`.
Jog/move commands need a new command at least every `cmd_timeout_ms` (default 2000) while a move is running in
CONSOLE, otherwise the move decelerates to a stop (lost-command stop). Replies: `ok ...` or `err <reason>`.

## 9. Settings (EEPROM, struct with version + CRC-16; defaults on a CRC or version mismatch)

`play_time_s` 30, `play_speed` 45, `credits_mode` 0, `grip_alpha` 4, `carry_alpha` 8, `grip_hold_ms` 1200,
`claw_deg_s` 120, `servo_closed_us` 1500, `servo_us_per_deg` -11.1, `x_dir` 0, `y_dir_l` 0, `y_dir_r` 1, `w_dir` 0,
`w_steps_mm` 49.9, `xy_steps_mm` 80, `drop_depth` 129.5, `led_max` 64 (of 255: caps the strip current, see 10),
`idle_off_s` 120, `sound` 1, `joy_swap_xy` 0, `joy_inv_x` 0, `joy_inv_y` 0, `cmd_timeout_ms` 2000.
Each setting has a range; `set` rejects values outside it.

## 10. LEDs, OLED, sound

- 26 WS2812B pixels (two strips of 13 on the inner faces of the front and back top rails). FastLED brightness capped
  by `led_max` (default 64/255 -> at most about 0.4 A at full white, S9 60 mA per pixel at full white).
- OLED 128 x 64: ATTRACT title + prize count, countdown, big timer, WIN/LOSE, fault code. Updated at most every
  100 ms (page buffer, about 30 ms per frame on I2C 400 kHz) and never from the step ISR.
- Buzzer: `tone()` uses Timer2 on the Mega; must not conflict with Timer1 (steps) or Timer5 (Servo).

## 11. Safe defaults and faults (all tested on the host)

Drivers off and servo closed at boot; heater MOSFET pins LOW; no motion before `home` succeeds; soft limits on every
command; chute rule on every winch-down; NC switches so an open wire reads as pressed; time limits on homing, every
motion state, and console moves; `stop` and every fault disable all drivers. Faults: `Z_HOME_TIMEOUT`,
`X_HOME_TIMEOUT`, `Y_HOME_TIMEOUT`, `SWITCH_STUCK`, `UNEXPECTED_SWITCH`, `Z_LOST`, `STATE_TIMEOUT`, `STOPPED`,
`SETTINGS_DEFAULTS` (warning only).

## 12. Host tests (native, `host-tests/`, no board) and simulation

- Game state machine through a full win and a full lose cycle with a simulated machine (positions, switches, beam);
  timer end and button both start the drop; credits mode; beam break in ATTRACT does not count.
- Planner: trapezoid reaches but never exceeds max speed/accel; stops inside soft limits from full speed; diagonal.
- Chute rule at the CLAW_FOOT boundary (1 mm inside/outside on both edges) and at the drop position.
- Homing: normal, switch already pressed, stuck switch, timeout on each axis, unexpected switch during play.
- Servo mapping and clamps, safe-boot order (write before attach, call recorder), rate limit, grip/carry sequence.
- Console parser: every command, bad args, range checks, lost-command stop, case and line endings.
- Settings: CRC mismatch -> defaults, range checks, save/load round trip.
- Joystick/button debounce (bounce bursts, diagonals, swap/invert settings).
- Mutation script (`mutate.sh`, `timeout 60` per mutant, pitfall 102) showing that the tests catch broken limits,
  chute rule, homing timeouts, servo order and the beam window.
- Wokwi: `diagram.json` + `wokwi.toml` with a Mega, 4 x A4988 + steppers, a servo, an SSD1306, a NeoPixel strip,
  pushbuttons for the joystick, the button and the three switches, and a slide switch standing in for the beam.
  Wokwi has no RAMPS board (wire the Mega pins directly) and no IR break beam.

## 13. Implementation decisions

The pin map is unchanged (docs/wiring.svg not touched). Decisions the spec left open or that changed while writing:

1. Step interrupt: Timer1 in CTC mode (TOP = OCR1A = 99, prescaler 8) with the interrupt on compare C. The Servo
   library owns the `TIMER1_COMPA` vector and FastLED 3.10 the `TIMER1_COMPB` vector on the Mega (link error otherwise).
   The DDA lives in `claw_logic.h` (`StepAxis`) so the host tests run the same code. A direction change takes one ISR
   tick without a step (DIR leads STEP by 50 us).
2. Hard guard in the ISR: after homing, steps beyond the soft limits + 0.3 mm (X, Y) and beyond d = -5.3 .. 129.8 mm
   (winch) are not made, whatever the planner asks.
3. Planner: braking curves use 80 % of the acceleration limit plus 12 ms reaction time (an OLED page or a serial line
   can delay the 2 ms planner tick); joystick motion stops within half a step of the soft limit.
4. Park and prize-drop position = the soft-limit corner (x_c -89.8, y_c -86.5), 0.5 mm off the switches, so the X/Y
   switches are released at rest. `UNEXPECTED_SWITCH` needs the switch pressed more than 2.0 mm from home (Z: depth
   more than 2.0 mm, not during LIFT or console `zup`).
5. Homing: the fast seek stops at once on the switch (no ramp; 25 mm/s = 2000 steps/s, Z 15 mm/s); a switch still
   pressed after the 3 mm back-off is `SWITCH_STUCK`; the slow re-approach must find the switch within 6 mm, else
   `<axis>_HOME_TIMEOUT`; each phase also has a time limit (1.5 x the travel time + 1 s). Switch debounce 3 ms,
   joystick and button 20 ms (the button acts on the press).
6. Fresh board: when the EEPROM holds no valid settings (`SETTINGS_DEFAULTS`), the board stays in BOOT and waits for
   `home` (directions are not yet known); after `save` it homes 1 s after every power-on, as in section 7.
7. Beam: sampled in the step interrupt (50 us); a win needs one continuous break of at least 5000 us between the start
   of RELEASE and 3000 ms later; the decision is made at the end of that window.
8. LIFT re-zeroes the depth at the Z switch at 30 mm/s; the simulation shows about 0.14 mm overtravel (3 ms debounce).
9. After `idle_off_s` the X/Y drivers are off; the next start runs a full homing, then READY. `bench` is refused until
   then (`err carriages were off: home first`).
10. Console: all motion commands (`move`, `jog`, `zdown`, `zup`, `claw`, `servo`) work in CONSOLE only. Console X/Y
    moves run at 40 mm/s and are refused (`err claw low over chute: zup first`) when the claw is deeper than 40.5 mm
    and the swept footprint touches the chute. `zup` lifts to the switch (`Z_LOST` 5 mm past d = 0). The lost-command
    stop covers all console motion; console moves also have the motion time limit (`STATE_TIMEOUT`). `exit` runs a full
    homing before ATTRACT.
11. Settings: direction and steps/mm settings and `defaults` are accepted only while the drivers are off (BOOT or
    FAULT, e.g. after `stop`) and clear the homed state; other settings in ATTRACT, CONSOLE, FAULT and BOOT
    (`err busy` during a game). `defaults` does not save. The prize counter lives in RAM (no EEPROM wear).
12. `help` is refused while an axis moves (long replies block the loop); fault beeps ignore `sound`. `status` reply:
    `ok state=.. homed=.. x=.. y=.. d=.. claw=.. sw=XYZ beam=.. credits=.. prizes=.. beam_events=.. crc=.. fault=..`.
13. LED frames at most every 250 ms while an axis moves (a 26-pixel frame blocks interrupts for about 0.8 ms), 40 ms
    otherwise. The OLED is drawn one 128 x 8 page per loop pass. No watchdog (older Mega 2560 bootloaders hang after a
    watchdog reset).
14. No Wi-Fi or phone page: the Mega has no radio and the arcade controls are local, so the originals Wi-Fi AP rule
    does not apply.
