"""
``utils.helper.uploads`` on its own: no request, no database, no OpenCV.

This is the module the upload defects were moved into so they could be tested
at all. While the same decisions were inline in the view, reaching them meant
building a multipart request and reading a JSON response back.
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from django.test import SimpleTestCase

from recognition.tests.support import jpeg_bytes, png_bytes
from utils.helper.uploads import (
    FALLBACK_EXTENSION,
    MAX_UPLOAD_BYTES,
    content_name,
    is_contained,
    safe_join,
    sniff_image_type,
    storage_extension,
    validate_upload,
)


class SniffTests(SimpleTestCase):
    def test_a_png_is_recognised(self):
        self.assertEqual(sniff_image_type(png_bytes()), "png")

    def test_a_jpeg_is_recognised(self):
        self.assertEqual(sniff_image_type(jpeg_bytes()), "jpg")

    def test_a_bmp_is_recognised(self):
        self.assertEqual(sniff_image_type(b"BM" + b"\x00" * 60), "bmp")

    def test_a_webp_needs_both_halves_of_its_signature(self):
        self.assertEqual(
            sniff_image_type(b"RIFF" + b"\x00" * 4 + b"WEBP" + b"\x00" * 8),
            "webp",
        )
        # RIFF alone is a container marker shared with WAV and AVI.
        self.assertEqual(sniff_image_type(b"RIFF" + b"\x00" * 4 + b"WAVE"), "")

    def test_the_two_tiff_byte_orders_are_distinguished(self):
        self.assertEqual(sniff_image_type(b"II*\x00" + b"\x00" * 16), "tif")
        self.assertEqual(sniff_image_type(b"MM\x00*" + b"\x00" * 16), "tiff")

    def test_something_that_is_not_an_image_is_not_recognised(self):
        self.assertEqual(sniff_image_type(b"not an image at all"), "")

    def test_empty_bytes_are_not_recognised(self):
        self.assertEqual(sniff_image_type(b""), "")

    def test_a_signature_must_be_at_the_start(self):
        self.assertEqual(sniff_image_type(b"\x00" + png_bytes()), "")


class StorageExtensionTests(SimpleTestCase):
    """The extension comes from the bytes, and never fails."""

    def test_a_recognised_format_keeps_its_own_extension(self):
        self.assertEqual(storage_extension(png_bytes()), "png")
        self.assertEqual(storage_extension(jpeg_bytes()), "jpg")

    def test_an_unrecognised_format_falls_back_rather_than_failing(self):
        # OpenCV reads formats this module has no signature for (PPM, PGM, SR).
        # Refusing them here would reject images the decoder can handle.
        self.assertEqual(
            storage_extension(b"P6\n1 1\n255\n\x00\x00\x00"), FALLBACK_EXTENSION
        )

    def test_the_fallback_is_one_opencv_can_write(self):
        import cv2
        import numpy as np

        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / f"x.{FALLBACK_EXTENSION}"
            self.assertTrue(cv2.imwrite(str(target), np.zeros((4, 4, 3), np.uint8)))
            self.assertTrue(target.exists())


class ValidateUploadTests(SimpleTestCase):
    def test_a_normal_image_passes(self):
        verdict = validate_upload(png_bytes())
        self.assertTrue(verdict.ok)
        self.assertEqual(verdict.error, "")

    def test_an_empty_upload_is_refused_as_unreadable(self):
        verdict = validate_upload(b"")
        self.assertFalse(verdict.ok)
        self.assertEqual(verdict.status, 415)

    def test_an_oversized_upload_is_refused_with_413(self):
        verdict = validate_upload(b"\x00" * 11, max_bytes=10)
        self.assertFalse(verdict.ok)
        self.assertEqual(verdict.status, 413)
        self.assertIn("larger than", verdict.error)

    def test_the_limit_itself_is_accepted(self):
        self.assertTrue(validate_upload(b"\x00" * 10, max_bytes=10).ok)

    def test_the_default_limit_is_ten_megabytes(self):
        self.assertEqual(MAX_UPLOAD_BYTES, 10 * 1024 * 1024)

    def test_the_message_names_the_limit_in_megabytes(self):
        limit = 2 * 1024 * 1024
        verdict = validate_upload(b"\x00" * (limit + 1), max_bytes=limit)
        self.assertFalse(verdict.ok)
        self.assertIn("2 MB", verdict.error)


class ContentNameTests(SimpleTestCase):
    def test_a_digest_and_extension_become_a_filename(self):
        self.assertEqual(content_name("abc123", "png"), "abc123.png")

    def test_the_same_digest_always_gives_the_same_name(self):
        self.assertEqual(
            content_name("deadbeef", "jpg"), content_name("deadbeef", "jpg")
        )

    def test_an_empty_digest_is_refused_rather_than_named(self):
        """
        The defect this module exists for: an empty digest used to become the
        filename ".ocr", shared by every upload that produced one.
        """
        with self.assertRaises(ValueError):
            content_name("", "png")

    def test_a_digest_with_no_hex_in_it_at_all_is_refused(self):
        with self.assertRaises(ValueError):
            content_name("../../../", "png")

    def test_a_path_shaped_digest_survives_only_as_hex(self):
        """
        Not a raise: "zzz/passwd" contains the hex letters a and d, so it
        reduces to a short name rather than an empty one. What matters is that
        what comes out is one plain component, which is what safe_join then
        insists on.
        """
        name = content_name("../../../zzz/passwd", "png")
        self.assertEqual(name, "ad.png")
        self.assertNotIn("/", name)
        self.assertNotIn("\\", name)
        self.assertNotIn("..", name)

    def test_non_hex_characters_are_stripped_from_the_digest(self):
        self.assertEqual(content_name("ab/cd", "png"), "abcd.png")

    def test_a_path_separator_cannot_arrive_through_the_extension(self):
        self.assertEqual(content_name("abcd", "../png"), "abcd.png")

    def test_an_empty_extension_falls_back(self):
        self.assertEqual(content_name("abcd", ""), f"abcd.{FALLBACK_EXTENSION}")

    def test_the_digest_is_bounded(self):
        self.assertEqual(content_name("a" * 500, "png"), "a" * 64 + ".png")

    def test_case_is_normalised_so_one_picture_gets_one_name(self):
        self.assertEqual(content_name("ABCDEF", "PNG"), content_name("abcdef", "png"))


class SafeJoinTests(SimpleTestCase):
    def setUp(self):
        self.directory = Path(tempfile.mkdtemp(prefix="mrs-join-"))
        self.addCleanup(shutil.rmtree, self.directory, True)

    def test_a_plain_name_joins(self):
        self.assertEqual(safe_join(self.directory, "a.png"), self.directory / "a.png")

    def test_a_relative_traversal_is_refused(self):
        for name in ("../escaped.png", "../../escaped.png", "a/../../escaped.png"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                safe_join(self.directory, name)

    def test_an_absolute_name_is_refused(self):
        """
        The sharpest case: pathlib discards the base entirely when the
        right-hand side is absolute, so base / "C:/x.png" *is* "C:/x.png".
        """
        absolute = (
            "C:/Windows/Temp/escaped.png" if Path("C:/").exists() else "/tmp/escaped.png"
        )

        with self.assertRaises(ValueError):
            safe_join(self.directory, absolute)

    def test_a_backslash_is_refused_on_every_platform(self):
        # posixpath does not treat a backslash as a separator, so a POSIX host
        # would otherwise accept a name a Windows host would not.
        with self.assertRaises(ValueError):
            safe_join(self.directory, "..\\escaped.png")

    def test_the_empty_name_and_the_dots_are_refused(self):
        for name in ("", ".", ".."):
            with self.subTest(name=name), self.assertRaises(ValueError):
                safe_join(self.directory, name)


class IsContainedTests(SimpleTestCase):
    def setUp(self):
        self.directory = Path(tempfile.mkdtemp(prefix="mrs-contain-"))
        self.addCleanup(shutil.rmtree, self.directory, True)

    def test_a_child_is_contained(self):
        self.assertTrue(is_contained(self.directory, self.directory / "a.png"))

    def test_a_deeper_child_is_contained(self):
        self.assertTrue(is_contained(self.directory, self.directory / "x" / "a.png"))

    def test_the_directory_itself_is_contained(self):
        self.assertTrue(is_contained(self.directory, self.directory))

    def test_a_sibling_is_not_contained(self):
        self.assertFalse(is_contained(self.directory, self.directory.parent / "a.png"))

    def test_a_traversal_is_resolved_not_compared_as_text(self):
        self.assertFalse(
            is_contained(self.directory, self.directory / ".." / ".." / "a.png")
        )
