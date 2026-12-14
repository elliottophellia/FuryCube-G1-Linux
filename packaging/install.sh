#!/usr/bin/env bash
# FuryCube G1 - system integration (udev rule, desktop launcher, icon, autostart).
#
#   sudo ./packaging/install.sh              install
#   sudo ./packaging/install.sh --uninstall  remove everything this script created
#
# The Python package itself is installed separately (see README):
#   pipx install ".[gui]"
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RULE_NAME="99-furycube-g1.rules"
RULE_DEST="/etc/udev/rules.d/${RULE_NAME}"

die() { echo "error: $*" >&2; exit 1; }

[[ "$(uname -s)" == "Linux" ]] || die "this script only supports Linux"
[[ $EUID -eq 0 ]] || die "root is required for the udev rule - run: sudo $0 $*"

TARGET_USER="${SUDO_USER:-root}"
TARGET_HOME="$(getent passwd "${TARGET_USER}" | cut -d: -f6)"
APPS="${TARGET_HOME}/.local/share/applications"
ICONS="${TARGET_HOME}/.local/share/icons/hicolor/512x512/apps"
AUTOSTART="${TARGET_HOME}/.config/autostart"

as_user() { sudo -u "${TARGET_USER}" "$@"; }

reload_udev() {
    udevadm control --reload-rules
    udevadm trigger --subsystem-match=hidraw --subsystem-match=input --action=change
}

if [[ "${1:-}" == "--uninstall" ]]; then
    rm -f "${RULE_DEST}" \
          "${APPS}/furycube-g1-hub.desktop" \
          "${ICONS}/furycube-g1.png" \
          "${AUTOSTART}/furycube-g1-input.desktop"
    reload_udev
    echo "Removed the udev rule, launcher, icon and autostart entry."
    exit 0
fi

install -m 0644 "${HERE}/${RULE_NAME}" "${RULE_DEST}"
echo "ok  ${RULE_DEST}"

as_user mkdir -p "${APPS}" "${ICONS}" "${AUTOSTART}"
as_user install -m 0644 "${HERE}/furycube-g1-hub.desktop" "${APPS}/furycube-g1-hub.desktop"
as_user install -m 0644 "${HERE}/furycube-g1.png" "${ICONS}/furycube-g1.png"
as_user install -m 0644 "${HERE}/furycube-g1-input.desktop" "${AUTOSTART}/furycube-g1-input.desktop"
echo "ok  launcher, icon and autostart entry for ${TARGET_USER}"

reload_udev
echo "ok  udev rules reloaded"

if ! id -nG "${TARGET_USER}" | tr ' ' '\n' | grep -qx plugdev; then
    echo "note: ${TARGET_USER} is not in the 'plugdev' group; the rule still grants access via uaccess,"
    echo "      but you can add the group with: sudo usermod -aG plugdev ${TARGET_USER}"
fi

echo
echo "Unplug and re-plug the dongle, then run:  furycube-g1 status"
