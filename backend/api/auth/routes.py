from flask import Blueprint, request, jsonify, current_app
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date, timedelta
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity, get_jwt
from ...models import db, User, Patient, Doctor
from ...utils.decorators import get_current_user
from ...utils.security import (
    create_refresh_session,
    refresh_access_token,
    revoke_refresh_session,
    revoke_all_sessions_for_user,
    write_audit,
    log_security_event,
)
from ...utils.patient_crypto import encrypt_patient_write_fields, decrypt_patient_read_fields, patient_email_exists, find_patient_by_email, normalize_email
import logging
import re
import time
import secrets

auth_bp = Blueprint('api_auth', __name__)
logger = logging.getLogger(__name__)

EMAIL_RE = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')

CSRF_TOKEN_RE = re.compile(r'^[a-f0-9]{32}$')


def check_rate_limit(user_identifier, max_attempts=5, window_seconds=60):
    redis_client = current_app.redis_client
    key = f"rate_limit:login:{user_identifier}"
    try:
        attempts = redis_client.get(key)
        if attempts and int(attempts) >= max_attempts:
            ttl = redis_client.ttl(key)
            return False, ttl or window_seconds
        return True, 0
    except Exception:
        return True, 0


def record_attempt(user_identifier):
    redis_client = current_app.redis_client
    key = f"rate_limit:login:{user_identifier}"
    try:
        pipe = redis_client.pipeline()
        pipe.incr(key)
        pipe.expire(key, 60)
        pipe.execute()
    except Exception:
        pass


def clear_attempts(user_identifier):
    redis_client = current_app.redis_client
    key = f"rate_limit:login:{user_identifier}"
    try:
        redis_client.delete(key)
    except Exception:
        pass
@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    username = data.get('username', '').strip()
    password = data.get('password', '')

    if not username or not password:
        return jsonify({'error': 'Username and password are required'}), 400

    allowed, retry_after = check_rate_limit(username)
    if not allowed:
        log_security_event('auth_login_rate_limited', severity='high', details={'username': username})
        return jsonify({
            'error': 'Too many login attempts. Please try again later.',
            'retry_after': retry_after
        }), 429

    user = User.query.filter_by(username=username).first()

    if user and user.lockout_until and user.lockout_until > datetime.utcnow():
        log_security_event(
            'auth_login_blocked',
            severity='high',
            details={'username': username, 'lockout_until': user.lockout_until.isoformat()},
            user_id=user.id,
        )
        return jsonify({'error': 'Account temporarily locked. Try again later.'}), 423

    if user and check_password_hash(user.password, password):
        clear_attempts(username)

        user.failed_login_attempts = 0
        user.lockout_until = None
        user.last_login_at = datetime.utcnow()

        if user.role == 'doctor':
            doctor = Doctor.query.filter_by(uuid=user.id).first()
            if doctor and doctor.is_blacklisted:
                return jsonify({'error': 'Your account has been blacklisted. Contact admin.'}), 403

        additional_claims = {'role': user.role, 'token_version': user.token_version or 0}
        access_token = create_access_token(
            identity=user.id,
            additional_claims=additional_claims
        )
        refresh_token = create_refresh_session(user)
        db.session.commit()
        log_security_event('auth_login_success', severity='low', details={'username': username}, user_id=user.id)
        write_audit('login', 'user', user.id, {'username': username}, user.id)

        return jsonify({
            'access_token': access_token,
            'refresh_token': refresh_token,
            'user': {
                'id': user.id,
                'username': user.username,
                'role': user.role
            }
        }), 200

    record_attempt(username)
    if user:
        user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
        max_attempts = int(current_app.config.get('LOGIN_MAX_FAILED_ATTEMPTS', 5))
        lockout_mins = int(current_app.config.get('LOGIN_LOCKOUT_MINUTES', 15))
        if user.failed_login_attempts >= max_attempts:
            user.lockout_until = datetime.utcnow() + timedelta(minutes=lockout_mins)
            user.failed_login_attempts = 0
        db.session.commit()
    log_security_event('auth_login_failed', severity='medium', details={'username': username}, user_id=user.id if user else None)
    write_audit('login_failed', 'user', user.id if user else None, {'username': username}, user.id if user else None)
    return jsonify({'error': 'Invalid username or password'}), 401


