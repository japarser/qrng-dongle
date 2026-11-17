# Cheapest high-bandwidth quantum RNG dongle: investigation and design

Date: 2026-11-16, electrical revision after review 2026-11-17 (sections 4, 8, 9, 12). Everything marked **[unverified]** is from memory or an
assumption and was not checked against a datasheet, a live product page or
hardware. Prices are snapshots (source and date given), not quotes. Nothing
here has been built or measured: the bit rates are a model, the board is a
generated design that passes KiCad's rule checks (see `STATUS.md`).

## 1. Recommendation

**OV2640 camera module (24-pin FPC, lens left on or unscrewed) + CH32V307VCT6
(RISC-V MCU with a parallel camera port and a built-in USB 2.0 high-speed PHY)
+ one white LED driven from a filtered PWM, on a 72 x 26 mm 4-layer board with
a USB-C receptacle.**

| | Recommended HS design | Cheaper FS variant (described, not drawn) |
|---|---|---|
| Sensor | OV2640 module, RAW10 over DVP | same |
| MCU / USB | CH32V307VCT6, USB 2.0 HS (480 Mbit/s), DVP peripheral | RP2040 (PIO capture), USB FS (12 Mbit/s) |
| Raw sample rate from the sensor | 14.4 MS/s (SVGA 30 fps) to 28.8 MS/s (UXGA 15 fps), 10 bit | same sensor, but only ~1 MS/s can leave over USB |
| Quantum min-entropy per sample (model, section 4) | 6.1 bit bound, **3 bit credited** | same |
| Credited entropy produced by the sensor | 43 Mbit/s (SVGA) / 86 Mbit/s (UXGA) | same |
| Raw-mode USB stream (host does the extraction) | target 8-14 MB/s = 64-115 Mbit/s raw low bytes, i.e. **>= 24-43 Mbit/s** credited **[unverified: CH32V307 USBHS throughput not measured]** | <= ~1 MB/s = 8 Mbit/s raw, <= 3 Mbit/s credited |
| On-device conditioned output | **~8-12 Mbit/s** with the seeded linear extractor (CPU-bound, estimate); ~2 Mbit/s with SHA-256 (estimate) | ~3-6 Mbit/s (USB-bound and CPU-bound, estimate) |
| Unit cost at JLCPCB, qty 5 / 10 / 100 (ex shipping/tax) | **$16.18 / $11.87 / $6.64** | about $1.7 less per unit in parts |
| of which parts incl. camera module | $7.63 / $7.17 / $5.41 | |

Cost basis: component prices from the JLCPCB parts database mirror on
2026-11-16 (`bom/jlc_parts.json`, `bom/cost_estimate.txt`); the PCB price,
assembly fees and the camera-module price ($3 at qty 5/10, $2 at qty 100) are
**assumptions [unverified]**, see section 8. The MCU alone is $2.93 of it at
qty 10.

Why this combination:

- The sensor is not the bottleneck in any design: even a $1-3 VGA/2MP sensor
  makes tens of Mbit/s of shot-noise entropy. The cost and the bandwidth are
  decided by **who can ingest a 12-36 MHz pixel clock and push the data out
  over high-speed USB**. The CH32V307 is the cheapest part I found that has
  both a parallel camera interface (DVP, 8/10/12 bit, datasheet limit 144 MHz
  pixel clock) and a USB HS controller **with the PHY inside** (no ULPI chip,
  no 60 MHz clock), and it is in JLCPCB's assembly library.
- No bare image sensor is in JLCPCB's assembly library (searched: OV2640,
  OV7670, OV7725, GC0308, GC032A, GC2145, BF3005, OV7251: no hits), so JLCPCB
  cannot place the sensor. An FPC module that you plug in by hand is the only
  JLCPCB-ready option, and those modules are cheaper than bare sensors in
  small quantities anyway.
- A monochrome or lensless sensor is not cheaper. See section 3.

## 2. What you get and what "quantum" means here

Photons from an LED arrive at a pixel as a Poisson process; the number of
photo-electrons collected in one exposure is Poisson distributed with
variance equal to the mean. That shot noise is the quantum part. Everything
else that moves a pixel value is classical and must be treated as known to an
adversary or at least as unproven:

| Noise | Nature | How this design treats it |
|---|---|---|
| Photon shot noise | quantum (Poisson) | the only entropy that is credited |
| Read noise, reset (kTC) noise, ADC noise | thermal/electronic, classical | assumed fully known to the adversary (same assumption as Sanguinetti et al.) |
| Fixed-pattern noise, PRNU, hot pixels, dark current offsets | static per pixel | static, so zero entropy; assumed known; only shifts the mean |
| Row/column correlated noise, supply ripple, black-level servo steps | classical, correlated across many pixels | assumed known; detected by the row/column statistics in the health tests |
| LED intensity noise, PWM ripple, LED thermal drift | classical, common to all pixels | PWM is RC-filtered to DC (two poles, ~34 Hz); what remains changes the mean of every pixel together and is covered by the same worst case |
| Dark-current shot noise | quantum too, but not from the LED | negligible at ms exposures; ignored, not credited |
| Light from outside the cap | photons are photons: adds Poisson noise, but an attacker could saturate or blind the sensor | detected (clip counter, mean window, LED on/off response test), not prevented |

Honest limits: (1) this is a "trusted device" QRNG, like ID Quantique's
Quantis chips (LED + CMOS image sensor on one chip) and like the phone
experiment of Sanguinetti et al.; it is not device-independent, and the
quantum claim rests on a noise model that the prototype has to confirm with a
photon-transfer measurement. (2) The MCU, its firmware and the USB host are in
the trust base. (3) I credit only half of the modelled quantum min-entropy and
then extract with a further 2:1 margin; those factors are engineering
judgement, not a proof.

## 3. Sensor choice

All figures are from the sources cited in section 12 unless marked.

