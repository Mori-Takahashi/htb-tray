FROM kalilinux/kali-rolling
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 python3-pyqt6 python3-pytest ruff openvpn iproute2 sudo pkexec adduser \
    dpkg-dev lintian ca-certificates shellcheck python3-yaml \
    && rm -rf /var/lib/apt/lists/*
