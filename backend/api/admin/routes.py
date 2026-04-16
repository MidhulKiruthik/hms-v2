from flask import Blueprint, request, jsonify, Response
from werkzeug.security import generate_password_hash
from sqlalchemy import or_
import secrets
from datetime import datetime
from flask_jwt_extended import jwt_required
import csv
import io
import zipfile
from ...models import db, User, Patient, Doctor, Appointment, Department
from ...utils.decorators import get_current_user
from ...utils.security import verify_audit_integrity
from ...models import AuditLog
from ...utils.patient_crypto import (
    encrypt_patient_write_fields,
    decrypt_patient_read_fields,
    patient_email_exists,
    normalize_email,
)
from ...utils.redis_cache import (
    cache_get_or_set,
    invalidate_doctor_cache,
    invalidate_department_cache,
    invalidate_patient_cache,
    CacheKeys,
    CacheTTL,
)

admin_bp = Blueprint('api_admin', __name__)


@admin_bp.route('/dashboard', methods=['GET'])
@jwt_required()
def admin_dashboard():
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    from sqlalchemy import func
    from datetime import datetime, timedelta

    today = datetime.now().date()
    month_start = datetime.now().replace(day=1).date()

    # Total counts
    total_doctors = Doctor.query.count()
    total_patients = Patient.query.count()
    total_departments = Department.query.count()
    total_appointments = Appointment.query.count()

    # Today's appointments
    today_appointments = Appointment.query.filter(
        Appointment.date == today
    ).count()

    # Pending appointments
    pending_appointments = Appointment.query.filter(
        Appointment.status == 'pending'
    ).count()

    # New patients this month
    new_patients_month = Patient.query.filter(
        func.date(Patient.created_at) >= month_start
    ).count()

    # Completed appointments this month
    completed_appointments_month = Appointment.query.filter(
        Appointment.date >= month_start,
        Appointment.status == 'completed'
    ).count()

    # Cancelled appointments this month
    cancelled_appointments_month = Appointment.query.filter(
        Appointment.date >= month_start,
        Appointment.status == 'cancelled'
    ).count()

    return jsonify({
        'doctors': total_doctors,
        'patients': total_patients,
        'departments': total_departments,
        'appointments': total_appointments,
        'todayAppointments': today_appointments,
        'pendingAppointments': pending_appointments,
        'newPatients': new_patients_month,
        'completedAppointments': completed_appointments_month,
        'cancelledAppointments': cancelled_appointments_month
    }), 200


@admin_bp.route('/search', methods=['GET'])
@jwt_required()
def admin_search():
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    query = (request.args.get('q') or '').strip()
    if len(query) < 2:
        return jsonify({'doctors': [], 'patients': []}), 200

    pattern = f"%{query}%"

    doctors = (
        Doctor.query
        .filter(
            or_(
                Doctor.name.ilike(pattern),
                Doctor.email.ilike(pattern),
                Doctor.phone.ilike(pattern),
                Doctor.specialization.ilike(pattern),
            )
        )
        .limit(10)
        .all()
    )

    patients = (
        Patient.query
        .filter(
            or_(
                Patient.name.ilike(pattern),
                Patient.email.ilike(pattern),
                Patient.phone.ilike(pattern),
            )
        )
        .limit(10)
        .all()
    )

    return jsonify({
        'doctors': [{
            'id': d.id,
            'name': d.name,
            'specialization': d.specialization,
            'email': d.email,
            'phone': d.phone,
            'department': d.department.name if d.department else None,
        } for d in doctors],
        'patients': [{
            'id': p.id,
            'name': p.name,
            'email': p.email,
            'phone': p.phone,
        } for p in patients],
    }), 200


@admin_bp.route('/departments', methods=['GET'])
@jwt_required()
def get_departments():
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    def fetch():
        departments = Department.query.all()
        return [{
            'id': d.id,
            'name': d.name,
            'description': d.description,
            'phone_number': d.phone_number,
            'email': d.email,
            'doctor_count': len(d.doctors) if d.doctors else 0
        } for d in departments]

    result = cache_get_or_set(CacheKeys.ADMIN_DEPARTMENTS, fetch, CacheTTL.MEDIUM.value)
    return jsonify(result or []), 200


