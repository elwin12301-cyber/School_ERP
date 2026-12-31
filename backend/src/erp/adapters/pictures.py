"""Redraws uploaded pictures, so that nothing but their pixels is kept."""

import io
from typing import Literal

from PIL import Image, ImageOps, UnidentifiedImageError

from erp.core.errors import invalid

MAX_PIXELS = 50_000_000


def redraw(data: bytes, longest_side: int, kind: Literal["WEBP", "JPEG"]) -> bytes:
    """Scan the file before calling this. Location and other hidden data are lost."""
    try:
        with Image.open(io.BytesIO(data), formats=("PNG", "JPEG", "WEBP")) as image:
            if image.width * image.height > MAX_PIXELS:
                raise invalid("file", "too_large")
            picture = ImageOps.exif_transpose(image).convert("RGB")
    except UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError:
        raise invalid("file", "not_an_image") from None
    picture.thumbnail((longest_side, longest_side))
    output = io.BytesIO()
    picture.save(output, kind, quality=88)
    return output.getvalue()
