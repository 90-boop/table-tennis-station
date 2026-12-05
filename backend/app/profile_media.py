import io
import os
import secrets
import warnings
from pathlib import Path

from fastapi import HTTPException
from PIL import Image, UnidentifiedImageError


MAX_PROFILE_PHOTO_BYTES = 5 * 1024 * 1024
MAX_PROFILE_PHOTO_PIXELS = 20_000_000
Image.MAX_IMAGE_PIXELS = MAX_PROFILE_PHOTO_PIXELS
PROFILE_PHOTO_DIRECTORY = Path(__file__).resolve().parents[1] / "uploads" / "players"


def save_profile_photo(player_id: int, content: bytes) -> Path:
    if not content or len(content) > MAX_PROFILE_PHOTO_BYTES:
        raise HTTPException(413, "Profile photos must be smaller than 5 MB.")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(io.BytesIO(content))
            if image.format not in {"JPEG", "PNG", "WEBP"}:
                raise HTTPException(415, "Upload a JPEG, PNG, or WebP image.")
            image.verify()
            image = Image.open(io.BytesIO(content))
            image.load()
            image.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
            output = io.BytesIO()
            image.convert("RGB").save(output, format="WEBP", quality=82, method=6)
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        raise HTTPException(400, "The uploaded file is not a valid supported image.") from error

    PROFILE_PHOTO_DIRECTORY.mkdir(parents=True, exist_ok=True)
    destination = PROFILE_PHOTO_DIRECTORY / f"{player_id}.webp"
    temporary = PROFILE_PHOTO_DIRECTORY / f".{player_id}.{secrets.token_hex(8)}.tmp"
    try:
        temporary.write_bytes(output.getvalue())
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
    return destination


def profile_photo_path(player_id: int) -> Path:
    return PROFILE_PHOTO_DIRECTORY / f"{player_id}.webp"
