"""Smoke tests for the GitHub Pages data artifact, using Step 1 fixtures."""
import sys
import json
from pathlib import Path
import pytest

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / 'python'))
from prepare_site_data import build, rsi_wilder, atr_wilder


def test_site_data_export():
    output = build()
    assert output['meta']['mode'] == 'SYNTHETIC_DEMO'
    assert len(output['stocks']) == 5
    assert len(output['benchmark']['history']) == 90
    assert all(s['is_synthetic'] for s in output['stocks'])
    assert all(len(s['history']) == 90 for s in output['stocks'])
    assert any(s['default_pass'] for s in output['stocks'])
    assert json.loads((BASE / 'data/site_data.json').read_text())['meta']['mode'] == 'SYNTHETIC_DEMO'


def test_wilder_rsi_flat_series():
    import pandas as pd
    values = pd.Series([100]*30, dtype=float)
    r = rsi_wilder(values)
    assert r.iloc[:14].isna().all()
    assert r.iloc[-1] == pytest.approx(50)


def test_wilder_atr_constant_range():
    import pandas as pd
    df = pd.DataFrame({'close':[100.0]*31, 'high':[105.0]*31, 'low':[95.0]*31})
    atr=atr_wilder(df)
    assert atr.iloc[:14].isna().all()
    assert atr.iloc[-1] == pytest.approx(10)


def test_resistance_excludes_signal_day():
    output = build()
    a = next(s for s in output['stocks'] if s['ticker'] == 'DEMO_A')
    assert a['default_pass'] is True
    assert a['close'] > a['resistance20']
