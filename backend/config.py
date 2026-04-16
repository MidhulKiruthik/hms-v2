import os
from datetime import timedelta

def _env(key, default=''):
    return os.environ.get(key, default)

class Config:
    APP_NAME = _env('APP_NAME', 'HMS')
    SECRET_KEY = _env('SECRET_KEY', 'dev-secret-key-change-in-production')
    SQLALCHEMY_DATABASE_URI = _env('DATABASE_URL', 'sqlite:///hospital.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    JWT_SECRET_KEY = _env('JWT_SECRET_KEY', 'dev-jwt-secret-change-in-production')
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=int(_env('JWT_ACCESS_TOKEN_EXPIRES_MINUTES', '15')))
    REFRESH_TOKEN_EXPIRATION_DAYS = int(_env('REFRESH_TOKEN_EXPIRATION_DAYS', '7'))
    LOGIN_MAX_FAILED_ATTEMPTS = int(_env('LOGIN_MAX_FAILED_ATTEMPTS', '5'))
    LOGIN_LOCKOUT_MINUTES = int(_env('LOGIN_LOCKOUT_MINUTES', '15'))

    REDIS_HOST = _env("REDIS_HOST", "localhost")
    REDIS_PORT = int(_env("REDIS_PORT", "6379"))
    REDIS_DB = int(_env("REDIS_DB", "0"))
    REDIS_CACHE_EXPIRE = 300

    CELERY_BROKER_URL = _env("CELERY_BROKER_URL", "redis://localhost:6379/1")
    CELERY_RESULT_BACKEND = _env("CELERY_RESULT_BACKEND", "redis://localhost:6379/1")

    MAIL_SERVER = _env("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT = int(_env("MAIL_PORT", "587"))
    MAIL_USE_TLS = _env("MAIL_USE_TLS", "true").lower() in ("true", "1", "yes")
    MAIL_USERNAME = _env("MAIL_USERNAME", "")
    MAIL_PASSWORD = _env("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER = _env("MAIL_DEFAULT_SENDER", "noreply@hospital.local")

    GCHAT_WEBHOOK_URL = _env("GCHAT_WEBHOOK_URL", "")

    SMS_ACCOUNT_SID = _env("SMS_ACCOUNT_SID", "")
    SMS_AUTH_TOKEN = _env("SMS_AUTH_TOKEN", "")
    SMS_FROM_NUMBER = _env("SMS_FROM_NUMBER", "")

    EXPORT_DIR = _env("EXPORT_DIR", os.path.join("instance", "exports"))
    REPORT_DIR = _env("REPORT_DIR", os.path.join("instance", "reports"))
    BACKUP_DIR = _env("BACKUP_DIR", os.path.join("instance", "backups"))
    BACKUP_RETENTION_HOURS = int(_env("BACKUP_RETENTION_HOURS", "48"))
    S3_BACKUP_UPLOAD_ENABLED = _env("S3_BACKUP_UPLOAD_ENABLED", "false").lower() in ("true", "1", "yes")
    S3_BACKUP_BUCKET = _env("S3_BACKUP_BUCKET", "")
    S3_BACKUP_PREFIX = _env("S3_BACKUP_PREFIX", "backups")
    S3_UPLOAD_MAX_ATTEMPTS = int(_env("S3_UPLOAD_MAX_ATTEMPTS", "3"))

    ENABLE_TRANSFORMER_SUMMARIZATION = _env("ENABLE_TRANSFORMER_SUMMARIZATION", "false").lower() in ("true", "1", "yes")
    TRANSFORMER_MODEL_NAME = _env("TRANSFORMER_MODEL_NAME", "sshleifer/distilbart-cnn-12-6")
    FORECAST_MODEL = _env("FORECAST_MODEL", "baseline")
