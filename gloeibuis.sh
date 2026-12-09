#!/usr/bin/env bash
set -euo pipefail
# De Gloeibuis for Linux: checks the system packages, makes .venv-linux once and starts the radio.
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

if ! command -v python3 >/dev/null; then
    echo "Install Python 3 first (see README.md)."
    exit 1
fi

if ! python3 -c 'import tkinter, gi; gi.require_version("Gst", "1.0"); from gi.repository import Gst' 2>/dev/null; then
    echo "Missing Linux audio packages. See README.md."
    echo "Debian/Ubuntu:"
    echo "sudo apt install python3-venv python3-tk python3-gi gir1.2-gstreamer-1.0 gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-plugins-bad gstreamer1.0-libav gstreamer1.0-pulseaudio"
    exit 1
fi

if [[ ! -x .venv-linux/bin/python ]]; then
    python3 -m venv --system-site-packages .venv-linux || {
        echo "Could not create the environment. Install python3-venv (see README.md)."
        exit 1
    }
fi
if ! .venv-linux/bin/python -c 'import requests, bs4' 2>/dev/null; then
    .venv-linux/bin/python -m pip install -r requirements.txt
fi
exec .venv-linux/bin/python gloeibuis.py "$@"
