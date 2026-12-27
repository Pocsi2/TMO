"""Bounded PNG validation for screenshot evidence."""
import struct
import zlib


def validate_png(content):
    if not isinstance(content, bytes) or len(content) > 32 * 1024 * 1024 or content[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("a bounded PNG is required")
    pos, compressed, dimensions, ended = 8, bytearray(), None, False
    while pos + 12 <= len(content):
        size = struct.unpack_from(">I", content, pos)[0]
        tag = content[pos+4:pos+8]
        end = pos + 12 + size
        if end > len(content):
            raise ValueError("truncated PNG")
        data = content[pos+8:pos+8+size]
        crc = struct.unpack_from(">I", content, pos+8+size)[0]
        if zlib.crc32(tag + data) & 0xffffffff != crc:
            raise ValueError("invalid PNG checksum")
        if tag == b"IHDR":
            if pos != 8 or size != 13:
                raise ValueError("invalid PNG header")
            width, height, depth, color, compression, filtering, interlace = struct.unpack(">IIBBBBB", data)
            channels = {0: 1, 2: 3, 4: 2, 6: 4}.get(color)
            if not channels or depth != 8 or compression or filtering or interlace or not 0 < width <= 4096 or not 0 < height <= 4096:
                raise ValueError("unsupported PNG format or dimensions")
            dimensions = width, height, channels
        elif tag == b"IDAT":
            compressed.extend(data)
        elif tag == b"IEND":
            if size or end != len(content):
                raise ValueError("invalid PNG end")
            ended = True
            break
        pos = end
    if not dimensions or not ended or not compressed:
        raise ValueError("incomplete PNG")
    width, height, channels = dimensions
    expected = (width * channels + 1) * height
    decoder = zlib.decompressobj()
    try:
        pixels = decoder.decompress(compressed, expected + 1)
    except zlib.error as error:
        raise ValueError("invalid PNG image data") from error
    if (len(pixels) != expected or not decoder.eof or decoder.unused_data
            or any(pixels[i] > 4 for i in range(0, expected, width * channels + 1))):
        raise ValueError("invalid PNG scanlines")
    return width, height
