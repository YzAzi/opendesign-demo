import unittest

from src.auth.login import AuthenticationError, login


class LoginTests(unittest.TestCase):
    def test_login_validates_email_and_password_before_creating_session(self):
        session = login("user@example.com", "correct-password")

        self.assertEqual(session["session"], "sample-session")

    def test_invalid_credentials_return_authentication_error(self):
        with self.assertRaises(AuthenticationError):
            login("invalid-email", "correct-password")


if __name__ == "__main__":
    unittest.main()
