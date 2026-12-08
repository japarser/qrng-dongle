"""Test of the 'XOR of four pixel LSBs' extractor on raw windows.
Usage: lsb.py [gain] [frames] [led level]"""
import sys, time
import numpy as np
from dongle import Dongle
import raw

gain = int(sys.argv[1]) if len(sys.argv) > 1 else 31
N = int(sys.argv[2]) if len(sys.argv) > 2 else 40
LO, HI = 64, 960            # accept LO <= value < HI
d = Dongle()
raw.setup(d)
raw.led(d, int(sys.argv[3]) if len(sys.argv) > 3 else 0)
raw.manual(d, gain, int(sys.argv[4]) if len(sys.argv) > 4 else 1000)
if len(sys.argv) > 5: d.sccb_write([(0xff, 0x01), (0x11, int(sys.argv[5]))])
time.sleep(1.0)
raw.window(d, 536, 128, 128)
frames = np.stack([raw.window(d, 536, 128, 128) for _ in range(N)])
raw.led(d, 0)
flat = frames.reshape(N, -1)
print('gain %d, %d frames: mean %.1f, at 0: %.1f%%, at 1023: %.2f%%, temporal sd of a median pixel %.1f' % (
    gain, N, flat.mean(), 100 * (flat == 0).mean(), 100 * (flat >= 1022).mean(),
    np.median(flat.std(axis=0))))
hist = np.bincount(flat.ravel(), minlength=1024)
mid = hist[LO:HI]
print('codes %d..%d: %d samples, never-seen codes %d, even/odd code totals %d / %d' % (
    LO, HI, mid.sum(), (mid == 0).sum(), mid[0::2].sum(), mid[1::2].sum()))
for bit in range(3):
    ones = sum(hist[c] for c in range(LO, HI) if c >> bit & 1)
    print('  bit %d of accepted samples: P(1) = %.4f' % (bit, ones / mid.sum()))

def report(name, bits):
    n = len(bits); p = bits.mean()
    lag1 = np.corrcoef(bits[:-1], bits[1:])[0, 1]
    by = np.packbits(bits[:n // 8 * 8]); bh = np.bincount(by, minlength=256)
    chi = ((bh - len(by) / 256) ** 2 / (len(by) / 256)).sum()
    print('%-34s n %7d  P(1) %.4f (3 sigma %.4f)  lag-1 corr %+.4f  byte chi2 %.0f (expect ~255)' % (
        name, n, p, 1.5 / np.sqrt(n), lag1, chi))

seq = flat.ravel()                      # stream order: rows, then frames
acc = seq[(seq >= LO) & (seq < HI)]
lsb = (acc & 1).astype(np.uint8)
report('raw LSB of accepted pixels', lsb)
x4 = lsb[:len(lsb) // 4 * 4].reshape(-1, 4).sum(axis=1) & 1
report('LSB of sum of 4', x4.astype(np.uint8))
par = (np.bitwise_count(acc.astype(np.uint16)) & 1).astype(np.uint8)
report('parity of accepted pixels', par)
report('XOR of 4 pixel parities', par[:len(par) // 4 * 4].reshape(-1, 4).sum(axis=1).astype(np.uint8) & 1)
s4 = acc[:len(acc) // 4 * 4].reshape(-1, 4).sum(axis=1).astype(np.uint16)
report('parity of the sum of 4', (np.bitwise_count(s4) & 1).astype(np.uint8))
# the same pixel in consecutive frames: is its LSB new each time?
a, b = flat[:-1], flat[1:]
ok = (a >= LO) & (a < HI) & (b >= LO) & (b < HI)
print('same pixel, next frame: P(LSB equal) = %.4f, P(parity equal) = %.4f over %d pairs' % (((a ^ b) & 1 == 0)[ok].mean(), ((np.bitwise_count((a ^ b).astype(np.uint16)) & 1) == 0)[ok].mean(), ok.sum()))
