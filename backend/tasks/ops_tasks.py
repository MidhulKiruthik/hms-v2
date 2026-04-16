import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime, timedelta
from urllib.parse import urlparse

from backend.extensions import celery
from backend.tasks.telemetry import instrument_task


def _as_bool_env(name, default='False'):
    return os.environ.get(name, default).strip().lower() in ('true', '1', 'yes', 'on')


def _resolve_sqlite_path():
    db_url = os.environ.get('DATABASE_URL', 'sqlite:///hospital.db')
    parsed = urlparse(db_url)
    if parsed.scheme != 'sqlite':
        return ''
    if parsed.path:
        return parsed.path
    return db_url.replace('sqlite:///', '', 1)


def _cleanup_old_backups(backup_dir, retention_hours, extension):
    removed = 0
    if retention_hours <= 0:
        return removed

    cutoff = datetime.utcnow().timestamp() - (retention_hours * 3600)
    for name in os.listdir(backup_dir):
        if not name.endswith(extension):
            continue
        path = os.path.join(backup_dir, name)
        try:
            if os.path.getmtime(path) < cutoff:
                os.remove(path)
                removed += 1
        except OSError:
            continue
    return removed


def _upload_file_to_s3(local_path, bucket, prefix, max_attempts=3):
    bucket_name = (bucket or '').strip()
    object_prefix = (prefix or '').strip().strip('/')
    attempts = max(1, int(max_attempts))

    if not bucket_name:
        return {'uploaded': False, 'error': 'S3_BACKUP_BUCKET is empty'}

    key = f"{object_prefix}/{os.path.basename(local_path)}" if object_prefix else os.path.basename(local_path)
    sse_mode = os.environ.get('SSE_MODE', '').strip()
    kms_key_arn = os.environ.get('KMS_KEY_ARN', '').strip()

    try:
        import boto3
        from botocore.config import Config
        from botocore.exceptions import BotoCoreError, ClientError
    except Exception as exc:
        return {
            'uploaded': False,
            'bucket': bucket_name,
            'key': key,
            'attempts': 0,
            'error': f'boto3 unavailable: {exc}',
        }

    client = boto3.client('s3', config=Config(retries={'max_attempts': attempts, 'mode': 'standard'}))
    extra_args = {}
    if sse_mode:
        extra_args['ServerSideEncryption'] = sse_mode
    if sse_mode == 'aws:kms' and kms_key_arn:
        extra_args['SSEKMSKeyId'] = kms_key_arn

    for attempt in range(1, attempts + 1):
        try:
            client.upload_file(local_path, bucket_name, key, ExtraArgs=extra_args or None)
            return {
                'uploaded': True,
                'bucket': bucket_name,
                'key': key,
                'attempts': attempt,
                'sse_mode': sse_mode,
                'kms_key_arn': kms_key_arn if sse_mode == 'aws:kms' else '',
            }
        except (BotoCoreError, ClientError, OSError) as exc:
            if attempt == attempts:
                return {
                    'uploaded': False,
                    'bucket': bucket_name,
                    'key': key,
                    'attempts': attempt,
                    'error': str(exc),
                }

    return {'uploaded': False, 'bucket': bucket_name, 'key': key, 'attempts': attempts, 'error': 'unknown upload failure'}


@celery.task(name='backend.tasks.ops_tasks.run_backup')
@instrument_task('run_backup')
def run_backup():
    db_url = os.environ.get('DATABASE_URL', 'sqlite:///hospital.db').strip()
    parsed = urlparse(db_url)
    backup_dir = os.environ.get('BACKUP_DIR', os.path.join('instance', 'backups'))
    retention_hours = int(os.environ.get('BACKUP_RETENTION_HOURS', '48'))
    s3_upload_enabled = _as_bool_env('S3_BACKUP_UPLOAD_ENABLED', 'True')
    s3_bucket = os.environ.get('S3_BACKUP_BUCKET', '').strip()
    s3_prefix = os.environ.get('S3_BACKUP_PREFIX', 'backups').strip()
    s3_upload_attempts = int(os.environ.get('S3_UPLOAD_MAX_ATTEMPTS', '3'))

    os.makedirs(backup_dir, exist_ok=True)

    def maybe_upload(path):
        if not s3_upload_enabled:
            return {'uploaded': False, 'skipped': True, 'reason': 'S3_BACKUP_UPLOAD_ENABLED is False'}
        return _upload_file_to_s3(path, s3_bucket, s3_prefix, s3_upload_attempts)

    if parsed.scheme == 'sqlite':
        source = _resolve_sqlite_path()
        if not source:
            return {'status': 'error', 'message': 'Unable to resolve SQLite path'}
        if not os.path.exists(source):
            return {'status': 'error', 'message': f'Database source not found: {source}'}

        backup_name = f"hospital_backup_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.db"
        target = os.path.join(backup_dir, backup_name)
        shutil.copy2(source, target)

        digest = hashlib.sha256()
        with open(target, 'rb') as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b''):
                digest.update(chunk)

        removed = _cleanup_old_backups(backup_dir, retention_hours, '.db')
        s3_upload = maybe_upload(target)
        return {
            'status': 'ok',
            'backup': backup_name,
            'sha256': digest.hexdigest(),
            'source': source,
            'backup_dir': backup_dir,
            'retention_hours': retention_hours,
            'removed_old_backups': removed,
            's3_upload': s3_upload,
            'at': datetime.utcnow().isoformat(),
        }

    if parsed.scheme.startswith('postgres'):
        backup_name = f"hospital_backup_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.sql"
        target = os.path.join(backup_dir, backup_name)
        command = [
            'pg_dump',
            db_url,
            '--no-owner',
            '--no-privileges',
            '--format=plain',
            '--file',
            target,
        ]
        try:
            subprocess.run(command, check=True, capture_output=True)
        except FileNotFoundError:
            return {'status': 'error', 'message': 'pg_dump not found. Install PostgreSQL client tools.'}
        except subprocess.CalledProcessError as exc:
            stderr = (exc.stderr or b'').decode('utf-8', errors='ignore')
            return {'status': 'error', 'message': f'pg_dump failed: {stderr.strip() or exc}'}

        digest = hashlib.sha256()
        with open(target, 'rb') as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b''):
                digest.update(chunk)

        removed = _cleanup_old_backups(backup_dir, retention_hours, '.sql')
        s3_upload = maybe_upload(target)
        return {
            'status': 'ok',
            'backup': backup_name,
            'sha256': digest.hexdigest(),
            'source': 'postgres',
            'backup_dir': backup_dir,
            'retention_hours': retention_hours,
            'removed_old_backups': removed,
            's3_upload': s3_upload,
            'at': datetime.utcnow().isoformat(),
        }

    return {'status': 'error', 'message': f'Unsupported DATABASE_URL scheme: {parsed.scheme}'}


