class AuthenticationError(Exception):
    pass


_magic_link_tokens: dict[str, str] = {}


def login(email: str, password: str) -> dict[str, str]:
    if not email or "@" not in email:
        raise AuthenticationError("Invalid email credentials")
    if not password:
        raise AuthenticationError("Invalid password credentials")

    return {
        "session": "sample-session",
        "email": email,
    }


def create_magic_link_token(email: str) -> str:
    if not email or "@" not in email:
        raise AuthenticationError("Invalid email address for magic link token")

    token = f"magic-link-token-for-{email}"
    _magic_link_tokens[token] = email
    return token


def verify_magic_link_token(token: str) -> dict[str, str]:
    email = _magic_link_tokens.pop(token, None)
    if email is None:
        raise AuthenticationError("Invalid or reused magic link token")

    return {
        "session": "magic-link-session",
        "email": email,
    }
