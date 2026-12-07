"""Photon transfer: per-pixel temporal variance against per-pixel mean over N
frames of one window, binned by mean. For a pixel collecting Poisson electrons,
variance = read noise^2 + K * (mean - black), with K the conversion gain in
DN per electron. Usage: ptc.py [led level 0-2] [exposure lines] [frames]"""
import sys, time
import numpy as np
from dongle import Dongle
import raw

led_level = int(sys.argv[1]) if len(sys.argv) > 1 else 0
exposure = int(sys.argv[2]) if len(sys.argv) > 2 else 1000
N = int(sys.argv[3]) if len(sys.argv) > 3 else 12
d = Dongle()
raw.setup(d)
raw.led(d, led_level)
W = H = 128
for gain in (1, 2, 4, 8, 16):
    raw.manual(d, gain, exposure)
    time.sleep(1.0)
    raw.window(d, 536, W, H)
    frames = np.stack([raw.window(d, 536, W, H) for _ in range(N)]).astype(float)
    mean = frames.mean(axis=0).ravel()
    var = frames.var(axis=0, ddof=1).ravel()
    ok = frames.max(axis=0).ravel() < 1000          # never near the clip
    edges = [0, 8, 12, 16, 24, 32, 48, 64, 96, 128, 192, 256, 384, 512, 768, 1000]
    print('gain %2d: frame mean %.1f, median pixel %.1f, pixels at clip %d' % (gain, mean.mean(), np.median(mean), (~ok).sum()))
    xs, ys, ns = [], [], []
    for lo, hi in zip(edges, edges[1:]):
        sel = ok & (mean >= lo) & (mean < hi)
        if sel.sum() >= 20:
            xs.append(mean[sel].mean()); ys.append(var[sel].mean()); ns.append(sel.sum())
            print('   mean %6.1f  var %8.2f  n %5d' % (xs[-1], ys[-1], ns[-1]))
    if len(xs) >= 3:
        k, c = np.polyfit(xs, ys, 1, w=np.sqrt(ns))
        print('   fit: var = %.3f * mean + %.2f   ->  K = %.3f DN/e- (%.2f e-/DN)' % (k, c, k, 1 / k))
raw.led(d, 0)
