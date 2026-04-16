import os
import subprocess

from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

from backend.utils.decorators import get_current_user
from backend.tasks.ops_tasks import run_backup, run_dr_drill


ops_bp = Blueprint('api_ops', __name__)


def _ensure_admin():
    user = get_current_user()
    if not user or user.role != 'admin':
        return None
    return user


@ops_bp.route('/backup/trigger', methods=['POST'])
@jwt_required()
def trigger_backup():
    if not _ensure_admin():
        return jsonify({'error': 'Admin access required'}), 403

    task = run_backup.delay()
    return jsonify({'task_id': task.id, 'message': 'Backup started'}), 202


@ops_bp.route('/restore', methods=['POST'])
@jwt_required()
def restore_backup():
    if not _ensure_admin():
        return jsonify({'error': 'Admin access required'}), 403

    script = os.path.join('reference', 'scripts', 'restore_backup.py')
    if not os.path.exists(script):
        return jsonify({'error': 'restore script not found'}), 404

    try:
        proc = subprocess.run(['python', script], capture_output=True, text=True, check=False)
        return jsonify({
            'status_code': proc.returncode,
            'stdout': proc.stdout[-4000:],
            'stderr': proc.stderr[-4000:],
            'ok': proc.returncode == 0,
        }), (200 if proc.returncode == 0 else 500)
    except Exception as exc:
        return jsonify({'error': str(exc)}), 500


@ops_bp.route('/dr-drill/execute', methods=['POST'])
@jwt_required()
def execute_dr_drill():
    if not _ensure_admin():
        return jsonify({'error': 'Admin access required'}), 403

    task = run_dr_drill.delay()
    return jsonify({'task_id': task.id, 'message': 'DR drill started'}), 202
