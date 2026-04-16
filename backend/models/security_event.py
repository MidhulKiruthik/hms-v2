from backend.extensions import db
from datetime import datetime
import uuid as uuid_lib


class SecurityEvent(db.Model):
    __tablename__ = 'security_event'

    id = db.Column(db.String(36), primary_key=True, unique=True, nullable=False, default=lambda: str(uuid_lib.uuid4()))
    timestamp = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, server_default=db.func.now(), index=True)
    event_type = db.Column(db.String(120), nullable=False, index=True)
    severity = db.Column(db.String(20), nullable=False, default='medium', server_default='medium', index=True)
    user_id = db.Column(db.String(36), db.ForeignKey('user.id'), nullable=True, index=True)
    source_ip = db.Column(db.String(45), nullable=True)
    request_path = db.Column(db.String(255), nullable=True)
    details_json = db.Column(db.Text, nullable=True)

    user = db.relationship('User', backref=db.backref('security_events', lazy=True))
