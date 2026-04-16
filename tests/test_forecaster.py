from datetime import datetime, timedelta

from backend import create_app
from backend.extensions import db
from backend.models import WorkloadMetric, User, Department, Doctor
from backend.utils.forecaster import forecast_workload
from werkzeug.security import generate_password_hash


def test_requested_advanced_model_falls_back_cleanly_when_unavailable(monkeypatch):
    monkeypatch.setenv('FORECAST_MODEL', 'arima')
    app = create_app()

    with app.app_context():
        user = User(username='forecast_doctor_user', password=generate_password_hash('Test@12345'), role='doctor')
        db.session.add(user)
        db.session.flush()

        dept = Department(name='Forecast Dept', phone_number='1111111111', email='forecast-dept@example.com', description='')
        db.session.add(dept)
        db.session.flush()

        doctor = Doctor(
            uuid=user.id,
            name='Forecast Doctor',
            specialization='General Medicine',
            email='forecast-doctor@example.com',
            phone='9999999999',
            department_id=dept.id,
        )
        db.session.add(doctor)
        db.session.flush()

        now = datetime.utcnow()
        doctor_id = doctor.id
        for score in [0.22, 0.31, 0.44, 0.47, 0.5, 0.56]:
            db.session.add(WorkloadMetric(
                doctor_id=doctor_id,
                score=score,
                timestamp=now - timedelta(minutes=(30 - int(score * 10))),
            ))
        db.session.commit()

        result = forecast_workload(doctor_id, horizon_minutes=60)

    assert result['selected_model'] == 'arima'
    assert result['effective_model'] in ('arima+poisson', 'ewma+linear+poisson', 'baseline-default')
    assert len(result['forecast']) >= 2
    assert 'model_comparison' in result
    assert 'mae' in result
    assert 'rmse' in result
    assert 'backtest' in result
