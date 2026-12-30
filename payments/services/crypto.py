"""
payments/services/crypto.py

Cryptographic service providing authenticated Fernet (AES-128-CBC + HMAC-SHA256)
encryption and decryption for sensitive payment gateway API credentials.

Requirements:
- Dedicated GATEWAY_ENCRYPTION_KEY environment variable.
- In production (DEBUG=False or ENVIRONMENT=production), missing key raises a hard ConfigurationError.
- In development (DEBUG=True), falls back to a deterministic key derived from SECRET_KEY with a loud warning.
- MultiFernet support for safe transactional key rotation.
- Safe decryption error handling (GatewayDecryptionError).
- Masking utilities for public display.
"""

import base64
import hashlib
import json
import logging
import os
from typing import Any, Dict, Optional, Tuple

from cryptography.fernet import Fernet, MultiFernet, InvalidToken
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

logger = logging.getLogger("payments.crypto")


class GatewayCryptoError(Exception):
    """Base exception for payment gateway cryptographic operations."""
    pass


class GatewayConfigurationError(GatewayCryptoError, ImproperlyConfigured):
    """Raised when encryption keys are missing or invalid in production."""
    pass


class GatewayDecryptionError(GatewayCryptoError):
    """Raised when ciphertext cannot be decrypted or is corrupted."""
    pass


def _derive_dev_key(secret_key: str) -> bytes:
    """Derive a deterministic 32-byte url-safe base64 key from Django SECRET_KEY for dev fallback only."""
    digest = hashlib.sha256(f"dev-payment-gateway-salt:{secret_key}".encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def get_fernet_engine() -> MultiFernet:
    """
    Construct MultiFernet instance using GATEWAY_ENCRYPTION_KEY and optional
    secondary rotation keys (GATEWAY_ENCRYPTION_KEY_OLD).
    """
    primary_key_str = os.getenv("GATEWAY_ENCRYPTION_KEY", "").strip()
    old_keys_str = os.getenv("GATEWAY_ENCRYPTION_KEY_OLD", "").strip()

    is_production = not getattr(settings, "DEBUG", True) or os.getenv("ENVIRONMENT", "").lower() == "production"

    if not primary_key_str:
        if is_production:
            raise GatewayConfigurationError(
                "CRITICAL: GATEWAY_ENCRYPTION_KEY environment variable is not configured. "
                "Production payment gateway credentials cannot be encrypted or decrypted without a dedicated key."
            )
        else:
            logger.warning(
                "GATEWAY_ENCRYPTION_KEY is not set. Using dev fallback derived from SECRET_KEY. "
                "DO NOT USE THIS FALLBACK IN PRODUCTION."
            )
            primary_key_bytes = _derive_dev_key(getattr(settings, "SECRET_KEY", "fallback-dev-secret-key-12345"))
    else:
        try:
            primary_key_bytes = primary_key_str.encode("utf-8")
            # Validate valid 32-byte Fernet key format
            Fernet(primary_key_bytes)
        except Exception as exc:
            raise GatewayConfigurationError(
                f"Invalid GATEWAY_ENCRYPTION_KEY format. Key must be a 32-byte url-safe base64-encoded string: {exc}"
            ) from exc

    fernets = [Fernet(primary_key_bytes)]

    if old_keys_str:
        for old_k in old_keys_str.split(","):
            old_k = old_k.strip()
            if old_k:
                try:
                    fernets.append(Fernet(old_k.encode("utf-8")))
                except Exception as exc:
                    logger.error("Failed to parse rotation key in GATEWAY_ENCRYPTION_KEY_OLD: %s", exc)

    return MultiFernet(fernets)


def encrypt_gateway_credentials(credentials: Dict[str, Any]) -> str:
    """
    Encrypt a dictionary of credentials into an authenticated Fernet ciphertext token.
    Never logs or persists plaintext credentials.
    """
    if not isinstance(credentials, dict):
        raise ValueError("Credentials payload must be a dictionary.")

    engine = get_fernet_engine()
    raw_json = json.dumps(credentials, sort_keys=True).encode("utf-8")
    token = engine.encrypt(raw_json)
    return token.decode("utf-8")


def decrypt_gateway_credentials(ciphertext: str) -> Dict[str, Any]:
    """
    Decrypt an authenticated Fernet ciphertext token back into a dictionary of credentials.
    Raises GatewayDecryptionError if token is invalid or corrupted.
    """
    if not ciphertext or not ciphertext.strip():
        return {}

    engine = get_fernet_engine()
    try:
        decrypted_bytes = engine.decrypt(ciphertext.strip().encode("utf-8"))
        return json.loads(decrypted_bytes.decode("utf-8"))
    except InvalidToken as exc:
        logger.critical("Gateway credential decryption failed: invalid token or mismatched encryption key.")
        raise GatewayDecryptionError(
            "Unable to decrypt payment gateway credentials. Key may have rotated or ciphertext is corrupted."
        ) from exc
    except Exception as exc:
        logger.critical("Unexpected error while parsing decrypted credentials: %s", exc)
        raise GatewayDecryptionError(f"Error reading decrypted gateway credentials: {exc}") from exc


def mask_secret(value: Optional[str], visible_chars: int = 4) -> str:
    """
    Mask an API secret or key for public UI display.
    e.g. 'rzp_test_1234567890abcdef' -> 'rzp_test_••••cdef'
    """
    if not value:
        return ""
    val_str = str(value).strip()
    if len(val_str) <= visible_chars:
        return "••••"
    return f"{val_str[:visible_chars]}••••••••{val_str[-visible_chars:]}"


def rotate_credential_token(ciphertext: str) -> Tuple[bool, str]:
    """
    Re-encrypts a credential token with the latest primary Fernet key if it was
    encrypted with an older rotation key.
    Returns (was_rotated, new_token).
    """
    if not ciphertext or not ciphertext.strip():
        return False, ""

    engine = get_fernet_engine()
    try:
        new_token = engine.rotate(ciphertext.strip().encode("utf-8")).decode("utf-8")
        was_rotated = new_token != ciphertext.strip()
        return was_rotated, new_token
    except Exception as exc:
        raise GatewayDecryptionError(f"Rotation failed: {exc}") from exc

