from backend.extensions import db
import uuid as uuid_lib
from datetime import datetime

class User(db.Model):
    id = db.Column(db.String(36), primary_key=True, unique=True, nullable=False, default=lambda: str(uuid_lib.uuid4()))
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(20), nullable=False, index=True)  
    token_version = db.Column(db.Integer, nullable=False, default=0, server_default='0')
    failed_login_attempts = db.Column(db.Integer, nullable=False, default=0, server_default='0')
    lockout_until = db.Column(db.DateTime, nullable=True)
    last_login_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, server_default=db.func.now())

    # relationships
    patient = db.relationship('Patient', backref='user', uselist=False)
    doctor = db.relationship('Doctor', backref='user', uselist=False)
    admin = db.relationship('Admin', backref='user', uselist=False)
