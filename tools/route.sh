#!/bin/sh
# Autoroute routing/qrng.dsn -> routing/qrng.ses with Freerouting 1.9.0 (batch mode under Xvfb).
# Jar (not committed): https://github.com/freerouting/freerouting/releases/download/v1.9.0/freerouting-1.9.0.jar
# (2.1.0 was tried first: its session files did not match the routing state it reported.)
set -e
rm -f routing/qrng.ses
exec xvfb-run -a java -jar tools/freerouting-1.9.0.jar -de routing/qrng.dsn -do routing/qrng.ses -mp "${1:-100}" -dct 1
