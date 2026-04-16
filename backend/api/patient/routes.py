import logging
import os
import re
from collections import Counter
from math import log, sqrt
import razorpay
try:
    import spacy
    from spacy.matcher import PhraseMatcher
except Exception:  # pragma: no cover - optional dependency fallback
    spacy = None
    PhraseMatcher = None
from flask import Blueprint, request, jsonify, current_app, send_from_directory
from datetime import datetime, timedelta, date
from flask_jwt_extended import jwt_required
from sqlalchemy import or_
from sqlalchemy.orm import joinedload
from sqlalchemy.exc import IntegrityError
from ...models import db, Patient, Doctor, Appointment, Department, Treatment, Medication, DoctorAvailability, PaymentIntent
from ...extensions import razorpay_client
from ...utils.decorators import get_current_user
from ...utils.redis_cache import (
    cache_get_or_set,
    cache_delete_pattern,
    invalidate_doctor_cache,
    invalidate_patient_cache,
    invalidate_availability_cache,
    CacheTTL,
)
from ...utils.scheduler import find_best_doctor_by_workload
from ...utils.patient_crypto import encrypt_patient_write_fields, decrypt_patient_read_fields
from ...utils.security_crypto import decrypt_text_or_original

logger = logging.getLogger(__name__)

patient_bp = Blueprint('api_patient', __name__)

ACTIVE_STATUSES = {'scheduled', 'booked', 'rescheduled'}
CANCELLABLE_STATUSES = {'scheduled', 'booked', 'rescheduled'}
SAFE_FILENAME_RE = re.compile(r'[^a-zA-Z0-9._-]+')

NLP_STOPWORDS = {
    'a', 'an', 'and', 'are', 'as', 'at', 'be', 'been', 'by', 'for', 'from',
    'had', 'has', 'have', 'i', 'if', 'in', 'into', 'is', 'it', 'its', 'me',
    'my', 'of', 'on', 'or', 'that', 'the', 'to', 'too', 'very', 'was', 'we',
    'were', 'with', 'you', 'your'
}

SPECIALIZATION_CONTEXTS = {
    'cardiology': (
        'chest pain, high blood pressure, palpitations, shortness of breath, '
        'heart rhythm, swelling legs, fatigue while walking, cardiac risk'
    ),
    'dermatology': (
        'skin rash, itching, acne, eczema, psoriasis, fungal infection, hair '
        'loss, pigmentation, allergy on skin'
    ),
    'orthopedics': (
        'joint pain, knee pain, back pain, fracture, ligament injury, arthritis, '
        'sports injury, shoulder pain, bone pain'
    ),
    'neurology': (
        'headache, migraine, dizziness, numbness, weakness, seizures, tremors, '
        'memory problems, nerve pain'
    ),
    'ent': (
        'ear pain, hearing loss, sinus, throat pain, tonsils, voice problem, '
        'nasal blockage, frequent cold'
    ),
    'gastroenterology': (
        'acidity, stomach pain, bloating, nausea, vomiting, constipation, '
        'diarrhea, liver problem, digestion issue'
    ),
    'pulmonology': (
        'chronic cough, breathing difficulty, wheezing, asthma, chest congestion, '
        'lung infection, sleep apnea'
    ),
    'gynecology': (
        'irregular periods, pelvic pain, pregnancy concern, hormonal imbalance, '
        'vaginal infection, reproductive health'
    ),
    'urology': (
        'urinary pain, frequent urination, kidney stone, blood in urine, '
        'prostate issue, urinary infection'
    ),
    'psychiatry': (
        'anxiety, stress, depression, panic attacks, mood changes, sleep disturbance, '
        'mental health concern'
    ),
    'ophthalmology': (
        'blurred vision, eye pain, redness in eye, watery eyes, eye strain, '
        'double vision'
    ),
    'general medicine': (
        'fever, weakness, infection, body pain, cold, flu, general checkup, '
        'fatigue, unexplained symptoms'
    ),
    'pediatrics': (
        'child fever, pediatric cough, infant feeding issue, growth concern, '
        'vaccination, child allergy'
    )
}

SPECIALIZATION_ALIASES = {
    'cardiology': ('cardio', 'cardiac', 'heart', 'hypertension'),
    'dermatology': ('derma', 'skin', 'acne', 'eczema', 'psoriasis'),
    'orthopedics': ('ortho', 'bone', 'joint', 'muscle', 'fracture', 'arthritis'),
    'neurology': ('neuro', 'brain', 'nerve', 'migraine', 'seizure'),
    'ent': ('ear', 'nose', 'throat', 'sinus', 'otolaryngology'),
    'gastroenterology': ('gastro', 'stomach', 'gut', 'digestive', 'liver'),
    'pulmonology': ('pulmo', 'lung', 'respiratory', 'asthma', 'breathing'),
    'gynecology': ('gyn', 'gynaecology', 'women health', 'pregnancy', 'periods'),
    'urology': ('uro', 'urinary', 'kidney', 'bladder', 'prostate'),
    'psychiatry': ('mental health', 'anxiety', 'depression', 'mood'),
    'ophthalmology': ('eye', 'vision', 'ophthal', 'optic'),
    'general medicine': ('general physician', 'internal medicine', 'family medicine'),
    'pediatrics': ('pediatric', 'paediatric', 'child', 'infant')
}

_SPACY_NLP = None
_SPACY_MATCHER = None
_SPACY_INIT_ATTEMPTED = False


def _safe_filename(value):
    compact = SAFE_FILENAME_RE.sub('_', (value or '').strip())
    return compact.strip('_') or 'data'


def _normalize_text(value):
    cleaned = re.sub(r'[^a-zA-Z\s]', ' ', (value or '').lower())
    return re.sub(r'\s+', ' ', cleaned).strip()


def _stem_token(token):
    if len(token) <= 4:
        return token

    for suffix in ('ingly', 'edly', 'ing', 'ed', 'ment', 'tion', 'sion', 'ies', 'es', 's'):
        if token.endswith(suffix) and len(token) - len(suffix) >= 3:
            if suffix == 'ies':
                return token[:-3] + 'y'
            return token[:-len(suffix)]

    return token


def _split_context_phrases(context_text):
    if not context_text:
        return []
    return [segment.strip() for segment in context_text.split(',') if segment.strip()]


def _build_specialization_phrases_map():
    phrase_map = {}
    for specialization, context in SPECIALIZATION_CONTEXTS.items():
        phrases = [specialization]
        phrases.extend(SPECIALIZATION_ALIASES.get(specialization, ()))
        phrases.extend(_split_context_phrases(context))
        phrase_map[specialization] = tuple(dict.fromkeys(_normalize_text(item) for item in phrases if item))
    return phrase_map


