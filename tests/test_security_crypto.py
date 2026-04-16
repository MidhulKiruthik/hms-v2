import os
from importlib import reload

from backend.utils import security_crypto


def _fresh_crypto(monkeypatch, key):
    monkeypatch.setenv('DATA_ENCRYPTION_KEY', key)
    monkeypatch.delenv('DATA_ENCRYPTION_FALLBACK_KEYS', raising=False)
    reload(security_crypto)
    return security_crypto


def test_encrypt_decrypt_roundtrip(monkeypatch):
    crypto = _fresh_crypto(monkeypatch, 'p1S-UNLh9wQpSmPYv4Q-1fVk3QXHuowdMqqR5w9k8A0=')
    encrypted = crypto.encrypt_text('hello@example.com')
    assert encrypted.startswith('enc:v1:')
    assert crypto.decrypt_text(encrypted) == 'hello@example.com'


def test_plaintext_fallback_works(monkeypatch):
    crypto = _fresh_crypto(monkeypatch, 'p1S-UNLh9wQpSmPYv4Q-1fVk3QXHuowdMqqR5w9k8A0=')
    assert crypto.decrypt_text('legacy-plaintext') == 'legacy-plaintext'


def test_double_encryption_prevented(monkeypatch):
    crypto = _fresh_crypto(monkeypatch, 'p1S-UNLh9wQpSmPYv4Q-1fVk3QXHuowdMqqR5w9k8A0=')
    first = crypto.encrypt_text('1234567890')
    second = crypto.encrypt_text(first)
    assert second == first
