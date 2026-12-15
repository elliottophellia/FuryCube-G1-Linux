"""Tests for the HID report-descriptor parser."""

from furycube_g1.hid import descriptor as hidparse

MOUSE_DESC = bytes(
    [
        0x05,
        0x01,  # Usage Page (Generic Desktop)
        0x09,
        0x02,  # Usage (Mouse)
        0xA1,
        0x01,  # Collection (Application)
        0x85,
        0x01,  #   Report ID (1)
        0x09,
        0x01,  #   Usage (Pointer)
        0xA1,
        0x00,  #   Collection (Physical)
        0x05,
        0x09,  #     Usage Page (Button)
        0x19,
        0x01,
        0x29,
        0x03,
        0x15,
        0x00,
        0x25,
        0x01,
        0x95,
        0x03,
        0x75,
        0x01,
        0x81,
        0x02,  # 3 button bits
        0x95,
        0x01,
        0x75,
        0x05,
        0x81,
        0x03,  # 5 padding bits
        0x05,
        0x01,
        0x09,
        0x30,
        0x09,
        0x31,
        0x15,
        0x81,
        0x25,
        0x7F,
        0x75,
        0x08,
        0x95,
        0x02,
        0x81,
        0x06,  # X and Y, 8 bits each
        0xC0,
        0xC0,
    ]
)

VENDOR_DESC = bytes(
    [
        0x06,
        0x00,
        0xFF,  # Usage Page (Vendor 0xFF00)
        0x09,
        0x01,
        0xA1,
        0x01,
        0x85,
        0x05,  # Report ID (5)
        0x15,
        0x00,
        0x26,
        0xFF,
        0x00,
        0x75,
        0x08,
        0x95,
        0x40,
        0xB1,
        0x02,  # Feature, 64 bytes
        0xC0,
    ]
)

# Usage page 0x0A (Ordinal) — a standard page the G1 does not use.
ORDINAL_DESC = bytes(
    [
        0x05,
        0x0A,
        0x09,
        0x00,
        0xA1,
        0x01,
        0x85,
        0x08,
        0x15,
        0x00,
        0x26,
        0xFF,
        0x00,
        0x75,
        0x08,
        0x95,
        0x10,
        0xB1,
        0x02,  # Feature, 16 bytes
        0xC0,
    ]
)


class TestDescriptor:
    def test_mouse_collection_and_report_length(self):
        desc = hidparse.parse(MOUSE_DESC)
        assert len(desc.collections) == 1
        assert desc.collections[0].usage_page == 0x01
        assert desc.collections[0].usage == 0x02
        assert not desc.collections[0].vendor
        # 3 button bits + 5 padding + 2 motion bytes = 3 data bytes, +1 report ID byte
        assert desc.by_kind("input") == [hidparse.Report("input", 1, 4)]
        assert desc.by_kind("feature") == []

    def test_vendor_feature_report(self):
        desc = hidparse.parse(VENDOR_DESC)
        assert desc.collections[0].usage_page == 0xFF00
        assert desc.collections[0].vendor
        assert desc.has_vendor_collection
        assert desc.by_kind("feature") == [hidparse.Report("feature", 5, 65)]

    def test_vendor_page_range_only(self):
        # only the 0xFF00-0xFFFF range is vendor-defined on the G1
        assert not hidparse.parse(ORDINAL_DESC).has_vendor_collection
        assert hidparse.parse(ORDINAL_DESC).by_kind("feature")[0].length == 17

    def test_usage_page_name(self):
        assert "Vendor-defined" in hidparse.usage_page_name(0xFF00)
        assert "Generic Desktop" in hidparse.usage_page_name(0x01)
        assert "Unknown" in hidparse.usage_page_name(0x99)

    def test_truncated_descriptor_never_crashes(self):
        for cut in range(1, len(MOUSE_DESC)):
            hidparse.parse(MOUSE_DESC[:cut])

    def test_empty_descriptor(self):
        desc = hidparse.parse(b"")
        assert desc.collections == []
        assert desc.reports == []

    def test_hexdump_format(self):
        out = hidparse.hexdump(bytes(range(0x20)))
        assert len(out.splitlines()) == 2
        assert "0000" in out