| Sensor | Res / max rate | Samples/s | Pixel, full well | ADC / raw out | Interface | Typical form, price | JLCPCB assembly | Verdict |
|---|---|---|---|---|---|---|---|---|
| **OV2640** | UXGA 15 fps, SVGA 30, CIF 60 | 28.8 M (UXGA, PCLK 36 MHz), 14.4 M (SVGA) | 2.2 um, 12 ke- well, S/N 40 dB, DR 50 dB (datasheet) | two 10-bit ADCs; RAW10 or RAW8 on DVP with the DSP bypassed | DVP 10-bit, SCCB | 24-pin 0.5 mm FPC module with screw-in lens; Arducam $6.99 single (page seen), commodity modules ~$2-3 **[unverified]** | not stocked; FPC connector is (C262567) | **chosen**: best documented raw path, all 10 data bits on the standard FPC pinout, proven connector pinout |
| GC0308 | VGA 30 fps | 9.2 M | 3.4 um **[unverified]** | 10-bit ADC, 8-bit raw Bayer out **[unverified]** | DVP 8-bit | 24-pin FPC module, $1.32-1.64 at 100+ (Global Sources listing) | not stocked | cheapest; fine for a cost-down, but only 8 bits out and thinner documentation |
| GC032A | VGA 30 fps | 9.2 M | ~2.25 um **[unverified]** | 8-bit raw | SPI (1/2-bit) or DVP 8 | 20/24-pin FPC, ~$1 **[unverified]** | not stocked | SPI mode would allow a tiny MCU but caps the rate |
| OV7670 | VGA 30 fps | 9.2 M | 3.6 um, S/N 46 dB, DR 52 dB | 10-bit ADC, 8-bit raw Bayer out | DVP 8-bit | 18-pin header board or 24-pin FPC, ~$2-3 **[unverified]** | not stocked | works; old, 8-bit only |
| OV7725 | VGA 60 fps | 18.4 M | 6 um **[unverified]** | RAW10 | DVP 10-bit | module ~$5+ **[unverified]** | not stocked | larger well than needed; dearer |
| BF3005 (BYD) | VGA 30 fps | 9.2 M | **[unverified]** | 8-bit raw **[unverified]** | DVP 8 | module ~$1 **[unverified]** | not stocked | no advantage over GC0308, worse documentation |
| GC2145 | UXGA ~15 fps | ~28.8 M | 1.75 um **[unverified]** | RAW10 **[unverified]** | DVP 8/10 + MIPI | 24-pin FPC ~$2 **[unverified]** | not stocked | plausible drop-in alternative to OV2640; register docs are poor |
| OV5640 | 5 MP 15 fps | ~75 M | 1.4 um | RAW10 | DVP + MIPI | module ~$5-8 **[unverified]** | not stocked | more samples than any cheap MCU can move |
| OV7251 (mono, global shutter) | VGA 120 fps | 36.9 M | 3 um | RAW10 | **MIPI CSI-2 only** | bare CSP on LCSC (C17293269 seen), several $ **[unverified]** | not in the assembly library | needs a D-PHY receiver: wrong class of MCU; not cheap |
| mono GC0308/OV2640 variants | - | - | - | - | - | none found | - | not a commodity item |

Bayer filter: irrelevant for entropy. A colour filter just removes a fraction
of the photons before the photodiode, and a thinned Poisson process is still
exactly Poisson. The only effect is that the four Bayer phases (R, Gr, Gb, B)
see different mean levels under a given LED, so the firmware keeps statistics
per phase, servos the LED so the brightest phase sits at the target, and
credits the dimmer phases slightly less (entropy falls only as 1/2 log2 of
the mean ratio: half the light costs 0.5 bit). A white LED keeps the phases
within about 2x of each other **[unverified]**. Mono sensors are a low-volume
speciality and cost more, so "no Bayer filter required" does not save money.

Lens: also irrelevant, and removing it is optional. With a diffuse source
close to the lens the sensor sees a defocused, nearly uniform field. Lensless
modules are not a stock item; the pragmatic route is the standard module with
its lens either left in (plus a paper/PTFE diffuser) or unscrewed (many are
held by a dab of glue that cracks loose). Unscrewing removes vignetting and
makes illumination more uniform; it also exposes the sensor to dust, which
does not matter here.

OV2640 raw path (register names and bit values from the Linux `ov2640.c`
driver): `R_BYPASS (0x05) = 1` in the DSP bank sends the sensor output around
the whole ISP (no de-noise, no white-pixel cancelling, no gamma, no scaling);
`IMAGE_MODE (0xDA) = 0x04` selects RAW10 on DVP; `COM8 (0x13)` bits 2 and 0
switch AGC and AEC to manual, bit 5 the banding filter; `GAIN (0x00)` holds
manual gain (its bit packing is from memory **[unverified]**); exposure is
split over `REG45[5:0]`, `AEC (0x10)` = bits 9:2 and `REG04[1:0]`; `CLKRC
(0x11)` divides the clock. The datasheet says black-level calibration "can be
disabled" but I did not find the register: **open item**; if it cannot be
frozen, its steps show up as a slow common offset, which the entropy
accounting already treats as known.

## 4. Physics: entropy per sample and the operating point

Model of one sample: `DN = clip(round(g * (N + E) + offset))`, with
`N ~ Poisson(mu)` photo-electrons, `E` read noise in electrons, `g` the system
gain in DN per electron. `analysis/entropy_model.py` computes, for an OV2640
(12 ke- well, 10-bit ADC; the mapping "full well = ADC full scale at 1x" and
the read-noise-vs-gain law are assumptions to be replaced by measurement):

- the Shannon entropy of the Poisson variable (what Sanguinetti et al. quote),
- the min-entropy of the whole output distribution (not credited),
- the **quantum min-entropy with the classical noise handed to the
  adversary**: `-log2 max_k P(round(g N + phase) = k)`, worst case over the
  sub-LSB phase. This is the number used.

Closed form: a Poisson with mean mu has peak probability `1/sqrt(2 pi mu)`.
If one DN spans `1/g` electrons (g < 1) the peak bin holds `1/(g sqrt(2 pi
mu))`, so `Hmin_q = log2(g sqrt(2 pi mu))`; for g >= 1 the quantiser no
longer merges electron counts and `Hmin_q = 1/2 log2(2 pi mu)`. The ADC range
limits `g * mu` to about 80% of full scale (6 sigma of headroom). Putting the
two together:

