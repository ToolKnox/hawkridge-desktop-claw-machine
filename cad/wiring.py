"""Wiring diagram generator (our own SVG) + pin-map single source for the desktop claw machine.

Run: python3 cad/wiring.py   -> docs/wiring.svg ; checks that the docs/firmware-spec.md pin table == PINS and the
build-guide pin table == PINS (when those files exist). Exit code 1 on a mismatch.
Pin numbers of the RAMPS 1.4 headers: docs/sources.md S2 (RepRap wiki pin defines + the connector diagram).
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Arduino Mega 2560 pin -> (signal, module, where it plugs in on the RAMPS 1.4)
PINS = {
    "D54": ("X_STEP", "X motor driver", "X socket STEP"),
    "D55": ("X_DIR", "X motor driver", "X socket DIR"),
    "D38": ("X_EN", "X motor driver", "X socket EN"),
    "D60": ("YL_STEP", "Y motor left-rear driver", "Y socket STEP"),
    "D61": ("YL_DIR", "Y motor left-rear driver", "Y socket DIR"),
    "D56": ("YL_EN", "Y motor left-rear driver", "Y socket EN"),
    "D46": ("YR_STEP", "Y motor right-front driver", "Z socket STEP"),
    "D48": ("YR_DIR", "Y motor right-front driver", "Z socket DIR"),
    "D62": ("YR_EN", "Y motor right-front driver", "Z socket EN"),
    "D26": ("W_STEP", "Winch motor driver", "E0 socket STEP"),
    "D28": ("W_DIR", "Winch motor driver", "E0 socket DIR"),
    "D24": ("W_EN", "Winch motor driver", "E0 socket EN"),
    "D3": ("SW_X", "X home switch", "endstop X- S"),
    "D14": ("SW_Y", "Y home switch", "endstop Y- S"),
    "D18": ("SW_Z", "Z home switch", "endstop Z- S"),
    "D19": ("BEAM", "Prize beam receiver", "endstop Z+ S"),
    "D11": ("SERVO", "Claw servo", "SERVOS pin D11 signal"),
    "D6": ("BUZZER", "Passive buzzer", "SERVOS pin D6 signal"),
    "D23": ("JOY_UP", "Joystick", "AUX-4 D23"),
    "D25": ("JOY_DOWN", "Joystick", "AUX-4 D25"),
    "D27": ("JOY_LEFT", "Joystick", "AUX-4 D27"),
    "D29": ("JOY_RIGHT", "Joystick", "AUX-4 D29"),
    "D31": ("BTN", "Drop button", "AUX-4 D31"),
    "D44": ("LED_DATA", "LED strip", "AUX-2 D44 (through 330 ohm)"),
    "D20": ("SDA", "OLED", "I2C header 20"),
    "D21": ("SCL", "OLED", "I2C header 21"),
    "D13": ("LED", "on-board LED", "-"),
}
POWER = [
    ("12 V 5 A adapter plug", "Panel DC jack 5.5 x 2.1", "centre +"),
    ("DC jack +", "Rocker switch", "in"),
    ("Rocker switch out", "12V lever connector", "in"),
    ("12V lever connector", "RAMPS 5A input", "+ (drivers, Mega through D1)"),
    ("12V lever connector", "5 V buck module", "IN+"),
    ("5 V buck module OUT+", "5V lever connector", "set to 5.0 V before connecting"),
    ("5V lever connector", "Claw servo + LED strip + 1000 uF capacitor", "red / 5V / +"),
    ("DC jack -", "GND lever connector", "in"),
    ("GND lever connector", "RAMPS 5A -, buck IN-, LED strip, capacitor -", "GND"),
]
# Conductors per 5-port lever connector: the buck's OUT- pad is the same net as
# IN- on MP1584 modules and stays free; the servo's brown wire goes to the RAMPS servo-header GND (pin table).
LEVER_PORTS = 5
BUS = {"12V": ["rocker out", "RAMPS 5A +", "buck IN+"],
       "5V": ["buck OUT+", "servo red", "LED strip 5V", "1000 uF +"],
       "GND": ["DC jack -", "RAMPS 5A -", "buck IN-", "LED strip GND", "1000 uF -"]}
assert all(len(v) <= LEVER_PORTS for v in BUS.values()), BUS


def check_spec():
    spec = open(os.path.join(ROOT, "docs", "firmware-spec.md"), encoding="utf-8").read()
    rows = re.findall(r"^\|\s*(D\d+)\s*\|\s*`?(\w+)`?\s*\|", spec, re.M)
    got = {p: s for p, s in rows}
    want = {p: v[0] for p, v in PINS.items()}
    if got != want:
        print("PIN MAP MISMATCH spec vs wiring.py", sorted(set(got.items()) ^ set(want.items())))
        return False
    print("pin map: firmware-spec.md == wiring.py (", len(want), "pins )")
    return True


def check_guide():
    guide = open(os.path.join(ROOT, "docs", "build-guide.md"), encoding="utf-8").read()
    rows = dict((p, t.strip()) for p, t in re.findall(r"^\|\s*(D\d+)\s*\|\s*([^|]+)\|", guide, re.M))
    bad = []
    for pin, (sig, mod, where) in PINS.items():
        if mod == "on-board LED":
            continue
        want = f"{mod.lower()}"
        if want not in rows.get(pin, "").lower():
            bad.append((pin, want, rows.get(pin)))
    extra = sorted(set(rows) - set(PINS))
    print("guide pin table:", "OK" if not bad and not extra else (bad, extra))
    return not bad and not extra


def svg():
    W, H = 1500, 1060
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
         'font-family="Helvetica, Arial, sans-serif" font-size="13">',
         f'<rect width="{W}" height="{H}" fill="#ffffff"/>']

    def box(x, y, w, h, title, fill):
        o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="#333" stroke-width="1.5"/>')
        o.append(f'<text x="{x + w / 2}" y="{y + 20}" text-anchor="middle" font-weight="bold">{title}</text>')

    def txt(x, y, s, size=12, anchor="start", col="#000"):
        s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        o.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{col}">{s}</text>')

    def wire(x1, y1, x2, y2, col, mx, w=2.2):
        o.append(f'<path d="M{x1},{y1} H{mx} V{y2} H{x2}" fill="none" stroke="{col}" stroke-width="{w}"/>')
        o.append(f'<circle cx="{x1}" cy="{y1}" r="3.5" fill="{col}"/><circle cx="{x2}" cy="{y2}" r="3.5" fill="{col}"/>')

    # board
    bx, by, bw, bh = 560, 90, 380, 700
    box(bx, by, bw, bh, "Arduino Mega 2560 + RAMPS 1.4", "#e3f1f6")
    txt(bx + bw / 2, by + 40, "4 x A4988 in X, Y, Z, E0 (all 3 microstep jumpers fitted = 1/16)", 11, "middle")
    # drivers (left side of the board -> motors on the left)
    drivers = [("X socket", "X motor (on the left Y carriage)", ["D54", "D55", "D38"]),
               ("Y socket", "Y motor left-rear", ["D60", "D61", "D56"]),
               ("Z socket", "Y motor right-front", ["D46", "D48", "D62"]),
               ("E0 socket", "Winch motor (on the X carriage)", ["D26", "D28", "D24"])]
    for i, (sock, motor, pins) in enumerate(drivers):
        y = by + 80 + i * 110
        txt(bx + 10, y, f"{sock}: " + " / ".join(f"{PINS[p][0]} {p}" for p in pins), 11)
        box(60, y - 30, 330, 80, motor, "#f3e3f0")
        txt(70, y + 14, "17HS08-class pancake NEMA 17, 4 wires", 11)
        txt(70, y + 30, "coil pairs to 2B 2A 1A 1B (check with a meter)", 11)
        wire(390, y + 10, bx, y + 10, "#6a3d9a", mx=430 + 12 * i)
    txt(bx + 10, by + 520, "Y left-rear and right-front turn in lockstep: same step pulses,", 11)
    txt(bx + 10, by + 536, "the right-front DIR is inverted in firmware (setting y_dir_r).", 11)
    # endstops (right side)
    ins = [("D3", "X home switch", 110), ("D14", "Y home switch", 180), ("D18", "Z home switch (claw up)", 250),
           ("D19", "Prize beam receiver", 320)]
    for pin, title, y in ins:
        txt(bx + bw - 10, by + y + 4, f"{PINS[pin][0]} {pin} ({PINS[pin][2]})", 11, "end")
        if pin == "D19":
            box(1040, by + y - 26, 420, 80, title, "#fff4cc")
            txt(1050, by + y + 14, "white: signal to S, red: + (5 V), black: - (GND)", 11)
            txt(1050, by + y + 30, "emitter: red/black to the Y+ endstop + and -", 11)
        else:
            box(1040, by + y - 26, 420, 56, title, "#fff4cc")
            txt(1050, by + y + 14, "COM to -, NC to S (open wire reads as pressed)", 11)
        wire(bx + bw, by + y, 1040, by + y, "#2a6a2a", mx=980 + (y // 10 % 4) * 10)
    # servo + buzzer
    box(1040, by + 420, 420, 70, "Claw servo (MG90S class)", "#f3e3f0")
    txt(1050, by + 460, "orange: D11 S, brown: header GND, red: 5V lever (NOT the header 5V)", 11)
    txt(bx + bw - 10, by + 444, "SERVO D11", 11, "end")
    wire(bx + bw, by + 440, 1040, by + 452, "#d07000", mx=1000)
    box(1040, by + 500, 420, 50, "Passive buzzer", "#eeeeee")
    txt(1050, by + 538, "+ to D6 S through 100 ohm, - to header GND", 11)
    txt(bx + bw - 10, by + 524, "BUZZER D6", 11, "end")
    wire(bx + bw, by + 520, 1040, by + 525, "#555555", mx=1010)
    # joystick + button + OLED + LEDs (bottom left)
    box(60, 560, 330, 200, "Joystick + drop button", "#e6f2e6")
    for i, p in enumerate(["D23", "D25", "D27", "D29", "D31"]):
        y = 610 + i * 28
        txt(70, y + 4, f"{PINS[p][0].lower().replace('joy_', '')}: {p} ({PINS[p][2]})", 11)
        wire(390, y, bx, by + 570 + i * 16, "#2a6a2a", mx=440 + 10 * i, w=1.6)
    txt(70, 750, "switch commons and button to AUX-4 GND; internal pull-ups", 10)
    txt(bx + 10, by + 580, "AUX-4: D23 D25 D27 D29 D31 (joystick, button)", 11)
    box(1040, by + 570, 420, 70, "0.96 in OLED (SSD1306, I2C 0x3C)", "#eeeeee")
    txt(1050, by + 610, "SDA D20, SCL D21, VCC 5V, GND from the RAMPS I2C header", 11)
    txt(1050, by + 626, "check the module accepts 5 V (on-board regulator)", 11)
    txt(bx + bw - 10, by + 604, "I2C D20 SDA / D21 SCL", 11, "end")
    wire(bx + bw, by + 600, 1040, by + 600, "#1f5fbf", mx=1000)
    box(1040, by + 650, 420, 60, "WS2812B strip, 2 x 13 LEDs", "#eeeeee")
    txt(1050, by + 690, "DIN from D44 through 330 ohm; 5V and GND from the lever connectors", 11)
    txt(bx + bw - 10, by + 674, "LED_DATA D44 (AUX-2)", 11, "end")
    wire(bx + bw, by + 670, 1040, by + 670, "#1fa060", mx=990)
    # power chain
    py = 930
    box(20, py - 50, 170, 100, "12 V 5 A adapter", "#dddddd")
    txt(30, py + 12, "plug-in, 5.5 x 2.1 mm,", 11)
    txt(30, py + 28, "centre positive", 11)
    box(215, py - 50, 140, 100, "Panel DC jack", "#dddddd")
    box(380, py - 50, 140, 100, "Rocker switch", "#f6d0d0")
    box(545, py - 50, 190, 100, "12V lever connector", "#f6e1e1")
    txt(555, py + 12, "RAMPS 5A +, buck IN+", 11)
    box(760, py - 50, 170, 100, "RAMPS 5A input", "#e3f1f6")
    txt(770, py + 12, "drivers + Mega (D1)", 11)
    box(955, py - 50, 170, 100, "5 V buck (MP1584)", "#eeeeee")
    txt(965, py + 12, "set 5.0 V first", 11)
    box(1150, py - 50, 160, 100, "5V lever connector", "#f6e1e1")
    txt(1160, py + 12, "servo, LEDs, 1000 uF", 11)
    box(1330, py - 50, 150, 100, "GND lever connector", "#e0e0f6")
    txt(1340, py + 12, "jack -, RAMPS 5A -,", 11)
    txt(1340, py + 28, "buck IN-, LEDs, 1000 uF", 11)
    txt(1340, py + 44, "(buck OUT- stays free)", 11)
    for a, b in ((190, 215), (355, 380), (520, 545), (735, 760), (1125, 1150)):
        o.append(f'<path d="M{a},{py} H{b}" stroke="#c00000" stroke-width="3" fill="none"/>')
    o.append(f'<path d="M640,{py + 50} V{py + 70} H1040 V{py + 50}" stroke="#c00000" stroke-width="3" fill="none"/>')
    o.append(f'<path d="M845,{py - 50} V{by + bh}" stroke="#c00000" stroke-width="3" fill="none"/>')
    txt(20, py + 100, "18 AWG from the jack through the switch to the 12V lever connector and the RAMPS 5A input; 22 AWG on the "
        "5 V side. The Mega's USB 5 V never feeds the servo or the LEDs.", 12)
    txt(30, 36, "Desktop claw machine - wiring", 20)
    txt(30, 60, "Pin map is the single source for firmware-spec.md and the build guide (cad/wiring.py). No mains anywhere: "
        "a plug-in 12 V adapter only.", 12)
    o.append("</svg>")
    path = os.path.join(ROOT, "docs", "wiring.svg")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w").write("\n".join(o))
    print("wrote", path)


if __name__ == "__main__":
    svg()
    ok = True
    if os.path.exists(os.path.join(ROOT, "docs", "build-guide.md")):
        ok &= check_guide()
    if os.path.exists(os.path.join(ROOT, "docs", "firmware-spec.md")):
        ok &= check_spec()
    sys.exit(0 if ok else 1)
