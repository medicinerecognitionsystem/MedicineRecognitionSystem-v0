"""
The test runner, which undoes the parts of production hardening that a test
client cannot satisfy.

``DEBUG`` defaults to off so that a deployment which sets no environment
variables is not the insecure one. Three settings are derived from ``DEBUG``
when this module's settings are imported, and all three break the test client
rather than anything real:

* ``SECURE_SSL_REDIRECT`` answers every request with a 301 to an ``https://``
  URL. The test client does not follow it to a server that is not there, so
  every view test sees 301 instead of the response it asked for.
* ``SECURE_HSTS_SECONDS`` is harmless but pointless here, and is cleared with
  the rest so a test asserting on headers sees a plain response.
* WhiteNoise's manifest static storage requires ``collectstatic`` to have been
  run. Without it ``{% static %}`` raises, so the landing page cannot render.

Doing this here rather than in ``settings.py`` keeps the production settings
free of "if we are being tested" branches, which are the kind of thing that
quietly stops a security setting applying in production too.
"""

import logging

from django.test.runner import DiscoverRunner
from django.test.utils import override_settings


class MrsTestRunner(DiscoverRunner):
    """Django's runner with the DEBUG-derived hardening turned back off."""

    def setup_test_environment(self, **kwargs):
        super().setup_test_environment(**kwargs)

        self._overrides = override_settings(
            SECURE_SSL_REDIRECT=False,
            SECURE_HSTS_SECONDS=0,
            STORAGES={
                "default": {
                    "BACKEND": "django.core.files.storage.FileSystemStorage",
                },
                "staticfiles": {
                    "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
                },
            },
        )
        self._overrides.enable()

        # The application logs a banner and a dozen INFO lines per upload. Left
        # on, a failing assertion arrives buried in several screens of it.
        logging.disable(logging.CRITICAL)

    def teardown_test_environment(self, **kwargs):
        logging.disable(logging.NOTSET)
        self._overrides.disable()
        super().teardown_test_environment(**kwargs)
