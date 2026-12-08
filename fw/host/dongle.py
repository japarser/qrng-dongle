"""Host side of the console (see fw/src/main.rs for the protocol).

The console is a vendor USB interface, not a serial port: commands go out on
a bulk endpoint, replies come back packet by packet on an interrupt endpoint.
Needs pyusb and libusb-package:
    uv run --with pyusb --with libusb-package python <script>
On Linux, opening the device needs root or a udev rule granting access."""
import time
import usb.core
import usb.util
import libusb_package

USB_ID = dict(idVendor=0x1d50, idProduct=0x60c6)   # the ChaosKey ID the firmware presents
CONSOLE = dict(bInterfaceClass=0xff, bInterfaceSubClass=1)
PACKET = 512


class CommandError(Exception):
    pass


def wait_for_device(timeout=10.0):
    """Block until the dongle is on the bus (for use after a reset)."""
    t0 = time.time()
    while libusb_package.find(**USB_ID) is None:
        if time.time() - t0 > timeout:
            raise SystemExit('dongle not found')
        time.sleep(0.05)


class Dongle:
    def __init__(self, timeout=12.0):
        self.dev = libusb_package.find(**USB_ID)
        if self.dev is None:
            raise SystemExit('dongle not found')
        intf = usb.util.find_descriptor(self.dev.get_active_configuration(), **CONSOLE)
        if intf is None:
            raise SystemExit('device has no console interface (a real ChaosKey, or old firmware?)')
        direction = lambda e: usb.util.endpoint_direction(e.bEndpointAddress)
        self.ep_out = usb.util.find_descriptor(intf, custom_match=lambda e: direction(e) == usb.util.ENDPOINT_OUT)
        self.ep_in = usb.util.find_descriptor(intf, custom_match=lambda e: direction(e) == usb.util.ENDPOINT_IN)
        usb.util.claim_interface(self.dev, intf.bInterfaceNumber)
        self.timeout_ms = int(timeout * 1000)
        self.buf = bytearray()
        # throw away whatever an interrupted earlier session left unsent
        try:
            while True:
                self.ep_in.read(PACKET, timeout=50)
        except usb.core.USBTimeoutError:
            pass

    def _fill(self, size=PACKET):
        try:
            self.buf += bytes(self.ep_in.read(size, timeout=self.timeout_ms))
        except usb.core.USBTimeoutError:
            raise CommandError('timeout, got %r' % bytes(self.buf[:80]))

    def _line(self):
        while b'\n' not in self.buf:
            self._fill()
        line, _, rest = bytes(self.buf).partition(b'\n')
        self.buf = bytearray(rest)
        return line.decode()

    def _data(self, n):
        while len(self.buf) < n:
            # Data starts on a packet boundary and comes in full packets, so
            # the whole packets of it can be fetched in one transfer.
            whole = (n - len(self.buf)) // PACKET * PACKET
            self._fill(whole if whole and not self.buf else PACKET)
        data = bytes(self.buf[:n])
        del self.buf[:n]
        return data

    def cmd(self, text):
        """Send one command; return its reply lines (without the final ok)."""
        self.ep_out.write(text.encode() + b'\n', timeout=self.timeout_ms)
        lines = []
        while True:
            line = self._line()
            if line == 'ok':
                return lines
            if line.startswith('err'):
                raise CommandError('%s -> %s %s' % (text[:60], line, lines))
            if line.startswith('data '):
                n = int(line.split()[1], 16)
                lines.append(self._data(n))
            else:
                lines.append(line)

    def version(self):
        return self.cmd('v')[0]

    def peek(self, addr, count=1, width=32):
        return [int(w, 16) for w in self.cmd('r%d %x %x' % (width, addr, count))[0].split()]

    def poke(self, addr, value, width=32):
        self.cmd('w%d %x %x' % (width, addr, value))

    def sccb_read(self, reg):
        return int(self.cmd('sr %x' % reg)[0], 16)

    def sccb_write(self, pairs):
        """pairs: iterable of (reg, value)"""
        pairs = list(pairs)
        for i in range(0, len(pairs), 40):
            self.cmd('sw ' + ' '.join('%x %x' % p for p in pairs[i:i + 40]))

    def cam_lines(self, power, pwdn, reset):
        self.cmd('cam %d %d %d' % (power, pwdn, reset))

    def capture(self, cr0, cr1, cols, rows, timeout_ms):
        """Returns the firmware's statistics as a dict of ints."""
        line = self.cmd('cap %x %x %x %x %x' % (cr0, cr1, cols, rows, timeout_ms))[0]
        return {k: int(v, 16) for k, v in (kv.split('=') for kv in line.split())}

    def dump(self, offset, length):
        return self.cmd('d %x %x' % (offset, length))[0]