- for g < 1, `Hmin_q = 1/2 log2(2 pi * DN_mean * g)`: rises with gain;
- for g > 1, `Hmin_q = 1/2 log2(2 pi * DN_mean / g)`: falls with gain.

**The optimum is the analog gain at which one LSB equals one electron, with
the LED set so the mean sits as high as the ADC allows without clipping.**
More light with less gain wastes photons inside one ADC step; more gain with
less light throws away range. Model output (`analysis/entropy_model_output.txt`):

| Gain | DN per e- | mean (e- / DN) | shot sigma (DN) | quantum fraction of variance | Hmin_q, RAW10 | Hmin_q, top 8 bits only |
|---|---|---|---|---|---|---|
| 1x | 0.085 | 9600 / 818 | 8.4 | 0.88 | 4.36 | 2.40 |
| 4x | 0.34 | 2637 / 899 | 17.5 | 0.95 | 5.42 | 3.42 |
| 8x | 0.68 | 1257 / 857 | 24.2 | 0.94 | 5.47 | 3.89 |
| **12x** | **1.02** | **806 / 825** | **29.1** | **0.92** | **6.15** | 4.15 |
| 16x | 1.36 | 585 / 798 | 33.0 | 0.89 | 5.92 | 4.34 |
| 32x | 2.73 | 261 / 711 | 44.1 | 0.80 | 5.34 | 4.34 |

LED sweep at 12x: Hmin_q climbs slowly with brightness (5.1 bit at 200 DN,
5.8 at 500, 6.1 at 800, 6.2 at 900) and then collapses as soon as the upper
tail clips (4.7 bit at 950 DN, 1.2 bit at 1000). So the LED set-point is "as
bright as possible with ~6 sigma of headroom", about 800-850 DN of 1023, and
the curve is flat enough that 600-850 is all fine. That is the "LED
brightness that maximises Poisson entropy" asked for: the entropy optimum is
a clipping limit, not an interior maximum. For comparison, Sanguinetti et al.
ran a Nokia N9 at 1.9 codes per electron, mean 410 e-, and credited 6.4 bit
(Shannon) of a 10-bit pixel.

Use all 10 bits (or at least the low 8 of them): with shot sigma ~29 DN the
two MSBs are nearly constant, the low 8 bits carry essentially all of the
entropy. Taking only the top 8 bits, as an 8-bit DVP capture would, costs
about 2 bits per sample. This is why the board wires Y0 and Y1.

Conservative figure: **credit 3 bits of quantum min-entropy per 10-bit sample**
(half the model bound, to absorb the unverified conversion gain, per-phase
mean differences, pixel non-linearity near the top, residual correlation
between neighbours from charge sharing and the two ADC channels). That
happens to equal the "about 3 random bits per pixel" Sanguinetti et al. use
for their rate projection. Extracted output: 1.5 bit/sample at a 2:1
extractor margin (section 6).

### LED servo

Hardware (changed after the review, finding m6): TIM3_CH3 PWM (12-bit,
~35 kHz) into two RC stages (4.7k/1u each, corner ~34 Hz); the filtered
voltage drives the base of an NPN emitter follower (Q1, MMBT3904) whose
emitter resistor R14 = 10 k sets the current, with the white LED between
VBUS and the collector: I = (3.3 V x duty - Vbe) / R14. The first release
fed the LED from the 3.3 V PWM through 10.4 k, which left (3.3 V - Vf) of
only 0.2-0.7 V across the resistors: no light below about 80 % duty and a
current that moved several percent per percent of rail. Now the LED's
forward voltage (2.6-3.1 V at 5 mA for the KT-0603W) is taken from the 5 V
side and drops out of the equation. Numbers: Vbe about 0.5-0.6 V, so the
LED starts at about 15-18 % duty; from there the current rises 3.3 V / 10 k
/ 4096 = 81 nA per 12-bit PWM step up to about 110 uA at 51 % duty, where
the collector headroom ends in the worst case (VBUS 4.4 V, Vf 3.1 V; at
5.0 V and Vf 2.9 V it continues to about 190 uA). That is roughly 1 uA to
110 uA usable, a hundredfold range around the 10 uA region. Coarse range:
driving LED_HI (PB1) LOW puts R15 = 1 k in parallel with R14 (909 ohm
together): 0.9 uA per step, up to about 1.2 mA; leave PB1 Hi-Z for the fine
range. Vbe drifts about -2 mV/K (0.2 uA/K in the fine range), which the
servo removes. A red LED on the old circuit was the alternative considered
(no new part, Vf about 1.7 V): rejected because red light reaches only one
of the four Bayer phases at full strength, and section 3 relies on the
phases being roughly balanced. Cost of the change: one more basic part
(Q1) and the LED current is no longer limited by a 3.3 V source: a
firmware fault that parks the PWM at 100 % with LED_HI low gives about
(VBUS - Vf - 0.2 V) / 909 ohm, 2 mA, harmless. All of this is calculated,
not measured. My
estimate is that a few uA to tens of uA are enough at ms exposures with the
LED a few mm from the sensor **[unverified: needs the bench]**; the sensor's
exposure register (1 to 1247 lines) gives another three decades of coarse
range, and the resistor values are the obvious thing to change on the first
board. PWM straight into the LED is not acceptable: with a rolling shutter it
prints bands, which is classical, deterministic structure.

Loop (once per frame, per Bayer phase): compute mean and variance over a
fixed window; coarse-set exposure so the PWM is mid-range; integrate
`duty += k * (target - mean_brightest_phase)` with the target at 825 DN and a
time constant of several frames; freeze output and raise a health alarm if
the mean leaves 600-900 DN or any sample hits 0 or 1023 more often than
expected. The LED warms and dims over minutes; the loop only has to follow
that. Calibration (start-up, and on request): step the LED over ~10 levels,
fit variance against mean; the slope is `g` in DN per electron (photon
transfer), the intercept is the read noise. The firmware then picks the
analog gain whose slope is closest to 1 and reports `g`, read noise and the
resulting credited entropy over the control channel.

## 5. MCU and USB: where the bottleneck is

