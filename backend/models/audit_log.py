from backend.extensions import db
from datetime import datetime
import uuid as uuid_lib


class AuditLog(db.Model):
    __tablename__ = 'audit_log'

    id = db.Column(db.String(36), primary_key=True, unique=True, nullable=False, default=lambda: str(uuid_lib.uuid4()))
    timestamp = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, server_default=db.func.now(), index=True)
    user_id = db.Column(db.String(36), db.ForeignKey('user.id'), nullable=True, index=True)
    action = db.Column(db.String(120), nullable=False, index=True)
    entity_type = db.Column(db.String(80), nullable=True)
    entity_id = db.Column(db.String(64), nullable=True)
    details = db.Column(db.Text, nullable=True)
    ip_address = db.Column(db.String(45), nullable=True)
    previous_hash = db.Column(db.String(64), nullable=False, default='', server_default='')
    entry_hash = db.Column(db.String(64), nullable=False, unique=True, index=True)

    user = db.relationship('User', backref=db.backref('audit_entries', lazy=True))

    @staticmethod
    def _deny_mutation(*args, **kwargs):
        raise ValueError('AuditLog is append-only and cannot be modified or deleted')


@db.event.listens_for(AuditLog, 'before_update')
def _prevent_audit_update(mapper, connection, target):
    target._deny_mutation()


@db.event.listens_for(AuditLog, 'before_delete')
def _prevent_audit_delete(mapper, connection, target):
    target._deny_mutation()
