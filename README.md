# Desktop Claw Machine - Arcade Crane with Joystick and Prize Chute

![CAD render of the assembled desktop claw machine: 2020 frame, acrylic windows, gantry under the roof, claw, prize chute and console](renders/cover.png)

A claw machine for the desk: a 340 x 340 x 400 mm frame of 2020 aluminium profile with four clear acrylic windows, a belt-driven X/Y gantry under the roof, a stepper winch that lowers a two-finger claw on a braided line, and a prize chute in the front-left corner with a light beam that counts every win. Press the button, steer with a real arcade joystick against the clock, press again and the claw drops, grabs, lifts and carries the prize to the chute. An Arduino Mega 2560 with a RAMPS 1.4 shield runs four pancake NEMA 17 steppers, the claw servo, a small OLED timer, a buzzer and an LED strip in the roof.

Designed by Hawkridge. The printed parts and firmware are new and have not yet been printed or built; the firmware is compile- and unit-tested and simulated. A Hawkridge original design.

## Install and build guide

The firmware is in `firmware/claw_machine/` (written by Hawkridge, MIT licence; `firmware/README.md` lists every setting and console command). It compiles for the Arduino Mega 2560 and passes its host unit tests in `firmware/host-tests/` (GitHub Actions runs both on every change), but it has not been run on a physical build yet. The print files (STL, already in print orientation) are in `print-files/`; the CadQuery source of every part is in `cad/` with all dimensions in `cad/params.py`, and STEP files of every part and of the whole machine are in `cad/out/step/`. Paths in the guide below are relative to this repository.

### What to check on your first build

From `docs/risks.md` (only a real build can show these):

1. Before powering anything, move both carriages by hand over the whole travel with the belts on: nothing may rub
   (R1, belts are not in the CAD check) and the X gantry must stay square (R2).
2. Rods must slide into their sockets and the LM8UU bearings into their bores by hand pressure, without rocking (R3).
3. Read the sense resistor on your A4988 boards before setting the current (R13, step 9).
4. Route the wires to the carriages with service loops before the first homing and watch them over the full travel (R7).
5. Try real prizes and tune the grip settings (R4); test a few drops into the chute (R9).
6. Print the console shell first, with a brim (R12). Filament and time below are estimates, not slicer output (R15).

### What you need

Everything bought is in the Bill of Material PDF, one row per part with a link for each shop: the frame (4 x 400 mm and 8 x 300 mm 2020 profiles, 16 corner
brackets, 4 acrylic sheets 300 x 300 mm or 12 x 12 in x 3 mm), motion parts (4 pancake NEMA 17, 3 GT2 pulleys, 3 toothed idlers,
about 1.7 m of GT2 belt, 4 rods 8 x 300 mm, 6 LM8UU, MG90S servo, braided line), electronics (Mega 2560, RAMPS 1.4,
4 x A4988, OLED, IR break beam, 3 lever microswitches, arcade joystick and 30 mm button, WS2812B strip, passive
buzzer), power (12 V 5 A plug-in adapter, panel jack, rocker, 5 V buck, three 5-port lever connectors) and every screw size,
the T-nuts and the inserts. Tools: soldering iron with an insert tip, hex keys 1.5 to 4 mm, wire stripper,
multimeter.

### 1. Print the parts

Settings used for the estimates: PLA, 0.4 mm nozzle, 0.2 mm layers, 3 perimeters, 30 % infill, no supports (every
part has one orientation with overhangs at 45 degrees or less, or short bridges). All parts fit a 220 x 220 mm bed.

