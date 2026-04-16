from backend.extensions import db
from datetime import datetime
import uuid as uuid_lib


class ClinicalSummary(db.Model):
    __tablename__ = 'clinical_summary'

    id = db.Column(db.String(36), primary_key=True, unique=True, nullable=False, default=lambda: str(uuid_lib.uuid4()))
    appointment_id = db.Column(db.String(36), db.ForeignKey('appointment.id'), nullable=False, unique=True, index=True)
    summary_text = db.Column(db.Text, nullable=True)
    chief_complaint = db.Column(db.Text, nullable=True)
    findings = db.Column(db.Text, nullable=True)
    assessment = db.Column(db.Text, nullable=True)
    plan = db.Column(db.Text, nullable=True)
    entities_json = db.Column(db.Text, nullable=True)
    vitals_json = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(32), nullable=False, default='pending', server_default='pending', index=True)
    generation_method = db.Column(db.String(64), nullable=False, default='rule-based-nlp', server_default='rule-based-nlp')
    generation_model = db.Column(db.String(128), nullable=True)
    processing_time_s = db.Column(db.Float, nullable=False, default=0.0, server_default='0')
    source_notes_hash = db.Column(db.String(64), nullable=True, index=True)
    is_reviewed = db.Column(db.Boolean, nullable=False, default=False, server_default=db.text('0'))
    reviewed_by_user_id = db.Column(db.String(36), db.ForeignKey('user.id'), nullable=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    review_notes = db.Column(db.Text, nullable=True)
    generated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, server_default=db.func.now(), index=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow, server_default=db.func.now())

    appointment = db.relationship('Appointment', backref=db.backref('clinical_summary', uselist=False, lazy=True))
    reviewed_by = db.relationship('User', backref=db.backref('reviewed_clinical_summaries', lazy=True), foreign_keys=[reviewed_by_user_id])