@auth_bp.route('/register', methods=['POST'])
def register():
    data = request.get_json()

    username = data.get('username', '').strip()
    password = data.get('password', '')
    name = data.get('name', '').strip()
    gender = data.get('gender')
    dob_str = data.get('dob')
    phone = data.get('phone', '').strip()
    email = normalize_email(data.get('email', '')) or ''
    address = data.get('address', '').strip() or None
    city = data.get('city', '').strip() or None
    state = data.get('state', '').strip() or None
    zipcode = data.get('zipcode', '').strip() or None
    blood_type = data.get('blood_type') or None
    allergies = data.get('allergies', '').strip() or None
    medical_summary = data.get('medical_summary', '').strip() or None

    errors = []

    # Required-field validation
    if not username:
        errors.append("Username is required.")
    elif len(username) < 3:
        errors.append("Username must be at least 3 characters long.")

    if not name:
        errors.append("Name is required.")

    if not email:
        errors.append("Email is required.")
    elif not EMAIL_RE.match(email):
        errors.append("Please provide a valid email address.")

    # Validation
    if len(password) < 8:
        errors.append("Password must be at least 8 characters long.")

    dob = None
    if dob_str:
        try:
            dob = datetime.strptime(dob_str, '%Y-%m-%d').date()
            today = date.today()
            age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
            if age < 18:
                errors.append("You must be at least 18 years old to register.")
        except ValueError:
            errors.append("Date of birth must be a valid date.")

    if User.query.filter_by(username=username).first():
        errors.append("Username already exists!")

    if patient_email_exists(email):
        errors.append("Email already registered!")

    if errors:
        return jsonify({'errors': errors}), 400

    try:
        hashed_password = generate_password_hash(password)
        new_user = User(username=username, password=hashed_password, role='patient')
        db.session.add(new_user)
        db.session.flush()

        encrypted_fields = encrypt_patient_write_fields({
            'email': email,
            'phone': phone,
            'medical_summary': medical_summary,
        })

        new_patient = Patient(
            uuid=new_user.id,
            name=name,
            gender=gender,
            dob=dob,
            email=encrypted_fields.get('email'),
            phone=encrypted_fields.get('phone'),
            address=address,
            city=city,
            state=state,
            zipcode=zipcode,
            blood_type=blood_type,
            allergies=allergies,
            medical_summary=encrypted_fields.get('medical_summary')
        )
        db.session.add(new_patient)
        db.session.commit()

        return jsonify({'message': 'Registration successful! Please login.'}), 201

    except Exception as e:
        db.session.rollback()
        logger.exception("Registration failed")
        return jsonify({'error': 'Registration failed. Please try again.'}), 500


@auth_bp.route('/me', methods=['GET'])
@jwt_required()
def get_current_user_info():
    claims = get_jwt() or {}
    user = get_current_user()
    if not user:
        return jsonify({'error': 'User not found'}), 404

    token_version = claims.get('token_version')
    if token_version is not None and token_version != (user.token_version or 0):
        return jsonify({'error': 'Token revoked'}), 401

    response = {
        'id': user.id,
        'username': user.username,
        'role': user.role
    }

    if user.role == 'patient':
        patient = Patient.query.filter_by(uuid=user.id).first()
        if patient:
            decrypted = decrypt_patient_read_fields(patient)
            response['patient'] = {
                'id': patient.id,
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
            }

    elif user.role == 'doctor':
        doctor = Doctor.query.filter_by(uuid=user.id).first()
        if doctor:
            response['doctor'] = {
                'id': doctor.id,
                'name': doctor.name,
                'email': doctor.email,
                'phone': doctor.phone,
                'specialization': doctor.specialization,
                'department_id': doctor.department_id,
                'is_blacklisted': doctor.is_blacklisted
            }

    elif user.role == 'admin':
        response['admin'] = {'username': user.username}

    return jsonify(response), 200


