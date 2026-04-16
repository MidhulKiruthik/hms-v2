from backend.models import Patient
from backend.utils.security_crypto import encrypt_text, decrypt_text_or_original


def _clean(value):
    if value is None:
        return None
    if isinstance(value, str):
        return value.strip()
    return value


def normalize_email(value):
    cleaned = _clean(value)
    if not cleaned:
        return cleaned
    return cleaned.lower()


def encrypt_patient_write_fields(payload):
    data = dict(payload or {})

    if 'email' in data:
        raw_email = normalize_email(data.get('email'))
        data['email'] = encrypt_text(raw_email) if raw_email else raw_email

    if 'phone' in data:
        raw_phone = _clean(data.get('phone'))
        data['phone'] = encrypt_text(raw_phone) if raw_phone else raw_phone

    if 'medical_summary' in data:
        raw_medical_summary = _clean(data.get('medical_summary'))
        data['medical_summary'] = encrypt_text(raw_medical_summary) if raw_medical_summary else raw_medical_summary

    return data


def decrypt_patient_read_fields(patient):
    return {
        'email': decrypt_text_or_original(patient.email),
        'phone': decrypt_text_or_original(patient.phone),
        'medical_summary': decrypt_text_or_original(patient.medical_summary),
    }


def patient_email_exists(email, exclude_patient_id=None):
    target = normalize_email(email)
    if not target:
        return False

    query = Patient.query
    if exclude_patient_id:
        query = query.filter(Patient.id != exclude_patient_id)

    for row in query.with_entities(Patient.id, Patient.email).all():
        decrypted = normalize_email(decrypt_text_or_original(row.email))
        if decrypted == target:
            return True
    return False


def find_patient_by_email(email):
    target = normalize_email(email)
    if not target:
        return None

    for row in Patient.query.all():
        if normalize_email(decrypt_text_or_original(row.email)) == target:
            return row
    return None
