"""Set the sensor clock register and report the harvest rate.
Usage: rate.py <CLKRC hex> [seconds]   (bit 7: clock doubler, bits 5:0: divider - 1)"""
import sys, time
from dongle import Dongle

d = Dongle(timeout=3)


def hs():
    out = {}
    for line in d.cmd('hs'):
        for kv in line.split():
            k, v = kv.split('=')
            out[k] = v if k == 'servo' else int(v, 16)
    return out


clkrc = int(sys.argv[1], 16)
seconds = float(sys.argv[2]) if len(sys.argv) > 2 else 4
d.sccb_write([(0xff, 0x01), (0x11, clkrc)])
time.sleep(5)
a = hs(); t = time.time(); time.sleep(seconds); b = hs(); dt = time.time() - t
rows = b['rows'] - a['rows']
print('CLKRC %02x: %5.0f rows/s, %6.1f kB/s, kept %d of %d rows, late %d, fifo ov %d, bad frames %d, mean %d, exposure %d, servo %s%s' % (
    clkrc, rows / dt, (b['bytes'] - a['bytes']) / dt / 1e3, b['kept_rows'] - a['kept_rows'], rows,
    b['late_rows'] - a['late_rows'], b['fifo_ov'] - a['fifo_ov'], b['bad_frames'] - a['bad_frames'], b['mean'], b['exposure'], b['servo'],
    ''.join(', handler %s us' % b[k] for k in ('isr_us',) if k in b)))
