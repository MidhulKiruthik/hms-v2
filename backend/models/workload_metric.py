from backend.extensions import db
from datetime import datetime
import uuid as uuid_lib


class WorkloadMetric(db.Model):
    __tablename__ = 'workload_metric'

    id = db.Column(db.String(36), primary_key=True, unique=True, nullable=False, default=lambda: str(uuid_lib.uuid4()))
    doctor_id = db.Column(db.String(36), db.ForeignKey('doctor.id'), nullable=False, index=True)
    score = db.Column(db.Float, nullable=False, index=True)
    queue_length = db.Column(db.Integer, nullable=False, default=0, server_default='0')
    completed_today = db.Column(db.Integer, nullable=False, default=0, server_default='0')
    cancelled_today = db.Column(db.Integer, nullable=False, default=0, server_default='0')
    timestamp = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, server_default=db.func.now(), index=True)

    doctor = db.relationship('Doctor', backref=db.backref('workload_metrics', lazy=True, cascade='all, delete-orphan'))
