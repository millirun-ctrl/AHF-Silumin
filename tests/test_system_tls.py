"""Regression tests for the GitHub updater's Windows system certificate store."""
from __future__ import annotations

import ssl
import unittest
import urllib.error
from unittest.mock import patch

import truststore

from services import github_updater


class SystemCertificateStoreTests(unittest.TestCase):
    def test_updater_uses_truststore_ssl_context(self) -> None:
        context = github_updater._SYSTEM_SSL_CONTEXT
        self.assertIsInstance(context, truststore.SSLContext)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)

    def test_every_updater_request_passes_the_verified_system_context(self) -> None:
        expected_response = object()
        with patch(
            "services.github_updater.urllib.request.urlopen",
            return_value=expected_response,
        ) as open_url:
            response = github_updater._request("https://api.github.com/repos/example")

        self.assertIs(response, expected_response)
        self.assertIs(open_url.call_args.kwargs["context"], github_updater._SYSTEM_SSL_CONTEXT)
        self.assertEqual(open_url.call_args.kwargs["timeout"], 60)

    def test_certificate_failure_has_actionable_message(self) -> None:
        error = urllib.error.URLError(
            ssl.SSLCertVerificationError("CERTIFICATE_VERIFY_FAILED: unable to get issuer")
        )
        message = github_updater._network_error_message(error)
        self.assertIn("хранилище сертификатов Windows", message)
        self.assertIn("дату и время", message)
        self.assertIn("Проверка SSL остаётся включённой", message)

    def test_other_network_errors_keep_their_detail(self) -> None:
        error = urllib.error.URLError("connection timed out")
        self.assertEqual(github_updater._network_error_message(error), str(error))

    def test_tls_verification_is_never_disabled(self) -> None:
        self.assertNotEqual(github_updater._SYSTEM_SSL_CONTEXT.verify_mode, ssl.CERT_NONE)
        self.assertTrue(github_updater._SYSTEM_SSL_CONTEXT.check_hostname)


if __name__ == "__main__":
    unittest.main()
