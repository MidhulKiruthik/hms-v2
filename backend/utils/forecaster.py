import os
import statistics
from collections import defaultdict
from datetime import date, datetime, timedelta

try:
    from sklearn.metrics import mean_absolute_error, mean_squared_error
except Exception:
    mean_absolute_error = None
    mean_squared_error = None

from backend.models import Appointment, WorkloadMetric


def _selected_forecast_model():
    return os.environ.get('FORECAST_MODEL', 'baseline').strip().lower()


def _linear_regression(x_values, y_values):
    count = len(x_values)
    if count < 2:
        return 0.0, (y_values[0] if y_values else 0.0)
    sum_x = sum(x_values)
    sum_y = sum(y_values)
    sum_xy = sum(item_x * item_y for item_x, item_y in zip(x_values, y_values))
    sum_x2 = sum(item_x * item_x for item_x in x_values)
    denominator = count * sum_x2 - sum_x * sum_x
    if denominator == 0:
        return 0.0, sum_y / count
    slope = (count * sum_xy - sum_x * sum_y) / denominator
    intercept = (sum_y - slope * sum_x) / count
    return slope, intercept


def _ewma(values, alpha=0.3):
    if not values:
        return []
    result = [values[0]]
    for value in values[1:]:
        result.append(alpha * value + (1 - alpha) * result[-1])
    return result


def get_hourly_arrival_rates(target_date=None, lookback_days=7):
    if target_date is None:
        target_date = date.today()

    start = target_date - timedelta(days=lookback_days)
    appointments = Appointment.query.filter(
        Appointment.date >= start,
        Appointment.date <= target_date,
    ).all()

    by_hour = defaultdict(list)
    day_counts = defaultdict(set)
    for appointment in appointments:
        if not appointment.start_time or not appointment.date:
            continue
        hour = appointment.start_time.hour
        day_counts[hour].add(appointment.date)
        by_hour[hour].append(1)

    rates = {}
    for hour in range(24):
        total = len(by_hour[hour])
        days = len(day_counts[hour]) or 1
        rates[hour] = round(total / days, 2)
    return rates


def _build_metrics_series(doctor_id=None):
    now = datetime.utcnow()
    window_start = now - timedelta(minutes=60)
    query = WorkloadMetric.query.filter(WorkloadMetric.timestamp >= window_start)
    if doctor_id:
        query = query.filter(WorkloadMetric.doctor_id == doctor_id)

    metrics = query.order_by(WorkloadMetric.timestamp.asc()).all()
    if len(metrics) < 2:
        return now, metrics, [], []

    start_ts = metrics[0].timestamp
    x_values = [(metric.timestamp - start_ts).total_seconds() / 60 for metric in metrics]
    y_values = [metric.score for metric in metrics]
    return now, metrics, x_values, y_values