SPECIALIZATION_PHRASES = _build_specialization_phrases_map()


def _get_spacy_nlp():
    global _SPACY_NLP, _SPACY_INIT_ATTEMPTED

    if _SPACY_INIT_ATTEMPTED:
        return _SPACY_NLP

    _SPACY_INIT_ATTEMPTED = True
    if spacy is None:
        logger.warning('spaCy is not installed; falling back to lightweight NLP.')
        return None

    try:
        _SPACY_NLP = spacy.load('en_core_web_sm', disable=['ner', 'parser', 'textcat'])
    except OSError:
        logger.warning('spaCy model en_core_web_sm is missing; falling back to lightweight NLP.')
        _SPACY_NLP = None

    return _SPACY_NLP


def _get_spacy_phrase_matcher(nlp):
    global _SPACY_MATCHER

    if not nlp or PhraseMatcher is None:
        return None

    if _SPACY_MATCHER is not None:
        return _SPACY_MATCHER

    matcher = PhraseMatcher(nlp.vocab, attr='LOWER')
    for specialization, phrases in SPECIALIZATION_PHRASES.items():
        patterns = [nlp.make_doc(phrase) for phrase in phrases if phrase]
        if patterns:
            matcher.add(specialization, patterns)

    _SPACY_MATCHER = matcher
    return _SPACY_MATCHER


def _canonical_specialization(specialization):
    spec_normalized = _normalize_text(specialization)
    if not spec_normalized:
        return None

    for canonical, phrases in SPECIALIZATION_PHRASES.items():
        for phrase in phrases:
            if not phrase:
                continue
            if phrase in spec_normalized or spec_normalized in phrase:
                return canonical

    return None


def _tokenize_for_nlp(value):
    nlp = _get_spacy_nlp()
    if nlp:
        doc = nlp((value or '').lower())
        tokens = []
        for token in doc:
            if not token.is_alpha:
                continue
            lemma = _normalize_text(token.lemma_)
            if not lemma or lemma in NLP_STOPWORDS or len(lemma) < 3:
                continue
            tokens.append(lemma)
        if tokens:
            return tokens

    normalized = _normalize_text(value)
    tokens = []
    for token in normalized.split():
        if token in NLP_STOPWORDS or len(token) < 3:
            continue
        tokens.append(_stem_token(token))
    return tokens


def _build_tfidf_vector(tokens, doc_freq, total_docs):
    if not tokens:
        return {}, 0.0

    term_counts = Counter(tokens)
    total_terms = sum(term_counts.values()) or 1
    vector = {}

    for token, count in term_counts.items():
        tf = count / total_terms
        idf = log((1 + total_docs) / (1 + doc_freq.get(token, 0))) + 1.0
        vector[token] = tf * idf

    magnitude = sqrt(sum(weight * weight for weight in vector.values()))
    return vector, magnitude


def _cosine_similarity(vec_a, mag_a, vec_b, mag_b):
    if not mag_a or not mag_b:
        return 0.0

    overlap = set(vec_a.keys()) & set(vec_b.keys())
    dot = sum(vec_a[token] * vec_b[token] for token in overlap)
    return dot / (mag_a * mag_b)


def _context_for_specialization(specialization):
    canonical = _canonical_specialization(specialization)
    if canonical:
        return SPECIALIZATION_CONTEXTS.get(canonical, '')

    spec_normalized = _normalize_text(specialization)
    for key, context in SPECIALIZATION_CONTEXTS.items():
        if key in spec_normalized:
            return context
    return ''


def _extract_specialization_hints(issue_text):
    hints = Counter()
    issue_normalized = _normalize_text(issue_text)

    for specialization, phrases in SPECIALIZATION_PHRASES.items():
        for phrase in phrases:
            if phrase and phrase in issue_normalized:
                hints[specialization] += 1

    nlp = _get_spacy_nlp()
    matcher = _get_spacy_phrase_matcher(nlp)
    if nlp and matcher:
        doc = nlp(issue_normalized)
        for match_id, _, _ in matcher(doc):
            specialization = nlp.vocab.strings[match_id]
            hints[specialization] += 1

    return hints


def _specialization_marker(specialization):
    return f"specialty_{specialization.replace(' ', '_')}"


def _calibrate_confidence(score, top_score, second_score):
    if top_score <= 0:
        return 0.0

    relative_strength = score / top_score
    separation = max(0.0, top_score - second_score)
    confidence = (score * 0.65) + (relative_strength * 0.25) + (separation * 0.1)
    return max(0.0, min(0.99, confidence))


def _rank_doctors_by_issue(issue_text, doctors):
    issue_tokens = _tokenize_for_nlp(issue_text)
    issue_hints = _extract_specialization_hints(issue_text)
    for specialization, hit_count in issue_hints.items():
        issue_tokens.extend([_specialization_marker(specialization)] * max(1, hit_count))

    if not issue_tokens and not issue_hints:
        return []

    doctor_docs = []
    for doctor in doctors:
        department_name = doctor.department.name if doctor.department else ''
        department_desc = doctor.department.description if doctor.department else ''
        profile_context = _context_for_specialization(doctor.specialization)
        canonical_specialization = _canonical_specialization(doctor.specialization or '')
        doc_text = ' '.join([
            doctor.specialization or '',
            department_name or '',
            department_desc or '',
            profile_context,
        ])

        tokens = _tokenize_for_nlp(doc_text)
        if canonical_specialization:
            tokens.append(_specialization_marker(canonical_specialization))

        if not tokens and not canonical_specialization:
            continue
        doctor_docs.append((doctor, tokens, canonical_specialization))

    if not doctor_docs:
        return []

    all_documents = [issue_tokens] + [tokens for _, tokens, _ in doctor_docs]
    doc_freq = Counter()
    for tokens in all_documents:
        doc_freq.update(set(tokens))

    total_docs = len(all_documents)
    issue_vec, issue_mag = _build_tfidf_vector(issue_tokens, doc_freq, total_docs)
    issue_terms = {token for token in issue_tokens if not token.startswith('specialty_')}
    ranked = []

    for doctor, tokens, canonical_specialization in doctor_docs:
        doctor_vec, doctor_mag = _build_tfidf_vector(tokens, doc_freq, total_docs)
        similarity = _cosine_similarity(issue_vec, issue_mag, doctor_vec, doctor_mag)

        doctor_terms = {token for token in tokens if not token.startswith('specialty_')}
        overlap_ratio = 0.0
        if issue_terms:
            overlap_ratio = len(issue_terms & doctor_terms) / len(issue_terms)

        specialization_boost = 0.0
        if canonical_specialization and issue_hints.get(canonical_specialization):
            specialization_boost = min(1.0, issue_hints[canonical_specialization] / 2.0)

        weighted_score = (similarity * 0.7) + (overlap_ratio * 0.2) + (specialization_boost * 0.1)
        ranked.append((doctor, weighted_score))

    ranked.sort(key=lambda item: (item[1], item[0].experience or 0), reverse=True)
    return ranked


