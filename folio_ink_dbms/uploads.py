import os
import uuid

from PIL import Image, UnidentifiedImageError

BASE_DIR = os.path.dirname(__file__)
UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".webp"}
MAX_SIDE = 1200

_FORMATS = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}


def save_image(file, subfolder):
    if not file or not file.filename:
        return None
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ALLOWED_EXT:
        return None
    try:
        img = Image.open(file.stream)
        img.load()
    except (UnidentifiedImageError, OSError):
        return None

    fmt = _FORMATS[ext]
    if fmt == "JPEG" and img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    img.thumbnail((MAX_SIDE, MAX_SIDE))

    fname = uuid.uuid4().hex + ext
    folder = os.path.join(UPLOAD_FOLDER, subfolder)
    os.makedirs(folder, exist_ok=True)
    options = {"JPEG": {"quality": 85, "optimize": True},
               "PNG": {"optimize": True},
               "WEBP": {"quality": 85}}[fmt]
    img.save(os.path.join(folder, fname), fmt, **options)
    return "uploads/" + subfolder + "/" + fname


def delete_image(path):
    if path:
        full = os.path.join(BASE_DIR, "static", path)
        if os.path.isfile(full):
            os.remove(full)
