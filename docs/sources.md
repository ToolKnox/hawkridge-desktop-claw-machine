# Sources for bought-part dimensions and rules

Hawkridge keeps saved copies of these pages with SHA-256 sums (fetched 2026-12-24). Only bought parts and rules are taken from these; every printed part, the firmware spec
and the wiring are our own. The comparable builds in SCOUT.md were not opened for geometry, code or text. No file
from these sources is shipped with the project.

| Id | What we use | Source (page) | File, sha256 (first 12) |
|---|---|---|---|
| S1 | Pancake NEMA 17 17HS08-1004S: 42.3 x 42.3 x 20.5 mm body, 31 mm M3 hole square, M3 holes 2.5 mm deep min, 22 mm boss x 2, 5 mm shaft x 20, 1.8 deg, 1.0 A/phase | StepperOnline drawing, https://www.omc-stepperonline.com/download/17HS08-1004S.pdf (p. 1) | stepperonline-17HS08-1004S.pdf, dcda644b87e8 |
| S2 | RAMPS 1.4 pin defines (X 54/55/38, Y 60/61/56, Z 46/48/62, E0 26/28/24, endstops 3/2/14/15/18/19), servo header D11/D6/D5/D4, AUX-2/AUX-4 pins, I2C header 20/21, 5A input powers drivers and the Mega through D1, servo-header 5 V is a separate pin | RepRap wiki, https://reprap.org/wiki/RAMPS_1.4 ("RAMPS 1.4 test code", "Power for the Arduino Mega board") + connector diagram | ramps-1.4-reprap-wiki.html, 9560f61ffbce ; ramps-Arduinomega1-4connectors.png, a9fd913baf25 |
| S3 | RAMPS 1.4 schematic and endstop wiring picture (S, -, + order) | same wiki page | ramps-RAMPS1.4schematic.png, 968a94723b86 ; ramps-Rampsv14_wiring_endstop_w_details.png, 19d8ced3a4c3 |
| S4 | Arduino Mega 2560 Rev3: board 101.6 x 53.34 mm | https://docs.arduino.cc/resources/datasheets/A000067-datasheet.pdf (mechanical page) | arduino-mega-2560-rev3-datasheet.pdf, 09ec44981680 |
| S4a | Mega mounting-hole coordinates (15.24/50.8, 66.04/7.62, 66.04/35.56, 96.52/2.54 used) | kapycad hole table (secondary) | arduino-mega-holes-kapycad.html, eeb6f64c67e7 |
| S5 | MG90S servo: body 22.5 x 12 mm, ears 32.5 mm long, 2.5 mm thick at 21 mm, 4.8-6 V, 1.5 ms middle (O9 S27a) | Tower Pro datasheet copy, https://www.electronicoscaldas.com/datasheet/MG90S_Tower-Pro.pdf (p. 1-2) | towerpro-mg90s-datasheet.pdf, f9ab7305ef54 |
| S6 | Omron SS-5GL lever microswitch: body 19.8 x 10.2 x 6.4, holes 2.35 at 5.1/14.6, SPDT (COM/NO/NC) | https://omronfs.omron.com/en_US/ecb/products/pdf/en-ss.pdf (dimensions, ordering table) | omron-ss-microswitch.pdf, b7c3cc9e838c |
| S7 | IR break beam 5 mm (Adafruit 2168): 20 x 10 x 8 mm halves, 3.3-5.5 V, emitter 20 mA at 5 V, open-collector receiver (pull-up needed), < 2 ms, about 50 cm | https://www.adafruit.com/product/2168 (technical details) | adafruit-2168-ir-break-beam-5mm.html, 59ecd48084b4 |
| S8 | KCD11 mini rocker: cut-out 9-9.1 x 13.7-14 mm (secondary; O2 copy) | https://grabcad.com/library/rocker-switch-kcd1-11-2pin-15mm-x-10-5mm-1 | kcd1-11-grabcad.html, 8db1e0630a3e |
| S9 | WS2812B: 5 V, about 60 mA per pixel at full white, data timing | https://cdn-shop.adafruit.com/datasheets/WS2812B.pdf | ws2812b-datasheet.pdf, 670517e400d0 |
| S10 | ISO 273 clearance holes M2 2.4, M3 3.4, M5 5.5 (medium) (O2 copy) | https://kernelcad.com/blog/metric-clearance-holes/ | iso273-kernelcad.html, 42f10bec1159 |
| S11 | M3 heat-set insert pilot hole 4.0 mm (O2 copy) | CNC Kitchen, https://www.cnckitchen.com/blog/are-our-heat-set-insert-datasheets-wrong | cnckitchen-insert-holes.html, 0562c87968f9 |
| S12 | A4988: STEP high/low >= 1 us, DIR setup 200 ns (timing table); Pololu carrier: I_max = VREF / (8 x R_CS), R_CS 0.068 ohm since 2017 | Allegro datasheet, https://www.pololu.com/file/0J450/a4988_DMOS_microstepping_driver_with_translator.pdf ; https://www.pololu.com/product/1182 | a4988-allegro-datasheet.pdf, c7341f95ab7d ; a4988-pololu.html, 6252fa4eee7d |
| S13 | LM8UU: 8 mm bore, 15 mm OD, 24 mm long | https://iskbearing.com/product-details/lm8uu | lm8uu-iskbearing.html, 669919c995ca |
| S14 | GT2 20T 5 mm bore pulley: pitch dia 12.73, OD 12.22, flange 17.4, overall 15.875, hub 9.25 | https://communitycad.dev/models/20t-5-timing-pulley-gt2-2260 | gt2-20t-5-pulley-communitycad.html, 7067b1d5ea7e |
| S16 | Japanese-style arcade joystick mounting plate: 95 x 53 x 1.6 mm, slots at +-42 / +-20 mm, 24 mm shaft hole | Focus Attack plate measurement picture | sanwa-jlf-p1-measure-focusattack.jpg, fce870c6f652 |
| S17 | 30 mm snap-in arcade button: hole 30 +-0.1, panel 1.2-3.0 (Seimitsu PS-14-G drawing), <= 3.9 (Sanwa OBSF-30), 2.4-4.2 (clone clips, secondary) (O10 copies) | https://seimitsu.co.jp/ (PS-14-G drawing p. 1) ; https://sanwa-d.shop/shopdetail/000000000109/ ; https://pactotech.com/support/builders | seimitsu-ps-14-g.pdf, 590a35cc5e4c ; sanwa-obsf-30.html, 60722211de08 ; pactotech-builders.html, 099aa924f5e4 |
| S18 | MP1584EN buck module: 4.5-28 V in, 0.8-20 V out, 3 A max, 22 x 17 x 4 mm (O2 copy) | https://www.electrodragon.com/product/tiny-dc-buck-adj-module-mp1584en/ | mp1584en-module-electrodragon.html, f6943b538c01 |
| S20 | 2020 profile, slot 6: 20 x 20, slot opening 6.2, slot depth 6 | Misumi HFS5-2020 catalogue page, https://us.misumi-ec.com/pdf/fa/2019/2019_US_2686.pdf ; framing support PDF | misumi-hfs5-2020-catalog.pdf, 65fe688af21e ; misumi-framing-support-hfs5.pdf, 29332d0f08e6 |
| S21 | M5 drop-in T-nut for slot 6 (HNTT5 class): length 10, thread M5 | https://sg.misumi-ec.com/pdf/fa/2013/p1871.pdf | misumi-nuts-hntt5-p1871.pdf, ea8b784a8e0a |
| S22 | Cast corner bracket for 2020 (20 x 20 x 17 class) | https://jp.misumi-ec.com/archive/pdf/fa/2014/14-40.pdf | misumi-brackets-14-40.pdf, 40a036877e73 |

Assumed, not from a maker drawing (marked assumed in `cad/params.py`, listed in `docs/risks.md`): the GT2 20T
toothed idler envelope (S15: 18 mm flange, 8.5 mm wide, 3 mm bore); the T-nut width 9.6 (roll-in envelope); the slot
lip 1.8 mm; the corner bracket envelope and hole position; MG90S case height (22.7), ear hole spacing (27.5) and
shaft offset (5.9); the single-arm horn shape and hole radii; the microswitch lever positions (free 3.0, operating
1.5 mm above the body); the 0.96 in OLED module size and hole spacing; the RAMPS + drivers height (36 mm); the DC jack
panel hole (12 mm, DC-022 class) and the rocker body; bought-part masses other than the servo.
