"""Host side of the bring-up console (see fw/src/main.rs for the protocol)."""
import glob
import serial


class CommandError(Exception):
    pass


class Dongle:
    def __init__(self, port=None, timeout=12.0):
        if port is None:
            ports = glob.glob('/dev/cu.usbmodem*')
            if len(ports) != 1:
                raise SystemExit('expected one /dev/cu.usbmodem* port, found %r' % ports)
            port = ports[0]
        self.ser = serial.Serial(port, timeout=timeout)
        self.ser.reset_input_buffer()

    def _line(self):
        line = self.ser.readline()
        if not line.endswith(b'\n'):
            raise CommandError('timeout, got %r' % line)
        return line.decode().rstrip('\n')

    def cmd(self, text):
        """Send one command; return its reply lines (without the final ok)."""
        self.ser.write(text.encode() + b'\n')
        lines = []
        while True:
            line = self._line()
            if line == 'ok':
                return lines
            if line.startswith('err'):
                raise CommandError('%s -> %s %s' % (text[:60], line, lines))
            if line.startswith('data '):
                n = int(line.split()[1], 16)
                data = self.ser.read(n)
                if len(data) != n:
                    raise CommandError('short dump: %d of %d' % (len(data), n))
                lines.append(data)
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
