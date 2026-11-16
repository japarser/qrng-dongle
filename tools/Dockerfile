# KiCad 9 headless toolbox (kicad-cli + pcbnew python + freerouting) used to
# generate and verify this project. Built for linux/arm64 from Debian trixie
# because the official kicad/kicad image has no arm64 build.
FROM debian:trixie
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      kicad kicad-symbols kicad-footprints python3 default-jre-headless curl ca-certificates zip \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /work
# global library tables so ERC/DRC can resolve the stock libraries
RUN mkdir -p /root/.config/kicad/9.0 \
    && cp /usr/share/kicad/template/sym-lib-table /usr/share/kicad/template/fp-lib-table /root/.config/kicad/9.0/
# Freerouting 1.9.0 needs a display even in batch mode
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends xvfb xauth libxrender1 libxtst6 libxi6 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
# ... and a JRE with AWT (the headless JRE throws HeadlessException)
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends default-jre \
    && rm -rf /var/lib/apt/lists/*
