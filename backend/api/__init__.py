from flask import Blueprint

from .auth import auth_bp
from .admin import admin_bp
from .doctor import doctor_bp
from .patient import patient_bp
from .public import public_bp
from .clinical import clinical_bp
from .forecast import forecast_bp
from .receptionist import receptionist_bp
from .ops import ops_bp

api_bp = Blueprint('api', __name__, url_prefix='/api')

# Register sub-blueprints with their URL prefixes
api_bp.register_blueprint(auth_bp, url_prefix='/auth')
api_bp.register_blueprint(admin_bp, url_prefix='/admin')
api_bp.register_blueprint(doctor_bp, url_prefix='/doctor')
api_bp.register_blueprint(patient_bp, url_prefix='/patient')
api_bp.register_blueprint(public_bp, url_prefix='/public')
api_bp.register_blueprint(clinical_bp, url_prefix='/clinical')
api_bp.register_blueprint(forecast_bp, url_prefix='/forecast')
api_bp.register_blueprint(receptionist_bp, url_prefix='/receptionist')
api_bp.register_blueprint(ops_bp, url_prefix='/ops')