DVP at SVGA/UXGA raw rates means a 12-36 MHz pixel clock with data valid for
one cycle: it needs a real parallel-capture peripheral with DMA. Candidates
(prices: JLCPCB parts DB, qty 10-29, 2026-11-16):

| MCU | Pixel capture | USB | Price | Notes |
|---|---|---|---|---|
| **CH32V307VCT6** (LQFP-100) | DVP 8/10/12-bit with its own DMA row buffers; datasheet max PCLK 144 MHz | **HS, PHY built in** | $2.93, extended, 5710 in stock | chosen. 144 MHz RISC-V, 64 K RAM, 256 K flash. WCH's EVT examples include DVP and USBHS device projects for this chip |
| CH32V307RCT6 (LQFP-64M) | all DVP pins exist on the package; the datasheet table does not say clearly whether DVP is offered on it **[unverified]** | HS | $2.96 | no saving, less certain: not used |
| CH32V305RBT6 | no DVP; timer-triggered DMA from a GPIO port is a known trick, a few MHz at best **[unverified]** | HS | $2.58 | not worth the risk for $0.35 |
| RP2040 | PIO + DMA, easily 30+ MS/s **[unverified]** | FS only | $0.91 (+ QSPI flash + 12 MHz crystal) | the FS variant: cheapest working design, USB-limited to ~1 MB/s |
| RP2350A | PIO | FS only | $1.11 | same limit |
| ESP32-S3 | LCD_CAM | FS only | $2.77 (R8) | dearer than RP2040 for the same USB limit |
| AT32F405 | no camera port **[unverified]** | HS, PHY built in **[unverified]** | $1.5-2.2, stock 100-350 | no DVP; low stock |
| STM32F7/H7 + ULPI PHY | DCMI | HS | >$8 total **[unverified]** | much dearer |
| CH569 | HSPI/parallel **[unverified]** | HS + USB3 | not in JLCPCB library | overkill |
| CY7C68013A (FX2LP) | slave FIFO straight from PCLK/HREF | HS, ~40 MB/s **[unverified]** | $9.26 at JLCPCB | highest raw rate, but an 8051 cannot touch the data: no on-device conditioning or health tests; dearer |

USB arithmetic: full speed is 12 Mbit/s on the wire and at most 19 x 64-byte
bulk packets per 1 ms frame, 1.2 MB/s, in practice ~1 MB/s: **8 Mbit/s raw,
whatever the sensor does**. High speed carries up to 13 x 512 bytes per
125 us microframe, ~53 MB/s, and MCU-class devices typically reach 10-40 MB/s
**[unverified for this chip]**. The sensor makes 14.4-28.8 M ten-bit samples
per second, so:

- **FS design**: USB is the bottleneck by a factor of 15-50. Output <= ~1 MB/s
  of whatever you choose to send; with on-device extraction about 6 Mbit/s of
  full-entropy output is the ceiling, and an M0+ doing the extraction lands
  below that.
- **HS design**: the wire stops being the limit; the MCU's CPU becomes it.
  At 144 MHz and 14.4 MS/s there are 10 CPU cycles per sample. Streaming the
  low byte of each sample untouched is DMA work (row buffer to USB endpoint
  buffer) and should run at the sensor rate **[unverified]**. Running an
  extractor on the device costs ~10-15 cycles per input byte for a
  table-driven 64-bit linear hash and 30-40 cycles per byte for SHA-256
  **[estimates, not benchmarked]**, hence ~8-12 Mbit/s and ~2 Mbit/s of
  conditioned output respectively. The firmware simply captures fewer rows
  (DVP crop window) when it cannot keep up; every captured sample is used.

So "high bandwidth" in the sense of tens of Mbit/s of real entropy means: HS
PHY, raw low-byte stream with on-device health tests, extraction on the host
(a PC does a 2048-bit Toeplitz or SHA-256 at hundreds of Mbit/s). The
on-device extractor modes are for hosts that want to read finished random
bytes from a serial port.

## 6. Extraction / conditioning

Input to all modes: the low 8 bits of each RAW10 sample, credited 3 bit of
min-entropy each; blocks are discarded while any health test is failing.

