"""Read the entropy stream interface (the one the Linux chaoskey driver uses)
directly with libusb, the way that driver does: 64-byte bulk IN reads.
Usage: stream.py [bytes]"""
import sys, time
import numpy as np
import usb.core, usb.util
import libusb_package

want = int(sys.argv[1]) if len(sys.argv) > 1 else 1_000_000
dev = libusb_package.find(idVendor=0x1d50, idProduct=0x60c6)   # the ChaosKey ID the firmware presents
if dev is None:
    raise SystemExit('dongle not found')
cfg = dev.get_active_configuration()
print('interfaces:', ', '.join('%d: class %02x, endpoints %s' % (
    i.bInterfaceNumber, i.bInterfaceClass, ' '.join('%02x/%d' % (e.bEndpointAddress, e.wMaxPacketSize) for e in i)) for i in cfg))
intf = next(i for i in cfg if i.bInterfaceClass == 0xff and i.bInterfaceSubClass == 0)
ep = next(e for e in intf if usb.util.endpoint_direction(e.bEndpointAddress) == usb.util.ENDPOINT_IN
          and usb.util.endpoint_type(e.bmAttributes) == usb.util.ENDPOINT_TYPE_BULK)
usb.util.claim_interface(dev, intf.bInterfaceNumber)
out = bytearray(); sizes = {}; t0 = time.time()
while len(out) < want:
    data = ep.read(64, timeout=1000)        # chaoskey: 64 bytes, 1 s timeout
    sizes[len(data)] = sizes.get(len(data), 0) + 1
    out += bytes(data)
dt = time.time() - t0
usb.util.release_interface(dev, intf.bInterfaceNumber)
a = np.frombuffer(bytes(out), dtype=np.uint8)
bits = np.unpackbits(a); h = np.bincount(a, minlength=256)
chi = ((h - len(a) / 256) ** 2 / (len(a) / 256)).sum()
print('%d bytes in %.2f s = %.0f kB/s; read sizes %s' % (len(a), dt, len(a) / dt / 1e3, sizes))
print('P(1) = %.5f (%+.1f sigma), byte chi2 = %.0f (%+.1f sigma)' % (
    bits.mean(), (bits.mean() - 0.5) * 2 * np.sqrt(len(bits)), chi, (chi - 255) / np.sqrt(510)))