def _slot_lock_key(doctor_id, appt_date, slot_time):
    return f"lock:booking:{doctor_id}:{appt_date.isoformat()}:{slot_time.strftime('%H:%M')}"


def _acquire_slot_lock(doctor_id, appt_date, slot_time, ttl_seconds=30):
    redis_client = getattr(current_app, 'redis_client', None)
    if not redis_client:
        return True
    key = _slot_lock_key(doctor_id, appt_date, slot_time)
    return bool(redis_client.set(key, '1', ex=ttl_seconds, nx=True))


def _release_slot_lock(doctor_id, appt_date, slot_time):
    redis_client = getattr(current_app, 'redis_client', None)
    if not redis_client:
        return
    key = _slot_lock_key(doctor_id, appt_date, slot_time)
    redis_client.delete(key)


def _slot_matches_availability(block, appt_date, slot_time):
    if not block:
        return False

    if block.break_start and block.break_end and block.break_start <= slot_time < block.break_end:
        return False

    duration = block.slot_duration or 30
    start_dt = datetime.combine(appt_date, block.start_time)
    end_dt = datetime.combine(appt_date, block.end_time)
    slot_dt = datetime.combine(appt_date, slot_time)

    if slot_dt < start_dt or slot_dt >= end_dt:
        return False

    if (slot_dt - start_dt).total_seconds() % (duration * 60) != 0:
        return False

    return slot_dt + timedelta(minutes=duration) <= end_dt


# ── GET endpoints ─────────────────────────────────────────────────────────

@patient_bp.route('/dashboard', methods=['GET'])
@jwt_required()
def patient_dashboard():
    user = get_current_user()
    if not user or user.role != 'patient':
        return jsonify({'error': 'Patient access required'}), 403

    patient = Patient.query.filter_by(uuid=user.id).first()
    if not patient:
        return jsonify({'error': 'Patient profile not found'}), 404

    today = datetime.today().date()
    next_week = today + timedelta(days=7)
    base_filter = Appointment.patient_id == patient.id

    # Efficient count queries instead of loading all appointments into memory
    today_appointments_count = Appointment.query.filter(
        base_filter,
        Appointment.date == today
    ).count()

    pending_count = Appointment.query.filter(
        base_filter,
        Appointment.status.in_(ACTIVE_STATUSES)
    ).count()

    completed_count = Appointment.query.filter(
        base_filter,
        Appointment.status == 'completed'
    ).count()

    upcoming_appointments = Appointment.query.options(
        joinedload(Appointment.doctor)
    ).filter(
        base_filter,
        Appointment.date > today,
        Appointment.date <= next_week,
        Appointment.status.in_(ACTIVE_STATUSES)
    ).order_by(
        Appointment.date.asc(),
        Appointment.start_time.asc()
    ).all()

    appointments_preview = [{
        'id': appt.id,
        'doctor_name': appt.doctor.name if appt.doctor else 'N/A',
        'date': appt.date.strftime("%Y-%m-%d") if appt.date else None,
        'time': appt.start_time.strftime("%H:%M") if appt.start_time else None,
        'type': getattr(appt, 'type', None) or 'General',
        'status': appt.status
    } for appt in upcoming_appointments]

    result = {
        'patient': {
            'id': patient.id,
            'name': patient.name,
            'email': decrypt_text_or_original(patient.email)
        },
        'current_date': datetime.now().strftime("%A, %B %d, %Y"),
        'today_appointments_count': today_appointments_count,
        'pending_count': pending_count,
        'completed_count': completed_count,
        'upcoming_count': len(upcoming_appointments),
        'appointments': appointments_preview
    }

    return jsonify(result), 200


@patient_bp.route('/appointments', methods=['GET'])
@jwt_required()
def patient_appointments():
    user = get_current_user()
    if not user or user.role != 'patient':
        return jsonify({'error': 'Patient access required'}), 403

    patient = Patient.query.filter_by(uuid=user.id).first()
    if not patient:
        return jsonify({'error': 'Patient profile not found'}), 404

    today = datetime.now().date()
    inactive_statuses = ['completed', 'cancelled']

    upcoming = Appointment.query.filter(
        Appointment.patient_id == patient.id,
        Appointment.date >= today,
        Appointment.status.in_(ACTIVE_STATUSES)
    ).order_by(Appointment.date.asc()).all()

    past = Appointment.query.filter(
        Appointment.patient_id == patient.id,
        or_(
            Appointment.date < today,
            Appointment.status.in_(inactive_statuses)
        )
    ).order_by(Appointment.date.desc()).all()

    def format_appointment(a):
        treatment_obj = a.treatment
        prescription_list = []
        if treatment_obj:
            for med in treatment_obj.medications:
                prescription_list.append({
                    "medicine": med.medicine or "",
                    "dosage": med.dosage or "",
                    "frequency": med.frequency or "",
                    "duration": med.duration or "",
                })

        return {
            'id': a.id,
            'doctor_id': a.doctor_id,
            'doctor': {
                'name': a.doctor.name if a.doctor else None,
                'specialization': a.doctor.specialization if a.doctor else None,
            } if a.doctor else None,
            'date': a.date.strftime('%Y-%m-%d') if a.date else None,
            'time': a.start_time.strftime('%H:%M') if a.start_time else None,
            'status': a.status,
            'diagnosis': treatment_obj.diagnosis if treatment_obj else None,
            'prescription': prescription_list,
        }

    result = {
        'upcoming': [format_appointment(a) for a in upcoming],
        'past': [format_appointment(a) for a in past]
    }

    return jsonify(result), 200