| Part | Qty | Orientation | Size (mm) | Est. g each | Est. min each |
|---|---|---|---|---|---|
| corner-motor | 2 | plate top face on the bed (upside down) | 66 x 84 x 62 | 38 | 63 |
| corner-idler | 2 | plate top face on the bed (upside down) | 66 x 84 x 62 | 39 | 66 |
| y-carriage-left | 1 | outer side face on the bed | 58 x 62 x 39 | 37 | 62 |
| y-carriage-right | 1 | outer side face on the bed | 79 x 60 x 43 | 44 | 74 |
| y-belt-clamp | 2 | bottom face on the bed | 16 x 24 x 33 | 9 | 15 |
| x-motor-mount | 1 | motor face of the plate on the bed | 47 x 49 x 19 | 10 | 17 |
| x-carriage | 1 | -x side face on the bed | 67 x 64 x 44 | 42 | 71 |
| x-belt-clamp | 1 | top face on the bed (upside down) | 20 x 15 x 19 | 4 | 7 |
| z-stop-arm | 1 | flange top face on the bed (upside down) | 30 x 16 x 60 | 9 | 15 |
| winch-spool | 1 | outer flange on the bed | 32 x 32 x 16 | 6 | 11 |
| claw-body | 1 | back face on the bed | 45 x 56 x 39 | 30 | 50 |
| claw-finger-a | 1 | flat, front face on the bed | 30 x 86 x 10 | 10 | 17 |
| claw-finger-b | 1 | flat, front face on the bed | 30 x 86 x 10 | 10 | 17 |
| prize-chute | 1 | standing, table side on the bed | 96 x 138 x 112 | 209 | 351 |
| skirt-plain | 6 | flat | 170 x 95 x 3 | 53 | 89 |
| skirt-door | 1 | flat | 170 x 95 x 3 | 40 | 67 |
| skirt-console | 1 | flat | 170 x 95 x 3 | 52 | 88 |
| acrylic-clip | 16 | cover plate on the bed | 25 x 16 x 6 | 2 | 3 |
| console-shell | 1 | top panel on the bed (upside down), brim | 160 x 110 x 95 | 218 | 367 |
| console-base | 1 | flat, table side on the bed | 155 x 105 x 11 | 68 | 114 |

43 prints, about 1.3 kg of PLA and 37 hours in total (estimate from the part volumes; a slicer will differ). Press
the 19 M3 heat-set inserts into their 4.0 mm holes before assembly: carriage tops (belt clamps), the X carriage
(winch motor), the claw body (idle gear axle), the z-stop arm and the console parts.

![Exploded view](renders/exploded.png)

### 2. Frame

1. Drop M5 T-nuts into the slots as you go: count them per part from the step you are on (102 in total), it is much
   easier than adding them later.
2. Build the bottom ring from four 300 mm rails and four posts (400 mm) standing on it, with a cast corner bracket in
   each inside corner (M5 x 8 button heads). Then the top ring the same way. Check the diagonals: within 1 mm.
3. Screw the four corner parts on top of the top rails (M5 x 10 into T-nuts, four each) and into the inner post slot
   (M5 x 12 through the counterbore). Motor corners at left-rear and right-front, idler corners at left-front and
   right-rear. The left-front idler corner carries the Y home switch on its shelf (two M2 x 12,
   screwdriver down through the two holes in the plate above them).

### 3. Y axis

1. Fit two LM8UU into each Y carriage from both ends against the centre ring and tie each with two zip ties through
   the slots.
2. Slide each carriage onto its 8 mm Y rod and drop the rod ends into the sockets of the corner parts (1 mm end play).
3. Mount the two pancake motors on top of the motor corners, shaft down (four M3 x 6 each), pulleys on the shafts
   with the hub up, 1 mm under the plate. Idlers go on M3 x 25 axles with a nyloc nut under the idler corners.
4. Run one GT2 belt per side from the carriage's belt clamp around the pulley and the idler back to the clamp;
   clamp both ends with the printed Y belt clamp (two M3 x 10 into inserts). Tension by hand until it twangs.

![Corner with the Y motor](renders/detail-corner.png)

### 4. X gantry and winch

1. Push the two X rods into the blind sockets of the left and right Y carriages.
2. X carriage: one LM8UU per rod (zip ties), winch motor on top (shaft towards the back, four M3 x 6), spool on the
   shaft (M3 set screw onto the flat, through the nut trap). Screw the z-stop arm under the block (two M3 x 8) and the Z home switch to
   the back of the arm's tab (two M2 x 10, driven in from the back), lever down.
3. X motor: on the X motor mount under the left Y carriage (two M3 x 8, motor four M3 x 6). X idler between the
   right carriage's cheeks on an M3 x 20 axle with a nyloc nut. X home switch on the left carriage's shelf.
4. X belt from the pulley around the idler, both ends into the X belt clamp on the carriage (two M3 x 10).
5. Tie the braided line to the spool through its hole, wind two turns, and lead it down through the block and the
   arm tube.

![Gantry: X carriage, winch and the left Y carriage](renders/detail-gantry.png)

### 5. Claw

1. Put the MG90S into the claw body's pocket and screw its two ears (M2 x 8, or the servo's own screws).
2. Finger A goes on the servo spline with the single-arm horn screwed into it (two M2 x 6 + the horn's centre
   screw, M2 x 10). Do not tighten the centre screw until step 10: the horn is set when the firmware holds the closed
   pose.
