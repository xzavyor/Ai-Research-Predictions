import unittest

from supabase_config import DEFAULT_APP_URL, StreamlitAuthStorage, read_supabase_settings


class SupabaseSettingsTests(unittest.TestCase):
    def test_reads_top_level_streamlit_secrets(self):
        settings = read_supabase_settings({
            "SUPABASE_URL": "https://example.supabase.co",
            "SUPABASE_KEY": "sb_publishable_test-value",
        })
        self.assertEqual(settings["url"], "https://example.supabase.co")
        self.assertEqual(settings["key"], "sb_publishable_test-value")

    def test_reads_nested_settings_for_older_setup(self):
        settings = read_supabase_settings({
            "supabase": {
                "url": "https://nested.supabase.co",
                "publishable_key": "sb_publishable_nested",
                "app_url": "https://app.example.com",
            }
        })
        self.assertEqual(settings["url"], "https://nested.supabase.co")
        self.assertEqual(settings["key"], "sb_publishable_nested")
        self.assertEqual(settings["app_url"], "https://app.example.com")

    def test_rejects_secret_and_service_role_keys(self):
        legacy_service_role = (
            "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
            "eyJyb2xlIjoic2VydmljZV9yb2xlIn0.signature"
        )
        for key in ("sb_secret_do-not-use", legacy_service_role):
            with self.subTest(key=key[:18]):
                settings = read_supabase_settings({
                    "SUPABASE_URL": "https://example.supabase.co",
                    "SUPABASE_KEY": key,
                })
                self.assertEqual(settings["key"], "")

    def test_streamlit_storage_preserves_pkce_values_between_clients(self):
        session_state = {}
        first_client_storage = StreamlitAuthStorage(session_state)
        first_client_storage.set_item("supabase.auth.token-code-verifier", "pkce-value")

        second_client_storage = StreamlitAuthStorage(session_state)
        self.assertEqual(
            second_client_storage.get_item("supabase.auth.token-code-verifier"),
            "pkce-value",
        )
        second_client_storage.remove_item("supabase.auth.token-code-verifier")
        self.assertIsNone(first_client_storage.get_item("supabase.auth.token-code-verifier"))

    def test_missing_settings_return_empty_credentials(self):
        settings = read_supabase_settings({})
        self.assertEqual(settings["url"], "")
        self.assertEqual(settings["key"], "")
        self.assertEqual(settings["app_url"], DEFAULT_APP_URL)


if __name__ == "__main__":
    unittest.main()
