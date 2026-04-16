from functools import wraps
from flask import jsonify, request
from flask_jwt_extended import get_jwt_identity, get_jwt
from ..models import db, User
from ..utils.security import log_security_event, write_audit


def get_current_user():
    """Get the current user from JWT identity."""
    user_id = get_jwt_identity()
    if not user_id:
        return None
    return db.session.get(User, user_id)


def role_required(*roles):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            user = get_current_user()
            if not user:
                return jsonify({'error': 'Unauthorized'}), 401

            claims = get_jwt() or {}
            token_version = claims.get('token_version')
            if token_version is not None and token_version != (user.token_version or 0):
                return jsonify({'error': 'Token revoked'}), 401

            if user.role not in roles:
                try:
                    log_security_event(
                        'authorization_denied',
                        severity='high',
                        details={'required_roles': list(roles), 'actual_role': user.role},
                        user_id=user.id,
                    )
                    write_audit(
                        'authorization_denied',
                        'user',
                        user.id,
                        {'required_roles': list(roles), 'actual_role': user.role, 'path': request.path},
                        user.id,
                    )
                except Exception:
                    pass
                return jsonify({'error': 'Insufficient permissions'}), 403

            request.current_user_id = user.id
            return func(*args, **kwargs)

        return wrapper
    return decorator