@admin_bp.route('/departments', methods=['POST'])
@jwt_required()
def create_department():
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    data = request.get_json()
    name = data.get('name', '').strip()
    phone_number = data.get('phone_number', '').strip()
    email = data.get('email', '').strip()
    description = data.get('description', '').strip()

    if not all([name, phone_number, email]):
        return jsonify({'error': 'All fields except description are required'}), 400

    if Department.query.filter_by(name=name).first():
        return jsonify({'error': 'Department already exists'}), 400

    department = Department(
        name=name,
        phone_number=phone_number,
        email=email,
        description=description
    )
    db.session.add(department)
    db.session.commit()
    invalidate_department_cache()

    return jsonify({'message': f"Department '{name}' added successfully!"}), 201


@admin_bp.route('/departments/<string:id>', methods=['GET'])
@jwt_required()
def get_department(id):
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    department = Department.query.get(id)
    if not department:
        return jsonify({'error': 'Department not found'}), 404

    return jsonify({
        'id': department.id,
        'name': department.name,
        'description': department.description,
        'phone_number': department.phone_number,
        'email': department.email
    }), 200


@admin_bp.route('/departments/<string:id>', methods=['PUT'])
@jwt_required()
def update_department(id):
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    department = Department.query.get(id)
    if not department:
        return jsonify({'error': 'Department not found'}), 404

    data = request.get_json()
    department.name = data.get('name', department.name).strip()
    department.description = data.get('description', department.description)
    department.phone_number = data.get('phone_number', department.phone_number)
    department.email = data.get('email', department.email).strip()

    try:
        db.session.commit()
        invalidate_department_cache()

        return jsonify({'message': 'Department updated successfully!'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@admin_bp.route('/departments/<string:id>', methods=['DELETE'])
@jwt_required()
def delete_department(id):
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    department = Department.query.get(id)
    if not department:
        return jsonify({'error': 'Department not found'}), 404

    if department.doctors:
        return jsonify({'error': f"Cannot delete '{department.name}'. Reassign {len(department.doctors)} doctor(s) first."}), 400

    try:
        db.session.delete(department)
        db.session.commit()
        invalidate_department_cache()

        return jsonify({'message': f"Department '{department.name}' deleted successfully!"}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@admin_bp.route('/doctors', methods=['GET'])
@jwt_required()
def get_doctors():
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    doctors = Doctor.query.all()
    return jsonify([{
        'id': d.id,
        'uuid': d.uuid,
        'name': d.name,
        'specialization': d.specialization,
        'email': d.email,
        'phone': d.phone,
        'department_id': d.department_id,
        'department_name': d.department.name if d.department else None,
        'is_blacklisted': d.is_blacklisted,
        'experience': d.experience,
        'consultation_fee': d.consultation_fee
    } for d in doctors]), 200


@admin_bp.route('/doctors', methods=['POST'])
@jwt_required()
def create_doctor():
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    data = request.get_json()
    name = data.get('name', '').strip()
    specialization = data.get('specialization', '').strip()
    email = data.get('email', '').strip().lower()
    phone = data.get('phone', '').strip()
    department_id = data.get('department_id')
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()

    if not all([name, specialization, email, phone, department_id, username, password]):
        return jsonify({'error': 'All fields are required'}), 400

    if len(password) < 8:
        return jsonify({'error': 'Password must be at least 8 characters long'}), 400

    dept = Department.query.get(department_id)
    if not dept:
        return jsonify({'error': 'Selected department not found'}), 400

    if Doctor.query.filter((Doctor.email == email) | (Doctor.phone == phone)).first():
        return jsonify({'error': 'Email or phone already exists for another doctor'}), 400

    if User.query.filter_by(username=username).first():
        return jsonify({'error': 'Username already exists'}), 400

    try:
        hashed_password = generate_password_hash(password)
        new_user = User(username=username, password=hashed_password, role='doctor')
        db.session.add(new_user)
        db.session.flush()

        doctor = Doctor(
            uuid=new_user.id,
            name=name,
            specialization=specialization,
            email=email,
            phone=phone,
            department_id=department_id
        )
        db.session.add(doctor)
        db.session.commit()
        invalidate_doctor_cache()
        invalidate_department_cache()
        
        return jsonify({'message': f"Doctor '{name}' created successfully! Username: {username}"}), 201

    except Exception as exc:
        db.session.rollback()
        return jsonify({'error': str(exc)}), 500


@admin_bp.route('/doctors/<string:id>', methods=['GET'])
@jwt_required()
def get_doctor(id):
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    doctor = Doctor.query.get(id)
    if not doctor:
        return jsonify({'error': 'Doctor not found'}), 404

    return jsonify({
        'id': doctor.id,
        'uuid': doctor.uuid,
        'name': doctor.name,
        'specialization': doctor.specialization,
        'email': doctor.email,
        'phone': doctor.phone,
        'department_id': doctor.department_id,
        'department_name': doctor.department.name if doctor.department else None,
        'is_blacklisted': doctor.is_blacklisted
    }), 200


@admin_bp.route('/doctors/<string:id>', methods=['PUT'])
@jwt_required()
def update_doctor(id):
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    doctor = Doctor.query.get(id)
    if not doctor:
        return jsonify({'error': 'Doctor not found'}), 404

    data = request.get_json()
    doctor.name = data.get('name', doctor.name).strip()
    doctor.specialization = data.get('specialization', doctor.specialization).strip()
    doctor.email = data.get('email', doctor.email).strip()
    doctor.phone = data.get('phone', doctor.phone).strip()
    doctor.department_id = data.get('department_id', doctor.department_id)

    try:
        db.session.commit()
        invalidate_doctor_cache()
        invalidate_department_cache()

        return jsonify({'message': f"Doctor '{doctor.name}' updated successfully!"}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@admin_bp.route('/doctors/<string:id>', methods=['DELETE'])
@jwt_required()
def delete_doctor(id):
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    doctor = Doctor.query.get(id)
    if not doctor:
        return jsonify({'error': 'Doctor not found'}), 404

    user_acc = User.query.get(doctor.uuid)

    try:
        Appointment.query.filter_by(doctor_id=doctor.id).delete(synchronize_session=False)
        db.session.delete(doctor)
        if user_acc:
            db.session.delete(user_acc)
        db.session.commit()
        invalidate_doctor_cache()
        invalidate_department_cache()
        
        return jsonify({'message': f"Doctor '{doctor.name}' and associated user account deleted successfully!"}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@admin_bp.route('/doctors/<string:id>/blacklist', methods=['POST'])
@jwt_required()
def blacklist_doctor(id):
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    doctor = Doctor.query.get(id)
    if not doctor:
        return jsonify({'error': 'Doctor not found'}), 404

    doctor.is_blacklisted = not doctor.is_blacklisted
    db.session.commit()
    invalidate_doctor_cache()
    
    status = "blacklisted" if doctor.is_blacklisted else "removed from blacklist"
    return jsonify({'message': f"Doctor '{doctor.name}' has been {status}."}), 200


@admin_bp.route('/patients', methods=['GET'])
@jwt_required()
def get_patients():
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    patients = Patient.query.all()
    return jsonify([{
        'id': p.id,
        'uuid': p.uuid,
        'name': p.name,
        'email': decrypt_patient_read_fields(p)['email'],
        'phone': decrypt_patient_read_fields(p)['phone'],
        'gender': p.gender,
        'dob': p.dob.isoformat() if p.dob else None,
        'age': p.age,
        'address': p.address,
        'city': p.city,
        'state': p.state,
        'zipcode': p.zipcode,
        'blood_type': p.blood_type,
        'allergies': p.allergies,
        'medical_summary': decrypt_patient_read_fields(p)['medical_summary']
    } for p in patients]), 200


@admin_bp.route('/patients', methods=['POST'])
@jwt_required()
def create_patient():
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    data = request.get_json()
    name = data.get('name', '').strip()
    email = normalize_email(data.get('email', '')) or ''
    phone = data.get('phone', '').strip()
    dob_str = data.get('dob')

    username = email
    default_password = secrets.token_urlsafe(10)

    if not all([name, email, phone, dob_str]):
        return jsonify({'error': 'Name, Email, Phone, and DOB are required'}), 400

    if patient_email_exists(email):
        return jsonify({'error': 'A patient with this email already exists'}), 400

    if User.query.filter_by(username=username).first():
        return jsonify({'error': f"A user with username '{username}' already exists"}), 400

    try:
        dob = datetime.strptime(dob_str, '%Y-%m-%d').date()
        hashed_pw = generate_password_hash(default_password)
        new_user = User(username=username, password=hashed_pw, role='patient')
        db.session.add(new_user)
        db.session.flush()

        encrypted_fields = encrypt_patient_write_fields({
            'email': email,
            'phone': phone,
            'medical_summary': data.get('medical_summary'),
        })

        new_patient = Patient(
            uuid=new_user.id,
            name=name,
            dob=dob,
            email=encrypted_fields.get('email'),
            phone=encrypted_fields.get('phone'),
            gender=data.get('gender'),
            address=data.get('address'),
            city=data.get('city'),
            state=data.get('state'),
            zipcode=data.get('zipcode'),
            blood_type=data.get('blood_type'),
            allergies=data.get('allergies'),
            medical_summary=encrypted_fields.get('medical_summary')
        )
        db.session.add(new_patient)
        db.session.commit()
        invalidate_patient_cache()

        return jsonify({
            'message': f"Patient '{name}' added! Username: {username}, Pass: {default_password}"
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@admin_bp.route('/patients/<string:id>', methods=['GET'])
@jwt_required()
def get_patient(id):
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    patient = Patient.query.get(id)
    if not patient:
        return jsonify({'error': 'Patient not found'}), 404

    decrypted = decrypt_patient_read_fields(patient)
    return jsonify({
        'id': patient.id,
        'uuid': patient.uuid,
        'name': patient.name,
        'email': decrypted['email'],
        'phone': decrypted['phone'],
        'gender': patient.gender,
        'dob': patient.dob.isoformat() if patient.dob else None,
        'age': patient.age,
        'address': patient.address,
        'city': patient.city,
        'state': patient.state,
        'zipcode': patient.zipcode,
        'blood_type': patient.blood_type,
        'allergies': patient.allergies,
        'medical_summary': decrypted['medical_summary']
    }), 200


@admin_bp.route('/patients/<string:id>', methods=['PUT'])
@jwt_required()
def update_patient(id):
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    patient = Patient.query.get(id)
    if not patient:
        return jsonify({'error': 'Patient not found'}), 404

    data = request.get_json() or {}
    patient.name = data.get('name', patient.name)
    patient.gender = data.get('gender', patient.gender)
    patient.dob = datetime.strptime(data.get('dob'), '%Y-%m-%d').date() if data.get('dob') else patient.dob
    if data.get('email'):
        new_email = normalize_email(data.get('email'))
        if patient_email_exists(new_email, exclude_patient_id=patient.id):
            return jsonify({'error': 'A patient with this email already exists'}), 400

    encrypted_fields = encrypt_patient_write_fields({
        'email': data.get('email') if 'email' in data else None,
        'phone': data.get('phone') if 'phone' in data else None,
        'medical_summary': data.get('medical_summary') if 'medical_summary' in data else None,
    })

    if 'email' in data:
        patient.email = encrypted_fields.get('email')
    if 'phone' in data:
        patient.phone = encrypted_fields.get('phone')
    patient.address = data.get('address', patient.address)
    patient.city = data.get('city', patient.city)
    patient.state = data.get('state', patient.state)
    patient.zipcode = data.get('zipcode', patient.zipcode)
    patient.blood_type = data.get('blood_type', patient.blood_type)
    patient.allergies = data.get('allergies', patient.allergies)
    if 'medical_summary' in data:
        patient.medical_summary = encrypted_fields.get('medical_summary')

    try:
        db.session.commit()
        invalidate_patient_cache()
        return jsonify({'message': f"Patient '{patient.name}' updated successfully!"}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@admin_bp.route('/patients/<string:id>', methods=['DELETE'])
@jwt_required()
def delete_patient(id):
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    patient = Patient.query.get(id)
    if not patient:
        return jsonify({'error': 'Patient not found'}), 404

    user_acc = User.query.get(patient.uuid)

    try:
        Appointment.query.filter_by(patient_id=patient.id).delete(synchronize_session=False)
        db.session.delete(patient)
        if user_acc:
            db.session.delete(user_acc)
        db.session.commit()
        invalidate_patient_cache()
        return jsonify({'message': f"Patient '{patient.name}' and associated user account deleted successfully!"}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@admin_bp.route('/appointments', methods=['GET'])
@jwt_required()
def get_all_appointments():
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    appointments_list = Appointment.query.order_by(Appointment.date.desc(), Appointment.start_time.desc()).all()

    return jsonify([{
        'id': a.id,
        'doctor_name': a.doctor.name if a.doctor else 'N/A',
        'patient_name': a.patient.name if a.patient else 'N/A',
        'date': a.date.strftime("%Y-%m-%d") if a.date else None,
        'time': a.start_time.strftime("%H:%M") if a.start_time else None,
        'status': a.status
    } for a in appointments_list]), 200


def _csv_response(filename, headers, rows):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    writer.writerows(rows)
    return Response(
        output.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': f'attachment; filename="{filename}"'}
    )


@admin_bp.route('/reports/generate', methods=['POST'])
@jwt_required()
def generate_reports():
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    from backend.tasks.report_tasks import generate_monthly_reports

    task = generate_monthly_reports.delay()
    return jsonify({'task_id': task.id, 'message': 'Monthly report generation started'}), 202


@admin_bp.route('/reports/status/<string:task_id>', methods=['GET'])
@jwt_required()
def report_status(task_id):
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    from backend.extensions import celery

    result = celery.AsyncResult(task_id)
    payload = {'task_id': task_id, 'state': result.state}
    if result.state == 'SUCCESS':
        payload['result'] = result.result
    elif result.state == 'FAILURE':
        payload['error'] = str(result.info)
    return jsonify(payload), 200


@admin_bp.route('/reports/download/doctors', methods=['GET'])
@jwt_required()
def download_doctors_report():
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    doctors = Doctor.query.all()
    rows = [[
        d.id,
        d.name,
        d.specialization,
        d.email,
        d.phone,
        d.department.name if d.department else '',
        d.experience,
        d.consultation_fee,
        d.is_blacklisted,
    ] for d in doctors]
    return _csv_response(
        f'doctors_report_{datetime.now().strftime("%Y%m%d")}.csv',
        ['ID', 'Name', 'Specialization', 'Email', 'Phone', 'Department', 'Experience', 'Consultation Fee', 'Blacklisted'],
        rows,
    )


@admin_bp.route('/reports/download/patients', methods=['GET'])
@jwt_required()
def download_patients_report():
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    patients = Patient.query.all()
    rows = [[
        p.id,
        p.name,
        decrypt_patient_read_fields(p)['email'],
        decrypt_patient_read_fields(p)['phone'],
        p.gender,
        p.dob.isoformat() if p.dob else '',
        p.age,
        p.blood_type,
        p.city,
        p.state,
    ] for p in patients]
    return _csv_response(
        f'patients_report_{datetime.now().strftime("%Y%m%d")}.csv',
        ['ID', 'Name', 'Email', 'Phone', 'Gender', 'DOB', 'Age', 'Blood Type', 'City', 'State'],
        rows,
    )


@admin_bp.route('/reports/download/appointments', methods=['GET'])
@jwt_required()
def download_appointments_report():
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    appointments = Appointment.query.order_by(Appointment.date.desc()).all()
    rows = [[
        a.id,
        a.date.strftime('%Y-%m-%d') if a.date else '',
        a.start_time.strftime('%H:%M') if a.start_time else '',
        a.end_time.strftime('%H:%M') if a.end_time else '',
        a.status,
        a.patient.name if a.patient else '',
        a.doctor.name if a.doctor else '',
        a.reason,
        a.consultation_fee,
    ] for a in appointments]
    return _csv_response(
        f'appointments_report_{datetime.now().strftime("%Y%m%d")}.csv',
        ['ID', 'Date', 'Start Time', 'End Time', 'Status', 'Patient', 'Doctor', 'Reason', 'Consultation Fee'],
        rows,
    )


@admin_bp.route('/reports/download/all', methods=['GET'])
@jwt_required()
def download_all_reports():
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    zip_buffer = io.BytesIO()

    doctors = Doctor.query.all()
    patients = Patient.query.all()
    appointments = Appointment.query.order_by(Appointment.date.desc()).all()

    with zipfile.ZipFile(zip_buffer, mode='w', compression=zipfile.ZIP_DEFLATED) as zipf:
        doctors_io = io.StringIO()
        d_writer = csv.writer(doctors_io)
        d_writer.writerow(['ID', 'Name', 'Specialization', 'Email', 'Phone', 'Department', 'Experience', 'Consultation Fee', 'Blacklisted'])
        for d in doctors:
            d_writer.writerow([d.id, d.name, d.specialization, d.email, d.phone, d.department.name if d.department else '', d.experience, d.consultation_fee, d.is_blacklisted])
        zipf.writestr('doctors.csv', doctors_io.getvalue())

        patients_io = io.StringIO()
        p_writer = csv.writer(patients_io)
        p_writer.writerow(['ID', 'Name', 'Email', 'Phone', 'Gender', 'DOB', 'Age', 'Blood Type', 'City', 'State'])
        for p in patients:
            decrypted = decrypt_patient_read_fields(p)
            p_writer.writerow([p.id, p.name, decrypted['email'], decrypted['phone'], p.gender, p.dob.isoformat() if p.dob else '', p.age, p.blood_type, p.city, p.state])
        zipf.writestr('patients.csv', patients_io.getvalue())

        appts_io = io.StringIO()
        a_writer = csv.writer(appts_io)
        a_writer.writerow(['ID', 'Date', 'Start Time', 'End Time', 'Status', 'Patient', 'Doctor', 'Reason', 'Consultation Fee'])
        for a in appointments:
            a_writer.writerow([
                a.id,
                a.date.strftime('%Y-%m-%d') if a.date else '',
                a.start_time.strftime('%H:%M') if a.start_time else '',
                a.end_time.strftime('%H:%M') if a.end_time else '',
                a.status,
                a.patient.name if a.patient else '',
                a.doctor.name if a.doctor else '',
                a.reason,
                a.consultation_fee,
            ])
        zipf.writestr('appointments.csv', appts_io.getvalue())

    zip_buffer.seek(0)
    return Response(
        zip_buffer.getvalue(),
        mimetype='application/zip',
        headers={'Content-Disposition': f'attachment; filename="admin_export_{timestamp}.zip"'}
    )


@admin_bp.route('/analytics/appointments-trend', methods=['GET'])
@jwt_required()
def appointments_trend():
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403
    
    from sqlalchemy import func
    from datetime import datetime, timedelta
    
    # Get last 12 months of appointments
    end_date = datetime.now().date()
    start_date = end_date - timedelta(days=365)
    
    trend_data = db.session.query(
        func.strftime('%Y-%m', Appointment.date).label('month'),
        func.count(Appointment.id).label('count')
    ).filter(
        Appointment.date >= start_date,
        Appointment.date <= end_date
    ).group_by(
        func.strftime('%Y-%m', Appointment.date)
    ).order_by('month').all()
    
    # Format data for Chart.js LineChart
    labels = [item[0] for item in trend_data]
    data = [item[1] for item in trend_data]
    
    return jsonify({
        'labels': labels,
        'datasets': [{
            'label': 'Appointments per Month',
            'data': data,
            'borderColor': 'rgb(54, 162, 235)',
            'backgroundColor': 'rgba(54, 162, 235, 0.1)',
            'borderWidth': 2,
            'fill': True,
            'tension': 0.4
        }]
    }), 200


@admin_bp.route('/analytics/specialization-demand', methods=['GET'])
@jwt_required()
def specialization_demand():
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403
    
    from sqlalchemy import func
    
    # Get appointment counts by doctor specialization
    demand_data = db.session.query(
        Doctor.specialization,
        func.count(Appointment.id).label('count')
    ).outerjoin(
        Appointment, Doctor.id == Appointment.doctor_id
    ).group_by(
        Doctor.specialization
    ).order_by(func.count(Appointment.id).desc()).all()
    
    # Format data for Chart.js DoughnutChart
    labels = [item[0] or 'Unknown' for item in demand_data]
    data = [item[1] for item in demand_data]
    
    # Define colors for the doughnut chart
    colors = [
        'rgba(54, 162, 235, 0.7)',
        'rgba(75, 192, 75, 0.7)',
        'rgba(255, 99, 132, 0.7)',
        'rgba(255, 206, 86, 0.7)',
        'rgba(153, 102, 255, 0.7)',
        'rgba(255, 159, 64, 0.7)',
        'rgba(199, 199, 199, 0.7)',
        'rgba(83, 102, 255, 0.7)',
        'rgba(255, 99, 255, 0.7)',
        'rgba(99, 255, 132, 0.7)',
        'rgba(255, 206, 132, 0.7)',
        'rgba(132, 206, 255, 0.7)',
        'rgba(255, 132, 206, 0.7)',
        'rgba(206, 255, 132, 0.7)',
        'rgba(132, 132, 255, 0.7)',
        'rgba(255, 132, 132, 0.7)',
        'rgba(132, 255, 206, 0.7)'
    ]
    
    background_colors = colors[:len(labels)]
    border_colors = [color.replace('0.7', '1') for color in background_colors]
    
    return jsonify({
        'labels': labels,
        'datasets': [{
            'label': 'Appointments by Specialization',
            'data': data,
            'backgroundColor': background_colors,
            'borderColor': border_colors,
            'borderWidth': 2
        }]
    }), 200


@admin_bp.route('/analytics/monthly-stats', methods=['GET'])
@jwt_required()
def monthly_stats():
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403
    
    from sqlalchemy import func
    from datetime import datetime
    
    # Get current month stats
    current_date = datetime.now()
    month_start = current_date.replace(day=1)
    
    total_appointments = Appointment.query.filter(
        Appointment.date >= month_start.date()
    ).count()
    
    completed_appointments = Appointment.query.filter(
        Appointment.date >= month_start.date(),
        Appointment.status == 'completed'
    ).count()
    
    cancelled_appointments = Appointment.query.filter(
        Appointment.date >= month_start.date(),
        Appointment.status == 'cancelled'
    ).count()
    
    pending_appointments = Appointment.query.filter(
        Appointment.date >= month_start.date(),
        Appointment.status == 'pending'
    ).count()
    
    new_patients = Patient.query.filter(
        func.date(Patient.created_at) >= month_start.date()
    ).count()
    
    # Format data for Chart.js
    return jsonify({
        'labels': ['Appointments', 'Completed', 'Cancelled', 'Pending', 'New Patients'],
        'datasets': [{
            'label': 'Monthly Statistics',
            'data': [total_appointments, completed_appointments, cancelled_appointments, pending_appointments, new_patients],
            'backgroundColor': [
                'rgba(54, 162, 235, 0.5)',
                'rgba(75, 192, 75, 0.5)',
                'rgba(255, 99, 132, 0.5)',
                'rgba(255, 206, 86, 0.5)',
                'rgba(153, 102, 255, 0.5)'
            ],
            'borderColor': [
                'rgb(54, 162, 235)',
                'rgb(75, 192, 75)',
                'rgb(255, 99, 132)',
                'rgb(255, 206, 86)',
                'rgb(153, 102, 255)'
            ],
            'borderWidth': 1
        }]
    }), 200


@admin_bp.route('/audit/logs', methods=['GET'])
@jwt_required()
def audit_logs():
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 50, type=int)
    per_page = max(1, min(per_page, 200))

    query = AuditLog.query.order_by(AuditLog.timestamp.desc(), AuditLog.id.desc())
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)

    rows = [{
        'id': row.id,
        'timestamp': row.timestamp.isoformat() if row.timestamp else None,
        'user_id': row.user_id,
        'action': row.action,
        'entity_type': row.entity_type,
        'entity_id': row.entity_id,
        'details': row.details,
        'ip_address': row.ip_address,
        'previous_hash': row.previous_hash,
        'entry_hash': row.entry_hash,
    } for row in pagination.items]

    return jsonify({
        'items': rows,
        'page': pagination.page,
        'per_page': pagination.per_page,
        'total': pagination.total,
        'pages': pagination.pages,
    }), 200


@admin_bp.route('/audit/integrity-check', methods=['GET'])
@jwt_required()
def audit_integrity_check():
    user = get_current_user()
    if not user or user.role != 'admin':
        return jsonify({'error': 'Admin access required'}), 403

    result = verify_audit_integrity()
    return jsonify(result), (200 if result.get('ok') else 409)
