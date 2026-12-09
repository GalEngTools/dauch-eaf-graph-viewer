from pathlib import Path
import struct

directory = Path("outputs/clean-acceptance")
directory.mkdir(parents=True, exist_ok=True)

def recording(start):
    raw = bytearray(struct.pack("<4s17xH", b"\x81\x07\x0f\x2c", 1) + b"\x08Response")
    raw.extend(struct.pack("<I", 8))
    for index in range(8):
        raw.extend(struct.pack("<Hf", 1, start + index))
    raw.extend(struct.pack("<H", 8))
    for index in range(8):
        raw.extend(struct.pack("<IHHI", 1000 + index, 0, 0, 0))
    return bytes(raw + b"\0" * 4)

(directory / "legacy.rph").write_bytes(recording(1))
visualkb = recording(20)
(directory / "visualkb.rph").write_bytes(visualkb[:20] + b"\x08VisualKB" + visualkb[21:])
