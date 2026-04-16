"""
Public API routes with simplified caching.
"""

from flask import Blueprint, request, jsonify
from ...models import db, Doctor, Department
from ...utils.redis_cache import (
    cache_get_or_set,
    CacheKeys,
    CacheTTL,
)

public_bp = Blueprint('api_public', __name__)


@public_bp.route('/departments', methods=['GET'])
def get_public_departments():
    """Get all departments (public endpoint)."""
    def fetch_departments():
        departments = Department.query.all()
        return [{'id': d.id, 'name': d.name} for d in departments]

    result = cache_get_or_set(
        key=CacheKeys.PUBLIC_DEPARTMENTS,
        fetch_func=fetch_departments,
        ttl=CacheTTL.LONG.value
    )

    if result is None:
        result = fetch_departments()

    return jsonify(result or []), 200


@public_bp.route('/specializations', methods=['GET'])
def get_public_specializations():
    """Get all specializations filtered by department (public endpoint)."""
    department_id = request.args.get('department_id', 'all')
    cache_key = f"public:specializations:{department_id}" if department_id != 'all' else CacheKeys.PUBLIC_SPECIALIZATIONS

    def fetch_specializations():
        query = db.session.query(Doctor.specialization).filter(
            Doctor.is_blacklisted == False
        )
        if department_id != 'all':
            query = query.filter(Doctor.department_id == department_id)
        return [s[0] for s in query.distinct().all() if s[0]]

    result = cache_get_or_set(
        key=cache_key,
        fetch_func=fetch_specializations,
        ttl=CacheTTL.LONG.value
    )

    if result is None:
        result = fetch_specializations()

    return jsonify(result or []), 200


@public_bp.route('/doctors', methods=['GET'])
def get_public_doctors():
    """Get doctors filtered by department (public endpoint)."""
    department_id = request.args.get('department_id', 'all')
    cache_key = f"public:doctors:{department_id}" if department_id != 'all' else CacheKeys.PUBLIC_DOCTORS

    def fetch_doctors():
        query = Doctor.query.filter(Doctor.is_blacklisted == False)
        if department_id != 'all':
            query = query.filter(Doctor.department_id == department_id)

        doctors = query.all()
        return [
            {
                'id': d.id,
                'name': d.name,
                'specialization': d.specialization,
                'department_id': d.department_id,
                'experience_years': d.experience,
                'consultation_fee': d.consultation_fee
            }
            for d in doctors
        ]

    result = cache_get_or_set(
        key=cache_key,
        fetch_func=fetch_doctors,
        ttl=CacheTTL.LONG.value
    )

    if result is None:
        result = fetch_doctors()

    return jsonify(result or []), 200