@patient_bp.route('/doctors', methods=['GET'])
@jwt_required()
def search_doctors():
    """
    Search for doctors with filtering.

    Cache Strategy:
    - Cache for 10 minutes (MEDIUM TTL) - search results change moderately
    - Use stampede protection to prevent cache stampede
    - Cache key includes all search parameters for correctness
    NOTE: This caches SEARCH RESULTS, not patient-specific data.
          Patient-specific data (appointments, profile) should NOT be cached here.
    """
    user = get_current_user()
    if not user or user.role != 'patient':
        return jsonify({'error': 'Patient access required'}), 403

    search_query = request.args.get('search', '').strip()
    specialization_query = request.args.get('specialization', '').strip()
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)

    # Build cache key from search params
    import hashlib
    import json
    params_key = json.dumps({
        'search': search_query,
        'spec': specialization_query,
        'page': page,
        'per': per_page
    }, sort_keys=True)
    param_hash = hashlib.md5(params_key.encode()).hexdigest()[:8]
    cache_key = f"patient:doctors:search:{param_hash}"

    def fetch_doctors():
        query = Doctor.query.options(
            db.joinedload(Doctor.department)
        ).filter(Doctor.is_blacklisted == False)

        if search_query:
            search_term = f'%{search_query}%'
            query = query.outerjoin(Department, Doctor.department_id == Department.id).filter(
                or_(
                    Doctor.name.ilike(search_term),
                    Doctor.specialization.ilike(search_term),
                    Department.name.ilike(search_term)
                )
            )

        if specialization_query:
            query = query.filter(Doctor.specialization.ilike(f'%{specialization_query}%'))

        total = query.count()
        doctors = query.offset((page - 1) * per_page).limit(per_page).all()

        specializations_list = [
            spec[0]
            for spec in db.session.query(Doctor.specialization).filter(Doctor.is_blacklisted == False).distinct()
            if spec[0]
        ]

        return {
            'doctors': [{
                'id': d.id,
                'name': d.name,
                'specialization': d.specialization,
                'email': d.email,
                'phone': d.phone,
                'department_name': d.department.name if d.department else None,
                'experience': d.experience,
                'dr_consultation_fee': d.dr_consultation_fee,
                'consultation_fee': d.consultation_fee
            } for d in doctors],
            'specializations': specializations_list,
            'total': total,
            'page': page,
            'per_page': per_page
        }

    # Use cache_get_or_set with stampede protection
    result = cache_get_or_set(
        key=cache_key,
        fetch_func=fetch_doctors,
        ttl=CacheTTL.MEDIUM.value
    )

    if result is None:
        # Fallback to direct DB query if cache fails completely
        result = fetch_doctors()

    return jsonify(result), 200



@patient_bp.route('/doctors/<string:doctor_id>/slots', methods=['GET'])
@jwt_required()
def get_doctor_slots(doctor_id):
    user = get_current_user()
    if not user or user.role != 'patient':
        return jsonify({'error': 'Patient access required'}), 403

    date_str = request.args.get('date')
    if not date_str:
        return jsonify({'error': 'Missing date'}), 400

    try:
        appt_date = datetime.strptime(date_str, '%Y-%m-%d').date()
    except ValueError:
        return jsonify({'error': 'Invalid date format'}), 400

    if appt_date < date.today():
        return jsonify({'error': 'Cannot fetch slots for past date'}), 400

    # 1. Check doctor is available
    doctor = db.session.get(Doctor, doctor_id)
    if not doctor or not doctor.is_available or doctor.is_blacklisted:
        return jsonify({'slots': []}), 200

    # 2. Get availability blocks
    blocks = DoctorAvailability.query.filter_by(
        doctor_id=doctor_id,
        date=appt_date
    ).all()

    if not blocks:
        return jsonify({'slots': []}), 200

    # 2. Generate candidate slots
    candidate_slots = set()
    for block in blocks:
        start = datetime.combine(appt_date, block.start_time)
        end = datetime.combine(appt_date, block.end_time)
        duration = block.slot_duration or 30

        current = start
        while current + timedelta(minutes=duration) <= end:
            # Skip break time
            if block.break_start and block.break_end:
                break_start = datetime.combine(appt_date, block.break_start)
                break_end = datetime.combine(appt_date, block.break_end)
                if break_start <= current < break_end:
                    current += timedelta(minutes=duration)
                    continue

            candidate_slots.add(current.time())
            current += timedelta(minutes=duration)

    # 3. Fetch already booked appointments
    existing_appointments = Appointment.query.filter(
        Appointment.doctor_id == doctor_id,
        Appointment.date == appt_date,
        Appointment.status.in_(ACTIVE_STATUSES)
    ).all()

    booked_times = {a.start_time for a in existing_appointments if a.start_time}

    # 4. Remove booked + past times + enforce minimum lead time
    now = datetime.now()
    min_lead_time = now + timedelta(minutes=30)  # Must book at least 30 min in advance
    is_today = appt_date == now.date()
    valid_slots = []

    for slot_time in candidate_slots:
        slot_datetime = datetime.combine(appt_date, slot_time)

        if slot_time in booked_times:
            continue

        if slot_datetime <= now:
            continue

        if is_today and slot_datetime < min_lead_time:
            continue

        valid_slots.append(slot_time.strftime('%H:%M'))

    return jsonify({
        'slots': sorted(valid_slots),
        'booked_slots_hidden': True,
        'message': 'Unavailable slots are hidden',
        'is_fully_booked': len(valid_slots) == 0,
    }), 200


@patient_bp.route('/appointments/suggest-doctor', methods=['POST'])
@jwt_required()
def suggest_doctor_for_issue():
    user = get_current_user()
    if not user or user.role != 'patient':
        return jsonify({'error': 'Patient access required'}), 403

    data = request.get_json() or {}
    issue = (data.get('issue') or '').strip()

    if len(issue) < 10:
        return jsonify({'error': 'Please describe the issue in at least 10 characters'}), 400

    doctors = Doctor.query.options(
        joinedload(Doctor.department)
    ).filter(
        Doctor.is_available == True,
        Doctor.is_blacklisted == False
    ).all()

    if not doctors:
        return jsonify({'error': 'No doctors are currently available'}), 404

    ranked = _rank_doctors_by_issue(issue, doctors)

    if not ranked:
        return jsonify({'error': 'Could not process issue text. Please add more details.'}), 400

    top_score = ranked[0][1]
    second_score = ranked[1][1] if len(ranked) > 1 else 0.0
    scored_doctors = []

    for doctor, score in ranked[:5]:
        confidence = round(_calibrate_confidence(score, top_score, second_score) * 100, 2)
        scored_doctors.append({
            'id': doctor.id,
            'name': doctor.name,
            'specialization': doctor.specialization,
            'department_name': doctor.department.name if doctor.department else None,
            'experience': doctor.experience,
            'consultation_fee': doctor.consultation_fee,
            'nlp_confidence': confidence,
        })

    top_doctor = scored_doctors[0] if scored_doctors else None

    return jsonify({
        'issue': issue,
        'suggested_specialization': top_doctor.get('specialization') if top_doctor else None,
        'confidence': round(_calibrate_confidence(top_score, top_score, second_score) * 100, 2),
        'top_doctor': top_doctor,
        'suggested_doctors': scored_doctors,
        'recommendation_note': 'NLP suggestion based on symptoms. This is not a medical diagnosis.'
    }), 200


# ── Mutation endpoints (with cache invalidation) ──────────────────────────