3. Finger B turns on an M3 x 16 axle into the insert of the idle boss; its gear meshes with finger A's gear.
4. Tie the line through the hole in the hat (the hat is placed over the claw's centre of mass so it hangs level).
5. Run the coiled 4-core cord from the X carriage around the arm tube to the claw's cable hole (servo signal, 5 V,
   GND), leaving enough slack for the full 130 mm drop.

![Claw, fingers open](renders/detail-claw.png)

### 6. Chute, skirts and windows

1. Prize chute in the front-left inside corner on the bottom rails (two M5 x 8), tongue out through the door skirt.
2. Skirts (M5 x 8 into the posts and bottom rails): six plain, the door skirt at the front-left, the console skirt
   at the front-right. The IR beam halves glue to the outside of the chute tongue walls, facing each other.
3. Stand the four acrylic sheets on the skirts' top edge against the posts and hold each with four clips (M5 x 10
   into the posts' outer slots); 300 mm and 12 in (305 mm) sheets both fit. Peel the film last.
4. LED strip: two pieces of 13 LEDs on the inner faces of the front and back top rails, arrows towards the data
   end, linked with three wires.

### 7. Console

![Console electronics with the shell removed](renders/detail-console.png)

Screw the Mega (four M3 x 6) onto the console base, plug the RAMPS on top with the four A4988 in X, Y, Z and E0 (pin
orientation as printed on the RAMPS; the fifth socket stays empty). Fit all three microstep jumpers under each driver
(1/16 steps). Mount the joystick plate under the top (four M3 x 10 + nuts), the button (snap-in), the OLED (four
M2 x 6), the DC jack and the rocker in the side wall, and the buck module. The shell bolts to the console skirt (two
M3 x 10 + nuts) and closes onto the base (four M3 x 6).

### 8. Wiring

![Wiring diagram (also in this repository as docs/wiring.svg).](docs/wiring.png)

Power (no mains anywhere: a plug-in 12 V adapter only): jack + -> rocker -> 12 V lever connector -> RAMPS 5A input +
and buck IN+, 18 AWG. Jack - -> GND lever connector -> RAMPS 5A -, buck IN-, LED strip GND, capacitor -. The buck's
OUT- pad stays free: on these modules it is the same ground as IN-. Set the buck to 5.0 V with the multimeter before
connecting its output to the 5 V lever connector (claw servo red, LED strip 5 V, 1000 uF capacitor +). The claw
servo's red wire never goes to the RAMPS servo-header 5 V; its brown wire goes to the header GND. Each lever
connector then holds at most five wires (12 V: 3, 5 V: 4, GND: 5).

| Mega pin | Goes to |
|---|---|
| D54 | X motor driver: X socket STEP (on the RAMPS) |
| D55 | X motor driver: X socket DIR |
| D38 | X motor driver: X socket EN |
| D60 | Y motor left-rear driver: Y socket STEP |
| D61 | Y motor left-rear driver: Y socket DIR |
| D56 | Y motor left-rear driver: Y socket EN |
| D46 | Y motor right-front driver: Z socket STEP |
| D48 | Y motor right-front driver: Z socket DIR |
| D62 | Y motor right-front driver: Z socket EN |
| D26 | Winch motor driver: E0 socket STEP |
| D28 | Winch motor driver: E0 socket DIR |
| D24 | Winch motor driver: E0 socket EN |
| D3 | X home switch: endstop X- S (switch NC), COM to - |
| D14 | Y home switch: endstop Y- S (switch NC), COM to - |
| D18 | Z home switch: endstop Z- S (switch NC), COM to - |
| D19 | Prize beam receiver: endstop Z+ S (white), red to +, black to - |
| D11 | Claw servo: orange to SERVOS D11 S, brown to the header GND |
| D6 | Passive buzzer: + through 100 ohm, - to the header GND |
| D23 | Joystick: up (towards the back), AUX-4 |
| D25 | Joystick: down (towards you), AUX-4 |
| D27 | Joystick: left, AUX-4 |
| D29 | Joystick: right, AUX-4 |
| D31 | Drop button: AUX-4, other leg to AUX-4 GND |
| D44 | LED strip: DIN through 330 ohm, AUX-2 |
| D20 | OLED: SDA on the RAMPS I2C header |
| D21 | OLED: SCL on the RAMPS I2C header |

