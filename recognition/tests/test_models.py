"""``Medicine``, the one table, and the digest helper that names its images."""

from __future__ import annotations

from django.db import IntegrityError
from django.test import SimpleTestCase, TestCase

from recognition.models import Medicine
from recognition.tests.support import png_bytes
from utils.helper import HashGenerator


class MedicineTests(TestCase):
    def test_as_dict_is_the_shape_the_rest_of_the_application_uses(self):
        medicine = Medicine.objects.create(
            generic_name="aspirin", purpose="pain reliever", do_not_use="warning text"
        )

        self.assertEqual(medicine.as_dict(), {
            "generic_name": "aspirin",
            "purpose": "pain reliever",
            "do_not_use": "warning text",
        })

    def test_null_fields_read_back_as_empty_strings(self):
        """
        Both text columns are nullable, and the response builder calls
        .capitalize() on whatever comes out of as_dict().
        """
        medicine = Medicine.objects.create(generic_name="aspirin")

        self.assertEqual(medicine.as_dict()["purpose"], "")
        self.assertEqual(medicine.as_dict()["do_not_use"], "")

    def test_the_generic_name_is_unique(self):
        Medicine.objects.create(generic_name="aspirin")

        with self.assertRaises(IntegrityError):
            Medicine.objects.create(generic_name="aspirin")

    def test_rows_come_back_in_name_order(self):
        for name in ("zinc", "aspirin", "morphine"):
            Medicine.objects.create(generic_name=name)

        self.assertEqual(
            [m.generic_name for m in Medicine.objects.all()],
            ["aspirin", "morphine", "zinc"],
        )

    def test_the_string_form_is_the_name(self):
        self.assertEqual(str(Medicine(generic_name="aspirin")), "aspirin")

    def test_the_repr_names_the_row(self):
        self.assertIn("aspirin", repr(Medicine(generic_name="aspirin")))

    def test_the_table_is_the_one_the_migration_created(self):
        self.assertEqual(Medicine._meta.db_table, "medicines")


class HashGeneratorTests(SimpleTestCase):
    def test_the_digest_of_some_bytes_is_stable(self):
        data = png_bytes(seed=3)

        self.assertEqual(HashGenerator.generate_md5(data),
                         HashGenerator.generate_md5(data))

    def test_different_bytes_give_different_digests(self):
        self.assertNotEqual(HashGenerator.generate_md5(png_bytes(seed=3)),
                            HashGenerator.generate_md5(png_bytes(seed=4)))

    def test_the_digest_is_hex_of_the_expected_length(self):
        digest = HashGenerator.generate_md5(b"abc")

        self.assertEqual(len(digest), 32)
        self.assertEqual(digest, "900150983cd24fb0d6963f7d28e17f72")

    def test_empty_bytes_still_produce_a_digest(self):
        self.assertEqual(len(HashGenerator.generate_md5(b"")), 32)

    def test_a_path_is_refused_rather_than_hashed(self):
        """
        It used to take a *path*, open it, and answer any exception with an
        empty string. The empty string then became a cache key shared by every
        upload that produced one. Handing it a str now fails loudly instead.
        """
        with self.assertRaises(TypeError):
            HashGenerator.generate_md5("MRS/temp/pill.png")

    def test_a_bytearray_and_a_memoryview_are_accepted(self):
        digest = HashGenerator.generate_md5(b"abc")

        self.assertEqual(HashGenerator.generate_md5(bytearray(b"abc")), digest)
        self.assertEqual(HashGenerator.generate_md5(memoryview(b"abc")), digest)
