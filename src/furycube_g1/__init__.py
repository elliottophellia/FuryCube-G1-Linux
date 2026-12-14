"""FURYCUBE HUB for Linux: native configuration tool for the FuryCube G1 mouse."""

__version__ = "1.1.0"

# USB identifiers (recovered from FURYCUBE.exe, ``CMS_2_Page``)
DONGLE_VENDOR_ID = 0x1D57
DONGLE_PRODUCT_IDS = (0xFA60, 0xFA65, 0x2047)  # 2.4 GHz dongle / variants / wired

# Bluetooth LE mode: the BK3633 firmware reports a Microsoft placeholder
# VID/PID, so it must be matched by device name (``3-mode mouse``) as well.
BLE_PLACEHOLDER_IDS = (0x045E, 0x0077)
