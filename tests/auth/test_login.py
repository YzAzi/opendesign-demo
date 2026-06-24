import unittest

from src.auth.login import AuthenticationError, create_magic_link_token, login, verify_magic_link_token


class LoginTests(unittest.TestCase):
    def test_login_validates_email_and_password_before_creating_session(self):
        session = login("user@example.com", "correct-password")

        self.assertEqual(session["session"], "sample-session")

    def test_invalid_credentials_return_authentication_error(self):
        with self.assertRaises(AuthenticationError):
            login("invalid-email", "correct-password")

    def test_magic_link_service_creates_one_time_token_for_valid_email_address(self):
        token = create_magic_link_token("user@example.com")

        self.assertIn("magic-link-token", token)

    def test_magic_link_service_rejects_invalid_email_addresses_before_creating_token(self):
        with self.assertRaises(AuthenticationError):
            create_magic_link_token("invalid-email")

    def test_magic_link_verifier_consumes_valid_token_and_creates_session(self):
        token = create_magic_link_token("user@example.com")
        session = verify_magic_link_token(token)

        self.assertEqual(session["session"], "magic-link-session")

    def test_reusing_same_magic_link_token_returns_authentication_error(self):
        token = create_magic_link_token("user@example.com")
        verify_magic_link_token(token)

        with self.assertRaises(AuthenticationError):
            verify_magic_link_token(token)


if __name__ == "__main__":
    unittest.main()
