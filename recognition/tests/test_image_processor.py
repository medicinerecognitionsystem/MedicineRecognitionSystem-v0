"""
``ImageProcessor``: the OCR cache, its file format, and the confidence filter.

These run the real class against a real temporary directory with a fake reader
injected, so the cache is genuinely written and genuinely read back. The
original suite never exercised any of this: every upload test patched
``process_image`` out entirely.
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

import numpy as np
from django.test import SimpleTestCase

from recognition.tests.support import FakeOcrReader, decode, png_bytes
from utils.image_processor import ImageProcessor


class ProcessorTestCase(SimpleTestCase):
    """An ImageProcessor pointed at a temporary tree, with a fake reader."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="mrs-proc-"))
        self.addCleanup(shutil.rmtree, self.root, True)

        self.media = self.root / "media"
        self.cache = self.root / "cache"
        self.processor = ImageProcessor(
            media_dir=self.media, cache_dir=self.cache, model_dir=self.root / "model"
        )

        self.image = decode(png_bytes(seed=7))
        self.reader = FakeOcrReader(default=["ibuprofen", "400mg tablets"])
        self.processor._ocr_reader = self.reader

    def run_once(self, digest="a" * 32, name=None):
        return self.processor.process_image(self.image, name or f"{digest}.png", digest)


class CachingTests(ProcessorTestCase):
    def test_the_first_call_runs_ocr_and_writes_a_cache_file(self):
        result = self.run_once()

        self.assertEqual(result, ["ibuprofen", "400mg tablets"])
        self.assertEqual(self.reader.calls, 1)
        self.assertTrue((self.cache / f"{'a' * 32}.ocr").exists())

    def test_the_second_call_is_served_from_the_cache(self):
        self.run_once()
        result = self.run_once()

        self.assertEqual(result, ["ibuprofen", "400mg tablets"])
        self.assertEqual(self.reader.calls, 1, "OCR ran again despite a cache hit")

    def test_a_different_digest_is_a_different_cache_entry(self):
        self.run_once(digest="a" * 32)
        self.run_once(digest="b" * 32)

        self.assertEqual(self.reader.calls, 2)
        self.assertEqual(len(list(self.cache.glob("*.ocr"))), 2)

    def test_a_corrupted_cache_is_re_read_rather_than_failing_the_request(self):
        """
        One truncated cache file used to make that image fail forever: the
        parse raised, process_image caught it and returned None, and the view
        turned None into a 500. Nothing ever removed the file, so every later
        upload of the same picture hit it again.
        """
        self.run_once()
        (self.cache / f"{'a' * 32}.ocr").write_text("[(([[1, 2], [3", encoding="utf-8")

        result = self.run_once()

        self.assertEqual(result, ["ibuprofen", "400mg tablets"])
        self.assertEqual(self.reader.calls, 2, "a bad cache file was not re-read")

    def test_an_empty_cache_file_is_treated_as_a_miss(self):
        self.run_once()
        (self.cache / f"{'a' * 32}.ocr").write_text("", encoding="utf-8")

        self.assertEqual(self.run_once(), ["ibuprofen", "400mg tablets"])
        self.assertEqual(self.reader.calls, 2)


class CacheFormatTests(ProcessorTestCase):
    def test_the_numpy_wrappers_easyocr_emits_survive_the_round_trip(self):
        """
        EasyOCR returns numpy scalars, so the cache file contains text like
        ``np.int32(212)``. ast.literal_eval cannot read a call, which is why
        the reader unwraps them first.
        """
        self.run_once()
        raw = (self.cache / f"{'a' * 32}.ocr").read_text(encoding="utf-8")

        self.assertIn("np.int32(", raw)
        self.assertIn("np.float64(", raw)
        self.assertEqual(self.run_once(), ["ibuprofen", "400mg tablets"])

    def test_the_cache_is_read_as_data_and_never_executed(self):
        """
        The reader uses ast.literal_eval, not eval. A cache file that has been
        tampered with must fail to parse rather than run.
        """
        marker = self.root / "executed.txt"
        hostile = f'__import__("pathlib").Path({str(marker)!r}).write_text("x")'
        (self.cache / f"{'a' * 32}.ocr").write_text(hostile, encoding="utf-8")

        self.processor.process_image(self.image, f"{'a' * 32}.png", "a" * 32)

        self.assertFalse(marker.exists(), "the cache file was executed")

    def test_text_outside_the_system_code_page_survives_the_round_trip(self):
        """
        The cache was opened without an encoding, so it was written and read in
        whatever the platform default happened to be. On Windows that is a
        single-byte code page: a reading with a character outside it raised
        UnicodeEncodeError on the way in, which surfaced as a 500 for an image
        that had in fact been read perfectly well.
        """
        self.processor._ocr_reader = FakeOcrReader(default=["paracetamol", "παρα"])

        first = self.run_once()
        self.assertEqual(first, ["paracetamol", "παρα"])

        second = self.run_once()
        self.assertEqual(second, first, "the cached reading came back different")