@patient_bp.route('/appointments/create-payment-order', methods=['POST'])
@jwt_required()
def create_payment_order():
    user = get_current_user()
    if not user or user.role != 'patient':
        return jsonify({'error': 'Patient access required'}), 403

    patient = Patient.query.filter_by(uuid=user.id).first()
    if not patient:
        return jsonify({'error': 'Patient profile not found'}), 404

    data = request.get_json()
    doctor_id = data.get('doctor_id')
    preferred_doctor_id = doctor_id
    specialization = (data.get('specialization') or '').strip()
    date_str = data.get('appointment_date')
    time_str = data.get('appointment_time')
    reason = data.get('reason', '').strip()

    if not all([doctor_id, date_str, time_str]):
        return jsonify({'error': 'Doctor, date and time are required'}), 400

    doctor = db.session.get(Doctor, doctor_id) if doctor_id else None
    if not doctor and not specialization:
        return jsonify({'error': 'Doctor not found. Provide doctor_id or specialization'}), 404

    if not reason:
        return jsonify({'error': 'Appointment reason is required'}), 400

    if doctor and not doctor.is_available:
        return jsonify({'error': 'Doctor is currently unavailable'}), 400

    if doctor and doctor.is_blacklisted:
        return jsonify({'error': 'Doctor is not accepting appointments'}), 400

    try:
        appt_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        appt_time = datetime.strptime(time_str, '%H:%M').time()
    except ValueError:
        return jsonify({'error': 'Invalid date or time format'}), 400

    now = datetime.now()
    min_lead_time = timedelta(minutes=30)

    if datetime.combine(appt_date, appt_time) < now:
        return jsonify({'error': 'Cannot book an appointment in the past'}), 400

    if appt_date == now.date() and datetime.combine(appt_date, appt_time) < now + min_lead_time:
        return jsonify({'error': f'Appointments must be booked at least 30 minutes in advance'}), 400

    selected_doctor_id = doctor_id
    block = None

    if selected_doctor_id:
        block = DoctorAvailability.query.filter(
            DoctorAvailability.doctor_id == selected_doctor_id,
            DoctorAvailability.date == appt_date,
            DoctorAvailability.start_time <= appt_time,
            DoctorAvailability.end_time >= appt_time
        ).first()

    if not selected_doctor_id or not block:
        if not specialization:
            return jsonify({'error': 'Doctor is not available at this time'}), 400
        best = find_best_doctor_by_workload(specialization, appt_date, appt_time, exclude_doctor_id=preferred_doctor_id)
        if not best:
            return jsonify({'error': 'No available doctor for this specialization and slot'}), 409
        selected_doctor_id = best['doctor_id']
        doctor = db.session.get(Doctor, selected_doctor_id)
        block = DoctorAvailability.query.filter(
            DoctorAvailability.doctor_id == selected_doctor_id,
            DoctorAvailability.date == appt_date,
            DoctorAvailability.start_time <= appt_time,
            DoctorAvailability.end_time >= appt_time
        ).first()
        if not block:
            return jsonify({'error': 'No available doctor for this slot'}), 409

    # Check if the slot falls during a break
    if not _slot_matches_availability(block, appt_date, appt_time):
        return jsonify({'error': 'Selected slot is invalid for this availability window'}), 400

    if block.break_start and block.break_end:
        if block.break_start <= appt_time < block.break_end:
            return jsonify({'error': 'This time falls during the doctor\'s break'}), 400

    # Check for existing bookings on this slot
    clash = Appointment.query.filter(
        Appointment.doctor_id == selected_doctor_id,
        Appointment.date == appt_date,
        Appointment.start_time == appt_time,
        Appointment.status.in_(ACTIVE_STATUSES)
    ).first()

    if clash:
        return jsonify({'error': 'This slot has just been booked. Please choose another time'}), 409

    # Create PaymentIntent record
    amount = doctor.consultation_fee * 100  # Razorpay uses paise

    intent = PaymentIntent(
        patient_id=patient.id,
        doctor_id=selected_doctor_id,
        appointment_date=appt_date,
        slot_time=appt_time.strftime('%H:%M'),
        amount=amount,
        reason=reason or None,
        status='pending'
    )

    try:
        db.session.add(intent)
        db.session.flush()  # Populate intent_uuid before Razorpay call

        # Create Razorpay order
        order = razorpay_client.order.create({
            'amount': intent.amount,
            'currency': 'INR',
            'receipt': intent.intent_uuid
        })

        intent.order_id = order['id']
        db.session.commit()

        return jsonify({
            'order_id': order['id'],
            'amount': intent.amount,
            'razorpay_key': os.getenv('RAZORPAY_KEY_ID'),
            'intent_uuid': intent.intent_uuid,
            'doctor_id': selected_doctor_id,
            'reassigned': bool(preferred_doctor_id and preferred_doctor_id != selected_doctor_id)
        }), 201
    except Exception as e:
        db.session.rollback()
        logger.exception("Failed to create payment order")
        return jsonify({'error': 'Failed to create payment order. Please try again.'}), 500


