import json

from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

from backend.extensions import db
from backend.models import ForecastHistory
from backend.utils.decorators import get_current_user
from backend.utils.forecaster import forecast_workload, forecast_patient_demand


forecast_bp = Blueprint('api_forecast', __name__)


@forecast_bp.route('', methods=['GET'])
@jwt_required()
def get_forecast():
    user = get_current_user()
    if not user or user.role not in ('admin', 'doctor', 'receptionist'):
        return jsonify({'error': 'Access denied'}), 403

    workload = forecast_workload(doctor_id=None, horizon_minutes=120)
    demand = forecast_patient_demand(horizon_hours=4)

    row = ForecastHistory(
        scope='hospital',
        scope_id=None,
        selected_model=str(workload.get('selected_model', 'baseline')),
        effective_model=str(workload.get('effective_model', '')),
        horizon_minutes=int(workload.get('horizon_minutes', 120)),
        peak_predicted=float(workload.get('peak_predicted', 0.0)),
        avg_predicted=float(workload.get('avg_predicted', 0.0)),
        overload_expected=bool(workload.get('overload_expected', False)),
        mae=workload.get('mae'),
        rmse=workload.get('rmse'),
        payload_json=json.dumps({'workload': workload, 'demand': demand}, sort_keys=True),
    )
    db.session.add(row)
    db.session.commit()

    return jsonify({'workload': workload, 'demand': demand}), 200
