"""Build GitHub Pages JSON from Step-1 synthetic OHLCV + synthetic IHSG.

This is software demo data ONLY. Never pass off as actual IDX market data.
Usage: python python/prepare_site_data.py
"""
from __future__ import annotations
import json
from pathlib import Path
import sys
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / 'python'))
from idxscreener.validation import validate_prices, validate_index, validate_pair  # Step-1 validation reused

RAW_PRICES = BASE / 'python' / 'prices_demo.csv'
RAW_INDEX = BASE / 'python' / 'ihsg_demo.csv'
OUT = BASE / 'data' / 'site_data.json'


def rsi_wilder(close: pd.Series, n: int = 14) -> pd.Series:
    close = close.astype(float).reset_index(drop=True)
    diff = close.diff()
    gain = diff.clip(lower=0)
    loss = (-diff).clip(lower=0)
    result = pd.Series(np.nan, index=close.index, dtype=float)
    if len(close) <= n:
        return result
    avg_gain = gain.iloc[1:n+1].mean()
    avg_loss = loss.iloc[1:n+1].mean()
    def score(g, l):
        if l == 0:
            return 100.0 if g > 0 else 50.0
        return 100.0 - 100.0 / (1.0 + g/l)
    result.iloc[n] = score(avg_gain, avg_loss)
    for i in range(n+1, len(close)):
        avg_gain = (avg_gain * (n-1) + gain.iloc[i]) / n
        avg_loss = (avg_loss * (n-1) + loss.iloc[i]) / n
        result.iloc[i] = score(avg_gain, avg_loss)
    return result


def atr_wilder(df: pd.DataFrame, n: int = 14) -> pd.Series:
    prev = df['close'].shift(1)
    tr = pd.concat([df.high - df.low, (df.high - prev).abs(),
                    (df.low - prev).abs()], axis=1).max(axis=1)
    tr.iloc[0] = np.nan
    atr = pd.Series(np.nan, index=df.index)
    if len(df) <= n:
        return atr
    a = float(tr.iloc[1:n+1].mean())
    atr.iloc[n] = a
    for i in range(n+1, len(df)):
        a = ((n-1)*a + float(tr.iloc[i])) / n
        atr.iloc[i] = a
    return atr


def shape_demo_scenario(df: pd.DataFrame) -> pd.DataFrame:
    """Deterministically shape DEMO_A into an illustrative breakout candidate.

    DEMO_A is an entirely synthetic stock and this is not historical manipulation
    of real market data. Shaping lets the UI explain how PASS/FAIL changes.
    """
    df = df.copy()
    g = df.loc[df.ticker == 'DEMO_A'].sort_values('trade_date').copy()
    inds = g.index.to_list()
    beginning = len(inds) - 90
    seed_price = float(df.loc[inds[beginning-1], 'close'])
    prev = seed_price
    for k in range(90):
        idx = inds[beginning+k]
        # Upward trend with periodic mild pullbacks: ~60/40 up/down days
        drift = 0.00175 + 0.013*np.sin(k*1.82)
        cl = prev * (1 + drift)
        op = prev * (1 + 0.0008*np.cos(k))
        h = max(cl,op) * 1.0037
        l = min(cl,op) * 0.9959
        vol = int(7_200_000*(1+0.06*np.sin(k*0.9)))
        if k == 89:
            cl = max(cl, float(df.loc[inds[beginning+70:beginning+89], 'high'].max())*1.011)
            h = max(cl,op)*1.0028
            l = min(cl,op)*0.996
            vol = 17_000_000
        val = vol * (op+cl)/2
        for field, value in [('open',op),('high',h),('low',l),('close',cl),('volume_shares',vol),('trading_value_idr',val)]:
            df.at[idx,field] = round(value, 3 if field not in ('volume_shares', 'trading_value_idr') else (0 if field == 'volume_shares' else 2))
        prev = cl
    return df


def row_float(x, digits=3):
    return None if pd.isna(x) else round(float(x), digits)


def calc_features(g, benchmark):
    g = g.sort_values('trade_date').reset_index(drop=True).copy()
    c = g.close.astype(float)
    g['ema20'] = c.ewm(span=20, adjust=False, min_periods=20).mean()
    g['ema50'] = c.ewm(span=50, adjust=False, min_periods=50).mean()
    g['slope20'] = (g.ema20 / g.ema20.shift(5)-1)*100
    g['slope50'] = (g.ema50 / g.ema50.shift(5)-1)*100
    g['distance20'] = (c / g.ema20-1)*100
    g['rsi14'] = rsi_wilder(c)
    g['roc5'] = (c / c.shift(5)-1)*100
    g['roc20'] = (c / c.shift(20)-1)*100
    g['resistance20'] = g.high.shift(1).rolling(20,min_periods=20).max()
    g['avg_volume20'] = g.volume_shares.shift(1).rolling(20,min_periods=20).mean()
    g['rvol20'] = g.volume_shares / g.avg_volume20.replace(0,np.nan)
    g['adtv20'] = g.trading_value_idr.shift(1).rolling(20,min_periods=20).mean()
    g['atr14'] = atr_wilder(g)
    g['atr_pct'] = g.atr14 / c * 100
    g['clr'] = (c-g.low) / (g.high-g.low).replace(0,np.nan)
    b = benchmark.set_index('trade_date').close.astype(float)
    # Date alignment not positional index matching: synthetic stocks have full same dates.
    b20 = (b / b.shift(20)-1)*100
    g['benchmark_return20'] = g.trade_date.map(b20)
    g['rs_spread20'] = g.roc20-g.benchmark_return20
    return g


