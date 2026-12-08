# qrng-dongle

A USB random-number dongle that harvests entropy from the shot noise of a
cheap camera sensor.

![Assembled board: CH32V307 microcontroller, USB-C, OV2640 camera module](docs/board.jpg)

An OV2640 camera module sits under a light-tight cap with its own LED. A
CH32V307 RISC-V microcontroller holds the illumination steady, reads raw frames
over the sensor's parallel (DVP) interface and turns the pixel noise into an
entropy stream over USB.

## What is in here

| Path | Contents |
|---|---|
| `REPORT.md` | The investigation: why a camera sensor, the entropy model, the design choices |
| `analysis/` | Entropy model |
| `gen/` | Python generators for the KiCad project (edit these, not the KiCad files) |
| `qrng-dongle.kicad_*`, `fab/`, `bom/` | KiCad 9 project, fabrication outputs, BOM and cost estimate |
| `mech/` | 3D-printable light caps (OpenSCAD) |
| `fw/` | Rust firmware (`ch32-hal`, Embassy) |
| `fw/host/` | Host-side Python tools: console, raw capture, entropy and quality checks |
| `REVIEW.md`, `STATUS.md` | Design review and the pre-build status notes |

## Hardware

- 72 x 26 mm, 4-layer board, single-sided assembly, USB-C.
- CH32V307VCT6, OV2640 module on a 24-pin 0.5 mm FPC connector, white LED for
  controlled illumination, four M2 holes for the light cap.
- Built by JLCPCB in November 2026 (two assembled boards). For a re-order, read
  the CPL rotation notes in `STATUS.md` first: three parts needed their
  placement corrected by hand.

## Firmware

`fw/` builds with Rust for `riscv32imafc-unknown-none-elf`. As of 0.6 the dongle enumerates with
the USB ID of the (discontinued) ChaosKey, so the Linux `chaoskey` driver binds
to it and feeds the kernel's entropy pool; a console mode and the scripts in
`fw/host/` are there for looking at raw frames and checking the output.

## Status

Working prototype. `STATUS.md` and `REVIEW.md` were written before the boards
were built and describe the design at that point. This is a hobby project:
the entropy claims in `REPORT.md` are a model plus bench measurements, not a
certification. Do not rely on it as your only source of randomness.

## License

MIT, see `LICENSE`.
