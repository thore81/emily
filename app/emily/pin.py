"""Parents' PIN and recovery code as scrypt hashes.

Normally the parents set the PIN in the browser (/eltern); it is stored in the data volume together with a
recovery code. Older installations may still have EMILY_ELTERN_PIN_HASH in .env, created with
    docker compose run --rm --no-deps app python -m emily.pin
Format: scrypt:<n>:<r>:<p>:<salt hex>:<hash hex>  (no "$", so docker compose does not interpolate it).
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


# Recovery code: 20 characters without look-alikes (0/O, 1/I/L), about 99 bits, shown once in groups of 4.
CODE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"


def new_recovery_code() -> str:
    raw = "".join(secrets.choice(CODE_ALPHABET) for _ in range(20))
    return "-".join(raw[i:i + 4] for i in range(0, 20, 4))


def normalize_code(code: str) -> str:
    """Accept lower case, spaces and dashes; the hash is always over the 20 bare characters."""
    return "".join(ch for ch in code.upper() if ch.isalnum())


if __name__ == "__main__":
    first = getpass.getpass("Neue Eltern-PIN (4 bis 12 Ziffern): ")
    if not valid_pin(first):
        sys.exit("Die PIN muss aus 4 bis 12 Ziffern bestehen.")
    if getpass.getpass("PIN wiederholen: ") != first:
        sys.exit("Die beiden Eingaben stimmen nicht überein.")
    print("\nIn .env eintragen:\nEMILY_ELTERN_PIN_HASH=" + hash_pin(first))