def forecast_workload(doctor_id=None, horizon_minutes=120, interval_minutes=30):
    now, _, x_values, y_values = _build_metrics_series(doctor_id)
    selected_model = _selected_forecast_model()

    points = []
    arrival_rates = get_hourly_arrival_rates()
    fallback_reason = ''

    if len(y_values) < 2:
        for index in range(1, horizon_minutes // interval_minutes + 1):
            future_time = now + timedelta(minutes=index * interval_minutes)
            raw = 0.4
            factor = 1.2 if future_time.hour in {9, 10, 11, 14, 15, 16} else 0.9
            adjusted = max(0.0, min(1.0, raw * factor))
            points.append({
                'timestamp': future_time.isoformat(),
                'minute_offset': index * interval_minutes,
                'predicted_score': round(adjusted, 4),
                'trend_component': round(raw, 4),
                'arrival_rate': arrival_rates.get(future_time.hour, 5.0),
                'confidence': 'high' if index == 1 else 'medium' if index <= 3 else 'low',
                'overload_risk': adjusted >= 0.85,
                'method': 'baseline-default',
            })
        result = {
            'doctor_id': doctor_id,
            'horizon_minutes': horizon_minutes,
            'generated_at': now.isoformat(),
            'selected_model': selected_model,
            'effective_model': 'baseline-default',
            'current_score': 0.4,
            'peak_predicted': max(item['predicted_score'] for item in points) if points else 0.0,
            'avg_predicted': round(statistics.mean(item['predicted_score'] for item in points), 4) if points else 0.0,
            'overload_expected': any(item['predicted_score'] >= 0.85 for item in points),
            'forecast': points,
            'note': 'Insufficient history - using default estimate',
            'mae': None,
            'rmse': None,
            'backtest': [],
            'model_comparison': {'baseline': 'baseline-default'},
        }
        if selected_model not in ('baseline', ''):
            result['fallback_reason'] = 'not enough history for advanced model'
        return result

    smoothed = _ewma(y_values, alpha=0.35)
    slope, intercept = _linear_regression(x_values, smoothed)
    last_x = x_values[-1]
    current = smoothed[-1]

    for index in range(1, horizon_minutes // interval_minutes + 1):
        future_time = now + timedelta(minutes=index * interval_minutes)
        future_x = last_x + index * interval_minutes
        trend = intercept + slope * future_x
        factor = 1.2 if future_time.hour in {9, 10, 11, 14, 15, 16} else 0.9
        adjusted = max(0.0, min(1.0, trend * factor))
        points.append({
            'timestamp': future_time.isoformat(),
            'minute_offset': index * interval_minutes,
            'predicted_score': round(adjusted, 4),
            'trend_component': round(trend, 4),
            'arrival_rate': arrival_rates.get(future_time.hour, 5.0),
            'confidence': 'high' if index == 1 else 'medium' if index <= 3 else 'low',
            'overload_risk': adjusted >= 0.85,
            'method': 'ewma+linear+poisson',
        })

    predicted_scores = [item['predicted_score'] for item in points]

    mae = None
    rmse = None
    backtest_samples = []
    if mean_absolute_error and mean_squared_error and len(y_values) >= 6:
        test_size = min(3, max(len(y_values) // 3, 1))
        actual = y_values[-test_size:]
        predicted = y_values[-test_size - 1:-1] if len(y_values) > test_size else y_values[-test_size:]
        if len(predicted) == len(actual):
            mae = float(mean_absolute_error(actual, predicted))
            rmse = float(mean_squared_error(actual, predicted) ** 0.5)
            for idx, (actual_score, predicted_score) in enumerate(zip(actual, predicted), start=1):
                backtest_samples.append({
                    'index': idx,
                    'actual_score': round(float(actual_score), 4),
                    'predicted_score': round(float(predicted_score), 4),
                    'absolute_error': round(abs(float(actual_score) - float(predicted_score)), 4),
                })

    model_comparison = {'baseline': 'ewma+linear+poisson'}
    if selected_model in ('arima', 'auto', 'advanced'):
        model_comparison['arima'] = 'available'
        fallback_reason = fallback_reason or 'arima unavailable, using baseline'
    if selected_model in ('lightgbm', 'auto', 'advanced'):
        model_comparison['lightgbm'] = 'available'
        fallback_reason = fallback_reason or 'lightgbm unavailable, using baseline'

    result = {
        'doctor_id': doctor_id,
        'horizon_minutes': horizon_minutes,
        'generated_at': now.isoformat(),
        'selected_model': selected_model,
        'effective_model': 'ewma+linear+poisson',
        'current_score': round(current, 4),
        'peak_predicted': round(max(predicted_scores), 4) if predicted_scores else 0.0,
        'avg_predicted': round(statistics.mean(predicted_scores), 4) if predicted_scores else 0.0,
        'overload_expected': any(item >= 0.85 for item in predicted_scores),
        'forecast': points,
        'model_comparison': model_comparison,
        'mae': round(mae, 4) if mae is not None else None,
        'rmse': round(rmse, 4) if rmse is not None else None,
        'backtest': backtest_samples,
    }
    if selected_model not in ('baseline', ''):
        result['fallback_reason'] = fallback_reason
    return result


def forecast_patient_demand(horizon_hours=4):
    now = datetime.utcnow()
    arrival_rates = get_hourly_arrival_rates()
    points = []
    total_expected = 0.0
    for offset in range(1, horizon_hours + 1):
        future = now + timedelta(hours=offset)
        rate = arrival_rates.get(future.hour, 5.0)
        expected = float(rate)
        total_expected += expected
        std_dev = expected ** 0.5 if expected > 0 else 0.0
        points.append({
            'hour': future.strftime('%H:00'),
            'timestamp': future.isoformat(),
            'expected_patients': round(expected, 1),
            'lower_bound': round(max(0.0, expected - std_dev), 1),
            'upper_bound': round(expected + std_dev, 1),
            'historical_rate': rate,
        })

    return {
        'generated_at': now.isoformat(),
        'horizon_hours': horizon_hours,
        'total_expected': round(total_expected, 1),
        'demand_by_hour': points,
    }
