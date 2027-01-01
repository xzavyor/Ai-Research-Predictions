import base64
import unittest
from unittest.mock import Mock, patch

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

import kalshi_demo_client as client


class KalshiDemoClientTests(unittest.TestCase):
    def setUp(self):
        self.private_key = ed25519.Ed25519PrivateKey.generate()
        self.pem = self.private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        ).decode("utf-8")

    def test_headers_sign_timestamp_method_and_path(self):
        headers = client.build_auth_headers(
            "demo-key-id", self.pem, "GET",
            "/trade-api/v2/portfolio/balance?limit=1",
            timestamp_ms=123456789,
        )
        self.assertEqual(headers["KALSHI-ACCESS-KEY"], "demo-key-id")
        self.assertEqual(headers["KALSHI-ACCESS-TIMESTAMP"], "123456789")
        signature = base64.b64decode(headers["KALSHI-ACCESS-SIGNATURE"])
        self.private_key.public_key().verify(
            signature,
            b"123456789GET/trade-api/v2/portfolio/balance",
        )

    @patch.object(client.requests, "get")
    def test_balance_uses_demo_read_host(self, mock_get):
        response = Mock()
        response.status_code = 200
        response.json.return_value = {"balance": 100000, "currency": "USD"}
        mock_get.return_value = response

        result = client.get_demo_balance("demo-key-id", self.pem)

        self.assertEqual(result["balance"], 100000)
        called_url = mock_get.call_args.args[0]
        self.assertTrue(called_url.startswith(client.DEMO_READ_BASE_URL))
        self.assertIn(".demo.kalshi.co", called_url)
        self.assertNotIn("kalshi.com/trade-api", called_url)
        response.raise_for_status.assert_called_once()

    def test_missing_key_id_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "key ID"):
            client.build_auth_headers("", self.pem, "GET", client.BALANCE_PATH)

    def test_invalid_pem_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "valid PEM"):
            client.build_auth_headers("key", "not a key", "GET", client.BALANCE_PATH)


if __name__ == "__main__":
    unittest.main()
