import os
import logging
import time
from datetime import datetime
from flask import Flask, redirect, request, jsonify, g
from flasgger import Swagger
from backend.config import Config
from werkzeug.security import generate_password_hash
from backend.extensions import jwt, migrate, db
import redis
from sqlalchemy import text
from sqlalchemy import inspect
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity

from backend.utils.security import log_security_event, write_audit
from backend.utils.audit_hooks import register_audit_hooks

logger = logging.getLogger(__name__)

HTTP_REQUESTS_TOTAL = Counter(
    'hospital_http_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status_code'],
)

HTTP_REQUEST_LATENCY_SECONDS = Histogram(
    'hospital_http_request_latency_seconds',
    'HTTP request latency in seconds',
    ['method', 'endpoint'],
)

HTTP_ERRORS_TOTAL = Counter(
    'hospital_http_errors_total',
    'Total HTTP error responses',
    ['status_code', 'endpoint'],
)

DB_UP_GAUGE = Gauge(
    'hospital_db_up',
    'Database connectivity status (1=up,0=down)',
)

REDIS_UP_GAUGE = Gauge(
    'hospital_redis_up',
    'Redis connectivity status (1=up,0=down)',
)


def check_schema():
    inspector = inspect(db.engine)
    columns = [col['name'] for col in inspector.get_columns('user')]
    required = ['token_version', 'failed_login_attempts']

    for col in required:
        if col not in columns:
            raise RuntimeError(f"Missing column: {col}. Run migrations.")

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    register_audit_hooks()

    ALLOWED_ORIGINS = os.environ.get(
        'CORS_ALLOWED_ORIGINS',
        'http://localhost:3000,http://localhost:5000'
    ).split(',')

    @app.before_request
    def _request_timer_start():
        g._request_started_at = time.perf_counter()

    @app.after_request
    def add_cors_headers(response):
        origin = request.headers.get('Origin', '')
        if origin in ALLOWED_ORIGINS:
            response.headers['Access-Control-Allow-Origin'] = origin
            response.headers['Access-Control-Allow-Credentials'] = 'true'
        response.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, DELETE, OPTIONS'
        response.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization'
        response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate, private'
        response.headers['Pragma'] = 'no-cache'
        response.headers['Expires'] = '0'

        endpoint = request.endpoint or 'unknown'
        method = request.method
        status_code = str(response.status_code)
        started = getattr(g, '_request_started_at', None)
        if started is not None:
            elapsed = max(time.perf_counter() - started, 0.0)
            HTTP_REQUEST_LATENCY_SECONDS.labels(method=method, endpoint=endpoint).observe(elapsed)
        HTTP_REQUESTS_TOTAL.labels(method=method, endpoint=endpoint, status_code=status_code).inc()

        if response.status_code >= 400:
            HTTP_ERRORS_TOTAL.labels(status_code=status_code, endpoint=endpoint).inc()

        if response.status_code == 403 and request.path.startswith('/api'):
            current_user_id = None
            try:
                verify_jwt_in_request(optional=True)
                current_user_id = get_jwt_identity()
            except Exception:
                pass
            try:
                log_security_event(
                    'authorization_denied',
                    severity='high',
                    details={'path': request.path, 'method': request.method},
                    user_id=current_user_id,
                )
                write_audit(
                    'authorization_denied',
                    'request',
                    request.path,
                    {'method': request.method},
                    current_user_id,
                )
            except Exception:
                pass

        return response

    @app.route('/api/<path:subpath>', methods=['OPTIONS'])
    def handle_options(subpath):
        return '', 204

    jwt.init_app(app)

    db.init_app(app)
    migrate.init_app(app, db)
    import backend.extensions as extensions
    extensions.redis_client = redis.Redis(
        host=app.config["REDIS_HOST"],
        port=app.config["REDIS_PORT"],
        db=app.config["REDIS_DB"],
        decode_responses=True
    )

    app.redis_client = extensions.redis_client

    basedir = os.path.abspath(os.path.dirname(__file__))
    root_path = os.path.dirname(basedir)
    swagger_file_path = os.path.join(root_path, 'api.yaml')

    template = {
        "swagger": "2.0",
        "info": {
            "title": "Hospital Management System API",
            "version": "1.0.0",
            "description": "API documentation for the Hospital Management System"
        }
    }

    Swagger(app, template=template, template_file=swagger_file_path)

    if app.config.get('SQLALCHEMY_CREATE_TABLES', False):
        with app.app_context():
            db.create_all()

    @app.cli.command('init-admin')
    def init_admin():
        from backend.models import User, Admin

        admin = User.query.filter_by(role='admin').first()
        if admin:
            logger.info('Admin user already exists; nothing to initialize.')
            return

        default_admin_password = os.environ.get('ADMIN_DEFAULT_PASSWORD', 'Admin@123')
        admin = User(
            username='admin',
            password=generate_password_hash(default_admin_password),
            role='admin',
            token_version=0
        )
        db.session.add(admin)
        db.session.flush()

        admin_profile = Admin(uuid=admin.id, name='Super Admin')
        db.session.add(admin_profile)
        db.session.commit()
        logger.info('Admin user initialized successfully.')

    @app.before_request
    def enforce_schema_check_once():
        if app.config.get('_SCHEMA_CHECK_DONE'):
            return None

        check_schema()
        app.config['_SCHEMA_CHECK_DONE'] = True
        return None

    from .api import api_bp
    app.register_blueprint(api_bp)

    @app.route('/', methods=['GET', 'POST'])
    def home():
        return redirect('/api/docs')

    @app.route('/api/health', methods=['GET'])
    def health():
        return jsonify({
            'status': 'ok',
            'timestamp': datetime.utcnow().isoformat(),
            'service': 'Hospital Management System API'
        }), 200

    @app.route('/api/health/deep', methods=['GET'])
    def deep_health():
        checks = {}
        status = 'ok'
        http_code = 200

        try:
            db.session.execute(text('SELECT 1'))
            checks['database'] = {'status': 'ok'}
            DB_UP_GAUGE.set(1)
        except Exception as exc:
            checks['database'] = {'status': 'error', 'detail': str(exc)}
            DB_UP_GAUGE.set(0)
            status = 'degraded'
            http_code = 503

        try:
            if getattr(app, 'redis_client', None):
                app.redis_client.ping()
                checks['redis'] = {'status': 'ok'}
                REDIS_UP_GAUGE.set(1)
            else:
                checks['redis'] = {'status': 'missing'}
                REDIS_UP_GAUGE.set(0)
                status = 'degraded'
                http_code = 503
        except Exception as exc:
            checks['redis'] = {'status': 'error', 'detail': str(exc)}
            REDIS_UP_GAUGE.set(0)
            status = 'degraded'
            http_code = 503

        return jsonify({
            'status': status,
            'timestamp': datetime.utcnow().isoformat(),
            'checks': checks,
        }), http_code

    @app.route('/metrics', methods=['GET'])
    def metrics():
        return app.response_class(generate_latest(), mimetype=CONTENT_TYPE_LATEST)

    return app
