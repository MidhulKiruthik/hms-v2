from backend.extensions import db
from datetime import datetime
import uuid as uuid_lib


class AsyncTaskEvent(db.Model):
    __tablename__ = 'async_task_event'

    id = db.Column(db.String(36), primary_key=True, unique=True, nullable=False, default=lambda: str(uuid_lib.uuid4()))
    task_name = db.Column(db.String(128), nullable=False, index=True)
    status = db.Column(db.String(32), nullable=False, index=True)
    retry_count = db.Column(db.Integer, nullable=False, default=0, server_default='0')
    duration_ms = db.Column(db.Integer, nullable=True)
    details_json = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, server_default=db.func.now(), index=True)