The motors plug into the driver's 4-pin header (2B 2A 1A 1B): find the coil pairs with the multimeter (low
resistance between the two wires of a pair). The beam emitter takes 5 V and GND from the Y+ endstop header (+ and -).
Wire the three home switches COM + NC: an open wire then reads as "pressed" and the machine stops instead of crashing.
Route the X motor, winch, Z switch and claw wires in a service loop hanging from the top rail to the carriages.

### 9. Driver current

The pancake motors are 1.0 A per phase; set each A4988 to about 0.7 A. VREF = 8 x I x R_CS: with 0.068 ohm sense
resistors (R068) VREF = 0.38 V, with 0.050 ohm (R050) 0.28 V, with 0.100 ohm (R100) 0.56 V. Measure between the
potentiometer and GND with the 12 V on and the motors unplugged.

### 10. Firmware and first start

The firmware is in the `firmware/` folder of this repository (MIT licence). Never move the carriages by hand
while the drivers are enabled.

**Flashing.** Leave the 12 V switched off; the USB cable powers the Mega. In the Arduino IDE 2 install the board package
"Arduino AVR Boards" 1.8.8 and the libraries U8g2 2.36.19, FastLED 3.10.10 and Servo 1.3.0 from the Library Manager,
open `firmware/claw_machine/claw_machine.ino`, pick Tools > Board > "Arduino Mega or Mega 2560", Processor
"ATmega2560", the port, and Upload. With arduino-cli:

```
arduino-cli core install arduino:avr@1.8.8
arduino-cli lib install "U8g2@2.36.19" "FastLED@3.10.10" "Servo@1.3.0"
arduino-cli compile --fqbn arduino:avr:mega:cpu=atmega2560 firmware/claw_machine
arduino-cli upload --fqbn arduino:avr:mega:cpu=atmega2560 -p /dev/ttyACM0 firmware/claw_machine
```

CH340 clone boards show up as `/dev/ttyUSB0` (Linux) or a COM port (Windows) and may need the CH340 driver.

**Serial console.** Open the serial monitor at 115200 baud with "Newline" line endings. The board prints
`ok desktop-claw-machine fw 1.0.0` and, on a fresh board, `warn SETTINGS_DEFAULTS (no auto-home: send home)`: until you
save settings it never moves by itself. `help` lists the commands, `status` shows the state, positions, switches and
beam. Moves in bench mode stop when no command arrives for 2 s: send `status` while a long move runs, or
`set cmd_timeout_ms 10000` for the bench work below.

**First start** (12 V off unless a step says otherwise):

1. `status`: the switch field reads `sw=000` with all three home switches released. Press each switch by hand and
   send `status` again: its digit turns to 1 (X, Y, Z order). A 1 that stays on is an open wire or a wrong contact
   (COM + NC).
2. `beam`: for 10 s the board prints the beam state; put a finger through the chute tongue: `broken=1`. `joy`: push
   each direction and press the button; up (towards the back) must read `y=1`, right `x=1`. Fix a swapped or reversed
   stick with `set joy_swap_xy 1`, `set joy_inv_x 1`, `set joy_inv_y 1`.
3. `led test` cycles red, green, blue and white on both strips; `led attract` goes back to normal.
4. Set the driver currents (section 9) with the 12 V on and the motors unplugged, then switch off and plug the motors in.
5. Wind the spool by hand until the claw hangs about 10 mm under the Z switch, and loosen the grub screw of the
   right-front Y motor pulley so that motor spins free for now. Switch the 12 V on and keep a hand on the rocker switch.
   Send `home`. The claw must go up, then the X carriage to the left, then the gantry towards you. If an axis goes the
   wrong way, switch off (or send `stop`), send `set w_dir 1` (winch), `set x_dir 1` or `set y_dir_l 1` (left-rear Y
   motor), and `home` again. While the gantry moves, the loose right-front motor shaft must turn the way that would
   drive its belt with the gantry; if it turns the other way, `stop` and toggle `y_dir_r`. Then push both Y carriages
   against the front corner parts so the gantry is square, tighten the grub screw, and `home` once more.
6. `save`. From now on the machine homes by itself 1 s after power-on.
7. `bench`, then fit the claw horn: `servo 1500` holds the servo at its centre for 2 s; push the horn on with the
   fingers closed (3 mm tip gap). `claw 45` must open the fingers fully and `claw 0` close them. If they open the wrong
   way, send `set servo_us_per_deg 11.1` and try again; fine-tune the closed pulse with `set servo_closed_us <us>`
   (600-2400).
