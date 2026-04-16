from dotenv import load_dotenv
import os
from celery.schedules import crontab

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
dotenv_path = os.path.join(project_root, ".env")

load_dotenv(dotenv_path, override=True)

from backend import create_app
from backend.extensions import celery, init_celery

flask_app = create_app()
init_celery(flask_app)

import backend.tasks  # noqa: F401 — registers all @celery.task decorators

celery.conf.beat_schedule = {
    'send-daily-reminders': {
        'task': 'backend.tasks.reminder_tasks.send_daily_reminders',
        'schedule': crontab(hour=7, minute=0),
    },
    'generate-monthly-reports': {
        'task': 'backend.tasks.report_tasks.generate_monthly_reports',
        'schedule': crontab(day_of_month=1, hour=6, minute=0),
    },
    'snapshot-workloads-every-30s': {
        'task': 'backend.tasks.ops_tasks.snapshot_workload_metrics',
        'schedule': 30.0,
    },
    'update-forecasts-every-60s': {
        'task': 'backend.tasks.ops_tasks.update_all_forecasts',
        'schedule': 60.0,
    },
    'backup-every-15-minutes': {
        'task': 'backend.tasks.ops_tasks.run_backup',
        'schedule': crontab(minute='*/15'),
    },
}
