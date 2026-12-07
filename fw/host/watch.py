"""Print the illumination loop's state several times a second.
Usage: watch.py [seconds] [command to send first, e.g. "h 1"]"""
import sys, time, glob
from dongle import Dongle

t_end = float(sys.argv[1]) if len(sys.argv) > 1 else 6
while not glob.glob('/dev/cu.usbmodem*'):
    time.sleep(0.05)
time.sleep(0.3)
d = Dongle(timeout=3)
if len(sys.argv) > 2:
    d.cmd(sys.argv[2])


def hs():
    out = {}
    for line in d.cmd('hs'):
        for kv in line.split():
            k, v = kv.split('=')
            out[k] = v if k == 'servo' else int(v, 16)
    return out


t0 = time.time(); last = None
while time.time() - t0 < t_end:
    s = hs()
    key = (s['frames'], s['servo'], s['led_duty'], s['exposure'])
    if key != last:
        print('%5.2f s  frame %3d  mean %4d  exposure %4d  led %s duty %5d  %-10s kept %d/%d rows' % (
            time.time() - t0, s['frames'], s['mean'], s['exposure'], 'high' if s['led_high'] else 'fine',
            s['led_duty'], s['servo'], s['kept_rows'], s['rows']))
        last = key
    time.sleep(0.05)
