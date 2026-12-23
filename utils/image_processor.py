import ast
import logging
from pathlib import Path
from typing import List, Optional

import cv2
import numpy as np
from django.conf import settings

import PIL.Image

from utils.helper.uploads import safe_join

# EasyOCR still calls PIL.Image.ANTIALIAS, which Pillow 10 removed. The alias
# has to exist before easyocr is imported, which is why it is set here at
# module level rather than next to the import itself.
if not hasattr(PIL.Image, "ANTIALIAS"):
    PIL.Image.ANTIALIAS = PIL.Image.LANCZOS

logger = logging.getLogger(__name__)


class ImageProcessor:
    """Handles image processing and OCR operations."""

    def __init__(self, media_dir=None, cache_dir=None, model_dir=None):
        """
        Initialize ImageProcessor.

        Args:
            media_dir: Directory to store processed images (defaults to MEDIA_ROOT)
            cache_dir: Directory to store OCR cache files (defaults to MRS_CACHE_DIR)
            model_dir: Directory holding the EasyOCR weights (defaults to MRS_MODEL_DIR)
        """
        self.media_dir = Path(media_dir or settings.MEDIA_ROOT)
        self.cache_dir = Path(cache_dir or settings.MRS_CACHE_DIR)
        self.model_dir = Path(model_dir or settings.MRS_MODEL_DIR)
        self.min_confidence = settings.OCR_MIN_CONFIDENCE
        self.min_text_length = settings.OCR_MIN_TEXT_LENGTH
        self._ocr_reader = None

        # Create directories if they don't exist
        self.media_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    @property
    def ocr_reader(self):
        """
        Lazy load OCR reader.

        ``easyocr`` is imported here rather than at module level because it
        pulls in Torch and several hundred megabytes of weights. Nothing else
        in this file needs it, so the landing page, the health check and the
        whole of the test suite can run without it; a deployment missing it
        fails at the point OCR is first asked for, with an ordinary ImportError
        naming the package.
        """
        if self._ocr_reader is None:
            import easyocr

            logger.info("Initializing EasyOCR reader...")
            self._ocr_reader = easyocr.Reader(
                settings.OCR_LANGUAGES,
                gpu=settings.OCR_USE_GPU,
                model_storage_directory=str(self.model_dir),
                download_enabled=False,
            )
        return self._ocr_reader

    def process_image(
        self, image: np.ndarray, stored_name: str, md5_hash: str
    ) -> Optional[List[str]]:
        """
        Process image and perform OCR with caching.

        Args:
            image: OpenCV image array
            stored_name: name to store the image under. Must be one the caller
                generated - see ``utils.helper.uploads.content_name``. It used
                to be the filename the request supplied, which is how an
                unwritable path and a filename-dependent cache key got in.
            md5_hash: MD5 of the uploaded bytes, used as the cache key

        Returns:
            List of cleaned text strings or None on failure
        """
        try:
            media_path = safe_join(self.media_dir, stored_name)
            cache_path = safe_join(self.cache_dir, f"{md5_hash}.ocr")

            # Save image if not exists
            self._save_image(image, media_path)

            # Get OCR result (from cache or perform new)
            ocr_result = self._get_ocr_result(image, cache_path, md5_hash)

            # Clean and return the OCR result
            cleaned_result = self._clean_ocr_result(ocr_result)
            logger.info(
                f"OCR processing completed. Found {len(cleaned_result)} valid texts"
            )

            return cleaned_result

        except Exception as e:
            logger.exception(f"Exception in process_image: {str(e)}")
            logger.error("Image processing aborted!")
            return None

    def _save_image(self, image: np.ndarray, media_path: Path) -> None:
        """
        Save image to media folder if not exists.

        Skipping an existing file is only correct because the name is derived
        from the image's own digest: "already there" now means the same
        picture. While the name came from the request it meant the same
        *filename*, so a second photograph called ``pill.png`` was silently
        discarded and the first one kept.
        """
        if not media_path.exists():
            cv2.imwrite(str(media_path), image)
            logger.info(f"Image saved to media folder: {media_path}")
        else:
            logger.info(f"Image already exists in media folder: {media_path}")

    def _get_ocr_result(
        self, image: np.ndarray, cache_path: Path, hash_digest: str
    ) -> List:
        """
        Get OCR result from cache or perform new OCR.

        A cache file that cannot be read is treated as a miss rather than as a
        failure. It used to be fatal: the parse raised, ``process_image``
        caught it and returned None, and the view turned None into a 500 — for
        that image, permanently, because nothing removed the file. One
        truncated write, from a process killed mid-request or a full disk, was
        enough.
        """
        if cache_path.exists():
            try:
                # Explicitly UTF-8. Without it the file was written and read in
                # whatever the platform default was, so a reading containing a
                # character outside a single-byte code page failed on the way
                # in, and a cache written on one host was unreadable on another.
                raw = cache_path.read_text(encoding="utf-8").strip()
                if raw:
                    logger.info(f"Using cached OCR result: {cache_path}")
                    return self._parse_cache(raw)

                logger.warning(f"Cached OCR result is empty, re-reading: {cache_path}")

            except (OSError, UnicodeDecodeError, ValueError, SyntaxError) as e:
                logger.warning(f"Unreadable OCR cache {cache_path} ({e}); re-reading")

        else:
            logger.info("Cache not found. Performing OCR...")

        return self._perform_ocr(image, hash_digest)

    @staticmethod
    def _parse_cache(raw: str) -> List:
        """
        Turn a cache file back into an EasyOCR result list.

        Cache files are the ``repr()`` of the EasyOCR output, which contains
        numpy wrappers such as ``np.int32(212)``. ``ast.literal_eval`` cannot
        handle those calls, so they are unwrapped to plain Python numbers first.
        This is deliberately not ``eval()``: a corrupted or tampered cache file
        should never be able to execute code.
        """
        import re

        unwrapped = re.sub(
            r"np\.(?:int8|int16|int32|int64|uint8|uint16|uint32|uint64|float16|float32|float64)\(([^()]*)\)",
            r"\1",
            raw,
        )
        return ast.literal_eval(unwrapped)

    def _perform_ocr(self, image: np.ndarray, hash_digest: str) -> List:
        """
        Perform OCR on image using EasyOCR and cache the result.

        Args:
            image: OpenCV image array
            hash_digest: MD5 hash for cache filename

        Returns:
            OCR result list
        """
        try:
            logger.info("Performing OCR on image...")
            result = self.ocr_reader.readtext(image)

            # Cache the OCR result. UTF-8 explicitly: the reading can contain
            # anything the model emitted, and the platform default on Windows
            # is a single-byte code page that raises on most of it.
            cache_path = safe_join(self.cache_dir, f"{hash_digest}.ocr")
            cache_path.write_text(str(result), encoding="utf-8")

            logger.info(f"OCR completed and cached: {hash_digest}.ocr")
            logger.info(f"OCR found {len(result)} text regions")

            return result

        except Exception as e:
            logger.exception(f"Exception in _perform_ocr: {str(e)}")
            raise

    def _clean_ocr_result(self, ocr_result: List) -> List[str]:
        """
        Filter OCR results based on confidence and text length.

        Args:
            ocr_result: EasyOCR result list [[bbox, text, confidence], ...]

        Returns:
            List of cleaned text strings
        """
        good_texts = []

        try:
            for item in ocr_result:
                confidence = item[2] * 100
                text = item[1]

                if len(text) > self.min_text_length and confidence > self.min_confidence:
                    good_texts.append(text.lower())

            logger.info(f"Cleaned OCR result: {good_texts}")
            return good_texts

        except Exception as e:
            logger.exception(f"Exception in _clean_ocr_result: {str(e)}")
            return []

    def set_confidence_threshold(self, threshold: float) -> None:
        """Set minimum confidence threshold for OCR results."""
        self.min_confidence = threshold
        logger.info(f"Confidence threshold set to: {threshold}")

    def set_min_text_length(self, length: int) -> None:
        """Set minimum text length for OCR results."""
        self.min_text_length = length
        logger.info(f"Minimum text length set to: {length}")
