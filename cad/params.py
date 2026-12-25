"""Every dimension of the desktop claw machine (mm). Builders may change the values marked (B).

Frame: x right, y back (away from the player), z up; origin on the table under the centre of the cabinet.
Bought-part dimensions cite docs/sources.md (S-ids). "assumed" = not on a maker drawing (docs/risks.md).
"""

# ---------------- fits (docs/design-rules.md) ----------------
SLIDE = 0.2            # sliding fit per side (boards, plates in pockets)
LOOSE = 0.3            # loose locating fit per side (nuts, covers)
MOVE_CLR = 1.0         # minimum clearance of anything that moves, checked by sampling its travel
M2_CLEAR = 2.4         # ISO 273 medium (S10)
M2_PILOT = 1.6         # self-tapping M2 / servo-kit screws into PLA (assumed, common practice)
M3_CLEAR = 3.4
M3_INSERT_HOLE = 4.0   # CNC Kitchen M3 insert pilot (S11)
M3_INSERT_L = 5.7
M3_INSERT_OD = 4.4     # stand-in knurl OD (melts into the 4.0 hole: declared fit)
M3_HEAD_D, M3_HEAD_H = 5.5, 3.0
M3_NUT_AF, M3_NUT_H = 5.5, 2.4
M2_HEAD_D, M2_HEAD_H = 3.8, 2.0
M2_NUT_AF, M2_NUT_H = 4.0, 1.6
M5_CLEAR = 5.5         # ISO 273 medium M5 (S10)
M5_HEAD_D, M5_HEAD_H = 8.5, 5.0
M5_CBORE = 9.5         # counterbore for an M5 socket head

# ---------------- 2020 frame (S20 Misumi HFS5-2020, slot 6, depth 6) ----------------
F = 20.0
HIN = 150.0            # inner faces of the posts / rails
HOUT = 170.0           # outer faces
POST_L = 400.0         # 4 posts (B: changes the cabinet height; rods and acrylic follow)
RAIL_L = 300.0         # 8 rails (top ring + bottom ring)
TOP_Z0, TOP_Z1 = POST_L - F, POST_L
BOT_Z1 = F
SLOT_W = 6.2           # slot opening
SLOT_LIP = 1.8         # lip thickness (assumed from the drawing, S20)
SLOT_CAV_W = 11.5      # cavity behind the lips
SLOT_DEPTH = 6.1       # face to core (S20: slot depth 6)
TNUT_L, TNUT_W, TNUT_BODY, TNUT_TONGUE_W, TNUT_T = 10.0, 9.6, 3.3, 5.8, 4.1   # M5 drop-in nut for slot 6 (S21; width = assumed roll-in envelope)
TNUT_HOLE = 4.2        # M5 minor diameter (thread engagement is a declared overlap)
M5_TIP_MIN, M5_TIP_MAX = 4.0, SLOT_DEPTH   # screw tip depth below the profile face: engages the nut, misses the core
# cast corner bracket 20 x 20 x 17 (assumed envelope, S22)
BRK_LEG, BRK_W, BRK_T, BRK_HOLE, BRK_HOLE_POS = 20.0, 17.0, 3.5, 5.3, 12.0

# ---------------- acrylic windows (12 x 12 in, 1/8 in) + skirts ----------------
ACR = 304.8
ACR_T = 3.0
ACR_Z0 = POST_L - ACR  # 95.2: sheets sit on the skirts' top edge
SKIRT_T = 3.0
SKIRT_H = 95.0
SKIRT_HALF = 170.0     # each face = two halves, centre joint at 0
CLIP_Z = (150.0, 340.0)
CLIP_W, CLIP_H, CLIP_T = 20.0, 16.0, 3.0
CLIP_SPACER_X, CLIP_COVER_X = 153.5, 143.0   # spacer inner edge / cover inner edge (|x|): 300 and 305 mm sheets

# ---------------- motion parts ----------------
ROD_D, ROD_L = 8.0, 300.0      # 4 x 8 mm hardened rods 300 mm
ROD_HOLE = 8.2                 # rod sockets (locating fit 0.1 per side)
ROD_END_PLAY = 1.0             # axial play at each rod end
LM_D, LM_L = 15.0, 24.0        # LM8UU (S13)
LM_BORE = 15.0                 # housing bore = bearing OD, bearing held by two zip ties (contact fit)
ZIP_W, ZIP_T = 4.0, 2.0        # zip-tie slot through the housing wall

# GT2 20T 5 mm bore pulley (S14): pitch 12.73, OD 12.22, flange 17.4, flange section 10.3, overall 15.875, hub 9.25
PUL_PD, PUL_OD, PUL_FL, PUL_FLW, PUL_L, PUL_HUB_D = 12.73, 12.22, 17.4, 10.3, 15.875, 9.25
# GT2 20T toothed idler, 3 mm bore, bearing inside (assumed envelope S15)
IDL_FL, IDL_W, IDL_BORE = 18.0, 8.5, 3.0
BELT_W, BELT_T = 6.0, 1.38     # GT2 6 mm belt; strip from r = OD/2 to OD/2 + BELT_T
BELT_R0 = PUL_OD / 2
BELT_R1 = PUL_OD / 2 + BELT_T

