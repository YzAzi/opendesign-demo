class AuthenticationError(Exception):
    pass


def login(email: str, password: str) -> dict[str, str]:
    if not email or "@" not in email:
        raise AuthenticationError("Invalid email credentials")
    if not password:
        raise AuthenticationError("Invalid password credentials")

    return {
        "session": "sample-session",
        "email": email,
    }
