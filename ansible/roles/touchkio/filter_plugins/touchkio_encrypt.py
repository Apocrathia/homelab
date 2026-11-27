"""touchkio_encrypt: render the MQTT password in TouchKio's Arguments.json format.

TouchKio AES-256-CBC-encrypts the mqtt_password field before writing it
(upstream readArgs decrypts on load; a plaintext value fails with
"Invalid initialization vector" and the app exits). Key:
scrypt(/etc/machine-id, "touchkio", 32). Blob: base64(hex(iv) ":" hex(ciphertext)).

The IV is derived deterministically from the machine id and password so
identical inputs render an identical blob: applies stay idempotent and
do not restart the kiosk on every run. This matches upstream's at-rest
obfuscation, not a security boundary - the key material
(/etc/machine-id) sits on the same host as the ciphertext.
"""

from __future__ import annotations

import base64
import hashlib

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.padding import PKCS7


def touchkio_encrypt(password: str, machine_id: str) -> str:
    """Encrypt password the way TouchKio's Arguments.json expects."""
    machine = machine_id.strip().encode()
    key = hashlib.scrypt(
        machine,
        salt=b"touchkio",
        n=16384,
        r=8,
        p=1,
        dklen=32,
        maxmem=64 * 1024 * 1024,
    )
    iv = hashlib.sha256(
        b"touchkio-iv:" + machine + b":" + password.encode()
    ).digest()[:16]
    padder = PKCS7(128).padder()
    padded = padder.update(password.encode()) + padder.finalize()
    encryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
    ciphertext = encryptor.update(padded) + encryptor.finalize()
    return base64.b64encode((iv.hex() + ":" + ciphertext.hex()).encode()).decode()


class FilterModule(object):
    def filters(self):
        return {"touchkio_encrypt": touchkio_encrypt}