@celery.task(name='backend.tasks.ops_tasks.run_dr_drill')
@instrument_task('run_dr_drill')
def run_dr_drill():
    backup_result = run_backup()
    report = {
        'started_at': datetime.utcnow().isoformat(),
        'backup_result': backup_result,
        'status': 'ok' if backup_result.get('status') == 'ok' else 'error',
    }
    report['finished_at'] = datetime.utcnow().isoformat()
    return report


@celery.task(name='backend.tasks.ops_tasks.snapshot_workload_metrics')
@instrument_task('snapshot_workload_metrics')
def snapshot_workload_metrics():
    from backend.models import Doctor, WorkloadMetric
    from backend.utils.scheduler import compute_workload_score

    doctors = Doctor.query.filter_by(is_available=True, is_blacklisted=False).all()
    count = 0
    for doctor in doctors:
        workload = compute_workload_score(doctor.id)
        row = WorkloadMetric(
            doctor_id=doctor.id,
            score=workload.get('score', 0.0),
            queue_length=workload.get('queue_now', 0),
            completed_today=workload.get('completed_today', 0),
            cancelled_today=workload.get('cancelled_today', 0),
        )
        from backend.extensions import db
        db.session.add(row)
        count += 1
    from backend.extensions import db
    db.session.commit()
    return {'status': 'ok', 'snapshots': count, 'at': datetime.utcnow().isoformat()}


@celery.task(name='backend.tasks.ops_tasks.update_all_forecasts')
@instrument_task('update_all_forecasts')
def update_all_forecasts():
    import redis as redis_lib
    from backend.extensions import db
    from backend.models import Doctor, ForecastHistory
    from backend.utils.forecaster import forecast_workload, forecast_patient_demand

    redis_client = redis_lib.from_url(os.environ.get('CELERY_RESULT_BACKEND', 'redis://localhost:6379/1'))

    demand = forecast_patient_demand(horizon_hours=4)
    redis_client.setex('forecast:demand', 120, json.dumps(demand))

    hospital_forecast = forecast_workload(doctor_id=None, horizon_minutes=120)
    redis_client.setex('forecast:hospital', 120, json.dumps(hospital_forecast))
    db.session.add(ForecastHistory(
        scope='hospital',
        scope_id=None,
        selected_model=str(hospital_forecast.get('selected_model', 'baseline')),
        effective_model=str(hospital_forecast.get('effective_model', '')),
        horizon_minutes=int(hospital_forecast.get('horizon_minutes', 120)),
        peak_predicted=float(hospital_forecast.get('peak_predicted', 0.0)),
        avg_predicted=float(hospital_forecast.get('avg_predicted', 0.0)),
        overload_expected=bool(hospital_forecast.get('overload_expected', False)),
        mae=hospital_forecast.get('mae'),
        rmse=hospital_forecast.get('rmse'),
        payload_json=json.dumps(hospital_forecast, sort_keys=True),
    ))

    doctors = Doctor.query.filter_by(is_available=True, is_blacklisted=False).all()
    for doctor in doctors:
        forecast = forecast_workload(doctor.id, horizon_minutes=120)
        redis_client.setex(f'forecast:doctor:{doctor.id}', 120, json.dumps(forecast))
        db.session.add(ForecastHistory(
            scope='doctor',
            scope_id=doctor.id,
            selected_model=str(forecast.get('selected_model', 'baseline')),
            effective_model=str(forecast.get('effective_model', '')),
            horizon_minutes=int(forecast.get('horizon_minutes', 120)),
            peak_predicted=float(forecast.get('peak_predicted', 0.0)),
            avg_predicted=float(forecast.get('avg_predicted', 0.0)),
            overload_expected=bool(forecast.get('overload_expected', False)),
            mae=forecast.get('mae'),
            rmse=forecast.get('rmse'),
            payload_json=json.dumps(forecast, sort_keys=True),
        ))

    db.session.commit()
    return {'status': 'ok', 'doctors_updated': len(doctors)}
