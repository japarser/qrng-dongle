"""Read entropy from the dongle. Usage: entropy.py <bytes> [output file]
Prints harvest statistics and simple checks on what was read."""
import sys, time
import numpy as np
from dongle import Dongle

want = int(sys.argv[1]) if len(sys.argv) > 1 else 65536
d = Dongle()
print(d.version())


def stats():
    out = {}
    for line in d.cmd('hs'):
        for kv in line.split():
            k, v = kv.split('=')
            out[k] = v if k == 'servo' else int(v, 16)
    return out


s0 = stats(); t0 = time.time()
print(s0)
out = bytearray()
while len(out) < want:
    chunk = d.cmd('e %x' % min(0xffff, want - len(out)))[0]
    out += chunk
    if not chunk:
        time.sleep(0.02)
s1 = stats(); dt = time.time() - t0
print(s1)
print('%d bytes in %.2f s = %.1f kB/s read; device produced %.1f kB/s' % (
    len(out), dt, len(out) / dt / 1e3, (s1['bytes'] - s0['bytes']) / dt / 1e3))
rows = s1['rows'] - s0['rows']
if rows:
    print('rows kept: %d of %d;' % (s1['kept_rows'] - s0['kept_rows'], rows))
    rows = max(1, s1['kept_rows'] - s0['kept_rows'])
    print('accepted pixels per kept row: %.0f of 1600; ones fraction on device: %.4f' % (
        (s1['accepted'] - s0['accepted']) / rows, (s1['ones'] - s0['ones']) / max(1, s1['bits'] - s0['bits'])))
a = np.frombuffer(bytes(out), dtype=np.uint8)
bits = np.unpackbits(a)
h = np.bincount(a, minlength=256)
print('P(1) %.5f (3 sigma %.5f); byte chi2 %.0f (expect ~255 +- 45); lag-1 bit corr %+.5f; lag-8 %+.5f' % (
    bits.mean(), 1.5 / np.sqrt(len(bits)), ((h - len(a) / 256) ** 2 / (len(a) / 256)).sum(),
    np.corrcoef(bits[:-1], bits[1:])[0, 1], np.corrcoef(bits[:-8], bits[8:])[0, 1]))
if len(sys.argv) > 2:
    open(sys.argv[2], 'wb').write(out)
