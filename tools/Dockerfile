# KiCad 9 headless toolbox (kicad-cli + pcbnew python + freerouting) used to
# generate and verify this project. Built for linux/arm64 from Debian trixie
# because the official kicad/kicad image has no arm64 build.
FROM debian:trixie
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      kicad kicad-symbols kicad-footprints python3 default-jre-headless curl ca-certificates zip \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /work
