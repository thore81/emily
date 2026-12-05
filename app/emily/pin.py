"""Parents' PIN: scrypt hash stored in .env (EMILY_ELTERN_PIN_HASH).

Format: scrypt:<n>:<r>:<p>:<salt hex>:<hash hex>  (no "$", so docker compose does not interpolate it).
Create one with:  docker compose run --rm app python -m emily.pin
"""
from __future__ import annotations

import getpass
import hashlib
import hmac
import secrets
import sys

N, R, P = 2**15, 8, 1


def hash_pin(pin: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(pin.encode(), salt=salt, n=N, r=R, p=P, maxmem=128 * 1024 * 1024, dklen=32)
    return f"scrypt:{N}:{R}:{P}:{salt.hex()}:{digest.hex()}"


def verify_pin(pin: str, stored: str) -> bool:
    try:
        kind, n, r, p, salt, digest = stored.split(":")
        if kind != "scrypt":
            return False
        calc = hashlib.scrypt(pin.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p),
                              maxmem=128 * 1024 * 1024, dklen=len(bytes.fromhex(digest)))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(calc, bytes.fromhex(digest))


def valid_pin(pin: str) -> bool:
    return pin.isdigit() and 4 <= len(pin) <= 12


if __name__ == "__main__":
    first = getpass.getpass("Neue Eltern-PIN (4 bis 12 Ziffern): ")
    if not valid_pin(first):
        sys.exit("Die PIN muss aus 4 bis 12 Ziffern bestehen.")
    if getpass.getpass("PIN wiederholen: ") != first:
        sys.exit("Die beiden Eingaben stimmen nicht überein.")
    print("\nIn .env eintragen:\nEMILY_ELTERN_PIN_HASH=" + hash_pin(first))
