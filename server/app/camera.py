"""Caméra intelligente : cherche du feu ou de la fumée dans une photo.

Le modèle ml/camera.onnx est créé par ml/train_camera.py : 94 % de bonnes réponses sur 300 photos
qu'il n'avait jamais vues. La photo est analysée en mémoire et n'est pas enregistrée.
"""
import io
import threading

import numpy as np
from PIL import Image, ImageOps

from . import config

LABELS = ("normal", "fumée", "feu")
SIZE = 224
MAX_BYTES = 8_000_000
MAX_PIXELS = 50_000_000
ALERT_FROM = 0.6  # probabilité (fumée + feu) à partir de laquelle on crée une alerte

_session = None
_lock = threading.Lock()


def _model():
    global _session
    with _lock:
        if _session is None:  # chargé à la première photo
            import onnxruntime

            _session = onnxruntime.InferenceSession(
                str(config.CAMERA_MODEL_PATH), providers=["CPUExecutionProvider"]
            )
    return _session


def analyse(content: bytes) -> dict:
    """Lève ValueError si le fichier n'est pas une image utilisable."""
    try:
        image = Image.open(io.BytesIO(content))
        if image.width * image.height > MAX_PIXELS:
            raise ValueError("image trop grande")
        image = ImageOps.exif_transpose(image).convert("RGB")  # photos de téléphone tournées
    except Exception as exc:
        raise ValueError("Ce fichier n'est pas une image lisible") from exc
    pixels = np.asarray(image.resize((SIZE, SIZE), Image.BILINEAR), np.float32)
    normal, smoke, fire = (float(p) for p in _model().run(None, {"image": pixels[None]})[0][0])
    if smoke + fire < ALERT_FROM:
        label, level = "normal", 0
    elif fire >= smoke:
        label, level = "feu", 2
    else:
        label, level = "fumée", 1
    return {
        "label": label,
        "level": level,
        "probabilities": {"normal": round(normal, 3), "fumée": round(smoke, 3), "feu": round(fire, 3)},
    }
