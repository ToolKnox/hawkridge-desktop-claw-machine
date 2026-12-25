# Risks: what only a real build can show (O3 desktop-claw-machine)

Designed and simulated, not yet printed or built. Each item says what the design does about it and what to check on
the first build. Ids are referenced from the build guide's "what to check on your first build" list.

| Id | Risk | What the design does | Check on the first build |
|---|---|---|---|
| R1 | Belts are not modelled, so their paths are not proven free of the printed parts | pulleys and idlers placed from S14 with flanges 1 mm under the plates; belt clamps on the carriage towers | run each carriage by hand over its whole travel with the belts on before powering; look for rubbing on the corner parts and the X idler cheeks |
| R2 | Y racking: two Y motors run in lockstep from two drivers; a lost step on one side skews the X gantry | same step edge for both, same EN, homing on one side only (Y-) | square the gantry by hand before homing (both carriages against the front corner parts), watch for skew after long play; a second Y switch is a possible upgrade |
| R3 | Rods in printed sockets (8.2 mm) and LM8UU in 15.0 mm contact bores depend on printer accuracy | contact fit + zip ties; sockets are blind, both ends captured | rods must slide in by hand pressure; bearings must not rock; ream or sand the bore if tight |
| R4 | Claw grip on real prizes (two curved fingers, MG90S torque about 1.8 kg.cm at 4.8 V) | grip and carry angles are settings; soft prizes 40-60 mm assumed | try typical prizes; tune `grip_alpha`, `carry_alpha`; add rubber bands or TPU pads on the fingers if they slip |
| R5 | A disabled winch may let the claw sink (spool back-drive under 104 g x 10 mm) | firmware keeps the winch enabled while the claw hangs; Z switch re-homes on every game | check the claw holds when powered; watch the A4988 heatsink temperature in long idle |
| R6 | String winding: one layer assumed (about 2.1 turns paid out on a 20 mm core) | `w_steps_mm` setting; Z switch at the top on every lift | measure the real drop depth with `zdown 100`, correct `w_steps_mm` |
| R7 | Wires to the moving carriages (X motor on the left Y carriage, winch + Z switch on the X carriage, servo on the claw) are not modelled | the guide routes a service loop from the top rail and a coiled cord around the z-stop arm to the claw | route and tie the loops before the first homing; run the full travel slowly and watch that no wire catches |
| R8 | Open finger B reaches x_c + 74.7 mm; the soft limit 94.0 keeps 1.3 mm to the right acrylic/skirt | soft limit from the sampled check, firmware clamps every target | after homing, `move 93.5 0` then `claw 45` and look at the right window |
| R9 | Prize may hit the chute rim: drop point 22 mm inside the chute's x edge and 26 mm inside its y edge | drop at the home corner, open 45 deg | test drops with several prizes; a wider chute mouth is a parameter (`CH_X1`, `CH_Y1`) |
| R10 | Joystick and button parts differ between sellers (plate, shaft length, harness order) | plate slots from S16, firmware swap/invert settings, 2.8 mm button panel | `joy` console command shows each direction; set `joy_swap_xy`/`joy_inv_*` |
| R11 | Assumed envelopes (idler, T-nut width, bracket, MG90S case height and ear holes, horn shape, OLED module, DC jack hole) | listed in sources.md; generous clearances where possible | test-fit the claw servo, the horn and the OLED before printing the whole set |
| R12 | Large flat parts (console shell 160 x 110 x 95, skirts 170 x 95, chute) may warp | 3 mm skirts flat on the bed; brim advised in the guide | print the console shell first with a brim |
| R13 | A4988 current: pancake motors are 1.0 A/phase; clone drivers have different sense resistors (0.05, 0.068 or 0.1 ohm) | guide gives VREF for each R_CS at 0.7 A (S12) | read the sense resistor value before setting VREF |
| R14 | Mega 5 V regulator: the OLED, beam and logic run from the Mega; the servo and LEDs run from the buck | wiring keeps the servo off the RAMPS servo-header 5 V | check the Mega regulator is not hot after 10 min of attract mode |
| R15 | Print time and filament are volume estimates, not slicer output | stated settings in design-rules.md | slice before buying filament |
