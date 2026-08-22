"""Sign-MNIST CNN inference: a 28x28 grayscale image -> an ASL letter.

The model (`smnist.h5`) was trained on the Sign Language MNIST dataset, which
covers 24 static letters — the alphabet minus J and Z (both require motion).
"""
import numpy as np
from functools import lru_cache
from pathlib import Path
from tensorflow.keras.models import load_model

MODEL_PATH = Path(__file__).resolve().parent / "dl_models" / "models" / "smnist.h5"

# Sign-MNIST class order: A-Y, skipping J (no motion letters).
LABELS = list("ABCDEFGHIKLMNOPQRSTUVWXY")  # 24 letters


@lru_cache(maxsize=1)
def _model():
    """Load the Keras model once and cache it (compile=False: inference only)."""
    return load_model(str(MODEL_PATH), compile=False)


def preprocess(pil_image):
    """PIL image -> (1, 28, 28, 1) float32 array scaled to [0, 1]."""
    arr = np.asarray(pil_image.convert("L").resize((28, 28)), dtype="float32") / 255.0
    return arr.reshape(1, 28, 28, 1)


def predict_letter(pil_image):
    """Return (letter, confidence) for a hand-sign image."""
    probs = _model().predict(preprocess(pil_image), verbose=0)[0]
    idx = int(np.argmax(probs))
    return LABELS[idx], float(probs[idx])