| Method | Cost on a 144 MHz RV32 | Verdict |
|---|---|---|
| XOR-folding / parity of k samples | trivial | not an extractor with a proof for correlated inputs; keep only as a debugging aid |
| von Neumann | trivial, variable rate | only removes bias of independent bits; throws away > 75%; no |
| CRC-32 (hardware unit) | ~1 word per few cycles | fast linear hash, but 32-bit output and a fixed public polynomial: weak bound; no |
| **Seeded Toeplitz hash, LFSR/CRC-64 construction** (Krawczyk): 64-bit state, 256-entry x 64-bit table (2 KB), one table lookup + shift + XOR per input byte | ~10-15 cycles/byte **[estimate]**: ~8-12 Mbit/s out | **pick for the fast on-device mode.** 2-universal family, leftover hash lemma applies: block of n = 43 samples (>= 129 credited bits) to m = 64 output bits gives eps = 2^-32 per block; n = 64 gives 2^-64 at 1 bit/sample. Seed: fixed random value in flash, generated once from the device itself in raw mode, public (strong extractor), as in Sanguinetti's fixed random matrix |
| Wide Toeplitz (2048 -> 512 bit, Sanguinetti's ratio) | 16 KB table, ~50 cycles/byte | better block statistics, too slow on the MCU; **do this on the host** in raw mode |
| SHA-256 (software) | ~30-40 cycles/byte **[estimate]** | **pick for the "vetted" mode**: SP 800-90B lists it as a vetted conditioning function. Feed >= 512 credited bits (171 samples) per 256-bit output: ~2 Mbit/s |
| BLAKE2s | ~2x faster than SHA-256 on 32-bit **[unverified]** | good engineering choice, not on the 90B vetted list |
| AES-CBC-MAC | no AES hardware on this MCU; software AES ~ SHA-256 speed | vetted in 90B, no advantage here |

Modes exposed over USB: `RAW10` (16-bit little-endian samples, for
auditing and for SP 800-90B estimation), `RAW8` (low byte, for host-side
extraction, the high-rate mode), `TOEPLITZ64` (default, finished bytes),
`SHA256`. Raw output is always available; the mode is selected by a vendor
control request and reported in a status structure together with gain,
exposure, LED duty, per-phase mean/variance, measured DN-per-electron, and
health-test counters.

## 7. Health tests (SP 800-90B section 4.4) and self-tests

Continuous, on the low byte of every sample that is used, with the credited
H = 3 bit and alpha = 2^-20:

- Repetition count test: cutoff C = 1 + ceil(20/3) = **8** identical
  consecutive values.
- Adaptive proportion test: window 512, cutoff **103** occurrences of the
  first value (binomial 1 - 2^-20 quantile for p = 1/8).

Source-specific (per frame or per second), because the generic tests are
blind to most realistic failures of this source:

- per-Bayer-phase mean inside the servo window; count of samples at 0 or 1023;
- variance/mean ratio per phase within +-15% of the calibrated DN-per-electron
  (Fano factor: catches extra classical noise, clipping, a dead LED, a
  changed gain, the ISP accidentally re-enabled);
- variance of row means and of column means against the value expected from
  pixel noise alone (catches row noise, banding, supply ripple, LED flicker);
- lag-1 and lag-2 autocorrelation along a row and between rows;
- start-up: dark frame with the LED off (mean near black level, variance =
  read noise squared: measures the classical floor that is being discounted),
  then an LED step (the mean must follow the LED: catches a blinded or
  externally lit sensor), then the photon-transfer calibration.

On failure: stop output, flag the error in the status structure, light the
status LED, retry the start-up sequence.

## 8. Bill of materials

Component prices and basic/extended status: JLCPCB parts database mirror
(jlcsearch.tscircuit.com), retrieved 2026-11-16, stored in
`bom/jlc_parts.json`. The mirror returned no stock figure for most parts
("stock: null"), so **stock is unverified** except where a search the same day
returned one (CH32V307VCT6: 5710). `fab/bom_jlcpcb.csv` is the upload file.

| Ref | Part | LCSC | JLCPCB | $ each at 10 boards |
|---|---|---|---|---|
| U1 | CH32V307VCT6, LQFP-100 | C2943979 | extended | 2.928 |
| J1 | USB-C 16P receptacle, HRO TYPE-C-31-M-12 | C165948 | extended | 0.186 |
| J2 | FPC 24P 0.5 mm bottom contact, Jushuo AFC07-S24FCA-00 | C262567 | extended | 0.130 |
| U5 | USBLC6-2SC6 ESD | C7519 | extended | 0.164 |
| U2 | ME6211C33M5G-N 3.3 V LDO | C82942 | extended | 0.051 |
| U3 | ME6211C28M5G-N 2.8 V LDO (AVDD) | C53099 | extended | 0.057 |
| U4 | AP2127K-ADJTRG1 adjustable LDO, set to 1.32 V (DVDD) | C96343 | extended | 0.130 |
| Q1 | MMBT3904 NPN (LED current sink) | C20526 | basic | 0.011 |
| Y1 | 8 MHz 3225 crystal, 12 pF, XL2EL89COI-111YLC-8M | C2973805 | extended | 0.165 |
| SW1 | TS-1187A-B-A-B tact switch | C318884 | basic | 0.020 |
| D1 | white 0603 LED KT-0603W (illumination) | C2290 | basic | 0.012 |
| D2 | red 0603 LED KT-0603R (status) | C2286 | basic | 0.007 |
| C1 | 4.7 uF 0402 | C23733 | basic | 0.019 |
| C2 | 10 uF 0603 | C19702 | basic | 0.082 |
| C3,4,6,16,20,21,22 | 1 uF 0402 | C52923 | basic | 0.014 |
| C23 | 10 nF 0402 | C15195 | basic | 0.004 |
| C5,7-15,17 | 100 nF 0402 | C1525 | basic | 0.006 |
| C18,19 | 20 pF C0G 0402 | C1554 | basic | 0.003 |
| R1,2,18 | 5.1 k 0402 | C25905 | basic | 0.001 |
| R3,4,5,10,11,14 | 10 k 0402 | C25744 | basic | 0.003 |
| R6,7 | 33 R 0402 | C25105 | basic | 0.001 |
| R8,9,12,13 | 4.7 k 0402 | C25900 | basic | 0.001 |
| R15,16 | 1 k 0402 | C11702 | basic | 0.001 |
| R17 | 3.3 k 0402 | C25890 | basic | 0.001 |
| - | OV2640 24-pin FPC module (21 mm flex), hand-fitted | not at JLCPCB | - | ~3 **[unverified]** |

24 assembled BOM lines (53 placements), 8 of them extended. Per-board totals
(`bom/cost.py`): components $4.63 / $4.17 / $3.41 at 5 / 10 / 100 boards.
Assumed on top **[unverified, from JLCPCB's published fee structure as I
remember it]**: 4-layer 72 x 26 mm PCB $7 / $9 / $45 per lot; SMT set-up $8 +
stencil $1.50 + $3 per extended part type (8 x $3) per order; $0.0017 per
joint x 264 joints; camera module $3 / $3 / $2. That gives the
$16.18 / $11.87 / $6.64 in section 1. At qty 5 the one-off fees are 40% of
the cost; the parts floor is about $5.3 including the camera.

Cost-down options, in order of saving: RP2040 FS variant (-$1.7, loses the
bandwidth); GC0308 module instead of OV2640 (about -$1 **[unverified]**, 8-bit
only: about -2 bit per sample); fewer distinct LDO types (each extended part
type costs $3 per order); 2-layer board (section 9).

## 9. Electrical and mechanical design notes

- **Power** (changed after the 2026-11-16 review, findings m1/m2/m5): three
  regulators, each fed from VBUS: ME6211C33 3.3 V (U2: MCU, USB PHY, sensor
  DOVDD), ME6211C28 2.8 V (U3: sensor AVDD) and an adjustable AP2127K-ADJ set
  to 1.32 V (U4: sensor DVDD).
  - *Core voltage.* The OV2640 datasheet exists in two generations: v1.6
    (2006, the Waveshare copy first used here) says core 1.2 V +/-5 %
    (1.14-1.26 V); v2.2 (2007, uctronics.com/download/OV2640_DS.pdf) says
    "Core 1.3VDC + 5%", Table 6 VDD-D 1.24 / 1.3 / 1.36 V, and its change
    list records the move from 1.2 to 1.3 V. Both were read for this
    revision. ESP32-CAM and Tokay-Lite run the module at 1.2 V, so 1.2 V
    works in practice, but the current datasheet wants 1.3 V. No fixed 1.3 V
    SOT-23-5 regulator turned up in JLCPCB's parts list (searches in the
    parts mirror for ME6211C13, RT9013-13, RT9193-13, XC6219B132, AP2112K-1.3
    and by output voltage: nothing in this package), so U4 is the adjustable
    AP2127K-ADJTRG1 (LCSC C96343, 16 598 in stock in the mirror's listing on
    2026-11-16; Diodes datasheet DS36478 rev 7-2: SOT-23-5 pin 1 VIN, 2 GND,
    3 EN, 4 ADJ, 5 VOUT, the same positions as the ME6211 except that pin 4
    is used; VREF 0.8 V +/-2 %; VIN 2.5-6 V, 6.5 V absolute; EN high above
    1.5 V; 250 C/W). R17/R18 = 3.3 k/5.1 k (both already on the BOM, both
    JLCPCB basic parts) give 0.8 x (1 + 3.3/5.1) = 1.318 V, 1.281-1.354 V over
    the reference and 1 % resistor tolerances: inside 1.24-1.36 V, but
    off-centre (6 mV from the top at the worst-case corner). 3.3 k/5.1 k was
    chosen because an exact 1.300 V needs a 7.5 k, 8.2 k or 16 k part, none
    of which is a basic part (each would add a $3 extended-part fee). C23
    (10 nF) is the feed-forward capacitor the datasheet suggests (corner
    4.8 kHz, allowed 0.7-15 kHz).
  - *Dissipation.* Sensor currents from OV2640 v2.2 Table 6 (typ / max):
    analog 30 / 40 mA, core 30 / 40 mA in YUV mode (45 / 60 mA with the JPEG
    engine, not used here), I/O 6 / 15 mA. MCU 22 mA at 144 MHz (reviewer's
    reading of the CH32V307 datasheet); the HS PHY current is not specified,
    30-60 mA is a guess **[unverified]**. At VBUS = 5.0 V (5.25 V in
    brackets): U2 (3.3 V) 60-100 mA, 0.10-0.17 W (max 0.20 W); U3 (2.8 V)
    30-40 mA, 0.07-0.09 W (0.10 W); U4 (1.32 V) 30-40 mA, 0.11-0.15 W
    (0.16 W; 0.24 W at the 60 mA JPEG-mode maximum). Before the change U2
    carried all of it: 0.19-0.32 W against a 0.3 W package rating. The total
    heat is higher than before (the sensor rails now drop from 5 V), but each
    regulator stays inside its SOT-23-5 rating in normal use (ME6211 0.3 W:
    U2 at most about two thirds of it, U3 one third; AP2127K 0.4 W at 25 C:
    U4 about 40 %).
  - *Enables and sequencing.* Both sensor regulators are enabled by
    CAM_PWR_EN, pulled up to +3V3 by R3 and driven by PC5 (3.3 V logic).
    The enable thresholds (ME6211 1.0 V per the reviewer's reading, AP2127K
    1.5 V) are met by 3.3 V, and an enable below VIN is allowed for both
    (AP2127K: -0.3 V to VIN + 0.3 V). Because the pull-up goes to +3V3,
    AVDD and DVDD cannot rise before the 3.3 V rail: order at plug-in is
    VBUS, then +3V3 = DOVDD, then AVDD and DVDD together (their mutual order
    is not controlled, as before). With CAM_PWR_EN low, DOVDD stays up while
    the core is off: keep XCLK and SCCB idle in that state (review note n5).
  - *Capacitors.* 1 uF at each sensor regulator input (C3 at U3, C22 at U4,
    3.0 mm and 1.5 mm from the VIN pins); VBUS total 4.7 + 1 + 1 = 6.7 uF, inside
    the USB 10 uF limit.
  - *Layout.* VBUS reaches U3, U4 and the LED over a locked 0.4 mm trunk on
    the +3V3 plane layer (In2) that runs along the top, right and bottom
    board edges (about 0.3 ohm end to end, under 20 mV drop), because the
    autorouter could not get a VBUS track through the MCU/connector area.
    The plane is only trimmed at its edges.
