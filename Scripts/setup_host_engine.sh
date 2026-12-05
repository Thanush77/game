#!/bin/zsh
set -eu
cd "${0:A:h:h}"
python3 -m venv .venv
mkdir -p ThirdParty/downloads ThirdParty/licenses Reports/local
.venv/bin/python -m pip download --disable-pip-version-check --only-binary=:all: --no-deps unicorn==2.1.4 -d ThirdParty/downloads
.venv/bin/python Scripts/record_host_engine.py
.venv/bin/python -m pip install --disable-pip-version-check --no-index --no-deps --find-links ThirdParty/downloads unicorn==2.1.4
