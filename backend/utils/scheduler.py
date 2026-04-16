from datetime import datetime, timedelta, date

from backend.extensions import db
from backend.models import Doctor, Appointment, DoctorAvailability


OVERLOAD_THRESHOLD = 0.85


def compute_workload_score(doctor_id, target_date=None):
    if target_date is None:
        target_date = date.today()

    doctor = db.session.get(Doctor, doctor_id)
    if not doctor or not doctor.is_available or doctor.is_blacklisted:
        return {'score': 1.0, 'available': False, 'overloaded': True, 'components': {}}

    max_per_day = 40

    booked = Appointment.query.filter(
        Appointment.doctor_id == doctor_id,
        Appointment.date == target_date,
        Appointment.status.in_(['booked', 'rescheduled', 'scheduled']),
    ).count()
    completed = Appointment.query.filter(
        Appointment.doctor_id == doctor_id,
        Appointment.date == target_date,
        Appointment.status == 'completed',
    ).count()
    cancelled = Appointment.query.filter(
        Appointment.doctor_id == doctor_id,
        Appointment.date == target_date,
        Appointment.status == 'cancelled',
    ).count()

    total = booked + completed + cancelled
    appointment_ratio = min((booked + completed) / max_per_day, 1.0)

    now = datetime.now()
    near = now + timedelta(hours=2)
    queue_now = Appointment.query.filter(
        Appointment.doctor_id == doctor_id,
        Appointment.date >= now.date(),
        Appointment.status.in_(['booked', 'rescheduled', 'scheduled']),
    ).all()
    queue_now = sum(
        1
        for item in queue_now
        if item.date and item.start_time and datetime.combine(item.date, item.start_time) >= now and datetime.combine(item.date, item.start_time) <= near
    )
    avg_consult_pressure = min(queue_now / 12, 1.0)
    cancel_rate = cancelled / max(total, 1)
    cancellation_penalty = min(cancel_rate * 2, 1.0)
    queue_pressure = min(booked / max_per_day, 1.0)

    score = (
        0.40 * appointment_ratio
        + 0.30 * avg_consult_pressure
        + 0.20 * cancellation_penalty
        + 0.10 * queue_pressure
    )

    return {
        'score': round(score, 4),
        'available': True,
        'overloaded': score >= OVERLOAD_THRESHOLD,
        'booked_today': booked,
        'completed_today': completed,
        'cancelled_today': cancelled,
        'queue_now': queue_now,
        'max_per_day': max_per_day,
        'components': {
            'appointment_ratio': round(appointment_ratio, 4),
            'consult_pressure': round(avg_consult_pressure, 4),
            'cancellation_penalty': round(cancellation_penalty, 4),
            'queue_pressure': round(queue_pressure, 4),
        },
    }


def _doctor_available_for_slot(doctor_id, appt_date, appt_time):
    block = DoctorAvailability.query.filter(
        DoctorAvailability.doctor_id == doctor_id,
        DoctorAvailability.date == appt_date,
        DoctorAvailability.start_time <= appt_time,
        DoctorAvailability.end_time > appt_time,
    ).first()
    if not block:
        return False
    if block.break_start and block.break_end and block.break_start <= appt_time < block.break_end:
        return False
    return True


def find_best_doctor_by_workload(specialization, appt_date, appt_time, exclude_doctor_id=None):
    query = Doctor.query.filter(
        Doctor.specialization == specialization,
        Doctor.is_available == True,
        Doctor.is_blacklisted == False,
    )
    doctors = query.all()
    if exclude_doctor_id:
        doctors = [item for item in doctors if item.id != exclude_doctor_id]

    candidates = []
    for doctor in doctors:
        if not _doctor_available_for_slot(doctor.id, appt_date, appt_time):
            continue
        clash = Appointment.query.filter(
            Appointment.doctor_id == doctor.id,
            Appointment.date == appt_date,
            Appointment.start_time == appt_time,
            Appointment.status.in_(['scheduled', 'booked', 'rescheduled']),
        ).first()
        if clash:
            continue
        workload = compute_workload_score(doctor.id, appt_date)
        if workload['overloaded']:
            continue
        candidates.append((doctor, workload))

    if not candidates:
        return None

    candidates.sort(key=lambda item: item[1]['score'])
    selected, workload = candidates[0]
    return {
        'doctor_id': selected.id,
        'doctor_name': selected.name,
        'score': workload['score'],
        'workload_details': workload,
    }
