"""
The pages, the health check, CSRF, and the shape of every response the upload
endpoint can produce.

The success and error bodies are asserted here because the page reads
``data.genericName``, ``data.purpose`` and ``data.do_not_use`` on success and
``data.error`` otherwise, and nothing else checks that those names still exist.
"""

from __future__ import annotations

from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.urls import reverse

from recognition.models import Medicine
from recognition.tests.support import FakeOcrReader, IsolatedStorage, decode, png_bytes


class PageTests(TestCase):
    def test_the_landing_page_renders(self):
        response = self.client.get(reverse("recognition:home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Medicine Recognition System")
        self.assertContains(response, "csrfmiddlewaretoken")

    def test_the_health_check_reports_healthy(self):
        response = self.client.get(reverse("recognition:health"))
        body = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(body["status"], "healthy")
        self.assertIn("version", body)
        self.assertIn("timestamp", body)

    def test_the_favicon_redirects_to_the_static_file(self):
        response = self.client.get(reverse("recognition:favicon"))

        self.assertIn(response.status_code, (301, 302))
        self.assertIn("favicon.ico", response["Location"])

    def test_the_pages_refuse_a_post(self):
        for name in ("recognition:home", "recognition:health"):
            with self.subTest(name=name):
                self.assertEqual(self.client.post(reverse(name)).status_code, 405)


class CsrfTests(TestCase):
    """The upload endpoint is CSRF-protected, not exempt."""

    def test_a_post_without_a_token_is_rejected(self):
        strict = Client(enforce_csrf_checks=True)

        self.assertEqual(strict.post(reverse("recognition:upload"), {}).status_code, 403)

    def test_a_post_with_a_token_gets_past_csrf(self):
        import re

        strict = Client(enforce_csrf_checks=True)
        page = strict.get(reverse("recognition:home"))
        token = re.search(
            r'name="csrfmiddlewaretoken" value="([^"]+)"', page.content.decode()
        ).group(1)

        response = strict.post(
            reverse("recognition:upload"), {}, headers={"x-csrftoken": token}
        )

        # 406 (no photo) rather than 403 - CSRF passed, validation took over.
        self.assertEqual(response.status_code, 406)


class UploadResponseTests(TestCase):
    """Every status the endpoint documents, and the body that goes with it."""

    def setUp(self):
        from recognition import views

        self.storage = IsolatedStorage()
        self.addCleanup(self.storage.cleanup)

        override = self.storage.settings()
        override.enable()
        self.addCleanup(override.disable)

        self.processor = views.image_processor
        self._saved = (self.processor.media_dir, self.processor.cache_dir,
                       self.processor._ocr_reader)
        self.processor.media_dir = self.storage.media
        self.processor.cache_dir = self.storage.cache
        self.addCleanup(self._restore)

        self.image = png_bytes(seed=11)
        self.processor._ocr_reader = FakeOcrReader({
            FakeOcrReader.key_for(decode(self.image)): ["ibuprofen", "400mg tablets"],
        })

        Medicine.objects.create(
            generic_name="ibuprofen",
            purpose="pain reliever/fever reducer",
            do_not_use="if you have ever had an allergic reaction",
        )

    def _restore(self):
        (self.processor.media_dir, self.processor.cache_dir,
         self.processor._ocr_reader) = self._saved

    def post(self, data=None, name="pill.png"):
        if data is None:
            return self.client.post(reverse("recognition:upload"), {})

        photo = SimpleUploadedFile(name, data, content_type="image/png")
        return self.client.post(reverse("recognition:upload"), {"photo": photo})

    def test_a_get_is_not_allowed(self):
        self.assertEqual(self.client.get(reverse("recognition:upload")).status_code, 405)

    def test_no_photo_is_406(self):
        response = self.post()

        self.assertEqual(response.status_code, 406)
        self.assertIn("error", response.json())

    def test_an_empty_file_is_415(self):
        self.assertEqual(self.post(b"").status_code, 415)

    def test_bytes_that_are_not_an_image_are_415(self):
        response = self.post(b"not an image at all, but long enough to be read")

        self.assertEqual(response.status_code, 415)
        self.assertEqual(response.json()["error"], "Invalid image format")

    def test_an_oversized_upload_is_413(self):
        """
        Django's FILE_UPLOAD_MAX_MEMORY_SIZE only decides memory versus disk
        and DATA_UPLOAD_MAX_MEMORY_SIZE excludes file fields, so before this
        there was no cap at all on what one request could ask to be decoded.
        """
        with self.settings(MAX_UPLOAD_BYTES=64):
            response = self.post(self.image)

        self.assertEqual(response.status_code, 413)
        self.assertIn("larger than", response.json()["error"])

    def test_the_limit_is_configurable(self):
        with self.settings(MAX_UPLOAD_BYTES=10 * 1024 * 1024):
            self.assertEqual(self.post(self.image).status_code, 200)

    def test_no_text_found_is_422(self):
        with patch("recognition.views.image_processor.process_image", return_value=[]):
            response = self.post(self.image)

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"], "No medicines detected in the image")

    def test_text_that_matches_no_drug_is_422(self):
        with patch("recognition.views.image_processor.process_image",
                   return_value=["completely unrelated text"]):
            self.assertEqual(self.post(self.image).status_code, 422)

    def test_a_drug_with_no_information_is_422(self):
        Medicine.objects.all().delete()

        with patch("utils.helper.fda_client.FDAClient.query", return_value=None):
            self.assertEqual(self.post(self.image).status_code, 422)

    def test_a_processing_failure_is_500(self):
        with patch("recognition.views.image_processor.process_image", return_value=None):
            response = self.post(self.image)

        self.assertEqual(response.status_code, 500)
        self.assertIn("error", response.json())

    def test_an_unexpected_exception_is_500_and_not_a_traceback(self):
        with patch("recognition.views.image_processor.process_image",
                   side_effect=RuntimeError("boom")):
            response = self.post(self.image)

        self.assertEqual(response.status_code, 500)
        self.assertNotIn("boom", response.content.decode())

    def test_a_successful_response_has_the_shape_the_page_reads(self):
        response = self.post(self.image)
        body = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(body["genericName"], "Ibuprofen")
        self.assertEqual(body["purpose"], ["Pain reliever/fever reducer"])
        self.assertEqual(body["do_not_use"], ["If you have ever had an allergic reaction"])

    def test_two_medicines_are_joined_in_the_name_and_listed_in_the_fields(self):
        Medicine.objects.create(generic_name="paracetamol", purpose="fever",
                                do_not_use="warning")

        with patch("recognition.views.image_processor.process_image",
                   return_value=["ibuprofen", "paracetamol"]):
            body = self.post(self.image).json()

        self.assertEqual(body["genericName"], "Ibuprofen, Paracetamol")
        self.assertEqual(len(body["purpose"]), 2)
        self.assertEqual(len(body["do_not_use"]), 2)

    def test_every_error_body_uses_the_same_envelope(self):
        cases = [
            (self.post(), 406),
            (self.post(b""), 415),
            (self.post(b"not an image at all, but long enough"), 415),
        ]

        for response, status in cases:
            with self.subTest(status=status):
                self.assertEqual(response.status_code, status)
                self.assertEqual(list(response.json()), ["error"])
                self.assertIsInstance(response.json()["error"], str)
