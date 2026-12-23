import logging
from typing import Dict, Optional

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class FDAClient:
    """Thin wrapper around the openFDA drug-label endpoint."""

    BASE_URL = "https://api.fda.gov/drug/label.json?search=openfda.generic_name:"

    def __init__(self, timeout: int = None):
        self.timeout = timeout if timeout is not None else settings.FDA_API_TIMEOUT

    def query(self, generic_name: str) -> Optional[Dict[str, str]]:
        try:
            logger.info(f"Querying FDA API for: {generic_name}")
            # The FDA indexes paracetamol under its US name, acetaminophen.
            is_paracetamol = generic_name.lower() == "paracetamol"
            query_name = "acetaminophen" if is_paracetamol else generic_name
            substitute = "paracetamol" if is_paracetamol else None

            resp = requests.get(
                f'{self.BASE_URL}"{query_name}"', timeout=self.timeout
            )
            if resp.status_code == 200:
                data = self._parse_response(resp.json(), query_name)
                if data and substitute:
                    data = self._replace_generic_name(data, "acetaminophen", substitute)
                return data
            logger.warning(f"FDA API returned status code: {resp.status_code}")
            return None
        except requests.exceptions.RequestException as e:
            logger.error(f"FDA request failed: {str(e)}")
            return None
        except Exception as e:
            logger.exception(f"Exception in FDA query: {e}")
            return None

    @staticmethod
    def _first_text(value) -> str:
        """
        The first string in an openFDA label field.

        Label fields are lists of strings, but not reliably: a field can be
        absent, present and empty, or a bare string. The previous
        ``res.get("purpose", [""])[0]`` handled only the first of those. An
        empty list raised IndexError, which was caught far enough up that the
        whole label was thrown away and the user was told no medicine had been
        detected; a bare string was subscripted to its first letter, so
        "Pain reliever" was stored as "p".
        """
        if isinstance(value, str):
            return value.lower()

        if isinstance(value, (list, tuple)) and value:
            first = value[0]
            return first.lower() if isinstance(first, str) else str(first).lower()

        return ""

    def _parse_response(self, json_data: dict, generic_name: str) -> Optional[Dict[str, str]]:
        try:
            res = json_data["results"][0]
            return {
                "generic_name": generic_name,
                "purpose": self._first_text(res.get("purpose")),
                "do_not_use": self._first_text(res.get("do_not_use")),
            }
        except Exception as e:
            logger.error(f"FDA response parse error: {e}")
            return None

    @staticmethod
    def _replace_generic_name(data: Dict[str, str], old: str, new: str) -> Dict[str, str]:
        def replace_case(text: str):
            return (
                text.replace(old.lower(), new.lower())
                .replace(old.capitalize(), new.capitalize())
                .replace(old.upper(), new.upper())
            )

        return {k: replace_case(v) if isinstance(v, str) else v for k, v in data.items()}
