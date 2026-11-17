# Independent pre-order review: qrng-dongle rev A

## Re-review of 3f2ffae (2026-11-17)

**Verdict: No blocking issues found.** Both earlier MAJOR findings and all six MINOR findings are fixed in the generated board, netlist and fab files. The new circuitry checks out against the datasheets. New findings: 1 MINOR, 5 NOTE.

**Is it reasonable to order 5 boards with 2 assembled? Yes**, provided the order-time checklist below is worked through before paying. What remains cannot be settled from files: JLCPCB's part orientations, the CH32V307 lot code, and the fit of a real camera module.

How it was checked: ERC/DRC re-run on a scratch copy of 3f2ffae (0 ERC; 1 DRC warning, the known J1 footprint edit; 0 unconnected; 0 parity). Gerbers, drill, position file, BOM, CPL and `cpl_rotations.txt` regenerated and compared with `fab/`: identical apart from timestamps; the zip equals `fab/gerber/`. Zones refilled: unchanged. Board re-dumped with pcbnew and re-measured with my own scripts, not the designers' `check_usb.py`.

### Status of the earlier findings

| ID | Status | Evidence |
|---|---|---|
| M1 USB D- side branch | **fixed** | `/USB_DP` 16.87 mm, `/USB_DM` 17.20 mm, every segment 0.2 mm and locked. Each net is one through path plus the unavoidable 4 mm link to its second connector pad (one short B.Cu hop, 2 vias each). U5 pad 4-3 and 6-1 links are now explicit copper. No inner-layer tracks on In1; In1 is one unbroken GND fill under the pair. |
| M2 CPL rotations | **fixed in the file; preview still required** | Offsets applied: LQFP +270, SOT-23 family +180, HRO USB-C +180. By my own reasoning I believe no row is wrong. Unconfirmed rows: SOT-23 family (public tables disagree; +180 matches my experience), J2 and the LEDs (no reference). |
| m1 U2 load | **fixed** | U3.1, U4.1 on `/VBUS` in netlist and board. U2 now carries about 60-100 mA: 0.10-0.20 W. |
| m2 DVDD 1.2 V | **fixed, see N1** | U4 = AP2127K-ADJTRG1, nominal 1.318 V. |
| m3 tracks under USB-C shell | **fixed** | No F.Cu track and no via of any net inside x -0.5..6.4, y 8.5..17.5. |
| m4 silkscreen size | **fixed** | All 12 silk texts and 6 visible designators are 1.0 mm / 0.15 mm. |
| m5 U4 input capacitor | **fixed** | C22 (1 uF, VBUS) 1.5 mm from U4 pin 1; C3 now on VBUS at U3. |
| m6 LED range | **fixed by redesign, see N2** | Q1 emitter-resistor current sink, LED from VBUS. |
| n1 DVP_D5 lot | open by nature | Check the lot code on delivery. |
| n2-n8 | as the designers state | n3 and n5 are documentation changes; n6 not checkable (renders are git-ignored). |

### New findings

**N1 (MINOR) DVDD worst case sits on the sensor's upper limit.**
- Divider is the right way round: R17 3.3k from +1V3 to FB, R18 5.1k from FB to GND; Vout = 0.8 V x (1 + 3.3/5.1) = 1.318 V.
- AP2127 datasheet (DS36478 rev 7-2): VREF 0.784 / 0.800 / 0.816 V. With 1 % resistors: 1.281 / 1.318 / 1.355 V. Line regulation adds up to 5 mV (typ 0.5 mV), so the extreme corner is 1.360 V against the OV2640 maximum of 1.36 V. The low side has 41 mV of margin.
- Their claim holds: among JLCPCB basic 0402 values (as listed by the jlcsearch mirror) no two-resistor pair is closer to 1.300 V, and 7.5k is not basic.
- Better centring with basic values already on the BOM: make the top resistor 4.7k in parallel with 10k (3.197k) over 5.1k: 1.3015 V nominal, 1.265-1.338 V. One extra 0402.
- Confidence 85 %. Acceptable for a prototype as it is.

