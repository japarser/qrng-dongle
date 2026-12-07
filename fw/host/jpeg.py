"""Bring-up step 1: OV2640 in JPEG mode, one frame over the DVP, saved as a file."""
import sys
import time

import ov2640_wch as tables
from dongle import Dongle

# DVP_CR0: V_POLAR (bit 1), 10-bit data (bits 5:4 = 1), JPEG (bit 6)
CR0_JPEG_10BIT = 0x52
FRAME_BYTES = 40000


def setup(d, width, height, pclk_div, clkrc):
    d.cam_lines(power=1, pwdn=0, reset=1)
    time.sleep(0.02)
    d.cam_lines(power=1, pwdn=0, reset=0)
    time.sleep(0.02)
    d.sccb_write([(0xff, 0x01), (0x12, 0x80)])
    time.sleep(0.1)
    d.sccb_write([(0xff, 0x01)])
    ident = [d.sccb_read(r) for r in (0x1c, 0x1d, 0x0a, 0x0b)]
    print('MID %02x%02x PID %02x VER %02x' % tuple(ident))
    d.sccb_write(tables.INIT)
    d.sccb_write(tables.YUV422)
    d.sccb_write(tables.JPEG)
    # output size (WCH OV2640_OutSize_Set) and clock dividers (OV2640_Speed_Set)
    w, h = width // 4, height // 4
    d.sccb_write([(0xff, 0x00), (0xe0, 0x04), (0x5a, w & 0xff), (0x5b, h & 0xff),
                  (0x5c, ((w >> 8) & 0x03) | ((h >> 6) & 0x04)), (0xe0, 0x00)])
    d.sccb_write([(0xff, 0x00), (0xd3, pclk_div), (0xff, 0x01), (0x11, clkrc)])


def grab(d, cols=512, timeout_ms=4000):
    stats = d.capture(CR0_JPEG_10BIT, 0, cols, 0, timeout_ms)
    print(stats)
    raw = d.dump(0, FRAME_BYTES)
    return stats, raw


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else 'frame.jpg'
    d = Dongle()
    print(d.version())
    setup(d, 320, 240, pclk_div=30, clkrc=1)
    time.sleep(1.5)  # let exposure and gain settle
    stats, raw = grab(d)
    open(out + '.raw', 'wb').write(raw)
    words = [raw[i] | raw[i + 1] << 8 for i in range(0, len(raw), 2)]
    print('first words:', ' '.join('%04x' % w for w in words[:24]))
    data = bytes((w >> 2) & 0xff for w in words)
    start = data.find(b'\xff\xd8')
    end = data.find(b'\xff\xd9', start + 2) if start >= 0 else -1
    print('SOI at %d, EOI at %d' % (start, end))
    if start >= 0 and end > start:
        open(out, 'wb').write(data[start:end + 2])
        print('wrote %s, %d bytes' % (out, end + 2 - start))
