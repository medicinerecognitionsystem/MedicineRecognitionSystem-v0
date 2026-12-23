import logging
from pathlib import Path
from typing import List

from django.conf import settings
from thefuzz import fuzz

logger = logging.getLogger(__name__)


class DrugMatcher:
    """Fuzzy-matches OCR text against the NDC generic-name list."""

    def __init__(self, ndc_database_path=None, similarity_threshold=None):
        self.ndc_path = Path(ndc_database_path or settings.NDC_DATABASE_PATH)
        self.similarity_threshold = (
            similarity_threshold
            if similarity_threshold is not None
            else settings.DRUG_MATCH_THRESHOLD
        )
        self._drug_names_cache = None

    @property
    def drug_names(self) -> List[str]:
        if self._drug_names_cache is None:
            self._drug_names_cache = self._load_drug_names()
        return self._drug_names_cache

    def _load_drug_names(self) -> List[str]:
        if not self.ndc_path.exists():
            logger.warning(f"NDC database not found at: {self.ndc_path}")
            return []
        try:
            with open(self.ndc_path, "r", encoding="utf-8", errors="replace") as f:
                return [line.strip() for line in f if line.strip()]
        except Exception as e:
            logger.exception(f"Error loading drug names: {e}")
            return []

    def lookup(self, query_string: str) -> str:
        if not self.drug_names:
            return ""
        best_match, match_ratio = "", 0
        try:
            for drug_name in self.drug_names:
                similarity = fuzz.ratio(query_string, drug_name)
                if similarity > self.similarity_threshold and similarity > match_ratio:
                    match_ratio, best_match = similarity, drug_name
            if best_match:
                logger.info(f"'{query_string}' matched to '{best_match}' ({match_ratio}%)")
            else:
                logger.info(f"'{query_string}' => Not a drug")
            return best_match
        except Exception as e:
            logger.exception(f"Exception in lookup: {e}")
            return ""

    def identify_drugs(self, text_list: List[str]) -> List[str]:
        try:
            identified = []
            for text in text_list:
                drug_name = self.lookup(text)
                if drug_name and drug_name not in identified:
                    identified.append(drug_name)
            logger.info(f"Identified {len(identified)} drug(s): {identified}")
            return identified
        except Exception as e:
            logger.exception(f"Exception in identify_drugs: {e}")
            return []

    def set_similarity_threshold(self, threshold: int) -> None:
        if 0 <= threshold <= 100:
            self.similarity_threshold = threshold
            logger.info(f"Similarity threshold set to: {threshold}")
        else:
            logger.warning(f"Invalid threshold {threshold}. Must be 0-100")
