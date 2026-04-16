from datetime import datetime, timedelta

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from backend.extensions import db
from backend.models import User, Patient, Appointment, Doctor, DoctorAvailability
from backend.utils.decorators import get_current_user
from backend.utils.scheduler import find_best_doctor_by_workload
from backend.utils.patient_crypto import encrypt_patient_write_fields, patient_email_exists, normalize_email
from werkzeug.security import generate_password_hash


receptionist_bp = Blueprint('api_receptionist', __name__)
ACTIVE_STATUSES = {'scheduled', 'booked', 'rescheduled'}


def _require_receptionist_or_admin():
    user = get_current_user()
    if not user or user.role not in ('receptionist', 'admin'):
        return None
    return user


@receptionist_bp.route('/dashboard', methods=['GET'])
@jwt_required()
def receptionist_dashboard():
    user = _require_receptionist_or_admin()
    if not user:
        return jsonify({'error': 'Receptionist access required'}), 403

    today = datetime.now().date()
    return jsonify({
        'today_appointments': Appointment.query.filter(Appointment.date == today).count(),
        'active_appointments': Appointment.query.filter(Appointment.status.in_(list(ACTIVE_STATUSES))).count(),
        'total_patients': Patient.query.count(),
        'total_doctors': Doctor.query.count(),
    }), 200


@receptionist_bp.route('/patients/register', methods=['POST'])
@jwt_required()
def receptionist_register_patient():
    user = _require_receptionist_or_admin()
    if not user:
        return jsonify({'error': 'Receptionist access required'}), 403

    data = request.get_json() or {}
    name = (data.get('name') or '').strip()
    email = normalize_email(data.get('email') or '') or ''
    phone = (data.get('phone') or '').strip()
    dob_str = data.get('dob')

    if not all([name, email, phone, dob_str]):
        return jsonify({'error': 'name, email, phone, dob are required'}), 400

    if User.query.filter_by(username=email).first() or patient_email_exists(email):
        return jsonify({'error': 'Patient already exists'}), 409

    try:
        dob = datetime.strptime(dob_str, '%Y-%m-%d').date()
    except ValueError:
        return jsonify({'error': 'Invalid dob format, expected YYYY-MM-DD'}), 400

    password = (data.get('password') or 'Patient@123').strip()
    account = User(username=email, password=generate_password_hash(password), role='patient')
    db.session.add(account)
    db.session.flush()

    encrypted_fields = encrypt_patient_write_fields({
        'email': email,
        'phone': phone,
        'medical_summary': data.get('medical_summary'),
    })

    patient = Patient(
        uuid=account.id,
        name=name,
        email=encrypted_fields.get('email'),
        phone=encrypted_fields.get('phone'),
        dob=dob,
        gender=data.get('gender'),
        address=data.get('address'),
        city=data.get('city'),
        state=data.get('state'),
        zipcode=data.get('zipcode'),
        blood_type=data.get('blood_type'),
        allergies=data.get('allergies'),
        medical_summary=encrypted_fields.get('medical_summary'),
    )
    db.session.add(patient)
    db.session.commit()

    return jsonify({'id': patient.id, 'message': 'Patient registered successfully'}), 201


@receptionist_bp.route('/appointments/manage', methods=['POST'])
@jwt_required()
def receptionist_manage_appointment():
    user = _require_receptionist_or_admin()
    if not user:
        return jsonify({'error': 'Receptionist access required'}), 403

    data = request.get_json() or {}
    patient_id = data.get('patient_id')
    appt_date = data.get('date')
    appt_time = data.get('time')
    reason = (data.get('reason') or '').strip()
    specialization = (data.get('specialization') or '').strip()
    preferred_doctor_id = data.get('doctor_id')

    if not all([patient_id, appt_date, appt_time]):
        return jsonify({'error': 'patient_id, date, time are required'}), 400

    patient = db.session.get(Patient, patient_id)
    if not patient:
        return jsonify({'error': 'Patient not found'}), 404

    try:
        date_value = datetime.strptime(appt_date, '%Y-%m-%d').date()
        time_value = datetime.strptime(appt_time, '%H:%M').time()
    except ValueError:
        return jsonify({'error': 'Invalid date/time format'}), 400

    if datetime.combine(date_value, time_value) < datetime.now() + timedelta(minutes=15):
        return jsonify({'error': 'Appointment must be at least 15 minutes in advance'}), 400

    selected_doctor_id = preferred_doctor_id
    reassigned = False
    workload_info = None

    if not selected_doctor_id:
        if not specialization:
            return jsonify({'error': 'specialization required when doctor_id not provided'}), 400
        best = find_best_doctor_by_workload(specialization, date_value, time_value)
        if not best:
            return jsonify({'error': 'No available doctor for requested slot'}), 409
        selected_doctor_id = best['doctor_id']
        workload_info = best
    else:
        doctor = db.session.get(Doctor, selected_doctor_id)
        if not doctor or not doctor.is_available or doctor.is_blacklisted:
            return jsonify({'error': 'Selected doctor unavailable'}), 400

        block = DoctorAvailability.query.filter(
            DoctorAvailability.doctor_id == selected_doctor_id,
            DoctorAvailability.date == date_value,
            DoctorAvailability.start_time <= time_value,
            DoctorAvailability.end_time > time_value,
        ).first()
        if not block:
            if specialization:
                best = find_best_doctor_by_workload(specialization, date_value, time_value, exclude_doctor_id=selected_doctor_id)
                if not best:
                    return jsonify({'error': 'No alternative doctor available'}), 409
                selected_doctor_id = best['doctor_id']
                workload_info = best
                reassigned = True
            else:
                return jsonify({'error': 'Doctor not available at requested slot'}), 409
        else:
            clash = Appointment.query.filter(
                Appointment.doctor_id == selected_doctor_id,
                Appointment.date == date_value,
                Appointment.start_time == time_value,
                Appointment.status.in_(list(ACTIVE_STATUSES)),
            ).first()
            if clash:
                if specialization:
                    best = find_best_doctor_by_workload(specialization, date_value, time_value, exclude_doctor_id=selected_doctor_id)
                    if not best:
                        return jsonify({'error': 'Requested slot is taken and no alternative found'}), 409
                    selected_doctor_id = best['doctor_id']
                    workload_info = best
                    reassigned = True
                else:
                    return jsonify({'error': 'Requested slot already booked'}), 409

    final_doctor = db.session.get(Doctor, selected_doctor_id)
    block = DoctorAvailability.query.filter(
        DoctorAvailability.doctor_id == selected_doctor_id,
        DoctorAvailability.date == date_value,
        DoctorAvailability.start_time <= time_value,
        DoctorAvailability.end_time > time_value,
    ).first()
    duration = (block.slot_duration or 30) if block else 30
    end_time = (datetime.combine(date_value, time_value) + timedelta(minutes=duration)).time()

    appointment = Appointment(
        doctor_id=selected_doctor_id,
        patient_id=patient.id,
        date=date_value,
        start_time=time_value,
        end_time=end_time,
        status='booked',
        reason=reason,
        consultation_fee=final_doctor.consultation_fee if final_doctor else None,
    )
    db.session.add(appointment)
    db.session.commit()

    return jsonify({
        'appointment_id': appointment.id,
        'doctor_id': selected_doctor_id,
        'reassigned': reassigned,
        'workload': workload_info,
        'message': 'Appointment created successfully',
    }), 201
