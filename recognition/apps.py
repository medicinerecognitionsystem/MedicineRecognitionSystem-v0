import logging

from django.apps import AppConfig
from django.conf import settings

logger = logging.getLogger("recognition.apps")


class RecognitionConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "recognition"
    verbose_name = "Medicine Recognition"

    def ready(self):
        """
        Make sure the working directories exist before the first request.

        This replaces the FastAPI lifespan hook from the previous version.
        """
        directories = [
            settings.MEDIA_ROOT,
            settings.MRS_CACHE_DIR,
            settings.MRS_DATABASE_DIR,
            settings.MRS_MODEL_DIR,
            settings.LOGS_DIR,
        ]

        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)
            logger.info(f"Directory created/verified: {directory}")

        if not settings.DEBUG and settings.SECRET_KEY_IS_EPHEMERAL:
            logger.warning(
                "DJANGO_SECRET_KEY is not set, so a key was generated for this "
                "process. Nothing signed with it - sessions, password-reset "
                "links - survives a restart or spans more than one worker."
            )

        logger.info("Application startup complete - all services initialized")
