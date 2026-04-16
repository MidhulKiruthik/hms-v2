from backend.extensions import db
from datetime import datetime
import uuid as uuid_lib


class ClinicalSummaryRevision(db.Model):
    __tablename__ = 'clinical_summary_revision'

    id = db.Column(db.String(36), primary_key=True, unique=True, nullable=False, default=lambda: str(uuid_lib.uuid4()))
    summary_id = db.Column(db.String(36), db.ForeignKey('clinical_summary.id'), nullable=False, index=True)
    revised_by_user_id = db.Column(db.String(36), db.ForeignKey('user.id'), nullable=False, index=True)
    previous_summary_text = db.Column(db.Text, nullable=True)
    revised_summary_text = db.Column(db.Text, nullable=True)
    diff_json = db.Column(db.Text, nullable=True)
    reason = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, server_default=db.func.now(), index=True)

    summary = db.relationship('ClinicalSummary', backref=db.backref('revisions', lazy=True, cascade='all, delete-orphan'))
    revised_by = db.relationship('User', backref=db.backref('clinical_summary_revisions', lazy=True), foreign_keys=[revised_by_user_id])
