#!/usr/bin/env python3

from backend import create_app
from backend.extensions import db
from backend.models import Patient
from backend.utils.security_crypto import is_encrypted, encrypt_text
from backend.utils.patient_crypto import normalize_email


def _encrypt_if_plain(value, normalizer=None):
    if value is None or value == '':
        return value, False
    if is_encrypted(value):
        return value, False
    plain = normalizer(value) if normalizer else value
    if plain is None or plain == '':
        return plain, False
    return encrypt_text(plain), True


def backfill(batch_size=500):
    app = create_app()
    changed_rows = 0
    scanned_rows = 0

    with app.app_context():
        last_id = None
        while True:
            query = Patient.query.order_by(Patient.id.asc())
            if last_id:
                query = query.filter(Patient.id > last_id)
            rows = query.limit(batch_size).all()
            if not rows:
                break

            for row in rows:
                scanned_rows += 1
                row_changed = False

                email_new, email_changed = _encrypt_if_plain(row.email, normalizer=normalize_email)
                if email_changed:
                    row.email = email_new
                    row_changed = True

                phone_new, phone_changed = _encrypt_if_plain(row.phone)
                if phone_changed:
                    row.phone = phone_new
                    row_changed = True

                med_new, med_changed = _encrypt_if_plain(row.medical_summary)
                if med_changed:
                    row.medical_summary = med_new
                    row_changed = True

                if row_changed:
                    changed_rows += 1

            db.session.commit()
            last_id = rows[-1].id

    print(f"Backfill completed. scanned={scanned_rows} changed={changed_rows}")


if __name__ == '__main__':
    backfill()
