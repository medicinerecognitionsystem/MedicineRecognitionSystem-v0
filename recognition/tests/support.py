"""
Shared helpers for the test suite.

Two things here are worth knowing before writing a new test.

**Images are generated, not checked in.** ``png_bytes`` encodes a numpy array
with OpenCV, so a test that needs two genuinely different pictures can ask for
two and be sure they differ in their bytes as well as their pixels. Several of
the defects this suite covers turn on the difference between "the same picture"
and "the same filename", and a fixture file shared between tests would hide it.

**OCR is a fake reader, not a mock of the code under test.** ``FakeOcrReader``
is injected where ``easyocr.Reader`` would sit, so ``ImageProcessor`` runs its
real caching, its real cache file format and its real filtering. Patching
``process_image`` instead — which the original suite did for every upload test
— skips the whole of the code that the worst defect lived in.
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

import cv2
import numpy as np
from django.test import override_settings


def png_bytes(seed: int = 0, size: int = 8) -> bytes:
    """A small but genuinely decodable PNG, distinct for each ``seed``."""
    rng = np.random.default_rng(seed)
    image = rng.integers(0, 256, size=(size, size, 3), dtype=np.uint8)
    ok, buffer = cv2.imencode(".png", image)
    assert ok, "failed to encode the test image"

    return buffer.tobytes()


def jpeg_bytes(seed: int = 0, size: int = 8) -> bytes:
    """The same idea in JPEG, for tests about formats rather than pixels."""
    rng = np.random.default_rng(seed)
    image = rng.integers(0, 256, size=(size, size, 3), dtype=np.uint8)
    ok, buffer = cv2.imencode(".jpg", image)
    assert ok, "failed to encode the test image"

    return buffer.tobytes()


def decode(data: bytes) -> np.ndarray:
    """The OpenCV array for some image bytes, as the view would decode them."""
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    assert image is not None, "test image did not decode"

    return image


class FakeOcrReader:
    """
    Stands in for ``easyocr.Reader``.

    It answers from a table keyed by the mean pixel value of the image it is
    given, so two different pictures get two different readings and a test can
    assert that the right one came back. ``calls`` counts how often OCR
    actually ran, which is how the caching tests tell a cache hit from a miss.
    """

    def __init__(self, readings: dict[int, list[str]] | None = None,
                 default: list[str] | None = None):
        self.readings = readings or {}
        self.default = default if default is not None else ["unreadable"]
        self.calls = 0

    @staticmethod
    def key_for(image: np.ndarray) -> int:
        return int(round(float(np.asarray(image).mean())))

    def readtext(self, image):
        self.calls += 1
        texts = self.readings.get(self.key_for(image), self.default)

        # EasyOCR's shape: [[bbox, text, confidence], ...] with numpy scalars,
        # which is what the cache round-trip has to survive.
        return [
            (
                [[np.int32(0), np.int32(0)], [np.int32(10), np.int32(0)],
                 [np.int32(10), np.int32(10)], [np.int32(0), np.int32(10)]],
                text,
                np.float64(0.97),
            )
            for text in texts
        ]


class IsolatedStorage:
    """
    A temporary MRS directory tree, so a test never writes into the real one.

    The original suite had no such thing: running it left uploaded images in
    ``MRS/media`` and OCR caches in ``MRS/cache``, which meant the second run
    of a test could be served by the first run's cache.
    """

    def __init__(self):
        self.root = Path(tempfile.mkdtemp(prefix="mrs-test-"))
        self.media = self.root / "media"
        self.cache = self.root / "cache"

        for directory in (self.media, self.cache):
            directory.mkdir(parents=True, exist_ok=True)

    def settings(self):
        return override_settings(
            MEDIA_ROOT=self.media,
            MRS_CACHE_DIR=self.cache,
        )

    def cleanup(self):
        shutil.rmtree(self.root, ignore_errors=True)
