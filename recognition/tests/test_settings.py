"""
The settings that decide whether a deployment is safe when nobody sets anything.

These re-import ``config.settings`` under a chosen environment rather than
reading the live ``django.conf.settings``, because what is being asserted is
what the defaults are, and the live object has already been built once.
"""

from __future__ import annotations

import importlib
import os
from unittest.mock import patch

from django.conf import settings
from django.test import SimpleTestCase

# The value that used to be committed as the fallback signing key.
PUBLISHED_KEY = "django-insecure-change-me-before-deploying-medicine-recognition-system"


def settings_with(environment: dict):
    """A freshly imported settings module under exactly this environment."""
    import config.settings as module

    with patch.dict(os.environ, environment, clear=True):
        return importlib.reload(module)


class DebugDefaultTests(SimpleTestCase):
    def tearDown(self):
        # Leave the module as the running process had it.
        settings_with(dict(os.environ))

    def test_debug_is_off_when_nothing_is_set(self):
        """
        It used to default to on, so a deployment that missed one environment
        variable served full tracebacks, the settings and the SQL of every
        failing request to the internet.
        """
        self.assertFalse(settings_with({}).DEBUG)

    def test_debug_is_on_when_asked_for(self):
        self.assertTrue(settings_with({"DJANGO_DEBUG": "1"}).DEBUG)

    def test_anything_other_than_one_is_off(self):
        for value in ("0", "", "true", "yes", "False"):
            with self.subTest(value=value):
                self.assertFalse(settings_with({"DJANGO_DEBUG": value}).DEBUG)


class SecretKeyTests(SimpleTestCase):
    def tearDown(self):
        settings_with(dict(os.environ))

    def test_the_published_fallback_key_is_gone(self):
        self.assertNotEqual(settings_with({}).SECRET_KEY, PUBLISHED_KEY)
        self.assertNotEqual(settings.SECRET_KEY, PUBLISHED_KEY)

    def test_an_unset_key_is_generated_rather_than_fixed(self):
        first = settings_with({}).SECRET_KEY
        second = settings_with({}).SECRET_KEY

        self.assertNotEqual(first, second, "the fallback key is the same every time")
        self.assertGreater(len(first), 40)

    def test_a_supplied_key_is_used_as_given(self):
        module = settings_with({"DJANGO_SECRET_KEY": "supplied-key"})

        self.assertEqual(module.SECRET_KEY, "supplied-key")
        self.assertFalse(module.SECRET_KEY_IS_EPHEMERAL)

    def test_a_generated_key_is_flagged_as_ephemeral(self):
        self.assertTrue(settings_with({}).SECRET_KEY_IS_EPHEMERAL)


class HostTests(SimpleTestCase):
    def tearDown(self):
        settings_with(dict(os.environ))

    def test_the_bind_address_is_not_listed_as_a_host(self):
        """
        0.0.0.0 is an address to listen on, never a Host header a client sends,
        so listing it admitted nothing and suggested the two were the same
        thing.
        """
        self.assertNotIn("0.0.0.0", settings_with({}).ALLOWED_HOSTS)

    def test_local_names_are_still_allowed(self):
        hosts = settings_with({}).ALLOWED_HOSTS

        self.assertIn("localhost", hosts)
        self.assertIn("127.0.0.1", hosts)

    def test_extra_hosts_come_from_the_environment(self):
        module = settings_with({"DJANGO_ALLOWED_HOSTS": "a.example, b.example"})

        self.assertIn("a.example", module.ALLOWED_HOSTS)
        self.assertIn("b.example", module.ALLOWED_HOSTS)


class UploadLimitTests(SimpleTestCase):
    def tearDown(self):
        settings_with(dict(os.environ))

    def test_there_is_a_default_upload_limit(self):
        self.assertEqual(settings_with({}).MAX_UPLOAD_BYTES, 10 * 1024 * 1024)

    def test_the_limit_can_be_set_from_the_environment(self):
        module = settings_with({"MRS_MAX_UPLOAD_BYTES": "2048"})

        self.assertEqual(module.MAX_UPLOAD_BYTES, 2048)


class LayoutTests(SimpleTestCase):
    def test_the_temp_directory_setting_is_gone(self):
        """
        Nothing writes a temporary copy of the upload any more, and nothing
        ever deleted the ones that were written, so the directory only grew.
        """
        self.assertFalse(hasattr(settings, "MRS_TEMP_DIR"))

    def test_the_directories_the_application_uses_are_still_defined(self):
        for name in ("MRS_DIR", "MRS_DATABASE_DIR", "MRS_MODEL_DIR",
                     "MRS_CACHE_DIR", "MEDIA_ROOT", "LOGS_DIR"):
            with self.subTest(name=name):
                self.assertTrue(hasattr(settings, name))

    def test_the_ndc_list_setting_points_at_the_shipped_file(self):
        self.assertTrue(settings.NDC_DATABASE_PATH.exists())
