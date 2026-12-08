"""Raw (DSP-bypassed) 10-bit capture of a cropped window, for bring-up and calibration."""
import time

import numpy as np

import ov2640_wch as tables
from dongle import Dongle

DVP = 0x50050000
GPIOB = 0x40010C00
# DVP_CR0: 10-bit data, VSYNC polarity 0 (the bypassed sensor's VSYNC is the
# inverse of the DSP's); DVP_CR1: crop
CR0_RAW10 = 0x10
CR1_CROP = 0x20


def gain_reg(multiplier):
    """GAIN register for an analogue gain of 1..31 (x2 stages, then 1/16 steps)."""
    bits = 0
    while multiplier >= 2 and bits != 0xf0:
        bits = (bits << 1 | 0x10) & 0xf0
        multiplier /= 2
    return bits | min(15, round((multiplier - 1) * 16))


def setup(d):
    d.cam_lines(1, 0, 1); time.sleep(0.02); d.cam_lines(1, 0, 0); time.sleep(0.02)
    d.sccb_write([(0xff, 0x01), (0x12, 0x80)]); time.sleep(0.1)
    d.sccb_write(tables.INIT)
    d.sccb_write([(0xff, 0x00), (0x05, 0x01)])        # R_BYPASS: sensor data straight out
    d.sccb_write([(0xff, 0x01), (0x11, 0x01)])        # CLKRC: XCLK / 2


def manual(d, gain, exposure):
    """AGC and AEC off; analogue gain multiplier and exposure in lines."""
    d.sccb_write([(0xff, 0x01), (0x13, 0xe0), (0x00, gain_reg(gain)),
                  (0x45, (exposure >> 10) & 0x3f), (0x10, (exposure >> 2) & 0xff)])
    reg04 = d.sccb_read(0x04)
    d.sccb_write([(0x04, (reg04 & ~3) | (exposure & 3))])


def led(d, level):
    """0: off, 1: fine range (PB0 high), 2: high range (PB1 driven low as well)."""
    cfg = d.peek(GPIOB)[0] & ~0xf0
    d.poke(GPIOB + (0x10 if level else 0x14), 1)
    d.poke(GPIOB + 0x14, 2)
    d.poke(GPIOB, cfg | (0x20 if level == 2 else 0x40))


def window(d, y0, w, h):
    """Rows y0..y0+h, columns 0..w. (A non-zero horizontal offset makes the
    DVP produce several chunks per line, so the window starts at column 0.)"""
    d.poke(DVP + 0x18, 0, 16)
    d.poke(DVP + 0x1a, y0, 16)
    d.poke(DVP + 0x1c, w, 16)
    d.poke(DVP + 0x1e, h, 16)
    stats = d.capture(CR0_RAW10, CR1_CROP, w, h, 3000)
    if not stats['done'] or stats['rows'] not in (h, h + 1) or stats['fifo_ov']:
        raise RuntimeError('capture failed: %r' % stats)
    return np.frombuffer(d.dump(0, 2 * w * h), dtype='<u2').reshape(h, w).astype(np.int32)