# NEMA 17 pancake 42 x 42 x 20.5 (S1: 17HS08-1004S)
NEMA = 42.3
NEMA_L = 20.5
NEMA_HOLE = 31.0
NEMA_BOSS_D, NEMA_BOSS_H = 22.0, 2.0
NEMA_SHAFT_D, NEMA_SHAFT_L = 5.0, 20.0
NEMA_THREAD_DEPTH = 2.5        # M3 holes 2.5 min deep (S1): screws engage <= 2.5
NEMA_BOSS_HOLE = 22.6

# ---------------- Y axis (two motors, rods at x = +-YR_X) ----------------
YR_X = 140.0
YR_Z = 352.0
PULLEY_X = 128.0               # |x| of the Y motor shaft / idler axis (vertical)
PULLEY_Y = 110.0               # |y|: motors at left-rear and right-front, idlers at left-front and right-rear
PLATE_Z0, PLATE_Z1 = TOP_Z1, TOP_Z1 + 5.0     # corner plates on top of the rails
Y_PUL_Z0 = PLATE_Z0 - 1.0 - PUL_L             # pulley hub up, 1 mm under the plate
Y_BELT_ZC = Y_PUL_Z0 + (PUL_FLW / 2)          # belt centre height (centre of the flange section)
YC_TRAVEL = (-87.0, 88.0)      # carriage centre y: front limit = Y home switch, rear limit = tower vs pulley
YFLAG_FWD = 2.3                # Y home flag reaches this far in front of the housing: switch trips at y_c = -87.0
                               # (Y clamp then 2.0 mm clear of the front-left idler; at -89.3 they overlapped)

# corner part rod sockets
HOLD_X0, HOLD_X1 = -HIN, -128.0               # (left side)
HOLD_Y0 = 131.0                               # inner face of the rod holder (|y|)
HOLD_YMAX_HI = 150.0                          # above z 359 (touches the end rail's inner face, clear of its bracket)
HOLD_YMAX_LO = 154.0                          # rod socket region below the brackets
HOLD_ZLO, HOLD_ZSPLIT = 343.0, 359.0

# Y carriage (left canonical)
YCAR_HOUSE = (-151.0, -129.0, -30.0, 30.0, 341.0, 363.0)   # x0,x1,y0,y1,z0,z1 relative y
YCAR_TOWER = (-140.0, -124.0, -12.0, 12.0, 363.0, 396.0)
YCAR_LOWER = (-153.0, -124.0, -30.0, 30.0, 320.0, 341.0)

# ---------------- X axis ----------------
XR_Z = 328.0
XR_DY = 22.0                   # X rods at y_c +- XR_DY
XB_DY = -12.0                  # X belt plane at y_c + XB_DY
XB_Z = 295.0                   # X pulley / idler axis height (axis along y)
XP_X = 118.0                   # |x| of X pulley (left carriage) and X idler (right carriage)
XC_TRAVEL = (-90.3, 94.0)      # X carriage centre x: left = X home switch, right = soft limit: the open finger B
                               # reaches x_c + 74.7, so 94 keeps it 1.3 mm inside the acrylic / skirt (x 170)
XCAR = (-22.0, 22.0, -32.0, 32.0, 318.0, 342.0)   # block, relative to (x_c, y_c)

# winch on the X carriage
WM_Y0 = -32.0                  # motor body y from WM_Y0 to WM_Y0 + NEMA_L (relative y)
WM_PLATE_T = 4.0
SPOOL_CORE_D = 20.0
SPOOL_FL_D = 32.0
STRING_DX = SPOOL_CORE_D / 2   # the string hangs at x_c + 10 (first layer)
STRING_DY = 3.0
ARM_L = 60.0                   # z-stop arm below the block bottom (flange 4 + tube 56; room for the compressed coil cord)
ARM_D = 10.0

# ---------------- claw (local: origin at the string knot on the hat, z down) ----------------
GEAR_M, GEAR_Z, GEAR_PA = 1.5, 18, 20.0   # 18 teeth: no undercut at 20 degrees
GEAR_BACKLASH = 0.2            # total, taken off the tooth thickness
GEAR_W = 10.0
GEAR_CX = 13.5                 # gear axes at x = -+13.5 (centre distance 27 = m z)
GEAR_CZ = -30.0
CLAW_GY = 8.0                  # gear plane centre y (relative to the string)
FINGER_OPEN_DEG = 45.0         # servo travel used: 0 = closed (tip gap FINGER_GAP), 45 = open
FINGER_GAP = 3.0
HAT_D, HAT_T = 36.0, 5.0
# MG90S (S5): body 22.5 x 12 x 22.7 (height assumed), tabs 32.5 long, hole spacing 27.5 (assumed), tab 2.5 thick
SV_L, SV_W, SV_H = 22.5, 12.0, 22.7
SV_TAB_L, SV_TAB_T, SV_TAB_TOP = 32.5, 2.5, 21.0
SV_HOLE_SP, SV_HOLE_D = 27.5, 2.0
SV_SHAFT_OFF = 5.9             # shaft from the body end (assumed)
SV_TOWER_H = 4.0               # body top to spline top (assumed)

