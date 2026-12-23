from django.db import models


class Medicine(models.Model):
    """
    A single medicine and the information we know about it.

    Rows are populated lazily: when a drug is recognised for the first time we
    ask the openFDA label API for it and cache the answer here, so the second
    lookup never leaves the machine.
    """

    generic_name = models.CharField(max_length=255, unique=True, db_index=True)
    purpose = models.TextField(blank=True, null=True)
    do_not_use = models.TextField(blank=True, null=True)

    class Meta:
        db_table = "medicines"
        ordering = ["generic_name"]
        verbose_name = "medicine"
        verbose_name_plural = "medicines"

    def __str__(self):
        return self.generic_name

    def __repr__(self):
        return f"<Medicine(id={self.pk}, name={self.generic_name})>"

    def as_dict(self):
        """Shape used by the rest of the application."""
        return {
            "generic_name": self.generic_name,
            "purpose": self.purpose or "",
            "do_not_use": self.do_not_use or "",
        }
