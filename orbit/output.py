"""Write the P3 file plus an optional lossless GitHub preview from the same pixels."""

from pathlib import Path
from struct import pack
from zlib import compress, crc32


def write_ppm(path: Path, rows: list[bytes]) -> None:
    width = len(rows[0]) // 3
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="ascii", newline="\n") as file:
        print("P3", file=file)
        print(width, len(rows), file=file)
        print(255, file=file)
        for row in rows:
            for i in range(0, len(row), 3):
                print(row[i], row[i + 1], row[i + 2], file=file)


def write_preview(path: Path, rows: list[bytes]) -> None:
    """A minimal RGB PNG encoder using only byte packing and DEFLATE."""
    def chunk(tag: bytes, data: bytes) -> bytes:
        payload = tag + data
        return pack(">I", len(data)) + payload + pack(">I", crc32(payload))

    # RGB, 8 bits per channel, no interlacing. Zero selects the raw scanline filter.
    header = pack(">IIBBBBB", len(rows[0]) // 3, len(rows), 8, 2, 0, 0, 0)
    scanlines = b"".join(b"\x00" + row for row in rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
                     + chunk(b"IDAT", compress(scanlines, 9)) + chunk(b"IEND", b""))
