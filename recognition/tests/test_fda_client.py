"""
``FDAClient``: turning an openFDA label response into the three fields the
application stores. Nothing here touches the network.
"""

from __future__ import annotations

from unittest.mock import patch

import requests
from django.test import SimpleTestCase

from utils.helper import FDAClient


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload if payload is not None else {}

    def json(self):
        return self._payload


def label(**fields):
    """An openFDA label response, whose fields are lists of strings."""
    return {"results": [fields]}


class ParseTests(SimpleTestCase):
    def setUp(self):
        self.client = FDAClient()

    def test_a_normal_label_becomes_the_three_stored_fields(self):
        parsed = self.client._parse_response(
            label(purpose=["Pain reliever"], do_not_use=["If allergic"]), "ibuprofen"
        )

        self.assertEqual(parsed, {
            "generic_name": "ibuprofen",
            "purpose": "pain reliever",
            "do_not_use": "if allergic",
        })

    def test_only_the_first_entry_of_each_field_is_taken(self):
        parsed = self.client._parse_response(
            label(purpose=["first", "second"]), "ibuprofen"
        )

        self.assertEqual(parsed["purpose"], "first")

    def test_a_missing_field_becomes_an_empty_string(self):
        parsed = self.client._parse_response(label(purpose=["Pain reliever"]), "x")

        self.assertEqual(parsed["do_not_use"], "")

    def test_a_field_present_but_empty_does_not_lose_the_whole_label(self):
        """
        ``res.get("purpose", [""])[0]`` defends against the key being absent
        and not against it being an empty list, which openFDA does return. The
        IndexError was caught several frames up, so the drug was dropped
        entirely and the user was told no medicine had been detected — for a
        label the FDA had in fact returned.
        """
        parsed = self.client._parse_response(
            label(purpose=[], do_not_use=["If allergic"]), "ibuprofen"
        )

        self.assertIsNotNone(parsed, "a label with one empty field was discarded")
        self.assertEqual(parsed["purpose"], "")
        self.assertEqual(parsed["do_not_use"], "if allergic")

    def test_a_field_that_is_a_bare_string_is_not_sliced_to_its_first_letter(self):
        parsed = self.client._parse_response(label(purpose="Pain reliever"), "x")

        self.assertEqual(parsed["purpose"], "pain reliever")

    def test_a_response_with_no_results_is_refused(self):
        self.assertIsNone(self.client._parse_response({"results": []}, "x"))
        self.assertIsNone(self.client._parse_response({}, "x"))


class QueryTests(SimpleTestCase):
    def setUp(self):
        self.client = FDAClient()

    def test_a_successful_query_returns_the_parsed_label(self):
        response = FakeResponse(200, label(purpose=["Pain reliever"]))

        with patch("requests.get", return_value=response):
            result = self.client.query("ibuprofen")

        self.assertEqual(result["generic_name"], "ibuprofen")

    def test_a_non_200_response_returns_nothing(self):
        with patch("requests.get", return_value=FakeResponse(404)):
            self.assertIsNone(self.client.query("nosuchdrug"))

    def test_a_network_failure_returns_nothing_rather_than_raising(self):
        with patch("requests.get", side_effect=requests.exceptions.Timeout):
            self.assertIsNone(self.client.query("ibuprofen"))

    def test_the_configured_timeout_is_passed_to_requests(self):
        client = FDAClient(timeout=3)

        with patch("requests.get", return_value=FakeResponse(200, label())) as get:
            client.query("ibuprofen")

        self.assertEqual(get.call_args.kwargs["timeout"], 3)

    def test_the_generic_name_is_in_the_query(self):
        with patch("requests.get", return_value=FakeResponse(200, label())) as get:
            self.client.query("ibuprofen")

        self.assertIn("ibuprofen", get.call_args.args[0])


class ParacetamolTests(SimpleTestCase):
    """
    The FDA indexes paracetamol under its US name. The client asks for
    acetaminophen and translates the answer back, which is why the substitution
    has to reach the prose as well as the name.
    """

    def setUp(self):
        self.client = FDAClient()

    def test_paracetamol_is_asked_for_as_acetaminophen(self):
        with patch("requests.get", return_value=FakeResponse(200, label())) as get:
            self.client.query("paracetamol")

        self.assertIn("acetaminophen", get.call_args.args[0])

    def test_the_answer_comes_back_under_the_name_that_was_asked_for(self):
        payload = label(
            purpose=["Acetaminophen is a pain reliever"],
            do_not_use=["with any other drug containing ACETAMINOPHEN"],
        )

        with patch("requests.get", return_value=FakeResponse(200, payload)):
            result = self.client.query("paracetamol")

        self.assertEqual(result["generic_name"], "paracetamol")
        self.assertIn("paracetamol is a pain reliever", result["purpose"])
        self.assertNotIn("acetaminophen", result["do_not_use"])

    def test_a_request_for_acetaminophen_itself_is_not_translated(self):
        payload = label(purpose=["Acetaminophen is a pain reliever"])

        with patch("requests.get", return_value=FakeResponse(200, payload)):
            result = self.client.query("acetaminophen")

        self.assertEqual(result["generic_name"], "acetaminophen")
        self.assertIn("acetaminophen", result["purpose"])

    def test_the_translation_is_case_insensitive(self):
        replaced = FDAClient._replace_generic_name(
            {"a": "acetaminophen Acetaminophen ACETAMINOPHEN"},
            "acetaminophen",
            "paracetamol",
        )

        self.assertEqual(replaced["a"], "paracetamol Paracetamol PARACETAMOL")