@patient_bp.route('/appointments/verify-payment', methods=['POST'])
@jwt_required()
def verify_payment():
    user = get_current_user()
    if not user or user.role != 'patient':
        return jsonify({'error': 'Patient access required'}), 403

    patient = Patient.query.filter_by(uuid=user.id).first()
    if not patient:
        return jsonify({'error': 'Patient profile not found'}), 404

    data = request.get_json()
    razorpay_order_id = data.get('razorpay_order_id')
    razorpay_payment_id = data.get('razorpay_payment_id')
    razorpay_signature = data.get('razorpay_signature')

    if not all([razorpay_order_id, razorpay_payment_id, razorpay_signature]):
        return jsonify({'error': 'Payment verification details are required'}), 400

    # Find the PaymentIntent by order_id
    intent = PaymentIntent.query.filter_by(order_id=razorpay_order_id).first()
    if not intent:
        return jsonify({'error': 'Payment order not found'}), 404

    if intent.patient_id != patient.id:
        return jsonify({'error': 'Forbidden'}), 403

    if intent.status == 'paid':
        return jsonify({'error': 'Payment has already been processed'}), 409

    # Verify Razorpay signature
    try:
        razorpay_client.utility.verify_payment_signature({
            'razorpay_order_id': razorpay_order_id,
            'razorpay_payment_id': razorpay_payment_id,
            'razorpay_signature': razorpay_signature
        })
    except razorpay.errors.SignatureVerificationError:
        intent.status = 'failed'
        db.session.commit()
        return jsonify({'error': 'Payment verification failed'}), 400

    appt_date = intent.appointment_date
    appt_time = datetime.strptime(intent.slot_time, '%H:%M').time()

    if not _acquire_slot_lock(intent.doctor_id, appt_date, appt_time):
        return jsonify({'error': 'This slot is being booked right now. Please retry.'}), 409

    # Re-check slot availability to prevent double booking
    try:
        clash = Appointment.query.filter(
            Appointment.doctor_id == intent.doctor_id,
            Appointment.date == appt_date,
            Appointment.start_time == appt_time,
            Appointment.status.in_(ACTIVE_STATUSES)
        ).with_for_update().first()

        if clash:
            intent.status = 'failed'
            db.session.commit()
            return jsonify({'error': 'This slot has just been booked. Please choose another time. Payment will be refunded.'}), 409

        # Look up availability block for slot duration
        block = DoctorAvailability.query.filter(
            DoctorAvailability.doctor_id == intent.doctor_id,
            DoctorAvailability.date == appt_date,
            DoctorAvailability.start_time <= appt_time,
            DoctorAvailability.end_time > appt_time
        ).first()

        duration = (block.slot_duration or 30) if block else 30
        end_time = (datetime.combine(appt_date, appt_time) + timedelta(minutes=duration)).time()

        doctor = db.session.get(Doctor, intent.doctor_id)

        # Mark payment as paid and store payment_id
        intent.status = 'paid'
        intent.payment_id = razorpay_payment_id

        # Create the appointment
        appointment = Appointment(
            doctor_id=intent.doctor_id,
            patient_id=intent.patient_id,
            date=appt_date,
            start_time=appt_time,
            end_time=end_time,
            status='booked',
            reason=intent.reason,
            consultation_fee=doctor.consultation_fee if doctor else intent.amount // 100
        )

        db.session.add(appointment)
        db.session.commit()

        invalidate_doctor_cache()
        invalidate_patient_cache()
        invalidate_availability_cache()
        cache_delete_pattern('public:*')

        # Send booking confirmation email
        from backend.tasks.reminder_tasks import send_booking_confirmation
        appointment_datetime = datetime.combine(appt_date, appt_time)
        send_booking_confirmation.delay(appointment.id)
        
        # Schedule 1-hour reminder
        from backend.tasks.reminder_tasks import schedule_1hr_reminder
        schedule_1hr_reminder(appointment.id, appointment_datetime)

        return jsonify({
            'message': 'Payment verified and appointment booked successfully!',
            'appointment_id': appointment.id
        }), 201
    except IntegrityError:
        db.session.rollback()
        intent.status = 'failed'
        db.session.commit()
        return jsonify({'error': 'This slot has just been booked. Please choose another time. Payment will be refunded.'}), 409
    except Exception as e:
        db.session.rollback()
        logger.exception("Failed to verify payment and book appointment")
        return jsonify({'error': 'Failed to process payment. Please try again.'}), 500
    finally:
        _release_slot_lock(intent.doctor_id, appt_date, appt_time)


@patient_bp.route('/appointments/<string:appointment_id>/cancel', methods=['POST'])
@jwt_required()
def cancel_patient_appointment(appointment_id):
    user = get_current_user()
    if not user or user.role != 'patient':
        return jsonify({'error': 'Patient access required'}), 403

    patient = Patient.query.filter_by(uuid=user.id).first()
    if not patient:
        return jsonify({'error': 'Patient profile not found'}), 404

    appointment = db.session.get(Appointment, appointment_id)
    if not appointment:
        return jsonify({'error': 'Appointment not found'}), 404

    if appointment.patient_id != patient.id:
        return jsonify({'error': 'Forbidden'}), 403

    if appointment.status not in CANCELLABLE_STATUSES:
        return jsonify({'error': f'Cannot cancel an appointment with status \'{appointment.status}\''}), 400

    appointment.status = 'cancelled'

    try:
        db.session.commit()
        invalidate_doctor_cache()
        invalidate_patient_cache()
        invalidate_availability_cache()
        cache_delete_pattern('public:*')
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        logger.exception("Failed to cancel appointment")
        return jsonify({'error': 'Failed to cancel appointment. Please try again.'}), 500


@patient_bp.route('/appointments/reschedule', methods=['POST'])
@jwt_required()
def reschedule_appointment():
    user = get_current_user()
    if not user or user.role != 'patient':
        return jsonify({'error': 'Patient access required'}), 403

    patient = Patient.query.filter_by(uuid=user.id).first()
    if not patient:
        return jsonify({'error': 'Patient profile not found'}), 404

    data = request.get_json()
    appointment_id = data.get('appointment_id')
    new_date_str = data.get('new_date')
    new_time_str = data.get('new_time')

    if not all([appointment_id, new_date_str, new_time_str]):
        return jsonify({'error': 'Please select a date and time'}), 400

    appointment = db.session.get(Appointment, appointment_id)
    if not appointment:
        return jsonify({'error': 'Appointment not found'}), 404

    if appointment.patient_id != patient.id:
        return jsonify({'error': 'Forbidden'}), 403

    try:
        new_date = datetime.strptime(new_date_str, '%Y-%m-%d').date()
        new_start_time = datetime.strptime(new_time_str, '%H:%M').time()
    except ValueError:
        return jsonify({'error': 'Invalid date or time'}), 400

    new_start_dt = datetime.combine(new_date, new_start_time)
    if new_start_dt < datetime.now():
        return jsonify({'error': 'Cannot reschedule to a past time'}), 400

    if new_date == datetime.now().date() and new_start_dt < datetime.now() + timedelta(minutes=30):
        return jsonify({'error': 'Rescheduled appointments must be at least 30 minutes in advance'}), 400

    doctor = db.session.get(Doctor, appointment.doctor_id)
    if not doctor or not doctor.is_available or doctor.is_blacklisted:
        return jsonify({'error': 'Doctor is not available for rescheduling'}), 400

    # Validate doctor availability block exists for the new date/time
    block = DoctorAvailability.query.filter(
        DoctorAvailability.doctor_id == appointment.doctor_id,
        DoctorAvailability.date == new_date,
        DoctorAvailability.start_time <= new_start_time,
        DoctorAvailability.end_time > new_start_time
    ).first()

    if not block:
        return jsonify({'error': 'Doctor is not available at this time'}), 400

    # Validate the slot does not fall during a break
    if not _slot_matches_availability(block, new_date, new_start_time):
        return jsonify({'error': 'Selected slot is invalid for this availability window'}), 400

    if block.break_start and block.break_end:
        if block.break_start <= new_start_time < block.break_end:
            return jsonify({'error': 'This time falls during the doctor\'s break'}), 400

    # Check for scheduling conflicts with other appointments
    clash = Appointment.query.filter(
        Appointment.doctor_id == appointment.doctor_id,
        Appointment.date == new_date,
        Appointment.start_time == new_start_time,
        Appointment.id != appointment.id,
        Appointment.status.in_(ACTIVE_STATUSES)
    ).first()

    if clash:
        return jsonify({'error': 'That slot is already booked. Please choose another time'}), 400

    duration = block.slot_duration or 30
    new_end_time = (new_start_dt + timedelta(minutes=duration)).time()

    appointment.date = new_date
    appointment.start_time = new_start_time
    appointment.end_time = new_end_time
    appointment.status = 'rescheduled'

    try:
        db.session.commit()
        invalidate_doctor_cache()
        invalidate_patient_cache()
        invalidate_availability_cache()
        cache_delete_pattern('public:*')
        return jsonify({'message': 'Appointment rescheduled successfully!'}), 200
    except Exception as e:
        db.session.rollback()
        logger.exception("Failed to reschedule appointment")
        return jsonify({'error': 'Failed to reschedule appointment. Please try again.'}), 500


