from backend.extensions import db
from datetime import datetime
import uuid as uuid_lib


class AuthSession(db.Model):
    __tablename__ = 'auth_session'

    id = db.Column(db.String(36), primary_key=True, unique=True, nullable=False, default=lambda: str(uuid_lib.uuid4()))
    user_id = db.Column(db.String(36), db.ForeignKey('user.id'), nullable=False, index=True)
    refresh_token_hash = db.Column(db.String(64), unique=True, nullable=False, index=True)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    revoked_at = db.Column(db.DateTime, nullable=True, index=True)
    ip_address = db.Column(db.String(45), nullable=True)
    user_agent = db.Column(db.String(255), nullable=True)
    last_seen_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, server_default=db.func.now())
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, server_default=db.func.now())

    user = db.relationship('User', backref=db.backref('auth_sessions', lazy=True, cascade='all, delete-orphan'))

    def is_active(self):
        now = datetime.utcnow()
        return self.revoked_at is None and self.expires_at > now