**N2 (NOTE) LED sink: correct, with a duty ceiling the firmware must respect.**
- Pinout: MMBT3904 (JSCJ, C20526, basic) SOT-23 1 = B, 2 = E, 3 = C; netlist has B = LED_F2, E = LED_E, C = LED_K; D1 pad 1 (cathode) = LED_K, pad 2 = VBUS; R14 10k emitter to GND; R15 1k emitter to LED_HI. Topology is as described.
- I = (3.3 V x duty - Vbe) / 10k: starts near 15 % duty, 81 nA per 12-bit step.
- Q1 saturates once the emitter reaches VBUS - Vf - 0.1 V: about 110 uA at the worst case (VBUS 4.4 V, Vf 3.1 V), about 210 uA typically. Above that the current depends on Vf again. With LED_HI low the range is 11 times larger (about 1.2-2.3 mA).
- Reset and boot: PB0 and PB1 float, the filter capacitors sit at 0 V, so the LED is off. There is no base pull-down, so an unprogrammed board may show a faint glow from pin and collector leakage. Harmless.
- LED_HI driven high turns the LED off (emitter at 3.0 V, reverse Vbe 3 V, limit 6 V).

**N3 (NOTE) VBUS trunk on In2 is sound.**
- 0.4 mm locked track from (10.6, 1.9) along the top edge, down the right edge and back along the bottom edge to U4, with taps to U3 and D1. Centre 0.7 mm from the outline, so 0.5 mm copper-to-edge (JLCPCB minimum 0.2 mm); 1.9 mm from the cap-hole centres (rule 1.6 mm); 0.3 mm from the nearest other-net via.
- The 3V3 fill is still a single outline; only the strips outside the trunk are gone. 0 unconnected after refill, so no 3V3 pad or via is isolated.
- It does not pass under the USB pair or the crystal. F.Cu is shielded from it by the In1 ground plane; only 4 mm of CAM_PWR_EN on B.Cu runs beside it.
- 102 mm to U4: about 0.25 ohm if the inner copper is 0.5 oz, about 15-20 mV at 60-100 mA. Fine.

