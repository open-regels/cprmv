# The image that builds the CPRMV specification: sh scripts/build-spec.sh.
#
# Every tool the build needs, pinned the way the API image is: the base by digest
# (Renovate keeps it current), pandoc and the PlantUML jar by SHA-256. The Debian
# packages come from the pinned base's apt sources and are not version-pinned.
# The build context is the repository root; build.Dockerfile.dockerignore keeps it
# to the one file copied below.
FROM node:26.14.0-bookworm@sha256:9f86aa4ebc43c4d83c6c53ed61ec5b969a5204c6c59af9ff36a1d566b9b6218f

# Chromium renders the ReSpec, Java and Graphviz draw the PlantUML diagrams,
# librsvg and TeX Live let pandoc make the PDF (with the Logius SVG logo).
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        chromium \
        default-jre-headless \
        graphviz \
        librsvg2-bin \
        lmodern \
        python3-venv \
        texlive-fonts-recommended \
        texlive-latex-base \
        texlive-latex-recommended \
    && rm -rf /var/lib/apt/lists/*

# pandoc 3: Debian bookworm's 2.17 cannot embed the SVG logo in the PDF. The base is
# a multi-architecture image, so an Apple Silicon Mac builds for arm64: the package
# of the build's own architecture, each with its checksum.
RUN arch=$(dpkg --print-architecture) \
    && case $arch in \
        amd64) sum=d7fac78b58b8c8da39254955eff321233ab97d74e8b2d461c0f0719a1fb5f357 ;; \
        arm64) sum=566334d71769d15dfabf6514882ad6a41d57c0400ded1b6677bd72de7ec66a3d ;; \
        *) echo "no pandoc package pinned for $arch" >&2; exit 1 ;; \
       esac \
    && curl -fsSL -o /tmp/pandoc.deb \
        "https://github.com/jgm/pandoc/releases/download/3.8.3/pandoc-3.8.3-1-$arch.deb" \
    && echo "$sum  /tmp/pandoc.deb" | sha256sum -c - \
    && dpkg -i /tmp/pandoc.deb \
    && rm /tmp/pandoc.deb

RUN mkdir /opt/plantuml \
    && curl -fsSL -o /opt/plantuml/plantuml.jar \
        https://github.com/plantuml/plantuml/releases/download/v1.2026.2/plantuml-epl-1.2026.2.jar \
    && echo "263240cea1166eebc404dc6f8f5bb868ae0b74cc45f5a3aada3df6e764bfa92b  /opt/plantuml/plantuml.jar" | sha256sum -c -

# rdflib for html/shaclgen.py, at the versions and hashes the API ships: the
# entries of rdflib and its one dependency, pyparsing, taken from
# serve_api/requirements.txt. Both are pure Python, so they install on Debian's
# Python as well. --require-hashes fails the build if rdflib ever needs a package
# that has no entry here.
COPY serve_api/requirements.txt /tmp/requirements.txt
RUN awk '/^(rdflib|pyparsing)==/ { keep = 1; print; next } keep && /^ +--hash=/ { print; next } { keep = 0 }' \
        /tmp/requirements.txt > /tmp/rdflib.txt \
    && python3 -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir --require-hashes -r /tmp/rdflib.txt \
    && rm /tmp/requirements.txt /tmp/rdflib.txt

# puppeteer (via respec) uses Debian's Chromium instead of downloading its own.
ENV PATH=/opt/venv/bin:$PATH \
    PUPPETEER_SKIP_DOWNLOAD=1 \
    PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium \
    PLANTUML_JAR=/opt/plantuml/plantuml.jar
