"""
``DrugInformation`` and ``MedicineDatabase``: the local cache in front of the FDA.

The contract is that a drug is asked of the FDA once and answered from the
database every time after, so these tests count calls rather than only checking
return values.
"""

from __future__ import annotations

from unittest.mock import patch

from django.test import TestCase

from recognition.models import Medicine
from utils.helper import DrugInformation, MedicineDatabase

PAYLOAD = {
    "generic_name": "naproxen",
    "purpose": "pain reliever",
    "do_not_use": "if you have ever had an allergic reaction to naproxen",
}


class LocalFirstTests(TestCase):
    def test_a_known_drug_is_answered_without_asking_the_fda(self):
        Medicine.objects.create(generic_name="ibuprofen", purpose="p", do_not_use="d")

        with patch("utils.helper.fda_client.FDAClient.query") as query:
            info = DrugInformation().get_drug_info("ibuprofen")

        self.assertEqual(info["purpose"], "p")
        query.assert_not_called()

    def test_an_unknown_drug_is_fetched_and_then_cached(self):
        service = DrugInformation()

        with patch("utils.helper.fda_client.FDAClient.query",
                   return_value=PAYLOAD) as query:
            first = service.get_drug_info("naproxen")
            second = service.get_drug_info("naproxen")

        self.assertEqual(first["generic_name"], "naproxen")
        self.assertEqual(second["purpose"], PAYLOAD["purpose"])
        self.assertEqual(query.call_count, 1, "the FDA was asked twice")
        self.assertEqual(Medicine.objects.filter(generic_name="naproxen").count(), 1)

    def test_a_drug_the_fda_does_not_know_is_not_cached(self):
        service = DrugInformation()

        with patch("utils.helper.fda_client.FDAClient.query", return_value=None):
            self.assertIsNone(service.get_drug_info("nosuchdrug"))

        self.assertEqual(Medicine.objects.count(), 0)


class MultipleDrugsTests(TestCase):
    def setUp(self):
        Medicine.objects.create(generic_name="ibuprofen", purpose="p1", do_not_use="d1")
        Medicine.objects.create(generic_name="aspirin", purpose="p2", do_not_use="d2")

    def test_each_drug_gets_an_entry(self):
        with patch("utils.helper.fda_client.FDAClient.query", return_value=None):
            info = DrugInformation().get_multiple_drugs_info(["ibuprofen", "aspirin"])

        self.assertEqual(len(info), 2)
        self.assertEqual({entry["generic_name"] for entry in info.values()},
                         {"ibuprofen", "aspirin"})

    def test_a_drug_with_no_information_is_left_out(self):
        with patch("utils.helper.fda_client.FDAClient.query", return_value=None):
            info = DrugInformation().get_multiple_drugs_info(["ibuprofen", "unknown"])

        self.assertEqual(len(info), 1)

    def test_an_empty_list_gives_an_empty_result(self):
        self.assertEqual(DrugInformation().get_multiple_drugs_info([]), {})


class MedicineDatabaseTests(TestCase):
    def setUp(self):
        self.database = MedicineDatabase()

    def test_an_absent_medicine_reads_as_none(self):
        self.assertIsNone(self.database.get_medicine("nosuchdrug"))

    def test_a_saved_medicine_reads_back(self):
        self.assertTrue(self.database.save_medicine(PAYLOAD))

        stored = self.database.get_medicine("naproxen")
        self.assertEqual(stored["purpose"], PAYLOAD["purpose"])

    def test_saving_the_same_medicine_twice_is_not_an_error(self):
        self.assertTrue(self.database.save_medicine(PAYLOAD))
        self.assertTrue(self.database.save_medicine(PAYLOAD))

        self.assertEqual(Medicine.objects.filter(generic_name="naproxen").count(), 1)

    def test_the_first_stored_version_is_kept(self):
        self.database.save_medicine(PAYLOAD)
        self.database.save_medicine({**PAYLOAD, "purpose": "something else"})

        self.assertEqual(self.database.get_medicine("naproxen")["purpose"],
                         PAYLOAD["purpose"])

    def test_missing_optional_fields_are_stored_as_empty(self):
        self.assertTrue(self.database.save_medicine({"generic_name": "xyz"}))

        stored = self.database.get_medicine("xyz")
        self.assertEqual(stored["purpose"], "")
        self.assertEqual(stored["do_not_use"], "")
