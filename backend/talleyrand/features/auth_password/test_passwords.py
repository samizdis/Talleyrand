import pytest

from . import passwords


def test_hash_verifies_only_its_own_password():
    stored = passwords.hash_password("correct horse battery")
    assert passwords.verify_password("correct horse battery", stored)
    assert not passwords.verify_password("correct horse batterz", stored)
    assert not passwords.verify_password("", stored)


def test_same_password_hashes_differently_each_time():
    assert passwords.hash_password("same password") != passwords.hash_password("same password")


def test_hash_survives_env_and_compose_files():
    # "$" starts a substitution in .env and compose files and would mangle it.
    stored = passwords.hash_password("anything at all")
    assert "$" not in stored
    assert stored.startswith("scrypt:32768:8:1:")


@pytest.mark.parametrize(
    "stored",
    [
        "",
        "plaintext-password",
        "scrypt:32768:8:1:abcd",
        "bcrypt:32768:8:1:" + "00" * 16 + ":" + "00" * 32,
        "scrypt:32768:8:1:not-hex:" + "00" * 32,
        "scrypt:1000:8:1:" + "00" * 16 + ":" + "00" * 32,  # n not a power of two
        "scrypt:1048576:8:1:" + "00" * 16 + ":" + "00" * 32,  # n far too large
        "scrypt:32768:8:1:" + "00" * 2 + ":" + "00" * 32,  # salt too short
    ],
)
def test_malformed_hashes_are_rejected(stored: str):
    with pytest.raises(passwords.InvalidHashError):
        passwords.check_hash_format(stored)
    with pytest.raises(passwords.InvalidHashError):
        passwords.verify_password("whatever", stored)
