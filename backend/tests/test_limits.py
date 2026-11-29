"""Hostile or oversized media must be refused with a clear message, not crash the service or exhaust its memory."""
import io
import struct
import zlib

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def _png_bomb(width, height):
    """A valid PNG a few hundred KB big that claims to be width x height pixels."""
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    z, row, out = zlib.compressobj(9), b"\x00" * (width + 1), bytearray()
    for _ in range(height):
        out += z.compress(row)
    out += z.flush()
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", bytes(out)) + chunk(b"IEND", b""))


def test_a_decompression_bomb_image_is_refused_with_a_clear_message():
    url = client.post("/uploads", files={"file": ("bomb.png", io.BytesIO(_png_bomb(12000, 12000)))}).json()["file_url"]
    r = client.post("/lv-outline/predict", json={"file_url": url})
    assert r.status_code == 422 and "image" in r.json()["detail"].lower()
