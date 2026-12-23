"""
The upload endpoint, driven over HTTP with real OCR caching underneath.

Every test here runs ``ImageProcessor`` for real, with a fake reader standing
in for EasyOCR. That is deliberate: the original suite patched
``process_image`` out of every upload test, and the worst defect in this
project lived inside it.
"""

from __future__ import annotations

from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from recognition.models import Medicine
from recognition.tests.support import FakeOcrReader, IsolatedStorage, png_bytes

# Mean pixel values of the generated images, which is what FakeOcrReader keys on.
from recognition.tests.support import decode


class UploadTestCase(TestCase):
    """Base class: isolated storage, a fake OCR reader, two known medicines."""

    def setUp(self):
        from recognition import views

        self.storage = IsolatedStorage()
        self.addCleanup(self.storage.cleanup)

        override = self.storage.settings()
        override.enable()
        self.addCleanup(override.disable)

        # The view holds one ImageProcessor built at import time, so its
        # directories are redirected on the instance rather than in settings.
        self.processor = views.image_processor
        self._saved = (self.processor.media_dir, self.processor.cache_dir,
                       self.processor._ocr_reader)
        self.processor.media_dir = self.storage.media
        self.processor.cache_dir = self.storage.cache
        self.addCleanup(self._restore)

        self.image_a = png_bytes(seed=1)
        self.image_b = png_bytes(seed=2)

        self.reader = FakeOcrReader({
            FakeOcrReader.key_for(decode(self.image_a)): ["ibuprofen"],
            FakeOcrReader.key_for(decode(self.image_b)): ["paracetamol"],
        })
        self.processor._ocr_reader = self.reader

        Medicine.objects.create(generic_name="ibuprofen",
                                purpose="pain reliever", do_not_use="warning a")
        Medicine.objects.create(generic_name="paracetamol",
                                purpose="fever reducer", do_not_use="warning b")

    def _restore(self):
        (self.processor.media_dir, self.processor.cache_dir,
         self.processor._ocr_reader) = self._saved

    def upload(self, data: bytes, name: str = "pill.png"):
        photo = SimpleUploadedFile(name, data, content_type="image/png")

        return self.client.post(reverse("recognition:upload"), {"photo": photo})


class NonAsciiFilenameTests(UploadTestCase):
    """
    A filename outside ASCII must not be able to answer for another image.

    OpenCV's ``imwrite`` takes a narrow-character path. Handed a name with a
    character outside the system code page it reports success and writes the
    file under the Latin-1 reading of the name's UTF-8 bytes, so ``café.png``
    lands on disk as ``cafÃ©.png``. The caller then looks for the name it asked
    for, does not find it, and ``HashGenerator.generate_md5`` answers the
    resulting ``FileNotFoundError`` with an empty string. That empty digest
    becomes the OCR cache key, so every upload whose filename is not ASCII
    shares one cache entry — and the second one is answered with the first
    one's reading.
    """

    def test_two_different_images_with_non_ascii_names_get_their_own_readings(self):
        first = self.upload(self.image_a, name="café.png")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json()["genericName"], "Ibuprofen")

        second = self.upload(self.image_b, name="naïve.png")
        self.assertEqual(second.status_code, 200)
        self.assertEqual(
            second.json()["genericName"], "Paracetamol",
            "a second image was answered with the first image's OCR result",
        )

    def test_a_non_ascii_filename_still_produces_a_usable_digest(self):
        response = self.upload(self.image_a, name="药.png")
        self.assertEqual(response.status_code, 200)

        caches = list(self.storage.cache.glob("*.ocr"))
        self.assertEqual(len(caches), 1)
        self.assertNotEqual(
            caches[0].name, ".ocr",
            "the cache key collapsed to the empty string",
        )


class FilenameExtensionTests(UploadTestCase):
    """
    A valid image must be judged by its bytes, not by what it is called.

    The original built the temporary path from the client's filename and handed
    it to ``cv2.imwrite``, which picks its encoder from the extension. A name
    with no extension, or one OpenCV does not write, raised inside the decode
    block and came back as 415 "Invalid image format" — for a file that decoded
    perfectly well a line earlier.
    """

    def test_an_extensionless_name_is_accepted(self):
        response = self.upload(self.image_a, name="blob")
        self.assertEqual(
            response.status_code, 200,
            "a valid PNG was rejected because its name had no extension",
        )
        self.assertEqual(response.json()["genericName"], "Ibuprofen")

    def test_a_misleading_extension_is_accepted(self):
        response = self.upload(self.image_a, name="notes.txt")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["genericName"], "Ibuprofen")

    def test_a_double_extension_is_accepted(self):
        response = self.upload(self.image_a, name="pill.tar.gz")
        self.assertEqual(response.status_code, 200)


class CacheIdentityTests(UploadTestCase):
    """The OCR cache must be keyed by the picture, not by the request."""

    def test_the_same_image_under_two_names_is_read_once(self):
        self.assertEqual(self.upload(self.image_a, name="one.png").status_code, 200)
        self.assertEqual(self.reader.calls, 1)

        self.assertEqual(self.upload(self.image_a, name="two.jpg").status_code, 200)
        self.assertEqual(
            self.reader.calls, 1,
            "the same picture was read twice because it was named differently",
        )

    def test_different_images_are_read_separately(self):
        self.upload(self.image_a)
        self.upload(self.image_b)
        self.assertEqual(self.reader.calls, 2)


class StoredNameTests(UploadTestCase):
    """Nothing written to disk may take its name from the request."""

    def test_the_stored_name_owes_nothing_to_the_client(self):
        self.upload(self.image_a, name="chosen-by-the-client.png")

        written = [p.name for p in self.storage.media.iterdir()]
        self.assertTrue(written, "nothing was stored")
        for name in written:
            self.assertNotIn(
                "chosen-by-the-client", name,
                f"the stored file {name!r} was named by the request",
            )

    def test_two_different_images_sharing_a_name_are_both_stored(self):
        self.upload(self.image_a, name="pill.png")
        self.upload(self.image_b, name="pill.png")

        stored = sorted(p.stat().st_size for p in self.storage.media.iterdir())
        self.assertEqual(
            len(stored), 2,
            "the second image was dropped because the first had the same name",
        )
