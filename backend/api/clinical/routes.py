import hashlib
import json
from datetime import datetime

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from backend.extensions import db
from backend.models import (
    Appointment,
    ClinicalSummary,
    ClinicalSummaryRevision,
    Patient,
    Doctor,
)
from backend.utils.decorators import get_current_user
from backend.utils.nlp import generate_clinical_summary
from backend.utils.security import write_audit
from backend.utils.security_crypto import encrypt_text, decrypt_text_or_original


clinical_bp = Blueprint('api_clinical', __name__)


@clinical_bp.route('/summary/generate', methods=['POST'])
@jwt_required()
def generate_summary_endpoint():
    user = get_current_user()
    if not user or user.role not in ('doctor', 'admin'):
        return jsonify({'error': 'Doctor or admin access required'}), 403

    data = request.get_json() or {}
    appointment_id = data.get('appointment_id')
    notes = (data.get('notes') or '').strip()

    if not appointment_id:
        return jsonify({'error': 'appointment_id is required'}), 400

    appointment = db.session.get(Appointment, appointment_id)
    if not appointment:
        return jsonify({'error': 'Appointment not found'}), 404

    if not notes:
        if appointment.treatment:
            notes = ' '.join([
                appointment.treatment.symptoms or '',
                appointment.treatment.diagnosis or '',
                appointment.treatment.treatment_plan or '',
                appointment.treatment.notes or '',
            ]).strip()

    if len(notes) < 5:
        return jsonify({'error': 'notes are required with at least 5 characters'}), 400

    patient = db.session.get(Patient, appointment.patient_id)
    doctor = db.session.get(Doctor, appointment.doctor_id)
    context = {
        'patient_name': patient.name if patient else 'Unknown',
        'doctor_name': doctor.name if doctor else 'Unknown',
        'specialty': doctor.specialization if doctor else 'General',
        'date': appointment.date.strftime('%Y-%m-%d') if appointment.date else datetime.utcnow().strftime('%Y-%m-%d'),
    }

    result = generate_clinical_summary(notes, context)

    summary = ClinicalSummary.query.filter_by(appointment_id=appointment.id).first()
    if not summary:
        summary = ClinicalSummary(appointment_id=appointment.id)
        db.session.add(summary)

    summary.summary_text = encrypt_text(result.get('summary_text'))
    summary.chief_complaint = encrypt_text(result.get('chief_complaint'))
    summary.findings = encrypt_text(result.get('findings'))
    summary.assessment = encrypt_text(result.get('assessment'))
    summary.plan = encrypt_text(result.get('plan'))
    summary.entities_json = json.dumps(result.get('entities', {}), sort_keys=True)
    summary.vitals_json = json.dumps(result.get('vitals', {}), sort_keys=True)
    summary.status = result.get('status', 'ready')
    summary.generation_method = result.get('method', 'rule-based-nlp')
    summary.generation_model = result.get('model_name', '')
    summary.processing_time_s = float(result.get('processing_time_s', 0.0) or 0.0)
    summary.source_notes_hash = hashlib.sha256(notes.encode('utf-8')).hexdigest()
    summary.generated_at = datetime.utcnow()

    db.session.commit()
    write_audit('clinical_summary_generated', 'clinical_summary', summary.id, {'appointment_id': appointment.id}, user.id)

    return jsonify({
        'summary_id': summary.id,
        'appointment_id': appointment.id,
        'status': summary.status,
        'method': summary.generation_method,
        'processing_time_s': summary.processing_time_s,
        'summary_text': decrypt_text_or_original(summary.summary_text),
        'chief_complaint': decrypt_text_or_original(summary.chief_complaint),
        'findings': decrypt_text_or_original(summary.findings),
        'assessment': decrypt_text_or_original(summary.assessment),
        'plan': decrypt_text_or_original(summary.plan),
    }), 200


@clinical_bp.route('/summary/revise', methods=['PUT'])
@jwt_required()
def revise_summary_endpoint():
    user = get_current_user()
    if not user or user.role not in ('doctor', 'admin'):
        return jsonify({'error': 'Doctor or admin access required'}), 403

    data = request.get_json() or {}
    summary_id = data.get('summary_id')
    revised_text = (data.get('revised_summary_text') or '').strip()
    reason = (data.get('reason') or '').strip()

    if not summary_id or not revised_text:
        return jsonify({'error': 'summary_id and revised_summary_text are required'}), 400

    summary = db.session.get(ClinicalSummary, summary_id)
    if not summary:
        return jsonify({'error': 'Clinical summary not found'}), 404

    previous_text = decrypt_text_or_original(summary.summary_text) or ''
    revision = ClinicalSummaryRevision(
        summary_id=summary.id,
        revised_by_user_id=user.id,
        previous_summary_text=encrypt_text(previous_text),
        revised_summary_text=encrypt_text(revised_text),
        diff_json=json.dumps({'old_len': len(previous_text), 'new_len': len(revised_text)}, sort_keys=True),
        reason=reason,
    )
    db.session.add(revision)

    summary.summary_text = encrypt_text(revised_text)
    summary.is_reviewed = True
    summary.reviewed_by_user_id = user.id
    summary.reviewed_at = datetime.utcnow()
    summary.review_notes = reason
    summary.status = 'reviewed'
    db.session.commit()

    write_audit('clinical_summary_revised', 'clinical_summary', summary.id, {'revision_id': revision.id}, user.id)

    return jsonify({
        'summary_id': summary.id,
        'revision_id': revision.id,
        'status': summary.status,
        'reviewed_at': summary.reviewed_at.isoformat() if summary.reviewed_at else None,
    }), 200