- **USB**: USB-C receptacle, 5.1 k on CC1 and CC2, USBLC6-2SC6 on D+/D-
  (flow-through), no series resistors (the CH32V307 HS PHY is assumed to
  terminate internally: the independent review found the official EVT
  schematic wiring PB6/PB7 straight to the connector). D+/D- are hand-placed
  and locked in the generator from the connector pads through the ESD part
  (pad 4 to pad 3 and pad 6 to pad 1 straight under U5) to the MCU pads:
  0.2 mm tracks on the top layer over the GND plane, nothing under the
  connector shell. The first release claimed this but left the links under U5
  to the autorouter, which gave D- a 23 mm side branch (review finding M1).
  Now `tools/check_usb.py` fails the build if either net contains anything
  the generator did not place, and measures the copper from the board file:
  D+ 16.87 mm and D- 17.20 mm in total, of which 12.86 mm and 12.98 mm are
  the through path from the outer connector pad to the MCU pad and the rest
  is each signal's link to its second USB-C pad.
  The pair is **not impedance-tuned to 90 ohm** and is not tightly coupled:
  the two tracks are 0.5 mm apart at the connector and the MCU and spread to
  2.6 mm around the SOT-23-6 ESD part (at this length it should not matter,
  but it is not a controlled-impedance order). HSE 8 MHz crystal:
  the USBHS PLL needs an HSE reference, and WCH's examples assume 8 MHz
  **[unverified]**. Load caps are 20 pF for a 12 pF crystal, a little heavy
  (about 13-14 pF effective); 15-18 pF would be exact. Well inside USB's
  +-500 ppm either way. The crystal's pad assignment (1/3 crystal, 2/4 GND)
  is the usual 3225 convention, not checked against this part's datasheet.
