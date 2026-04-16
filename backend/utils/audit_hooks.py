import hashlib
import json
import uuid
from datetime import datetime

from flask import has_request_context, request
from sqlalchemy import event, select

from backend.models import Department, Doctor, Patient, Appointment, PaymentIntent, AuditLog


_HOOKS_REGISTERED = False


def _safe_entity_id(target):
    return getattr(target, 'id', None) or getattr(target, 'intent_uuid', None) or ''


def _append_audit(connection, action, entity_type, entity_id):
    user_id = None
    ip_address = ''
    if has_request_context():
        user_id = getattr(request, 'current_user_id', None)
        ip_address = request.remote_addr or ''

    details = json.dumps({'table': entity_type}, sort_keys=True)
    ts = datetime.utcnow()

    table = AuditLog.__table__
    previous = connection.execute(
        select(table.c.entry_hash).order_by(table.c.timestamp.desc(), table.c.id.desc()).limit(1)
    ).scalar()
    previous_hash = previous or ''

    payload = '|'.join([
        ts.isoformat(),
        str(user_id or ''),
        action,
        entity_type,
        str(entity_id or ''),
        details,
        ip_address,
        previous_hash,
    ])
    entry_hash = hashlib.sha256(payload.encode('utf-8')).hexdigest()

    connection.execute(table.insert().values(
        id=str(uuid.uuid4()),
        timestamp=ts,
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id else None,
        details=details,
        ip_address=ip_address,
        previous_hash=previous_hash,
        entry_hash=entry_hash,
    ))


def _attach_model_audit(model, entity_type):
    @event.listens_for(model, 'after_insert')
    def after_insert(mapper, connection, target):
        _append_audit(connection, 'create', entity_type, _safe_entity_id(target))

    @event.listens_for(model, 'after_update')
    def after_update(mapper, connection, target):
        _append_audit(connection, 'update', entity_type, _safe_entity_id(target))

    @event.listens_for(model, 'after_delete')
    def after_delete(mapper, connection, target):
        _append_audit(connection, 'delete', entity_type, _safe_entity_id(target))


def register_audit_hooks():
    global _HOOKS_REGISTERED
    if _HOOKS_REGISTERED:
        return
    _attach_model_audit(Department, 'department')
    _attach_model_audit(Doctor, 'doctor')
    _attach_model_audit(Patient, 'patient')
    _attach_model_audit(Appointment, 'appointment')
    _attach_model_audit(PaymentIntent, 'payment')
    _HOOKS_REGISTERED = True
