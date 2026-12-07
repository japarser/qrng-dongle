"""Read a block of entropy and run simple statistical checks on it.
Usage: quality.py <bytes> [CLKRC hex]"""
import sys, time
import numpy as np
from dongle import Dongle

want = int(sys.argv[1])
d = Dongle()
if len(sys.argv) > 2:
    d.sccb_write([(0xff, 0x01), (0x11, int(sys.argv[2], 16))])
    time.sleep(6)
    while d.cmd('e ffff')[0]:        # discard what was made at the old setting
        pass
out = bytearray(); t0 = time.time()
while len(out) < want:
    chunk = d.cmd('e %x' % min(0xffff, want - len(out)))[0]
    out += chunk
    if not chunk:
        time.sleep(0.02)
dt = time.time() - t0
a = np.frombuffer(bytes(out), dtype=np.uint8)
bits = np.unpackbits(a).astype(np.int8)
n = len(bits)
h = np.bincount(a, minlength=256)
chi = ((h - len(a) / 256) ** 2 / (len(a) / 256)).sum()
print('%s: %d bytes, %.0f kB/s' % (sys.argv[2] if len(sys.argv) > 2 else 'current clock', len(a), len(a) / dt / 1e3))
print('  P(1) = %.5f, %+.1f sigma' % (bits.mean(), (bits.mean() - 0.5) * 2 * np.sqrt(n)))
print('  byte chi2 = %.0f, %+.1f sigma (255 dof)' % (chi, (chi - 255) / np.sqrt(510)))
c = bits * 2 - 1
lags = [1, 2, 3, 4, 7, 8, 9, 16, 50 * 8, 400, 800, 400 * 1200]
print('  bit autocorrelation in sigma, lag: ' + ', '.join('%d: %+.1f' % (k, (c[:-k] * c[k:]).mean() * np.sqrt(n - k)) for k in lags))