- **Camera port**: Y[9:0] -> DVP_D[9:0], PCLK through 33 R at the connector,
  XCLK from PA8 (MCO or TIM1_CH1: 12 or 24 MHz) through 33 R at the MCU,
  SCCB on I2C2 with 4.7 k pull-ups, RESET with 10 k pull-up, PWDN with 10 k
  pull-down, both on GPIOs. **DVP_D5 is on PB3**: its default pin PB6 is the
  USB HS D- pin; the datasheet (note 8) says D5 moves to PB3 automatically
  when DVP and USBHS are both enabled, on parts whose lot number has a
  fifth-from-last digit greater than 1. Parts older than that cannot do
  DVP + USBHS at all. Current stock should be newer, but check the lot code.
- **FPC connector pinout**: bottom-contact connector, module lying lens-up
  with the flex going straight in; connector pad n carries module pin 25-n.
  Module pinout from Arducam's 24-pin table and the AI-Thinker ESP32-CAM V1.6
  schematic; the reversal and the pad-1 position were checked against the
  KiCad layout of a shipping board with the same module (maxlab Tokay-Lite)
  and Adafruit's Eagle package for the module. Not checked against a physical
  module. `reports/j2_pads.txt` lists pad positions and nets. This is the
  item to verify before ordering.
- **Programming**: WCH-LinkE two-wire debug on test pads (SWDIO PA13, SWCLK
  PA14, NRST, 3V3, GND) plus USART2 TX/RX pads, all on the back. BOOT0 button
  with 10 k pull-down, BOOT1 (PB2) pulled down. USB download works on this board's port: the WCH
  CH32V307 EVT manual V1.9, section 5, says the ROM loader uses "PA11/PA12 or
  PB6 (DM), PB7 (DP)" with BOOT0 high and BOOT1 low (citation from the
  independent review, REVIEW.md note n3; I did not open the manual myself).
  Hold the BOOT button while plugging in (there is no reset button). USART1
  download is not available (PA9/PA10 are DVP D0/D1). The WCH-LinkE pads
  remain the fallback. NRST has only 100 nF; the internal 30-50 k pull-up is
  in the datasheet (Table 4-25, per the review).
- **Layers**: 4 (signal / GND / 3V3 / signal). Reasons: a solid reference
  plane under the 480 Mbit/s pair and the 36 MHz pixel bus, quiet AVDD
  return, and it is what made scripted autorouting of a 100-pin 0.5 mm QFP
  converge. A 2-layer version is feasible by hand with a smaller MCU package
  or the RP2040, and would save a few dollars per small order.
- **Illumination and light-tightness**: the module lies lens-up on the right
  third of the board; the white LED sits on the board just beyond the camera
  head. Both go under one cap that is white inside and opaque outside: the
  sensor sees LED light scattered off the cap. The status LED is outside the
  cap and is turned off in normal operation. Since 2026-11-16 the board has
  screw mounting for a 3D-printed cap: four non-plated 2.2 mm holes (M2 x 6
  thread-forming screws from the back into cap bosses) on a 16.7 x 20.4 mm
  pattern around the camera head and LED, and a component-, via- and
  silkscreen-free landing ring on the top side for the cap wall (outer
  20.8 x 16.2 mm, cavity 16.8 x 13.2 mm, at least 7.5 mm, better 9 mm, clear
  height inside). The camera flex leaves the cap through a low slot under a
  2.5 mm thick wall next to the connector. Holes, ring, heights and the
  light-leak paths (flex slot, wall-to-mask seam, light piped through the
  FR-4 from the board edge) are described in `mech/cap_interface.md`;
  `mech/cap.scad` is an untested starting model. The module dimensions
  behind these numbers are second-hand and the light-tightness is
  **[unverified]**. Black heat-shrink over the whole board with white tape
  inside remains the zero-effort alternative. Sensor-facing-LED geometries
  (LED under a face-down module, LED through a slot from the back) are more compact but need a
  different connector type and pin order; not worth it at this size.
- **Form factor**: USB-C receptacle on a 72 x 26 mm board, used with a short
  cable or a C-to-A adapter. A plug-in USB-A stick needs a board-mount A plug
  (KiCad has footprints such as `USB_A_CNCTech_1001-011-01101`), whose LCSC
  equivalent and land pattern I did not verify; the receptacle footprint used
  here is the exact part KiCad's footprint was drawn for. The board grew to
  72 x 26 mm (from 70) to fit the cap wall beyond the LED. The board is long
  because the 21 mm camera flex lies flat; a module with a shorter flex would
  shorten it.

## 10. Firmware outline and test plan

Not written; this is the plan. Toolchain: WCH's EVT examples (DVP, USBHS
device) with a RISC-V GCC, or CherryUSB.

1. Clocks: HSE 8 MHz -> PLL 144 MHz; USBHS PLL from HSE; TIM1_CH1 or MCO on
   PA8 for XCLK (start at 12 MHz, raise to 24 MHz once capture is clean).
2. Sensor power-up: CAM_PWR_EN high, PWDN low, RESET pulse, read PID/VER
   over SCCB (expect 0x26 / 0x42). Init: soft reset (`COM7 = 0x80`), select
   resolution (SVGA to start: 800 x 600, 30 fps), `R_BYPASS = 1`,
   `IMAGE_MODE = RAW10`, `COM8`: AGC, AEC, banding off; manual `GAIN` and
   exposure; `CLKRC` for the frame rate; test first with the colour-bar bit
   (`COM7[1]`) to prove the capture path byte-exact.
3. Capture: DVP in 10-bit mode, row-complete interrupt with the two DMA row
   buffers alternating (800 samples x 2 bytes per row; 64 K RAM is plenty),
   crop window to throttle. Per row: update per-phase sums and sums of
   squares for a subset of rows, run RCT/APT on the low bytes, hand the row to
   the selected output mode.
4. LED servo and calibration as in section 4; health tests as in section 7.
5. Output: USBHS vendor-class bulk IN endpoint (512-byte packets, double
   buffering) for RAW8/RAW10, plus a CDC-ACM interface for the conditioned
   modes so `cat /dev/ttyACM0` works; vendor control requests for
   mode/gain/exposure/LED/status. Each raw frame starts with a small header
   (frame counter, gain, exposure, LED duty, flags) so captures are
   self-describing.
