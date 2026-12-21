#!/usr/bin/env bash
# Dedicated Ubuntu 24.04 build guest only.
set -euo pipefail
test "$(id -u)" != 0
sudo apt-get update
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    bc bison build-essential ccache curl flex g++-multilib gcc-multilib git git-lfs \
    gnupg gperf imagemagick lib32readline-dev lib32z1-dev libelf-dev liblz4-tool \
    libncurses-dev libsdl1.2-dev libssl-dev libxml2 libxml2-utils lzop pngcrush \
    rsync schedtool squashfs-tools xsltproc zip zlib1g-dev python3 python-is-python3 \
    python3-protobuf protobuf-compiler python3-mako python3-yaml libxml-simple-perl \
    libwxgtk3.2-dev meson ninja-build pkg-config gettext device-tree-compiler \
    repo unzip file xz-utils ca-certificates openjdk-17-jdk-headless
git config --global user.name 'Munch Lineage build'
git config --global user.email 'munch-build@localhost'
git config --global color.ui false
git lfs install
if [ ! -e /swap-munch ] && [ "$(free -m | awk '/^Swap:/ {print $2}')" -lt 32768 ]; then
    sudo fallocate -l 48G /swap-munch
    sudo chmod 600 /swap-munch
    sudo mkswap /swap-munch
    sudo swapon /swap-munch
fi
df -h "$HOME"
free -h