# ── Detail / profile endpoints (not cached) ──────────────────────────────

@patient_bp.route('/appointments/<string:appointment_id>', methods=['GET'])
@jwt_required()
def get_patient_appointment_detail(appointment_id):
    user = get_current_user()
    if not user or user.role != 'patient':
        return jsonify({'error': 'Patient access required'}), 403

    patient = Patient.query.filter_by(uuid=user.id).first()
    if not patient:
        return jsonify({'error': 'Patient profile not found'}), 404

    appointment = db.session.get(Appointment, appointment_id)
    if not appointment:
        return jsonify({'error': 'Appointment not found'}), 404

    if appointment.patient_id != patient.id:
        return jsonify({'error': 'Forbidden'}), 403

    doctor = db.session.get(Doctor, appointment.doctor_id)
    treatment = Treatment.query.filter_by(appointment_id=appointment.id).first()
    medications = Medication.query.filter_by(treatment_id=treatment.id).all() if treatment else []

    result = {
        'id': appointment.id,
        'date': str(appointment.date),
        'start_time': str(appointment.start_time) if appointment.start_time else None,
        'end_time': str(appointment.end_time) if appointment.end_time else None,
        'status': appointment.status,
        'reason': appointment.reason,
        'doctor': {
            'name': doctor.name if doctor else 'N/A',
            'specialization': doctor.specialization if doctor else 'N/A',
            'department': doctor.department.name if doctor and doctor.department else 'N/A'
        },
        'treatment': None,
        'prescription': []
    }

    if treatment:
        result['treatment'] = {
            'diagnosis': treatment.diagnosis,
            'symptoms': treatment.symptoms,
            'severity': treatment.severity,
            'treatment_plan': treatment.treatment_plan,
            'notes': treatment.notes,
            'follow_up': treatment.follow_up
        }
        result['prescription'] = [
            {
                'medicine': med.medicine,
                'dosage': med.dosage,
                'frequency': med.frequency,
                'duration': med.duration
            }
            for med in medications
        ]

    return jsonify(result)


@patient_bp.route('/profile', methods=['GET'])
@jwt_required()
def get_patient_profile():
    user = get_current_user()
    if not user or user.role != 'patient':
        return jsonify({'error': 'Patient access required'}), 403

    patient = Patient.query.filter_by(uuid=user.id).first()
    if not patient:
        return jsonify({'error': 'Patient profile not found'}), 404

    decrypted = decrypt_patient_read_fields(patient)
    return jsonify({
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
    }), 200


@patient_bp.route('/profile', methods=['PUT'])
@jwt_required()
def update_patient_profile():
    user = get_current_user()
    if not user or user.role != 'patient':
        return jsonify({'error': 'Patient access required'}), 403

    patient = Patient.query.filter_by(uuid=user.id).first()
    if not patient:
        return jsonify({'error': 'Patient profile not found'}), 404

    data = request.get_json() or {}
    encrypted_data = encrypt_patient_write_fields(data)
    name = data.get('name', '').strip()
    if name:
        patient.name = name

    current_plain_email = decrypt_text_or_original(patient.email)
    new_email = (data.get('email') or '').strip().lower()
    if new_email and new_email != current_plain_email:
        existing = Patient.query.filter(
            Patient.id != patient.id
        ).first()
        email_taken = False
        while existing:
            if decrypt_text_or_original(existing.email) == new_email:
                email_taken = True
                break
            existing = None
        if email_taken:
            return jsonify({'error': 'Email is already in use by another patient'}), 409
        patient.email = encrypted_data.get('email')

    if 'phone' in encrypted_data:
        patient.phone = encrypted_data.get('phone')
    patient.gender = data.get('gender', patient.gender)
    patient.address = data.get('address', patient.address)
    patient.city = data.get('city', patient.city)
    patient.state = data.get('state', patient.state)
    patient.zipcode = data.get('zipcode', patient.zipcode)
    patient.blood_type = data.get('blood_type', patient.blood_type)
    patient.allergies = data.get('allergies', patient.allergies)
    if 'medical_summary' in encrypted_data:
        patient.medical_summary = encrypted_data.get('medical_summary')

    dob_str = data.get('dob')
    if dob_str:
        try:
            patient.dob = datetime.strptime(dob_str, "%Y-%m-%d").date()
        except ValueError:
            return jsonify({'error': 'Invalid date format for DOB'}), 400

    try:
        db.session.commit()
        return jsonify({'message': 'Profile updated successfully!'}), 200
    except Exception as e:
        db.session.rollback()
        logger.exception("Failed to update patient profile")
        return jsonify({'error': 'Failed to update profile. Please try again.'}), 500


# ── Export endpoints ──────────────────────────────────────────────────────

@patient_bp.route('/export/treatment-history', methods=['POST'])
@jwt_required()
def export_treatment_history():
    """Trigger an async CSV export of the patient's treatment history.

    Returns 202 with {"task_id": ..., "message": ...}.
    """
    from backend.tasks.export_tasks import export_patient_treatment_history

    user = get_current_user()
    if not user or user.role != 'patient':
        return jsonify({'error': 'Patient access required'}), 403

    patient = Patient.query.filter_by(uuid=user.id).first()
    if not patient:
        return jsonify({'error': 'Patient profile not found'}), 404

    task = export_patient_treatment_history.delay(patient.id)

    redis_client = getattr(current_app, 'redis_client', None)
    if redis_client:
        redis_client.setex(f"export:task_owner:{task.id}", 86400, patient.id)

    return jsonify({
        'task_id': task.id,
        'message': 'Export started. You will be notified when it is ready.',
    }), 202


