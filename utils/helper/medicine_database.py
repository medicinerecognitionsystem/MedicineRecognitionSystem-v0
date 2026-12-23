import logging
from typing import Dict, Optional

from django.db import IntegrityError

logger = logging.getLogger(__name__)


class MedicineDatabase:
    """
    Read/write access to the cached medicine table.

    Backed by the Django ORM; the SQLAlchemy session handling from the previous
    version is gone, since Django manages connections per request itself.
    """

    def __init__(self):
        from recognition.models import Medicine

        self.Medicine = Medicine

    def get_medicine(self, generic_name: str) -> Optional[Dict[str, str]]:
        try:
            medicine = self.Medicine.objects.filter(generic_name=generic_name).first()
            return medicine.as_dict() if medicine else None
        except Exception as e:
            logger.exception(f"Database error: {e}")
            return None

    def save_medicine(self, drug_info: Dict[str, str]) -> bool:
        try:
            _, created = self.Medicine.objects.get_or_create(
                generic_name=drug_info["generic_name"],
                defaults={
                    "purpose": drug_info.get("purpose", ""),
                    "do_not_use": drug_info.get("do_not_use", ""),
                },
            )
            if created:
                logger.info(f"Cached new medicine: {drug_info['generic_name']}")
            return True
        except IntegrityError:
            # Another request cached the same drug first; not an error.
            return True
        except Exception as e:
            logger.exception(f"Error saving medicine: {e}")
            return False