6. Host tools (Python + libusb): capture raw frames; photon-transfer fit;
   Toeplitz 2048 -> 512 and SHA-256 extraction; rate measurement.

Host-side test plan:

- Raw data (RAW10 and its low byte, >= 1 M samples per sensor setting, and
  restart tests with 1000 power cycles): NIST `SP800-90B_EntropyAssessment`
  `ea_non_iid` and `ea_restart`; compare its min-entropy estimate (which
  includes classical noise, so it should be above the credited 3 bit) with
  the model; `ent` for a quick look; autocorrelation, row/column spectra.
- Photon-transfer curve at each analog gain: confirms linearity, gives DN per
  electron and read noise, i.e. the two numbers the whole entropy claim
  rests on. Dark frames at several exposures for dark current.
- Conditioned output (>= 32 GB for PractRand, several GB for `dieharder -a`,
  NIST STS on 1 Gbit): these only detect a broken extractor, they say nothing
  about entropy, and a good hash will pass with a dead sensor: the raw-data
  assessment is the one that counts.
- Fault injection: LED off, LED full, external light through an opened cap,
  sensor PWDN mid-stream, AVDD ripple injection: each must trip a health test.

## 11. Risks and what the first prototype must measure

1. **Conversion gain and read noise of the real sensor** (photon transfer):
   replaces the assumed K0 and decides the gain setting and the credited
   bits. If the OV2640 cannot reach ~1 DN/e- with acceptable read noise, the
   credited figure moves by about a bit either way.
2. **Is the raw path really raw?** Check that DSP bypass removes de-noise and
   defect correction (neighbour correlation should be ~0), whether black-level
   calibration can be frozen, and whether the two ADC channels differ.
3. **CH32V307 throughput**: DVP capture at 18-36 MHz PCLK into RAM while USBHS
   streams; sustained bulk MB/s; CPU cost of the extractors. All rate numbers
   for the device side are estimates until this is measured.
4. **DVP_D5 remap / lot code** (section 9) and the **FPC orientation**
   (verify with one module before buying boards in quantity).
5. **LED range**: required current is an estimate; R14/R15 and the exposure
   range may need changing. Also LED-to-sensor uniformity under the cap and
   the Bayer phase ratios under white light.
6. Rolling-shutter and row-noise structure, supply coupling from USB (HS
   packets at 8 kHz microframe rate) into AVDD: look for it in row-mean
   spectra.
7. Temperature: dark current and LED efficiency drift; the servo should
   absorb both.
8. Module variance: commodity OV2640 modules differ in flex length, lens and
   possibly in whether Y0/Y1 are bonded out; buy the common 21 mm
   ESP32-CAM type.
9. Not a certified design: no SP 800-90B validation, no tamper resistance,
   firmware and host in the trust base.

## 12. Sources

- Sanguinetti, Martin, Zbinden, Gisin, "Quantum random number generation on a
  mobile phone", Phys. Rev. X 4, 031056 (2014), arXiv:1405.0435
  (https://ar5iv.arxiv.org/html/1405.0435): operating point, Poisson entropy
  formula, technical noise assumed known to the adversary, 2000 -> 500 bit
  matrix extractor, ~3 bit/pixel projection.
- ID Quantique Quantis QRNG chips (LED + CMOS image sensor):
  https://www.idquantique.com/random-number-generation/products/ and "Quantum
  entropy model of an integrated QRNG chip", arXiv:2011.14129 (search-result
  summaries only; not read in full).
- OV2640 datasheet, Waveshare mirror
  (https://files.waveshare.com/wiki/common/OV2640DS_en.pdf): well capacity,
  S/N, dynamic range, supplies, frame/PCLK rates, 10-bit ADCs, BLC. This
  file is version 1.6 (February 2006), not 2.2 as this list said before
  2026-11-17; it gives the core supply as 1.2 V +/-5 %.
- OV2640 datasheet version 2.2 (February 2007),
  https://www.uctronics.com/download/OV2640_DS.pdf: core 1.3 V +/-5 %
  (Table 6: 1.24 / 1.3 / 1.36 V), supply currents; read 2026-11-17.
- Diodes Inc. AP2127 datasheet DS36478 rev 7-2
  (https://www.diodes.com/assets/Datasheets/AP2127.pdf): pinout, VREF,
  input range, enable thresholds, thermal resistance, feed-forward capacitor.
- JLCPCB rotation corrections: bennymeg/Fabrication-Toolkit
  `plugins/transformations.csv` and matthewlai/JLCKicadTools
  `jlc_kicad_tools/cpl_rotations_db.csv` (GitHub, fetched 2026-11-16).
- `REVIEW.md` (independent review, 2026-11-16) for the facts quoted from the
  CH32V307 datasheet V3.9, the EVT manual V1.9 and the ME6211 datasheet.
- Linux kernel `drivers/media/i2c/ov2640.c`: register names and bit values.
- Arducam OV2640/OV7670 comparison (24-pin pinout table, specs):
  https://www.arducam.com/blog/ov2640-vs-ov7670-detailed-comparisons-and-resources/
- AI-Thinker ESP32-CAM V1.6 schematic
  (https://github.com/SeeedDocument/forum_doc/raw/master/reg/ESP32_CAM_V1.6.pdf),
  maxlab Tokay-Lite KiCad files (https://github.com/maxlab-io/tokay-lite-pcb),
  Adafruit MEMENTO / OV5640 breakout Eagle files: connector orientation,
  pad-to-pin reversal, supply voltages.
- WCH CH32V307 datasheet CH32V307DS0 V3.0 (Chinese edition, LCSC mirror for
  C2943979): pin table, DVP timing (144 MHz), USBHS, note 8 on DVP_D5;
  https://github.com/openwch/ch32v307 for the EVT examples list.
- JLCPCB parts database mirror https://jlcsearch.tscircuit.com (prices,
  basic/extended), 2026-11-16; Global Sources GC0308 module listing; Arducam
  product page for the OV2640 module price.
- NIST SP 800-90B (health tests, vetted conditioning components): from
  memory, not re-read for this report.