**N4 (NOTE) U3/U4 from VBUS: no hazard found.**
- Limits: ME6211 6.0 V operating / 6.5 V absolute; AP2127 2.5-6.0 V operating / 6.5 V absolute. Dissipation U3 about 0.09 W, U4 0.11-0.22 W (250 C/W, so up to about +55 C at the sensor's 60 mA maximum).
- Enables: ME6211 on above 1.0 V, AP2127 on above 1.5 V (active high, 3 Mohm pull-down), both satisfied by a 3.3 V GPIO or R3. R3 pulls to +3V3 and PC5 is powered from +3V3, so AVDD/DVDD cannot lead DOVDD. AP2127 discharges its output when disabled.
- VBUS capacitance: 4.7 + 1 + 1 = 6.7 uF nominal, under the 10 uF limit.
- Usual caveat: three regulators with a 6.5 V limit now sit directly on VBUS; a hot-plug overshoot is absorbed only by the ceramics and U5.

**N5 (NOTE) AP2127 details.** Pinout 1 VIN, 2 GND, 3 EN, 4 ADJ, 5 VOUT matches the netlist and the SOT-23-5 footprint. R18 = 5.1k is at the bottom of the datasheet's 5k-200k range for the low-side resistor. Feed-forward C23 10 nF gives 4.8 kHz, inside the recommended 0.7-15 kHz. Output and input capacitors 1 uF as required. Regulation is specified from 1 mA load; the divider alone draws 0.16 mA, so with no module fitted the rail may read slightly high.

**N6 (NOTE) Placement changes.** No courtyard or silkscreen DRC items; no pad, via or track inside the cap landing ring or within the hole keep-outs; D1 is still the only part in the cavity. New parts Q1, R14, R15 sit left of H3; R17, R18, C23 right of U4, all outside the ring.

### BOM and CPL
- 53 designators in the BOM, 53 rows in the CPL, identical sets, and identical to the board's assembled footprints.
- New parts: U4 C96343 AP2127K-ADJTRG1 SOT-23-5 (Extended, about 16 000 in stock); Q1 C20526 MMBT3904 SOT-23 (Basic); C23 C15195 10 nF 50 V X7R 0402 (Basic); R17 C25890, R18 C25905, C22 C52923 (Basic, already used). Extended parts: still 8.

### Order-time checklist (before paying)
Board seen from the top, USB-C on the left.

1. **Layer order** in JLCPCB's Gerber viewer: L1 `F_Cu`, L2 `In1_Cu` (solid ground), L3 `In2_Cu` (3V3 plane with the thin VBUS track round three edges), L4 `B_Cu`. Board 72 x 26 mm, 4 layers, 1.6 mm, standard stackup, vias tented.
2. **Drill:** four plated slots for the USB-C shell, two 0.65 mm and four 2.2 mm non-plated holes.
3. **Assembly:** top side only, 2 boards, "confirm parts placement" on.
4. **Placement preview, each of these:**
   - U1: pin-1 dot at the lower-left corner (towards the BOOT button).
   - U2, U3, U4: the three-pin side faces left, pin 1 upper-left.
   - U5: the three-pin side faces right (towards U1), pin 1 lower-right.
   - Q1: two pins on the left, single pin on the right.
   - J1: mouth over the left board edge, signal pads towards U5.
   - J2: solder tails on the left (towards U1), latch and cable opening on the right.
   - D1: cathode on the lower pad. D2: cathode on the left pad.
   - Y1 and SW1: sitting square on their pads.
5. **Parts:** every BOM line matched to the stated LCSC number, in stock, no substitutions. Look specifically at C2943979 (CH32V307VCT6), C96343 (must be the ADJ version), C262567 (FPC), C165948 (USB-C), C2973805 (crystal).
6. **On delivery:** CH32V307 lot code (n1), and the "1"/"24" marks on the back of the camera tail before plugging it in.

---

## First review (ebb6940, 2026-11-16)

**Verdict at that time: No blocking issues found.** Two MAJOR findings (M1, M2) should be fixed before the order is placed; neither needs hardware to fix.

Reviewed: `main` at 3b2e9b7, 2026-11-16. Reviewer did not design the board. Nothing in the design, generators or `fab/` was changed.

Counts: BLOCKER 0, MAJOR 2, MINOR 6, NOTE 8.

How it was checked: ERC/DRC re-run with KiCad 9.0.2 on a copy of HEAD (same result as `reports/`: 0 ERC, 1 DRC warning, 0 unconnected, 0 parity); Gerbers, drill and position files regenerated from the board and compared with `fab/` (identical apart from timestamps; the zip equals `fab/gerber/`); zones refilled (unchanged); the board dumped with the pcbnew API and analysed with scripts; pin tables read from the WCH datasheet (CH32V303/305/307/317 DS V3.9), the official EVT schematic (CH32V307V-R1) and EVT manual V1.9, OmniVision OV2640 datasheet v2.2, the LCSC datasheets of the exact parts, and JLCPCB's capability pages.

---

## Findings, most severe first

### M1 (MAJOR) USB D- carries a 23 mm autorouted side branch; D+ does not
- **What:** the hand-placed pair ends at U5 pads 4 (D-) and 6 (D+) and restarts at pads 3 and 1. `usb_routes()` (`gen/gen_pcb.py:314-368`) never links pad 4 to pad 3 or pad 6 to pad 1. The autorouter closed D+ with a 2.3 mm link under U5. For D- that path is blocked by a VBUS track under U5 ((12.23, 11.22)-(12.23, 12.42)), so the router joined U5.3 to J1.B7 the long way: 0.15 mm, 22.8 mm, from (13.54, 12.05) up to (12.67, 6.08), **between the pad rows of U2**, around to (9.80, 3.06), diagonally to (4.62, 8.25), then **under the USB-C shell** to pad B7 (board coordinates, mm).
- **Evidence:** track dump of `/USB_DM` in `qrng-dongle.kicad_pcb`: 39.3 mm of copper against 15.6 mm for `/USB_DP`. STATUS.md:63 and :96 and REPORT.md:366-367 say the pair is hand-placed, 0.2 mm, about 13 mm; that is not what is in the Gerbers.
- **Effect:** D- has two parallel paths (through the USBLC6's internally joined pins 4/3, and round the detour), about 2 pF more capacitance than D+, a run beside VBUS under the 3.3 V regulator, and a run under the connector shell. USB 2.0 asks for D+/D- matched within about 1 pF. High-speed may still enumerate on a short cable, but the eye and the EMI margin are degraded for no reason.
- **Confidence:** facts 95 %; that it causes visible HS trouble, about 40 %.
- **Fix:** in `usb_routes()` add locked 0.2 mm links pad 4 to pad 3 and pad 6 to pad 1 under U5; move the VBUS feed to U5.5 so it does not cross between them; add a check that fails the build if `/USB_DP` or `/USB_DM` contains any unlocked track.

### M2 (MAJOR) CPL rotations are raw KiCad angles; six parts are expected to be wrong at JLCPCB
- **What:** `gen/gen_fab.py` copies KiCad's rotation. JLCPCB's part library uses different zero orientations for several packages.
- **Evidence:** `fab/cpl_jlcpcb.csv` against the public correction table `cpl_rotations_db.csv` (matthewlai/JLCKicadTools, also used by Bouni/kicad-jlcpcb-tools) and bennymeg/Fabrication-Toolkit `transformations.csv`:

| Ref | Package | CPL now | Table says | Likely needed |
|---|---|---|---|---|
| U1 | LQFP-100 | 90 | `^LQFP-` +270 | 0 |
| U2, U3, U4 | SOT-23-5 | 0 | `^SOT-23` +180 (one table), -90 (the other) | 180 or 270: the tables disagree |
| U5 | SOT-23-6 | 180 | same | 0 or 90 |
| J1 | HRO TYPE-C-31-M-12 | -90 | +180 | 90 |
| J2, D1, D2 | FPC, 0603 LED | 90, 90, 0 | no entry | unknown: check pin 1 / cathode |
| Y1, SW1 | 3225-4, TS-1187A | 0, 0 | no entry | safe: both are electrically symmetric under 180 degrees |

- **Effect:** if the file is accepted as it stands, U1 goes on a quarter turn off and the board is dead. JLCPCB's engineers often correct obvious cases, but that is not guaranteed.
- **Confidence:** 80 % that U1, U2-U5 and J1 show wrong in the preview without correction.
- **Fix:** apply the corrections in `gen_fab.py`, then confirm every part in the table in JLCPCB's placement preview before paying. Write J1's angle as a positive number.

### m1 (MINOR) U2 carries the whole board load in a SOT-23-5
- **What:** U3 and U4 are fed from +3V3 (`gen/design.py:171-174`), so MCU, USB PHY and all three sensor rails pass through U2 with 1.7-1.95 V across it.
- **Evidence:** OV2640 v2.2 Table 6: analog 30-40 mA, core 30-60 mA, I/O 6-15 mA. CH32V307 DS Table 4-6: 22 mA at 144 MHz with peripherals on; the HS PHY current is not specified. ME6211 datasheet: SOT-23-5 dissipation 300 mW.
- **Effect:** roughly 110-165 mA, so 0.19-0.32 W: at or over the package rating, worse under heat-shrink or a cap.
- **Confidence:** 60 % (PHY current is an estimate).
- **Fix:** feed U3 and U4 from VBUS (ME6211 takes 6 V), which takes about 70-100 mA off U2; or use a larger 3.3 V regulator.

### m2 (MINOR) Sensor core supply is 1.2 V; the datasheet minimum is 1.24 V
- **Evidence:** OV2640 v2.2 Key Specifications "Core 1.3VDC +/- 5%", Table 6 VDD-D 1.24 / 1.3 / 1.36 V; the revision history records the change from 1.2 V to 1.3 V. REPORT.md:358 says the datasheet gives "1.2 V +5%", which is not what v2.2 (the version it cites) says.
- **Effect:** ESP32-CAM and Tokay-Lite also run these modules at 1.2 V, so it works in practice, but it is out of specification and this design depends on sensor noise behaviour.
- **Confidence:** 90 % on the facts.
- **Fix:** a 1.3 V regulator for U4, or accept knowingly.

### m3 (MINOR) Signal tracks on the top layer under the USB-C metal shell
- **Evidence:** `/CC1` (4.95, 8.39)-(6.23, 11.75) and `/USB_DM` (4.62, 8.25)-(6.21, 12.25) on F.Cu inside the shell outline (x -0.5..6.8, y 8.5..17.5), between the shell legs.
- **Effect:** only solder mask separates them from the grounded shell. A CC1 short to the shell stops the host supplying VBUS in one plug orientation.
- **Confidence:** 90 % on the facts; low probability per board.
- **Fix:** F.Cu track keep-out under J1 (M1's fix removes the D- part).

### m4 (MINOR) Silkscreen text is below JLCPCB's minimum
- **Evidence:** all silk text is 0.8 mm high with 0.12 mm strokes (`gen/gen_pcb.py:174-175, 261-262, 283-289`). JLCPCB capabilities page: minimum height 1.0 mm, minimum line 0.15 mm.
- **Effect:** designators and the DIO/CLK/RST/TX/RX pad labels may print broken.
- **Confidence:** 85 %.
- **Fix:** 1.0 mm / 0.15 mm.

### m5 (MINOR) U4 has no input capacitor nearby
- **Evidence:** nearest +3V3 capacitor to U4 pin 1 is C8 (100 nF) at 17.8 mm; C3, labelled "U3/U4 input" (`gen/design.py:177`), is at U3 on the opposite board edge. ME6211 datasheet asks for 1 uF at the input.
- **Confidence:** 90 % on the facts; the 3V3 plane makes a real problem unlikely.
- **Fix:** add 1 uF at U4 pin 1.

### m6 (MINOR) White LED from a 3.3 V rail leaves little control range
- **Evidence:** KT-0603W Vf 2.6-3.1 V at 5 mA (Kento datasheet). Fine path is 4.7k + 4.7k + 1k (`gen/design.py:211-215`), so current is (3.3 V x duty - Vf) / 10.4k: nothing below about 75-80 % duty, at most about 70 uA, and it scales with the rail minus Vf (a 1 % rail change moves the light by several percent). LED_HI adds at most about 0.2 mA through 3.3k.
- **Effect:** probably enough light for long exposures, not shown by the documents; coarse resolution near the top of the PWM range.
- **Confidence:** 60 %.
- **Fix:** a red or amber LED (lower Vf), or lower resistor values; decide after a bench test with a real module.

### Notes
- **n1 DVP_D5 on PB3 depends on the chip lot.** Datasheet V3.9 Table 3-1 note 8 confirms the claim: D5 moves from PB6 to PB3 automatically when DVPEN = 1, USBHSEN = 1 and RB_UC_RST_SIE = 0, only for lots whose fifth-from-last digit is above 1 or sixth-from-last is not 0. The lot cannot be chosen at JLCPCB and the board has no fallback.
- **n2 Crystal.** YXC part: ESR 150 ohm max; WCH recommends at most 80 ohm (Table 4-12 note 1). Oscillator gm 17 mA/V gives roughly 50 times the critical gain, so start-up should be fine. 20 pF load capacitors on a 12 pF crystal pull it a few tens of ppm low; harmless for USB.
- **n3 Programming over USB works, contrary to REPORT.md:395.** EVT manual V1.9 section 5: the ROM loader uses "PA11/PA12 or PB6 (DM), PB7 (DP)", with BOOT0 high and BOOT1 low. Hold SW1 while plugging in (there is no reset button). PA10 (loader UART RX) is driven by sensor D1; not expected to matter for USB.
- **n4 No stackup in the board file.** Choose a JLCPCB standard 1.6 mm 4-layer stackup when ordering; the USB pair is not impedance-controlled, acceptable at this length once M1 is fixed.
- **n5 DOVDD stays at 3.3 V when CAM_PWR_EN turns AVDD/DVDD off.** Sensor I/O is powered with the core off; keep XCLK and SCCB idle in that state.
- **n6 `reports/board_f.png` is stale** (02:33, before the cap holes were added).
- **n7 Debug pads** are 1.0 mm pads at 2.6 mm pitch on the back, no header: pogo pins or soldered wires.
- **n8 Assembly cost:** 8 Extended parts (U1-U5, J1, J2, Y1); all parts are within Economic PCBA limits (one side, 4 layers, 1.6 mm, 0402, 0.5 mm pitch).

---

## Checked and found correct

- **MCU symbol and pinout.** All 100 pins of `qrng.kicad_sym` and `MCU_PINS` match datasheet V3.9 Table 3-1, LQFP100 column. VDD 11/28/75, VIO 50/100, VSS 10/27/49/74/99, VDDA 22, VSSA 19, VREF+ 21, VREF- 20, VBAT 6, pin 73 unused. Schematic netlist and board pad nets agree for every U1 pin.
- **Pin functions used.** DVP HSYNC PA4, VSYNC PA5, PCLK PA6, D0 PA9, D1 PA10, D2 PC8, D3 PC9, D4 PC11, D6 PB8, D7 PB9, D8 PC10, D9 PC12; USBHS DM PB6, DP PB7; I2C2 PB10/PB11; MCO/TIM1_CH1 PA8; TIM3_CH3 PB0, TIM3_CH4 PB1; SWDIO PA13, SWCLK PA14; BOOT1 PB2. All as in the datasheet. DVP pixel clock limit 144 MHz (Table 4-37) against 36 MHz from the sensor.
- **USB HS needs nothing extra.** The EVT schematic wires PB6/PB7 straight to the connector; HSE 3-25 MHz with 8 MHz typical; USB supply range 3.0-3.6 V; NRST has an internal 30-50 k pull-up (Table 4-25) and the reference circuit is just 100 nF.
- **J2 pin order and orientation: I agree with the design** (about 95 %).
  - Connector: Jushuo drawing for AFC07-S**F*A: "Type3 Lower" contact, drawer latch, Circuit 1 at the left with the tails up and the cable entering from below. The KiCad footprint and its 90 degree placement reproduce that: pad 1 at y = 18.75, opening towards +x.
  - Module: vendor photos from two sources (Probots, LilyGO) show the gold fingers on the back, a stiffener on the lens face, and printed "24" left / "1" right seen from the back with the tail down. So lens-up with the tail towards you, pin 1 is on the left, which is what `CAM_CONN` (pad n = module pin 25 - n) assumes.
  - Other boards: Tokay-Lite rev 3.2 (Jushuo AFC01-S24FCC-00, also lower contact, module lens-up with a straight flex in its product photo) has the same pad-to-signal order; Espressif ESP32-S3-EYE and Adafruit MEMENTO layouts put pin 1 on the same side.
  - Module signal list (pin 1 NC ... 24 Y0) matches Espressif's and Adafruit's schematics. PWDN active high with pull-down, RESETB active low with pull-up, XVCLK 6-24 MHz, AVDD 2.8 V and DOVDD 3.3 V are inside the datasheet ranges.
- **USB-C.** HRO land pattern order A1/B12, A4/B9, B8, A5, B7, A6, A7, B6, A8, B5, B4/A9, B1/A12 matches the footprint pads; D+ on A6+B6, D- on A7+B7; 5.1 k on each CC; board edge 2.11 mm in front of the front shell slots as the HRO drawing asks (mouth overhangs 0.5 mm); legs are 1.0 mm, fine in 1.6 mm.
- **USBLC6-2SC6** (genuine ST at C7519): 1/6 I/O1, 3/4 I/O2, 2 GND, 5 VBUS, as wired.
- **ME6211** (C82942 3.3 V, C53099 2.8 V, C236672 1.2 V): SOT-23-5 pins 1 VIN, 2 VSS, 3 CE, 4 NC, 5 VOUT as wired; 6 V maximum input; CE high above 1.0 V and not left floating (R3).
- **Crystal** C2973805: 8 MHz, pads 1 and 3 crystal, 2 and 4 ground, numbered as the KiCad footprint.
- **Switch** C318884: the two pads of each row are joined internally, as the footprint's 1/1 and 2/2 assume.
- **All 22 LCSC numbers** are the parts the BOM names (LCSC and JLCPCB part APIs).
- **Layout against JLCPCB rules.** Tracks 0.15 mm minimum, vias 0.6/0.3 mm (no surcharge), copper at least 0.66 mm from the edge, plated slots 0.6 mm, NPTH 0.65 and 2.2 mm; In1 (GND) and In2 (+3V3) are single unbroken fills; every GND/+3V3 pad is connected (0 unconnected after refill); vias tented; no via centred in a signal pad (two GND vias sit in J2's mounting pads); MCU supply pins are 1.1-1.5 mm from a plane via and 1.8-4.2 mm from a 100 nF.
- **Fab files.** 4 copper layers, mask, paste, silk, outline, PTH and NPTH Excellon (metric, slots as G85), names JLCPCB recognises; BOM and CPL column headers are JLCPCB's; 48 placements match 48 BOM designators; H1-H4 and test pads excluded.
- **Mechanical.** Four 2.2 mm NPTH hits at the documented positions; J2 with the latch open ends at x = 49.7, the cap wall starts at 51.0; nothing stands in front of the USB-C mouth.

## Could not verify

- **A physical module.** Head size, flex shape, insertion depth, and so the 1-2 mm margin between the camera head and D1, and cap fit and light-tightness. Before ordering, look at the module you will buy for the "1"/"24" marks on the back of the tail.
- **The CH32V307 lot JLCPCB will place** (n1), and the USB HS PHY supply current (m1).
- **JLCPCB's actual library orientation** for each part (M2): only their placement preview shows it.
- **Whether the underside of the AFC07 housing is closed plastic.** +1V2, +2V8 and DVP_D6 tracks and four tented vias run under it on the top layer.
- **Firmware-level claims:** 10-bit DVP plus USBHS throughput, bit rates, entropy. No firmware exists.
- **Real stock and price at JLCPCB**; no Gerber upload or quote was made.
