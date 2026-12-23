"""
``DrugMatcher``: fuzzy-matching OCR readings against the NDC generic-name list.

Most tests here point the matcher at a small list written for the test, so what
is being asserted is the matching rule rather than the contents of a 22,000-line
data file. The last class uses the real file, because a threshold is only
meaningful against the data it will actually see.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from utils.helper import DrugMatcher

NAMES = [
    "ibuprofen",
    "paracetamol",
    "acetaminophen",
    "naproxen sodium",
    "aspirin",
]


class MatcherTestCase(SimpleTestCase):
    def matcher(self, names=None, threshold=85):
        handle = tempfile.NamedTemporaryFile(
            "w", suffix=".txt", delete=False, encoding="utf-8"
        )
        handle.write("\n".join(NAMES if names is None else names) + "\n")
        handle.close()
        path = Path(handle.name)
        self.addCleanup(path.unlink, True)

        return DrugMatcher(ndc_database_path=path, similarity_threshold=threshold)


class LookupTests(MatcherTestCase):
    def test_an_exact_name_matches_itself(self):
        self.assertEqual(self.matcher().lookup("ibuprofen"), "ibuprofen")

    def test_a_small_misreading_still_matches(self):
        # OCR routinely turns 0 into O and l into 1.
        self.assertEqual(self.matcher().lookup("ibuprofcn"), "ibuprofen")

    def test_unrelated_text_matches_nothing(self):
        self.assertEqual(self.matcher().lookup("keep out of reach of children"), "")

    def test_the_best_of_several_candidates_wins(self):
        matcher = self.matcher(names=["aspirin", "aspirine", "aspirinx"], threshold=50)
        self.assertEqual(matcher.lookup("aspirin"), "aspirin")

    def test_an_empty_query_matches_nothing(self):
        self.assertEqual(self.matcher().lookup(""), "")

    def test_a_threshold_of_one_hundred_admits_only_exact_matches(self):
        matcher = self.matcher(threshold=99)
        self.assertEqual(matcher.lookup("ibuprofen"), "ibuprofen")
        self.assertEqual(matcher.lookup("ibuprofcn"), "")


class LoadingTests(MatcherTestCase):
    def test_a_missing_file_gives_an_empty_list_rather_than_raising(self):
        matcher = DrugMatcher(ndc_database_path=Path("does-not-exist.txt"))

        self.assertEqual(matcher.drug_names, [])
        self.assertEqual(matcher.lookup("ibuprofen"), "")

    def test_blank_lines_are_skipped(self):
        matcher = self.matcher(names=["ibuprofen", "", "   ", "aspirin"])

        self.assertEqual(matcher.drug_names, ["ibuprofen", "aspirin"])

    def test_the_file_is_read_once_and_kept(self):
        matcher = self.matcher()
        matcher.drug_names

        Path(matcher.ndc_path).unlink()

        self.assertEqual(matcher.lookup("ibuprofen"), "ibuprofen")


class IdentifyDrugsTests(MatcherTestCase):
    def test_every_reading_is_looked_up(self):
        matcher = self.matcher()
        result = matcher.identify_drugs(["ibuprofen", "aspirin"])

        self.assertEqual(result, ["ibuprofen", "aspirin"])

    def test_a_repeated_match_appears_once(self):
        matcher = self.matcher()
        result = matcher.identify_drugs(["ibuprofen", "ibuprofcn", "ibuprofen"])

        self.assertEqual(result, ["ibuprofen"])

    def test_readings_that_match_nothing_are_dropped(self):
        matcher = self.matcher()
        result = matcher.identify_drugs(["pharmacy medicine", "ibuprofen", "400mg"])

        self.assertEqual(result, ["ibuprofen"])

    def test_no_readings_gives_no_drugs(self):
        self.assertEqual(self.matcher().identify_drugs([]), [])

    def test_the_order_of_first_appearance_is_kept(self):
        matcher = self.matcher()
        self.assertEqual(
            matcher.identify_drugs(["aspirin", "ibuprofen"]), ["aspirin", "ibuprofen"]
        )


class ThresholdTests(MatcherTestCase):
    def test_a_valid_threshold_is_accepted(self):
        matcher = self.matcher()
        matcher.set_similarity_threshold(60)

        self.assertEqual(matcher.similarity_threshold, 60)

    def test_an_out_of_range_threshold_is_ignored(self):
        matcher = self.matcher()
        matcher.set_similarity_threshold(150)
        matcher.set_similarity_threshold(-1)

        self.assertEqual(matcher.similarity_threshold, 85)

    def test_the_bounds_themselves_are_accepted(self):
        matcher = self.matcher()

        matcher.set_similarity_threshold(0)
        self.assertEqual(matcher.similarity_threshold, 0)

        matcher.set_similarity_threshold(100)
        self.assertEqual(matcher.similarity_threshold, 100)


class RealNdcListTests(SimpleTestCase):
    """
    Against the shipped list, which is what the configured threshold is for.

    The readings used here are the ones that actually came out of the sample
    photographs in MRS/media, so this is the matching step of a real request
    rather than an invented one.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.matcher = DrugMatcher()

    def test_the_shipped_list_is_present_and_lowercased(self):
        names = self.matcher.drug_names

        self.assertGreater(len(names), 10000)
        self.assertEqual(names, [name.lower() for name in names])

    def test_the_readings_from_the_sample_photographs_resolve(self):
        self.assertEqual(self.matcher.lookup("ibuprofen"), "ibuprofen")
        self.assertEqual(self.matcher.lookup("paracetamol"), "paracetamol")

    def test_packaging_boilerplate_does_not_resolve_to_a_drug(self):
        for reading in ("pharmacy medicine", "keep out of reach of children",
                        "400mg tablets bp", "store below 25c"):
            with self.subTest(reading=reading):
                self.assertEqual(self.matcher.lookup(reading), "")

    def test_the_configured_threshold_is_what_the_application_uses(self):
        self.assertEqual(self.matcher.similarity_threshold,
                         settings.DRUG_MATCH_THRESHOLD)
