"""FURYCUBE HUB for Linux: native configuration tool for the FuryCube G1 mouse."""

__version__ = "2.0.0"

# USB identities (recovered from G1 MOUSE.exe, see docs/protocol.md).
# The Evision VS11M17A platform presents itself differently on the cable and
# through the 2.4 GHz receiver; both carry the same configuration channel.
VENDOR_ID = 0x320F
PRODUCT_ID_WIRED = 0x226E  # "EVISION 3-mode mouse"
PRODUCT_ID_DONGLE = 0x226F  # "Telink 2.4G Wireless Receiver"
PRODUCT_IDS = (PRODUCT_ID_WIRED, PRODUCT_ID_DONGLE)

# Older firmware recorded in the vendor DefaultData/Mouse.json.
LEGACY_VENDOR_ID = 0x0C45
