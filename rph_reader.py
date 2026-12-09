"""Read the legacy and VisualKB headers of the observed binary RPH layout.

RPH is not a renamed CSV. Validate every boundary before interpreting samples;
unknown layouts fail explicitly instead of producing plausible-looking charts.
Source bytes are never changed. Timestamps remain UTC internally.
"""
from dataclasses import dataclass
import struct
import numpy as np


@dataclass
class Recording:
    names: list[str]
    values: np.ndarray
    milliseconds: np.ndarray
    gap_after: np.ndarray
    layout: str

    @property
    def seconds(self) -> np.ndarray:
        return self.milliseconds / 1000

    def elapsed_minutes(self, origin_ms=None) -> np.ndarray:
        if origin_ms is None:
            origin_ms = self.milliseconds[0]
        return (self.milliseconds - origin_ms) / 60_000

    @property
    def gaps(self) -> int:
        return int(np.count_nonzero(self.gap_after))


def read_rph(raw: bytes) -> Recording:
    if raw[:4] != b"\x81\x07\x0f\x2c":
        raise ValueError("Unrecognized file signature. The supported RPH headers are legacy and VisualKB.")
    # Some recordings place a length-prefixed VisualKB marker before the count.
    visualkb = raw[20:29] == b"\x08VisualKB"
    count_offset = 29 if visualkb else 21
    if len(raw) < count_offset + 2:
        raise ValueError("RPH signal count is truncated.")
    columns = struct.unpack_from("<H", raw, count_offset)[0]
    if not 1 <= columns <= 4096:
        raise ValueError("Invalid RPH signal count.")
    offset, names = count_offset + 2, []
    for _ in range(columns):
        if offset >= len(raw):
            raise ValueError("RPH signal list is truncated.")
        size = raw[offset]
        offset += 1
        if not size or offset + size > len(raw):
            raise ValueError("Invalid RPH signal name length.")
        try:
            name = raw[offset:offset + size].decode("ascii")
        except UnicodeDecodeError as exc:
            raise ValueError("Unsupported RPH signal-name encoding.") from exc
        if any(ord(c) < 32 for c in name):
            raise ValueError("RPH signal name contains control characters.")
        names.append(name)
        offset += size
    if len(set(names)) != columns or offset + 4 > len(raw):
        raise ValueError("Duplicate signal names or incomplete RPH header.")
    rows = struct.unpack_from("<I", raw, offset)[0]
    offset += 4
    stride = 2 + 4 * columns
    end = offset + rows * stride
    expected = end + 2 + rows * 12 + 4
    if rows == 0 or rows > 65535 or expected != len(raw):
        raise ValueError("RPH length does not match its sample counts; file is incomplete or uses another layout.")
    widths = np.ndarray((rows,), dtype="<u2", buffer=raw, offset=offset, strides=(stride,))
    if np.any(widths != columns) or struct.unpack_from("<H", raw, end)[0] != rows:
        raise ValueError("RPH sample widths or timestamp count do not match.")
    if raw[-4:] != b"\0" * 4:
        raise ValueError("Unsupported RPH footer.")
    values = np.ndarray((rows, columns), dtype="<f4", buffer=raw,
                        offset=offset + 2, strides=(stride, 4)).copy()
    stamps = np.ndarray((rows,), dtype=np.dtype([("s", "<u4"), ("ms", "<u2"),
                         ("bias", "<u2"), ("reserved", "<u4")]), buffer=raw, offset=end + 2)
    if np.any(stamps["ms"] >= 1000) or np.any(stamps["reserved"] != 0):
        raise ValueError("Unsupported RPH timestamp record.")
    milliseconds = stamps["s"].astype(np.int64) * 1000 + stamps["ms"]
    intervals = np.diff(milliseconds)
    if np.any(intervals <= 0):
        raise ValueError("RPH timestamps are duplicated or out of order.")
    return Recording(names, values, milliseconds, intervals > 5000,
                     "visualkb" if visualkb else "legacy")
