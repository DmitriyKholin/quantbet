from __future__ import annotations

import json
import subprocess
import importlib
from datetime import datetime, timezone
from pathlib import Path

from src.utils.logger import logger
from src.scripts.train_market_calibration import train_market_calibration
from src.analysis.ml_model import cache_ml_predictions, MODELS_DIR

REPORTS_DIR = Path('/app/backend/models/reports')
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

try:
    from src.analysis.model_validation_ext import validate_model_report
except Exception:
    validate_model_report = None

try:
    from src.analysis.backtest_report import build_backtest_report
except Exception:
    build_backtest_report = None


def evaluate_quality_gate(report: dict) -> dict:
    reasons = []
    status = 'PASS'

    steps = report.get('steps', {}) or {}
    train_step = steps.get('train_pipeline', {}) or {}
    validation = steps.get('validation', {}) or {}
    backtest = steps.get('backtest', {}) or {}

    if not train_step.get('ok'):
        return {'status': 'FAIL', 'reasons': ['train_pipeline failed']}

    if validation.get('skipped'):
        reasons.append('validation skipped')

    if backtest.get('skipped'):
        reasons.append('backtest skipped')

    if validation and not validation.get('ok') and not validation.get('skipped'):
        return {'status': 'FAIL', 'reasons': ['validation failed']}

    if backtest and not backtest.get('ok') and not backtest.get('skipped'):
        return {'status': 'FAIL', 'reasons': ['backtest failed']}

    n_samples = validation.get('n_samples', 0)
    val_metrics = validation.get('validation', {}) or {}
    ece_avg = val_metrics.get('ece_avg')
    brier_edge_vs_market = val_metrics.get('brier_edge_vs_market')

    bet_count = backtest.get('bet_count', 0)
    roi_pct = backtest.get('roi_pct')

    if validation and validation.get('ok'):
        if n_samples < 1500:
            reasons.append(f'low sample size: n_samples={n_samples}')

        if ece_avg is None:
            reasons.append('ece_avg missing')
        elif ece_avg > 0.06:
            return {'status': 'FAIL', 'reasons': reasons + [f'ece too high: {ece_avg:.4f}']}
        elif ece_avg > 0.03:
            reasons.append(f'ece above target: {ece_avg:.4f}')

        if brier_edge_vs_market is None:
            reasons.append('brier comparison to market missing')
        elif brier_edge_vs_market < -0.002:
            reasons.append(f'brier worse than market: {brier_edge_vs_market:.4f}')
        elif brier_edge_vs_market < 0:
            reasons.append(f'brier slightly worse than market: {brier_edge_vs_market:.4f}')

    if backtest and backtest.get('ok'):
        if bet_count < 20:
            reasons.append(f'low bet count: {bet_count}')

        if roi_pct is None:
            reasons.append('roi missing')
        elif roi_pct <= -15:
            return {'status': 'FAIL', 'reasons': reasons + [f'roi too low: {roi_pct:.2f}%']}
        elif roi_pct <= -5:
            reasons.append(f'roi below threshold: {roi_pct:.2f}%')

    if reasons:
        status = 'WARN'

    return {'status': status, 'reasons': reasons}


def safe_read_json(path: Path):
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        return None


def run_train_pipeline():
    logger.info('🧠 Trying to run train_pipeline...')

    module = importlib.import_module('src.scripts.train_pipeline')

    for fn_name in ['main', 'train_pipeline', 'run', 'train_and_save_model']:
        fn = getattr(module, fn_name, None)
        if callable(fn):
            logger.info(f'✅ train_pipeline entrypoint found: {fn_name}()')
            fn()
            return {'ok': True, 'mode': 'callable', 'entrypoint': fn_name}

    script_path = '/app/src/scripts/train_pipeline.py'
    logger.info('ℹ️ No callable entrypoint found, fallback to subprocess execution...')
    subprocess.run(['python', script_path], check=True)
    return {'ok': True, 'mode': 'subprocess', 'entrypoint': '__main__'}


def main():
    started_at = datetime.now(timezone.utc).isoformat()
    logger.info('🚀 RETRAIN AND REPORT PIPELINE STARTED...')

    report = {
        'started_at': started_at,
        'steps': {},
        'status': 'started',
    }

    # 1. Train model
    try:
        train_result = run_train_pipeline()
        report['steps']['train_pipeline'] = train_result
    except Exception as e:
        logger.exception('❌ train_pipeline failed')
        report['steps']['train_pipeline'] = {'ok': False, 'error': str(e)}
        report['status'] = 'failed'
        report['finished_at'] = datetime.now(timezone.utc).isoformat()
        report['quality_gate'] = evaluate_quality_gate(report)
        _save_report(report)
        raise

    # 2. Validation report
    if validate_model_report is None:
        logger.warning('⚠️ validate_model_report is unavailable, skipping validation step')
        report['steps']['validation'] = {
            'ok': False,
            'skipped': True,
            'reason': 'validate_model_report is unavailable',
        }
    else:
        try:
            validation_report = validate_model_report()
            report['steps']['validation'] = validation_report
        except Exception as e:
            logger.exception('❌ validation failed')
            report['steps']['validation'] = {'ok': False, 'error': str(e)}

    # 3. Backtest report
    if build_backtest_report is None:
        logger.warning('⚠️ build_backtest_report is unavailable, skipping backtest step')
        report['steps']['backtest'] = {
            'ok': False,
            'skipped': True,
            'reason': 'build_backtest_report is unavailable',
        }
    else:
        try:
            backtest_report = build_backtest_report()
            report['steps']['backtest'] = backtest_report
        except Exception as e:
            logger.exception('❌ backtest failed')
            report['steps']['backtest'] = {'ok': False, 'error': str(e)}

    # 4. Market calibration
    try:
        train_market_calibration()
        market_meta = safe_read_json(MODELS_DIR / 'market_calibrators_meta.json')
        report['steps']['market_calibration'] = {
            'ok': True,
            'meta': market_meta,
        }
    except Exception as e:
        logger.exception('❌ market calibration failed')
        report['steps']['market_calibration'] = {'ok': False, 'error': str(e)}

    # 5. Prediction cache refresh
    try:
        cache_ml_predictions()
        report['steps']['cache_refresh'] = {'ok': True}
    except Exception as e:
        logger.exception('❌ cache refresh failed')
        report['steps']['cache_refresh'] = {'ok': False, 'error': str(e)}

    model_meta = safe_read_json(MODELS_DIR / 'calibrator_meta.json')
    if model_meta:
        report['model_meta'] = model_meta

    report['status'] = 'completed'
    report['finished_at'] = datetime.now(timezone.utc).isoformat()
    report['quality_gate'] = evaluate_quality_gate(report)

    report_path = _save_report(report)
    logger.info(f"✅ RETRAIN AND REPORT DONE -> {report_path} | quality_gate={report['quality_gate']['status']}")
    return report_path


def _save_report(report: dict) -> str:
    ts = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    path = REPORTS_DIR / f'retrain_report_{ts}.json'
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    path.write_text(payload, encoding='utf-8')

    latest_path = REPORTS_DIR / 'latest.json'
    latest_path.write_text(payload, encoding='utf-8')
    return str(path)


if __name__ == '__main__':
    main()