8. Depth (risk R6): `move 0 0`, then `zdown 100`. Measure how far the claw hat went down from the Z switch. If it is
   not 100 mm, work out 49.9 x 100 / measured, then `zup`, `stop`, `set w_steps_mm <value>`, `home`, `bench` (steps
   per mm and directions change only while the drivers are off; `zup` first so the claw hangs at the switch).
9. Right window (risk R8): `move 93.5 0`, `claw 45`, and look at the right acrylic: the open finger must not touch it.
   `claw 0`.
10. Grip (risk R4): put a typical prize under the claw, `zdown 120`, `claw 4`, `zup`. If the prize slips, lower
    `grip_alpha` and `carry_alpha` (smaller angle = harder squeeze, 0 is fully closed); if the servo buzzes hard, raise
    them. `exit` homes again and returns to the attract screen. `save` keeps the settings.

Over the chute the firmware never lowers the open claw deeper than 40.5 mm (`zdown` answers `clamped`), and X/Y moves
with the claw lower than that are refused when they would pass over the chute (`zup` first). Faults (shown on the OLED
and the console, the board LED blinks fast) switch every driver off; fix the cause and send `home`, or switch off and on.
Fault names: `Z_HOME_TIMEOUT`, `X_HOME_TIMEOUT`, `Y_HOME_TIMEOUT` (switch not found), `SWITCH_STUCK` (switch still
pressed after backing off, or an open wire), `UNEXPECTED_SWITCH` (a switch pressed during play: lost steps),
`Z_LOST` (the claw went up past the switch), `STATE_TIMEOUT` (a move took too long), `STOPPED` (`stop` command).

### 11. Playing

Press the button: a 3 s countdown, then 30 s to steer with the joystick. Press again (or wait for the timer) and the
claw drops, closes, lifts and carries the prize to the chute. The beam in the chute tongue counts the win.
`set play_time_s <10-90>` changes the play time; `set credits_mode 1` makes each game need a credit, added with
`credit <n>` on the console. After 2 minutes without a game the X/Y motors switch off (the winch stays on so the claw
does not sink); the next start homes again before the countdown.

## Bill of Material and build guide (PDF)

- **Bill of Material (web page):** [open in the browser](https://toolknox.github.io/hawkridge-desktop-claw-machine/bill-of-material.html) - click straight through to each part.
- More Hawkridge builds: [browse every project with its parts list](https://toolknox.github.io/?utm_source=github&utm_medium=readme&utm_campaign=desktop-claw-machine)
- [Bill of Material (PDF)](docs/Desktop%20Claw%20Machine%20-%20Arcade%20Crane%20with%20Joystick%20and%20Prize%20Chute%20-%20Bill%20of%20Material.pdf) - every part to buy, with shop links.
- [Build Guide (PDF)](docs/Desktop%20Claw%20Machine%20-%20Arcade%20Crane%20with%20Joystick%20and%20Prize%20Chute%20-%20Build%20Guide.pdf)

## Repository contents

- `firmware/` - Hawkridge's own Arduino Mega 2560 + RAMPS 1.4 firmware (MIT, `firmware/LICENSE`): the sketch `claw_machine/` (`claw_machine.ino`, `config.h` with the settings, `pins.h` with the pin map, `claw_logic.h` with homing, the game, the chute rule, the motion planner and the serial console), host unit tests and a mutation check in `host-tests/`, a Wokwi simulation in `wokwi/` and a README with every command.
- `print-files/` - the 20 print files (STL, 43 prints; the guide's print table gives the count of each): corners, Y and X carriages, belt clamps, X motor mount, z-stop arm, winch spool, claw body and fingers, prize chute, skirts, window clips, console shell and base.
- `cad/` - CadQuery source of every part and the assembly (`params.py` holds every dimension), the geometry check in `checks/`, and the exported STL and STEP files in `out/`.
- `renders/` - CAD renders of the assembled machine.
- `docs/` - this build guide as Markdown and PDF, the Bill of Material PDF, the wiring diagram (SVG and PNG), the firmware specification, the design rules, the sources for bought-part dimensions and the list of risks only a real build can show.
- `.github/workflows/firmware.yml` - the firmware check (host tests, sanitizer run, mutation check and Arduino Mega 2560 compile).

## Licence

Designed by Hawkridge. Printed parts, CAD, STL/STEP files, renders and documents: Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International (CC BY-NC-SA 4.0), see `LICENSE.md`. Firmware in `firmware/`: MIT licence (`firmware/LICENSE`).
