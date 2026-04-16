import json
import time
from functools import wraps

from backend.extensions import db
from backend.models import AsyncTaskEvent


def log_task_event(task_name, status, details=None, retry_count=0, duration_ms=None):
    try:
        row = AsyncTaskEvent(
            task_name=task_name,
            status=status,
            retry_count=retry_count,
            duration_ms=duration_ms,
            details_json=json.dumps(details or {}, sort_keys=True),
        )
        db.session.add(row)
        db.session.commit()
    except Exception:
        db.session.rollback()


def instrument_task(task_name):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            started = time.perf_counter()
            log_task_event(task_name, 'started')
            try:
                result = func(*args, **kwargs)
                duration = int((time.perf_counter() - started) * 1000)
                log_task_event(task_name, 'success', duration_ms=duration)
                return result
            except Exception as exc:
                duration = int((time.perf_counter() - started) * 1000)
                log_task_event(task_name, 'error', details={'error': str(exc)}, duration_ms=duration)
                raise
        return wrapper
    return decorator
