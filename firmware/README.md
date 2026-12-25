# Desktop Claw Machine firmware

Designed by Hawkridge. The printed parts and firmware are new and have not yet been printed or built; the firmware is
compile- and unit-tested and simulated.

Firmware for an Arduino Mega 2560 with a RAMPS 1.4 shield: four A4988 drivers (X, the Y pair, the winch), an MG90S
claw servo, three NC home switches, an IR break beam in the prize chute, an arcade joystick and drop button, a 128 x 64
SSD1306 OLED, 26 WS2812B pixels and a passive buzzer. Licence: MIT (`LICENSE`). Written from `docs/firmware-spec.md`;
the pin map is `claw_machine/pins.h` (same as the wiring diagram and the build guide).

## Files

| Path | What it is |
|---|---|
| `claw_machine/claw_machine.ino` | pins, the 20 kHz step interrupt (Timer1 compare C), servo, OLED, LEDs, buzzer, EEPROM |
| `claw_machine/claw_logic.h` | all decisions, no Arduino headers: settings + CRC, debounce, step DDA + hard guard, beam sampler, planner, chute rule, homing, game, console |
| `claw_machine/config.h`, `pins.h` | machine numbers from the CAD, pin map |
| `host-tests/` | native unit tests with a simulated machine (`make -C firmware/host-tests`), `mutate.sh` mutation check |
| `wokwi/` | `diagram.json` + `wokwi.toml` for the Wokwi simulator |
| `.github/workflows/firmware.yml` | CI: host tests, sanitizers, mutation check, Mega compile with pinned versions |

## Build and flash

Arduino IDE 2: install the board package "Arduino AVR Boards" 1.8.8 and the libraries U8g2 2.36.19, FastLED 3.10.10 and
Servo 1.3.0 (Library Manager), open `claw_machine/claw_machine.ino`, pick Tools > Board > Arduino Mega or Mega 2560,
Processor ATmega2560, the port, and Upload.

arduino-cli:

```
arduino-cli core install arduino:avr@1.8.8
arduino-cli lib install "U8g2@2.36.19" "FastLED@3.10.10" "Servo@1.3.0"
arduino-cli compile --fqbn arduino:avr:mega:cpu=atmega2560 firmware/claw_machine
arduino-cli upload --fqbn arduino:avr:mega:cpu=atmega2560 -p /dev/ttyACM0 firmware/claw_machine
```

The port is `/dev/ttyACM0` (16U2 boards) or `/dev/ttyUSB0` (CH340 clones) on Linux, `COM3`-style on Windows.

## Behaviour

- Boot: heater MOSFET gates LOW, all drivers off, the claw servo gets the closed pulse before it is attached. A board
  with no saved settings (first flash) waits for `home` on the USB console; after `save` it homes 1 s after every
  power-on.
- Homing: winch up to the Z switch, X to its switch, Y to its switch (each fast, back off 3 mm, slow re-approach), then
  park 0.5 mm off the switches. Faults: `Z_HOME_TIMEOUT`, `X_HOME_TIMEOUT`, `Y_HOME_TIMEOUT`, `SWITCH_STUCK`.
- Game: press the button, 3 s countdown, `play_time_s` (30 s) to steer, button or timer drops the claw, it closes,
  lifts to the Z switch, carries to the chute corner, opens, and a beam break of 5 ms or more within 3 s counts a win.
- Safety: soft limits on every move plus a hard step guard in the interrupt, the chute rule (the open claw never goes
  below 40.5 mm depth over the chute), time limits on every move, lost-command stop for console moves, NC switches so a
  broken wire stops the machine, every fault and `stop` switch all drivers off and detach the servo.

## Console (USB, 115200 baud, newline)

`help`, `status`, `home`, `stop`, `bench`, `exit`, `move <x> <y>`, `jog <x|y|w> <mm>`, `zdown <mm>`, `zup`,
`claw <deg>`, `servo <us>`, `beam`, `joy`, `led <test|off|attract>`, `credit <n>`, `get <name>`, `set <name> <value>`,
`save`, `defaults`, `ver`. Motion commands work in bench mode only (`bench` from the attract screen). Console moves
stop when no command arrives for `cmd_timeout_ms` (2 s): send `status` while a long move runs, or raise the setting.
Direction and steps-per-mm settings and `defaults` are accepted only while the drivers are off (after `stop`, a fault or
on a fresh board).

Settings (EEPROM, CRC-16): `play_time_s` 30, `play_speed` 45, `credits_mode` 0, `grip_alpha` 4, `carry_alpha` 8,
`grip_hold_ms` 1200, `claw_deg_s` 120, `servo_closed_us` 1500, `servo_us_per_deg` -11.1, `x_dir` 0, `y_dir_l` 0,
`y_dir_r` 1, `w_dir` 0, `w_steps_mm` 49.9, `xy_steps_mm` 80, `drop_depth` 129.5, `led_max` 64, `idle_off_s` 120,
`sound` 1, `joy_swap_xy` 0, `joy_inv_x` 0, `joy_inv_y` 0, `cmd_timeout_ms` 2000.

## Tests

```
make -C firmware/host-tests                      # native tests with a simulated machine
bash firmware/host-tests/mutate.sh /tmp/claw-mut # every seeded bug must make the tests fail
```

The tests drive the logic through the same step DDA and beam sampler the interrupt runs, with switches, a beam and a
joystick simulated: homing (normal, switch already pressed, stuck switch, timeout per axis), full win and lose games,
the chute rule at its edges, soft limits from full speed, faults (lost steps, Z lost, dead drivers), the console, the
settings and a `millis()` wrap.

## Simulation (Wokwi)

`wokwi/diagram.json` wires a Mega straight to 4 A4988 + steppers, the servo, an SSD1306, two 13-pixel strips, a buzzer,
pushbuttons for the joystick (arrow keys) and the drop button (space), and slide switches for the three home switches
and the beam (left = released / beam seen, right = pressed / broken). Wokwi has no RAMPS board, no IR break beam and no
NC microswitch, and its motors do not press the switches: flip the switch by hand when the axis reaches it during
homing (pressed, released after the back-off, pressed again). Compile with `--output-dir firmware/build` first.
