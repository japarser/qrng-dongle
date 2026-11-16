#!/bin/sh
# Autoroute routing/qrng.dsn -> routing/qrng.ses with Freerouting (headless).
# Jar: https://github.com/freerouting/freerouting/releases/download/v2.1.0/freerouting-2.1.0.jar
set -e
JAR=tools/freerouting-2.1.0.jar
exec java -Djava.awt.headless=true -jar "$JAR" --gui.enabled=false -da \
     -de routing/qrng.dsn -do routing/qrng.ses -mp "${1:-40}" -mt 1