@auth_bp.route('/refresh', methods=['POST'])
def refresh_token():
    data = request.get_json() or {}
    refresh_token_value = (data.get('refresh_token') or '').strip()
    if not refresh_token_value:
        return jsonify({'error': 'refresh_token is required'}), 400

    access_token, new_refresh_token, err = refresh_access_token(refresh_token_value)
    if err:
        log_security_event('auth_refresh_failed', severity='medium', details={'reason': err})
        return jsonify({'error': err}), 401

    return jsonify({'access_token': access_token, 'refresh_token': new_refresh_token}), 200


@auth_bp.route('/logout', methods=['POST'])
@jwt_required()
def logout():
    data = request.get_json() or {}
    refresh_token_value = (data.get('refresh_token') or '').strip()
    user_id = get_jwt_identity()
    if refresh_token_value:
        revoke_refresh_session(refresh_token_value)
    log_security_event('auth_logout', severity='low', details={'user_id': user_id}, user_id=user_id)
    write_audit('logout', 'user', user_id, {}, user_id)
    return jsonify({'status': 'ok'}), 200


@auth_bp.route('/logout-all', methods=['POST'])
@jwt_required()
def logout_all():
    user_id = get_jwt_identity()
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404

    revoke_all_sessions_for_user(user)
    log_security_event('auth_logout_all', severity='medium', details={'user_id': user.id}, user_id=user.id)
    write_audit('logout_all', 'user', user.id, {}, user.id)
    return jsonify({'status': 'ok'}), 200


@auth_bp.route('/change-password', methods=['POST'])
@jwt_required()
def change_password():
    data = request.get_json()
    user_id = get_jwt_identity()
    current_password = data.get('current_password', '')
    new_password = data.get('new_password', '')

    if not current_password or not new_password:
        return jsonify({'error': 'Current and new passwords are required'}), 400

    if len(new_password) < 8:
        return jsonify({'error': 'New password must be at least 8 characters long'}), 400

    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404

    if not check_password_hash(user.password, current_password):
        return jsonify({'error': 'Current password is incorrect'}), 401

    user.password = generate_password_hash(new_password)
    db.session.commit()

    return jsonify({'message': 'Password changed successfully'}), 200


@auth_bp.route('/csrf-token', methods=['GET'])
@jwt_required()
def get_csrf_token():
    if 'csrf_token' not in request.headers:
        return jsonify({'error': 'CSRF token required in X-CSRF-Token header'}), 403

    token = request.headers.get('X-CSRF-Token')
    if not CSRF_TOKEN_RE.match(token):
        return jsonify({'error': 'Invalid CSRF token format'}), 403

    return jsonify({'message': 'CSRF token validated'}), 200


@auth_bp.route('/reset-password-request', methods=['POST'])
def reset_password_request():
    data = request.get_json()
    email = normalize_email(data.get('email', '')) or ''

    if not email or not EMAIL_RE.match(email):
        return jsonify({'error': 'Valid email is required'}), 400

    patient = find_patient_by_email(email)
    if not patient:
        return jsonify({'message': 'If an account with that email exists, a reset link has been sent'}), 200

    reset_token = secrets.token_hex(32)
    redis_client = current_app.redis_client
    redis_client.setex(f"password_reset:{reset_token}", 3600, patient.uuid)

    logger.info("Password reset requested for account: %s", patient.uuid)

    return jsonify({'message': 'If an account with that email exists, a reset link has been sent'}), 200


@auth_bp.route('/reset-password', methods=['POST'])
def reset_password():
    data = request.get_json()
    token = data.get('token', '')
    new_password = data.get('new_password', '')

    if not token or not new_password:
        return jsonify({'error': 'Token and new password are required'}), 400

    if len(new_password) < 8:
        return jsonify({'error': 'New password must be at least 8 characters long'}), 400

    redis_client = current_app.redis_client
    user_id = redis_client.get(f"password_reset:{token}")

    if not user_id:
        return jsonify({'error': 'Invalid or expired reset token'}), 400

    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404

    user.password = generate_password_hash(new_password)
    db.session.commit()

    redis_client.delete(f"password_reset:{token}")

    return jsonify({'message': 'Password reset successfully. Please login.'}), 200
