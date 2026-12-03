"""
Password hashing for AUTH_MODE=password, and the command that makes a hash.

Accounts are configured, not registered: AUTH_USERS maps each username to a
hash produced here, so the server never holds a password and there is no
sign-up to abuse. To add or change an account, run from the backend directory:

    python3 -m talleyrand.features.auth_password.passwords

and paste the line it prints into AUTH_USERS. This module is standard library
only and imports no settings, so that command works on any Python 3.12+ with
nothing installed and nothing configured.

A hash is "scrypt:<n>:<r>:<p>:<salt hex>:<key hex>". Colons rather than the
usual "$" because these values live in .env and compose files, where "$" starts
a variable substitution and would silently mangle the hash.
"""

import getpass
import hashlib
import hmac
import secrets
import sys

SCHEME = "scrypt"
# scrypt cost: 2**15 * 8 * 128 bytes = 32 MB and roughly a tenth of a second
# per attempt. Enough to make guessing expensive, small enough for a 256 MB host.
SCRYPT_N = 2**15
SCRYPT_R = 8
SCRYPT_P = 1
SALT_BYTES = 16
KEY_BYTES = 32
# hashlib refuses to use more than 32 MB unless told it may.
_MAXMEM = 128 * 1024 * 1024
# Bounds on the parameters a configured hash may ask for, so a typo in the
# config cannot turn a sign-in into a gigabyte allocation.
_MAX_N = 2**17
_MAX_R = 16
_MAX_P = 4

MIN_PASSWORD_LENGTH = 12


class InvalidHashError(ValueError):
    """A configured password hash is not in the format this module writes."""


def _derive(password: str, salt: bytes, n: int, r: int, p: int, length: int) -> bytes:
    return hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=length, maxmem=_MAXMEM
    )


def hash_password(password: str) -> str:
    """Hash a password for storing in AUTH_USERS."""
    salt = secrets.token_bytes(SALT_BYTES)
    key = _derive(password, salt, SCRYPT_N, SCRYPT_R, SCRYPT_P, KEY_BYTES)
    return f"{SCHEME}:{SCRYPT_N}:{SCRYPT_R}:{SCRYPT_P}:{salt.hex()}:{key.hex()}"


def _parse(stored: str) -> tuple[int, int, int, bytes, bytes]:
    parts = stored.split(":")
    if len(parts) != 6 or parts[0] != SCHEME:
        raise InvalidHashError("expected scrypt:<n>:<r>:<p>:<salt>:<key>")
    try:
        n, r, p = (int(part) for part in parts[1:4])
        salt, key = bytes.fromhex(parts[4]), bytes.fromhex(parts[5])
    except ValueError as exc:
        raise InvalidHashError("parameters must be integers, salt and key hex") from exc
    power_of_two = n > 1 and n & (n - 1) == 0
    if not power_of_two or n > _MAX_N or not 1 <= r <= _MAX_R or not 1 <= p <= _MAX_P:
        raise InvalidHashError("scrypt parameters out of range")
    if len(salt) < 8 or len(key) < 16:
        raise InvalidHashError("salt or key too short")
    return n, r, p, salt, key


def check_hash_format(stored: str) -> None:
    """Raise InvalidHashError unless `stored` is a hash verify_password can check."""
    _parse(stored)


def verify_password(password: str, stored: str) -> bool:
    """Whether `password` is the one `stored` was made from."""
    n, r, p, salt, key = _parse(stored)
    candidate = _derive(password, salt, n, r, p, len(key))
    return hmac.compare_digest(candidate, key)


def main() -> int:
    password = getpass.getpass("Password: ")
    if len(password) < MIN_PASSWORD_LENGTH:
        print(f"Use at least {MIN_PASSWORD_LENGTH} characters.", file=sys.stderr)
        return 1
    if getpass.getpass("Again: ") != password:
        print("The two entries differ.", file=sys.stderr)
        return 1
    print(hash_password(password))
    return 0


if __name__ == "__main__":
    sys.exit(main())
