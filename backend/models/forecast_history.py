from backend.extensions import db
from datetime import datetime
import uuid as uuid_lib


class ForecastHistory(db.Model):
    __tablename__ = 'forecast_history'

    id = db.Column(db.String(36), primary_key=True, unique=True, nullable=False, default=lambda: str(uuid_lib.uuid4()))
    scope = db.Column(db.String(32), nullable=False, index=True)
    scope_id = db.Column(db.String(36), nullable=True, index=True)
    selected_model = db.Column(db.String(32), nullable=False, default='baseline', server_default='baseline')
    effective_model = db.Column(db.String(64), nullable=True)
    horizon_minutes = db.Column(db.Integer, nullable=False, default=120, server_default='120')
    peak_predicted = db.Column(db.Float, nullable=False, default=0.0, server_default='0')
    avg_predicted = db.Column(db.Float, nullable=False, default=0.0, server_default='0')
    overload_expected = db.Column(db.Boolean, nullable=False, default=False, server_default=db.text('0'))
    mae = db.Column(db.Float, nullable=True)
    rmse = db.Column(db.Float, nullable=True)
    payload_json = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, server_default=db.func.now(), index=True)