def default_checks(s):
    required = ['close','ema20','ema50','slope20','slope50','distance20','rsi14',
                'roc5','rs_spread20','rvol20','adtv20','resistance20','clr','atr14']
    if any(s[k] is None for k in required): return False
    return all([
        s['adtv20']>=5e9,
        s['close']>s['ema20']>s['ema50'],
        s['slope20']>0 and s['slope50']>0,
        0<=s['distance20']<=5,
        50<=s['rsi14']<=75,
        s['roc5']>0,
        s['rs_spread20']>0,
        s['close']>s['resistance20'],
        s['rvol20']>=1.5,
        s['clr']>=0.70,
    ])


def build():
    raw = pd.read_csv(RAW_PRICES)
    bench = pd.read_csv(RAW_INDEX)
    # Step1 source is synthetic. Confirm that strictly before exporting public demo.
    if not (raw['is_synthetic'].astype(str).str.lower()=='true').all():
        raise ValueError('Only synthetic source allowed in this public demo')
    if not (bench['is_synthetic'].astype(str).str.lower()=='true').all():
        raise ValueError('Benchmark must be synthetic in this public demo')
    # Reuse the actual Step-1 validator before deriving any indicators.
    report_p, clean_p = validate_prices(raw)
    report_b, clean_b = validate_index(bench)
    pair_errors, _ = validate_pair(clean_p, clean_b)
    if not report_p.valid or not report_b.valid or pair_errors:
        raise ValueError(f'Validation failed: {report_p.errors + report_b.errors + pair_errors}')
    raw = shape_demo_scenario(raw)
    shaped_report, _ = validate_prices(raw)
    if not shaped_report.valid:
        raise ValueError(f'Synthetic scenario produced invalid OHLCV: {shaped_report.errors}')
    info = {
        'DEMO_A': ('Breakout Simulasi', 'Basic Materials'),
        'DEMO_B': ('Konsolidasi Simulasi', 'Financials'),
        'DEMO_C': ('Downtrend Simulasi', 'Consumer'),
        'DEMO_D': ('Momentum Simulasi', 'Energy'),
        'DEMO_E': ('Volatilitas Simulasi', 'Industrials'),
    }
    stocks=[]
    keys=['open','high','low','close','ema20','ema50','slope20','slope50','distance20',
          'rsi14','roc5','roc20','rvol20','adtv20','atr14','atr_pct','clr','resistance20','rs_spread20']
    for ticker, group in raw.groupby('ticker'):
        g=calc_features(group,bench)
        last=g.iloc[-1]
        s={k:row_float(last[k],4 if k in ('rsi14','rvol20','slope20','slope50') else 3) for k in keys}
        s['ticker']=ticker
        s['name'],s['sector']=info[ticker]
        s['prev_close']=row_float(g.close.iloc[-2])
        s['return1']=row_float((last.close/g.close.iloc[-2]-1)*100)
        s['date']=str(last.trade_date)
        s['status']='DEMO_ACTIVE'
        s['is_synthetic']=True
        s['history']=[{
            'date':str(r.trade_date),'open':row_float(r.open),'high':row_float(r.high),
            'low':row_float(r.low),'close':row_float(r.close),
            'ema20':row_float(r.ema20),'ema50':row_float(r.ema50),
            'volume':int(r.volume_shares)
        } for _,r in g.tail(90).iterrows()]
        s['default_pass']=default_checks(s)
        stocks.append(s)
    ixhist=[{'date':str(r.trade_date),'close':row_float(r.close)} for _,r in bench.tail(90).iterrows()]
    last_ix=float(bench.close.iloc[-1]); previous_ix=float(bench.close.iloc[-2])
    result={
      'meta': {
         'project': 'IDX Swing Screener', 'mode': 'SYNTHETIC_DEMO',
         'as_of': str(bench.trade_date.iloc[-1]), 'source': 'Step 1 deterministic synthetic OHLCV; DEMO_A reshaped for UI test',
         'caveat': 'BUKAN harga pasar BEI, bukan sinyal trading, hari kerja sintetis bukan kalender resmi BEI',
         'generator': 'python/prepare_site_data.py',
         'price_basis': 'RAW_SYNTHETIC',
         'strategy': 'BRK_V1C illustrative filter, not backtested'
       },
       'benchmark': {
         'name':'IHSG (simulasi)', 'close':row_float(last_ix),
         'return1':row_float((last_ix/previous_ix-1)*100), 'history':ixhist
       },
       'stocks': sorted(stocks,key=lambda x:x['ticker'])
    }
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps(result,ensure_ascii=False,separators=(',',':'),allow_nan=False), encoding='utf-8')
    print(f'Wrote {OUT} ({OUT.stat().st_size} bytes); default PASS: {[s["ticker"] for s in stocks if s["default_pass"]]}')
    for s in stocks:
        print(s['ticker'], 'RSI',s['rsi14'],'RVOL',s['rvol20'],'DIST',s['distance20'],'RES',s['resistance20'],'CLOSE',s['close'])
    return result

if __name__=='__main__':
    build()
