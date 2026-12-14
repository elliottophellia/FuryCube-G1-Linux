"""HID report descriptor parser.

Just enough parsing to find the top-level collections and the length of every
report, which is the minimum information needed before a vendor protocol can
be reverse engineered.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field

MAIN, GLOBAL, LOCAL = 0, 1, 2

TAG_INPUT, TAG_OUTPUT, TAG_FEATURE = 0x08, 0x09, 0x0B
TAG_COLLECTION, TAG_END_COLLECTION = 0x0A, 0x0C

TAG_USAGE_PAGE, TAG_REPORT_SIZE, TAG_REPORT_ID, TAG_REPORT_COUNT = 0x00, 0x07, 0x08, 0x09
TAG_USAGE = 0x00

STANDARD_PAGES = {
    0x01: "Generic Desktop",
    0x02: "Simulation",
    0x07: "Keyboard/Keypad",
    0x08: "LED",
    0x09: "Button",
    0x0A: "Ordinal",
    0x0B: "Telephony",
    0x0C: "Consumer",
    0x0D: "Digitizer",
}

REPORT_KINDS = {TAG_INPUT: "input", TAG_OUTPUT: "output", TAG_FEATURE: "feature"}


def usage_page_name(page: int) -> str:
    """Return a human-readable usage page name.

    Args:
        page: HID usage page number.

    Returns:
        The page name with its hex value; vendor-defined pages are flagged.
    """
    if 0xFF00 <= page <= 0xFFFF:
        return f"Vendor-defined (0x{page:04X})"
    name = STANDARD_PAGES.get(page)
    return f"{name} (0x{page:04X})" if name else f"Unknown (0x{page:04X})"


def is_vendor_page(page: int) -> bool:
    """Tell whether a usage page is unusual for a mouse (private channel candidate).

    Besides the official vendor range 0xFF00-0xFFFF, the G11 dongle uses pages
    0x0A and 0x0B (Ordinal/Telephony) for its configuration channel.

    Args:
        page: HID usage page number.

    Returns:
        True if the page is a candidate for a vendor-private channel.
    """
    return 0xFF00 <= page <= 0xFFFF or page in (0x0A, 0x0B)


@dataclass(frozen=True)
class Report:
    """One HID report.

    Attributes:
        kind: ``"input"``, ``"output"`` or ``"feature"``.
        report_id: Report ID (0 when the descriptor does not use IDs).
        length: Length in bytes, including the report ID byte when used.
    """

    kind: str
    report_id: int
    length: int

    def __str__(self) -> str:
        return f"{self.kind} id=0x{self.report_id:02X} len={self.length}"


@dataclass(frozen=True)
class Collection:
    """A top-level HID collection.

    Attributes:
        usage_page: Usage page of the collection.
        usage: Usage ID of the collection.
    """

    usage_page: int
    usage: int

    @property
    def vendor(self) -> bool:
        """Whether the collection lives on a vendor/non-standard usage page."""
        return is_vendor_page(self.usage_page)

    def __str__(self) -> str:
        return f"{usage_page_name(self.usage_page)} usage=0x{self.usage:04X}"


@dataclass
class Descriptor:
    """A parsed report descriptor.

    Attributes:
        collections: Top-level collections.
        reports: Reports with their computed lengths.
        raw: The unparsed descriptor bytes.
    """

    collections: list[Collection] = field(default_factory=list)
    reports: list[Report] = field(default_factory=list)
    raw: bytes = b""

    def has_collection(self, usage_page: int, usage: int) -> bool:
        """Tell whether a top-level collection with this page and usage exists."""
        return any(c.usage_page == usage_page and c.usage == usage for c in self.collections)

    def by_kind(self, kind: str) -> list[Report]:
        """Return the reports of one kind.

        Args:
            kind: ``"input"``, ``"output"`` or ``"feature"``.

        Returns:
            Matching reports.
        """
        return [r for r in self.reports if r.kind == kind]

    @property
    def has_vendor_collection(self) -> bool:
        """Whether any top-level collection is vendor/non-standard."""
        return any(c.vendor for c in self.collections)


def _items(desc: bytes) -> Iterator[tuple[int, int, int]]:
    """Yield ``(item_type, tag, value)`` tuples from descriptor bytes."""
    i, n = 0, len(desc)
    while i < n:
        prefix = desc[i]
        i += 1

        if prefix == 0xFE:  # long item: not used by real devices
            if i + 2 > n:
                return
            data_len = desc[i]
            i += 2 + data_len
            continue

        size = prefix & 0x03
        if size == 3:
            size = 4
        item_type = (prefix >> 2) & 0x03
        tag = (prefix >> 4) & 0x0F

        if i + size > n:
            return
        value = int.from_bytes(desc[i : i + size], "little") if size else 0
        i += size
        yield item_type, tag, value


def parse(desc: bytes) -> Descriptor:
    """Parse a report descriptor into collections and a report list.

    Args:
        desc: Raw report descriptor bytes.

    Returns:
        The parsed :class:`Descriptor`.
    """
    page = usage_id = report_id = report_size = report_count = 0
    depth = 0
    local_usages: list[int] = []
    bits: dict[tuple[str, int], int] = {}
    uses_report_id = False
    result = Descriptor(raw=desc)

    for item_type, tag, value in _items(desc):
        if item_type == GLOBAL:
            if tag == TAG_USAGE_PAGE:
                page = value
            elif tag == TAG_REPORT_SIZE:
                report_size = value
            elif tag == TAG_REPORT_ID:
                report_id = value
                uses_report_id = True
            elif tag == TAG_REPORT_COUNT:
                report_count = value

        elif item_type == LOCAL:
            if tag == TAG_USAGE:
                local_usages.append(value)

        elif item_type == MAIN:
            if tag == TAG_COLLECTION:
                if depth == 0:
                    usage_id = local_usages[0] if local_usages else 0
                    result.collections.append(Collection(page, usage_id))
                depth += 1
            elif tag == TAG_END_COLLECTION:
                depth = max(0, depth - 1)
            else:
                kind = REPORT_KINDS.get(tag)
                if kind:
                    key = (kind, report_id)
                    bits[key] = bits.get(key, 0) + report_size * report_count
            local_usages.clear()

    for (kind, rid), total_bits in sorted(bits.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        length = (total_bits + 7) // 8 + (1 if uses_report_id and rid else 0)
        result.reports.append(Report(kind, rid, length))

    return result


def hexdump(data: bytes, width: int = 16, indent: str = "  ") -> str:
    """Format bytes as a hexdump with an ASCII column.

    Args:
        data: Bytes to dump.
        width: Bytes per line.
        indent: Prefix for every line.

    Returns:
        The multi-line hexdump string.
    """
    lines = []
    for off in range(0, len(data), width):
        chunk = data[off : off + width]
        hexed = " ".join(f"{b:02X}" for b in chunk).ljust(width * 3 - 1)
        text = "".join(chr(b) if 0x20 <= b < 0x7F else "." for b in chunk)
        lines.append(f"{indent}{off:04X}  {hexed}  {text}")
    return "\n".join(lines)