@patient_bp.route('/export/status/<task_id>', methods=['GET'])
@jwt_required()
def export_status(task_id):
    """Check the status of a running export task.

    Returns the Celery task state, progress metadata, and result (if done).
    """
    from backend.extensions import celery

    user = get_current_user()
    if not user or user.role != 'patient':
        return jsonify({'error': 'Patient access required'}), 403

    if not task_id or not re.match(r'^[a-zA-Z0-9-]+$', task_id):
        return jsonify({'error': 'Invalid task id'}), 400

    patient = Patient.query.filter_by(uuid=user.id).first()
    if not patient:
        return jsonify({'error': 'Patient profile not found'}), 404

    redis_client = getattr(current_app, 'redis_client', None)
    if redis_client:
        owner = redis_client.get(f"export:task_owner:{task_id}")
        if owner and owner != patient.id:
            return jsonify({'error': 'Forbidden'}), 403

    result = celery.AsyncResult(task_id)

    response = {'task_id': task_id, 'state': result.state}

    if result.state == 'PROGRESS':
        response['progress'] = result.info  # {"current", "total", "percent"}
    elif result.state == 'SUCCESS':
        response['result'] = result.result  # {"file", "rows"}
    elif result.state == 'FAILURE':
        response['error'] = str(result.info)

    return jsonify(response), 200


@patient_bp.route('/export/download/<filename>', methods=['GET'])
@jwt_required()
def export_download(filename):
    """Download a completed export file.

    Only allows downloading CSV files from the configured export directory.
    """
    import os

    user = get_current_user()
    if not user or user.role != 'patient':
        return jsonify({'error': 'Patient access required'}), 403

    patient = Patient.query.filter_by(uuid=user.id).first()
    if not patient:
        return jsonify({'error': 'Patient profile not found'}), 404

    # Basic filename sanitation — prevent path traversal
    if '..' in filename or '/' in filename or '\\' in filename:
        return jsonify({'error': 'Invalid filename'}), 400

    if not filename.endswith('.csv'):
        return jsonify({'error': 'Only CSV exports can be downloaded'}), 400

    expected_prefix = f"treatment_history_{_safe_filename(patient.name).lower()}_"
    if not filename.startswith(expected_prefix):
        return jsonify({'error': 'Forbidden filename'}), 403

    export_dir = current_app.config.get('EXPORT_DIR', os.path.join('instance', 'exports'))
    filepath = os.path.join(export_dir, filename)

    if not os.path.isfile(filepath):
        return jsonify({'error': 'File not found'}), 404

    return send_from_directory(
        os.path.abspath(export_dir),
        filename,
        as_attachment=True,
        mimetype='text/csv',
    )


@patient_bp.route('/data/download', methods=['GET'])
@jwt_required()
def download_my_data():
    """Download patient's own complete data as CSV directly.
    
    This provides an immediate download instead of async task + email.
    """
    import csv
    import io

    user = get_current_user()
    if not user or user.role != 'patient':
        return jsonify({'error': 'Patient access required'}), 403

    patient = Patient.query.filter_by(uuid=user.id).first()
    if not patient:
        return jsonify({'error': 'Patient profile not found'}), 404

    output = io.StringIO()
    writer = csv.writer(output)
    
    writer.writerow(['=== MY PROFILE ==='])
    writer.writerow(['Field', 'Value'])
    writer.writerow(['Name', patient.name])
    writer.writerow(['Email', decrypt_text_or_original(patient.email)])
    writer.writerow(['Phone', decrypt_text_or_original(patient.phone)])
    writer.writerow(['Gender', patient.gender or ''])
    writer.writerow(['Date of Birth', patient.dob.isoformat() if patient.dob else ''])
    writer.writerow(['Age', patient.age or ''])
    writer.writerow(['Blood Type', patient.blood_type or ''])
    writer.writerow(['Address', patient.address or ''])
    writer.writerow(['City', patient.city or ''])
    writer.writerow(['State', patient.state or ''])
    writer.writerow(['Zipcode', patient.zipcode or ''])
    writer.writerow(['Allergies', patient.allergies or ''])
    writer.writerow(['Medical Summary', decrypt_text_or_original(patient.medical_summary) or ''])
    writer.writerow([])
    
    writer.writerow(['=== MY APPOINTMENTS ==='])
    writer.writerow(['Date', 'Time', 'Doctor', 'Specialization', 'Status', 'Reason', 'Consultation Fee'])
    
    appointments = (
        Appointment.query
        .filter_by(patient_id=patient.id)
        .options(
            db.joinedload(Appointment.doctor),
            db.joinedload(Appointment.treatment).joinedload(Treatment.medications)
        )
        .order_by(Appointment.date.desc())
        .all()
    )
    
    for appt in appointments:
        writer.writerow([
            appt.date.strftime('%Y-%m-%d') if appt.date else '',
            appt.start_time.strftime('%H:%M') if appt.start_time else '',
            appt.doctor.name if appt.doctor else '',
            appt.doctor.specialization if appt.doctor else '',
            appt.status or '',
            appt.reason or '',
            appt.consultation_fee or ''
        ])
    writer.writerow([])
    
    writer.writerow(['=== MY TREATMENTS & PRESCRIPTIONS ==='])
    writer.writerow(['Date', 'Doctor', 'Diagnosis', 'Symptoms', 'Severity', 'Treatment Plan', 'Medications', 'Follow-up'])
    
    for appt in appointments:
        if appt.treatment:
            treatment = appt.treatment
            meds = '; '.join(
                f"{m.medicine} ({m.dosage}, {m.frequency}, {m.duration})"
                for m in (treatment.medications or [])
            )
            writer.writerow([
                appt.date.strftime('%Y-%m-%d') if appt.date else '',
                appt.doctor.name if appt.doctor else '',
                treatment.diagnosis or '',
                treatment.symptoms or '',
                treatment.severity or '',
                treatment.treatment_plan or '',
                meds,
                treatment.follow_up or ''
            ])
    writer.writerow([])
    
    writer.writerow(['=== SUMMARY ==='])
    total_appts = len(appointments)
    completed = sum(1 for a in appointments if a.status == 'completed')
    cancelled = sum(1 for a in appointments if a.status == 'cancelled')
    writer.writerow(['Total Appointments', total_appts])
    writer.writerow(['Completed', completed])
    writer.writerow(['Cancelled', cancelled])
    writer.writerow(['Pending/Scheduled', total_appts - completed - cancelled])
    writer.writerow([])
    writer.writerow(['Report generated on:', datetime.now().strftime('%Y-%m-%d %H:%M:%S')])

    filename = f"my_data_{_safe_filename(patient.name)}_{date.today().strftime('%Y%m%d')}.csv"
    
    return (
        output.getvalue(),
        200,
        {
            'Content-Type': 'text/csv',
            'Content-Disposition': f'attachment; filename="{filename}"'
        }
    )
