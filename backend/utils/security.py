import datetime
import hashlib
import json
import secrets
from flask import request, has_request_context, current_app
from flask_jwt_extended import create_access_token

from backend.extensions import db
from backend.models import User, AuthSession, AuditLog, SecurityEvent


def hash_token(token_value):
    return hashlib.sha256((token_value or '').encode('utf-8')).hexdigest()


def request_context_details():
    if not has_request_context():
        return {'ip': '', 'path': '', 'user_agent': ''}
    return {
        'ip': request.remote_addr or '',
        'path': request.path or '',
        'user_agent': request.headers.get('User-Agent', ''),
    }


def validate_password_policy(password):
    value = password or ''
    if len(value) < 8:
        return 'Password must be at least 8 characters long'
    return ''


def create_access_token_for_user(user):
    claims = {'role': user.role, 'token_version': user.token_version or 0}
    return create_access_token(identity=user.id, additional_claims=claims)


def create_refresh_session(user):
    raw_token = secrets.token_urlsafe(48)
    expires_at = datetime.datetime.utcnow() + datetime.timedelta(
        days=int(current_app.config.get('REFRESH_TOKEN_EXPIRATION_DAYS', 7))
    )
    ctx = request_context_details()
    session = AuthSession(
        user_id=user.id,
        refresh_token_hash=hash_token(raw_token),
        expires_at=expires_at,
        ip_address=ctx['ip'],
        user_agent=ctx['user_agent'],
        last_seen_at=datetime.datetime.utcnow(),
    )
    db.session.add(session)
    db.session.commit()
    return raw_token


def refresh_access_token(refresh_token):
    token_hash = hash_token(refresh_token)
    session = AuthSession.query.filter_by(refresh_token_hash=token_hash).first()
    if not session or not session.is_active():
        return None, None, 'Invalid or expired refresh token'

    user = db.session.get(User, session.user_id)
    if not user:
        return None, None, 'User not found'

    old_session = session
    old_session.revoked_at = datetime.datetime.utcnow()

    new_raw = secrets.token_urlsafe(48)
    new_expiry = datetime.datetime.utcnow() + datetime.timedelta(
        days=int(current_app.config.get('REFRESH_TOKEN_EXPIRATION_DAYS', 7))
    )
    ctx = request_context_details()
    new_session = AuthSession(
        user_id=user.id,
        refresh_token_hash=hash_token(new_raw),
        expires_at=new_expiry,
        ip_address=ctx['ip'],
        user_agent=ctx['user_agent'],
        last_seen_at=datetime.datetime.utcnow(),
    )
    db.session.add(new_session)
    db.session.commit()

    return create_access_token_for_user(user), new_raw, None


def revoke_refresh_session(refresh_token):
    token_hash = hash_token(refresh_token)
    session = AuthSession.query.filter_by(refresh_token_hash=token_hash).first()
    if not session:
        return False
    session.revoked_at = datetime.datetime.utcnow()
    db.session.commit()
    return True


def revoke_all_sessions_for_user(user):
    now = datetime.datetime.utcnow()
    AuthSession.query.filter_by(user_id=user.id, revoked_at=None).update({'revoked_at': now})
    user.token_version = (user.token_version or 0) + 1
    db.session.commit()


def log_security_event(event_type, severity='medium', details=None, user_id=None):
    payload = details or {}
    ctx = request_context_details()
    event = SecurityEvent(
        event_type=event_type,
        severity=severity,
        user_id=user_id,
        source_ip=ctx['ip'],
        request_path=ctx['path'],
        details_json=json.dumps(payload, sort_keys=True),
    )
    db.session.add(event)
    db.session.commit()


def write_audit(action, entity_type='', entity_id=None, details=None, user_id=None):
    try:
        req_user_id = None
        remote_ip = ''
        if has_request_context():
            req_user_id = getattr(request, 'current_user_id', None)
            remote_ip = request.remote_addr or ''

        details_json = json.dumps(details or {}, sort_keys=True)
        timestamp = datetime.datetime.utcnow()
        previous = AuditLog.query.order_by(AuditLog.timestamp.desc(), AuditLog.id.desc()).first()
        previous_hash = previous.entry_hash if previous else ''
        payload = '|'.join([
            timestamp.isoformat(),
            str(user_id or req_user_id or ''),
            action or '',
            entity_type or '',
            str(entity_id or ''),
            details_json,
            remote_ip,
            previous_hash,
        ])
        entry_hash = hashlib.sha256(payload.encode('utf-8')).hexdigest()

        log = AuditLog(
            timestamp=timestamp,
            user_id=user_id or req_user_id,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id is not None else None,
            details=details_json,
            ip_address=remote_ip,
            previous_hash=previous_hash,
            entry_hash=entry_hash,
        )
        db.session.add(log)
        db.session.commit()
    except Exception:
        pass


def verify_audit_integrity():
    previous_hash = ''
    checked = 0
    rows = AuditLog.query.order_by(AuditLog.timestamp.asc(), AuditLog.id.asc()).all()
    for row in rows:
        timestamp = row.timestamp.isoformat() if row.timestamp else ''
        payload = '|'.join([
            timestamp,
            str(row.user_id or ''),
            row.action or '',
            row.entity_type or '',
            str(row.entity_id or ''),
            row.details or '{}',
            row.ip_address or '',
            previous_hash,
        ])
        expected_hash = hashlib.sha256(payload.encode('utf-8')).hexdigest()
        checked += 1

        if row.previous_hash != previous_hash:
            return {
                'ok': False,
                'checked': checked,
                'failed_id': row.id,
                'reason': 'previous_hash mismatch',
            }

        if row.entry_hash != expected_hash:
            return {
                'ok': False,
                'checked': checked,
                'failed_id': row.id,
                'reason': 'entry_hash mismatch',
            }

        previous_hash = row.entry_hash

    return {'ok': True, 'checked': checked}
