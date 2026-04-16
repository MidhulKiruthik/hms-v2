import os
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken


ENC_PREFIX_V1 = 'enc:v1:'


def is_encrypted(value):
    if not isinstance(value, str):
        return False
    return value.startswith(ENC_PREFIX_V1)


def _split_fallback_keys(raw_value):
    if not raw_value:
        return []
    return [item.strip() for item in raw_value.split(',') if item.strip()]


@lru_cache(maxsize=1)
def _load_fernets():
    primary_key = (os.environ.get('DATA_ENCRYPTION_KEY') or '').strip()
    fallback_keys = _split_fallback_keys(os.environ.get('DATA_ENCRYPTION_FALLBACK_KEYS', ''))

    keys = []
    if primary_key:
        keys.append(primary_key)
    keys.extend(fallback_keys)

    fernets = []
    for item in keys:
        try:
            fernets.append(Fernet(item.encode('utf-8')))
        except Exception as exc:
            raise ValueError('Invalid DATA_ENCRYPTION_KEY or fallback key format') from exc
    return fernets


def _require_primary_fernet():
    fernets = _load_fernets()
    if not fernets:
        raise RuntimeError('DATA_ENCRYPTION_KEY is required for encryption')
    return fernets[0]


def encrypt_text(value):
    if value is None:
        return None
    if value == '':
        return ''
    if is_encrypted(value):
        return value

    plain = value if isinstance(value, str) else str(value)
    token = _require_primary_fernet().encrypt(plain.encode('utf-8')).decode('utf-8')
    return f'{ENC_PREFIX_V1}{token}'


def decrypt_text(value):
    if value is None:
        return None
    if value == '':
        return ''
    if not is_encrypted(value):
        return value

    token = value[len(ENC_PREFIX_V1):]
    token_bytes = token.encode('utf-8')
    fernets = _load_fernets()
    if not fernets:
        raise RuntimeError('DATA_ENCRYPTION_KEY is required for decrypting encrypted data')

    for fernet in fernets:
        try:
            return fernet.decrypt(token_bytes).decode('utf-8')
        except InvalidToken:
            continue

    raise ValueError('Unable to decrypt value with configured keys')


def decrypt_text_or_original(value):
    try:
        return decrypt_text(value)
    except Exception:
        return value