class FilteringTests(ProcessorTestCase):
    def test_a_low_confidence_reading_is_dropped(self):
        result = self.processor._clean_ocr_result([
            [None, "ibuprofen", 0.99],
            [None, "smudge", 0.10],
        ])

        self.assertEqual(result, ["ibuprofen"])

    def test_a_short_reading_is_dropped(self):
        result = self.processor._clean_ocr_result([
            [None, "ibuprofen", 0.99],
            [None, "mg", 0.99],
        ])

        self.assertEqual(result, ["ibuprofen"])

    def test_readings_are_lowercased_to_match_the_ndc_list(self):
        result = self.processor._clean_ocr_result([[None, "IBUPROFEN", 0.99]])

        self.assertEqual(result, ["ibuprofen"])

    def test_the_thresholds_are_settable(self):
        self.processor.set_confidence_threshold(99.5)
        self.assertEqual(self.processor._clean_ocr_result([[None, "ibuprofen", 0.99]]), [])

        self.processor.set_min_text_length(50)
        self.processor.set_confidence_threshold(0)
        self.assertEqual(self.processor._clean_ocr_result([[None, "ibuprofen", 0.99]]), [])

    def test_a_malformed_row_does_not_take_the_whole_reading_down(self):
        self.assertEqual(self.processor._clean_ocr_result([["only one field"]]), [])


class StorageTests(ProcessorTestCase):
    def test_the_image_is_written_to_the_media_directory(self):
        self.run_once()

        self.assertTrue((self.media / f"{'a' * 32}.png").exists())

    def test_an_existing_file_of_the_same_name_is_left_alone(self):
        """
        Correct only because the name is the image's digest: "already there"
        means the same picture. It is asserted here so that a later change to
        how names are chosen has to come past this test.
        """
        self.run_once()
        target = self.media / f"{'a' * 32}.png"
        target.write_bytes(b"sentinel")

        self.run_once()

        self.assertEqual(target.read_bytes(), b"sentinel")

    def test_a_stored_name_that_is_not_a_plain_component_is_refused(self):
        """
        safe_join is the last line of defence. Every caller is meant to be
        passing a name content_name produced; reaching here with anything else
        means one of them is not, so it fails the request rather than writing.
        """
        result = self.processor.process_image(self.image, "../escaped.png", "a" * 32)

        self.assertIsNone(result, "a traversing stored name was accepted")
        self.assertFalse((self.media.parent / "escaped.png").exists())

    def test_the_media_and_cache_directories_are_created_on_construction(self):
        fresh = Path(tempfile.mkdtemp(prefix="mrs-fresh-"))
        self.addCleanup(shutil.rmtree, fresh, True)

        ImageProcessor(
            media_dir=fresh / "m", cache_dir=fresh / "c", model_dir=fresh / "model"
        )

        self.assertTrue((fresh / "m").is_dir())
        self.assertTrue((fresh / "c").is_dir())


class LazyOcrImportTests(SimpleTestCase):
    def test_the_module_imports_without_easyocr_present(self):
        """
        easyocr pulls in Torch. Importing it at module level meant the landing
        page, the health check and every test needed several hundred megabytes
        of weights on disk to do anything at all.
        """
        import utils.image_processor as module

        self.assertNotIn("easyocr", dir(module))

    def test_the_reader_is_only_built_when_ocr_is_actually_asked_for(self):
        root = Path(tempfile.mkdtemp(prefix="mrs-lazy-"))
        self.addCleanup(shutil.rmtree, root, True)

        processor = ImageProcessor(
            media_dir=root / "m", cache_dir=root / "c", model_dir=root / "model"
        )

        self.assertIsNone(processor._ocr_reader)