# claw positions
CLAW_HOME_TOP = XCAR[4] - ARM_L - 1.5          # hat top at home: lever pressed to its operating point
CLAW_MIN_TIP_Z = 2.0                           # lowest finger tip (table at 0)

# ---------------- prize chute (front-left inside) ----------------
CH_X0, CH_X1 = -148.0, -58.0
CH_Y0, CH_Y1 = -148.0, -58.0
CH_TOP = 112.0
CH_WALL = 2.4
CH_TONGUE_X = (-128.0, -60.0)  # outer x of the tongue walls (clear of the bottom bracket at x < -130)
CH_TONGUE_Y0 = -196.0
CH_RAMP_Z_BACK = 64.0
CH_FLOOR_T = 3.0
BEAM_Y = -184.0                # IR break beam across the tongue, outside the skirt
BEAM_Z = 32.0
DOOR = (-130.0, -58.0, 19.5, 82.0)            # skirt opening x0,x1,z0,z1
CH_TONGUE_TOP = 80.0
CH_FRONT_Z0 = 80.0             # front wall above the exit

# ---------------- console (front right, outside) ----------------
CON = (10.0, 170.0, -283.0, -173.0, 0.0, 95.0)
CON_WALL = 2.4
CON_TOP_T = 4.0
CON_BASE_T = 5.0
JOY_XY = (62.0, -228.0)
JOY_HOLE = 24.0                # Sanwa JLF shaft hole (S16)
JOY_PLATE = (95.0, 53.0, 1.6)  # S16
JOY_SLOTS = (42.0, 20.0)       # slot centres +-42, +-20 (S16)
BTN_XY = (135.0, -228.0)
BTN_HOLE = 30.1                # 30 mm arcade button (S17: hole 30 +-0.1; printed holes come out small)
BTN_CBORE_D, BTN_PANEL = 40.0, 2.8   # panel left under a 30 mm snap-in button: 2.8 fits every published range
                                     # (S17: Seimitsu 1.2-3.0, Sanwa <= 3.9, Sanwa-type clones 2.4-4.2)
OLED_XY = (135.0, -195.0)
OLED_PCB = (27.3, 27.8, 1.6)   # assumed generic 0.96 in module
OLED_HOLES = (11.65, 11.9)     # assumed, slotted bosses
OLED_WIN = (24.0, 13.0)
MEGA_ORIGIN = (19.3, -270.0)   # board corner (USB end) in the console
MEGA = (101.6, 53.34, 1.6)     # S4
MEGA_HOLES = ((15.24, 50.8), (66.04, 7.62), (66.04, 35.56), (96.52, 2.54))   # S4a (4 of 6 used)
MEGA_STANDOFF = 6.0
RAMPS_H = 36.0                 # envelope above the Mega PCB with drivers + heatsinks (assumed)
DCJACK_HOLE = 12.0             # DC-022 class panel jack (pitfall: 11.5-12 mm)
DCJACK_YZ = (-262.0, 30.0)
ROCKER_CUT = (9.1, 14.0)       # KCD11 (S8)
ROCKER_YZ = (-238.0, 30.0)
USB_CUT = (13.0, 12.5)         # wall opening for the Mega USB-B

# ---------------- LED strip (WS2812B 60/m, 10 mm) ----------------
LED_X = 110.0                  # strip from -110 to +110 on the front and back top rails' inner faces
LED_W, LED_T = 10.0, 2.2

# ---------------- printing / estimates (docs/design-rules.md) ----------------
PLA_DENSITY = 1.24
PERIMETER_T = 1.2
INFILL = 0.30
FLOW_MM3_S = 8.0

# claw height limits (firmware-spec Z_LOW / Z_SAFE_CHUTE; checked by sampling in checks/geometry_check.py)
FINGER_DROP = 101.0                                  # hat top to finger tips (closed)
CLAW_LOW_TOP = BOT_Z1 + 6.0 + FINGER_DROP            # lowest hat top over the play floor: tips 6 mm above rail top
CHUTE_CLEAR_TOP = CH_TOP + 3.0 + FINGER_DROP         # lowest hat top while any finger is over the chute
# claw footprint around the string with the fingers fully open (x0, x1, y0, y1; measured from the CAD:
# footprint probe: finger A -58.98, finger B +63.48, body -20.68, gear-axle screw head +25.62, plus
# ~1 mm margin). Firmware rule Z_SAFE_CHUTE: while this rectangle overlaps the chute opening the hat stays at or
# above CHUTE_CLEAR_TOP.
CLAW_FOOT = (-60.0, 66.0, -22.0, 27.0)
