"""2단계 추가 자산 표 → rawdata/step2/assets_ext.csv (dataset_v2 날짜에 맞춤)
열: <자산>_px, <자산>_div, <자산>_syn (1=합성/대체 구간)
- SPY, XLU, XLP, XLV: 실측(1999-03 이전부터 존재)
- SSO(2배)·UPRO(3배) S&P500: 상장 전 = L × SPY 총수익 − 보수(0.89%/0.91%) − (L−1)×(3개월 T-bill + 0.5%) (TQQQ 합성과 같은 방식)
- SHY(1-3년)·IEF(7-10년): 2002-07-30 이전 = 뱅가드 단기국채 VFISX / 중기국채 VFITX 총수익 − 0.05%/년 (TLT·VUSTX 와 같은 처리)
검증표: research/step2/out/assets_ext_check.md
사용: python3 -I build_assets_ext.py
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'step1'))
from common import tbill_bey, accrual_days, lev_synth
RAW = os.path.join(HERE, '..', '..', 'rawdata'); Y2 = os.path.join(RAW, 'step2', 'yahoo_csv'); Y1 = os.path.join(RAW, 'step1', 'yahoo_csv')
D = pd.read_csv(os.path.join(RAW, 'step1', 'dataset_v2.csv'), usecols=['date']); idx = pd.to_datetime(D.date)


def ya(t):
    p = os.path.join(Y2, t + '.csv')
    if not os.path.exists(p): p = os.path.join(Y1, t + '.csv')
    return pd.read_csv(p, parse_dates=['date']).set_index('date')


def tr_ret(d):
    g = (d['close'] + d['div'].fillna(0)) / d['close'].shift(1) - 1
    return g


out = pd.DataFrame(index=idx); rep = ['# 2단계 추가 자산 — 합성·대체 구간 점검', '']
# 실측 자산
for t in ('SPY', 'XLU', 'XLP', 'XLV'):
    d = ya(t).reindex(idx)
    assert d['close'].notna().all(), t
    out[t + '_px'] = d['close'].values; out[t + '_div'] = d['div'].fillna(0).values; out[t + '_syn'] = 0

# 레버리지 S&P 합성
spy = ya('SPY'); full = spy.index
r_spy = tr_ret(spy).fillna(0); rate = tbill_bey(full); days = accrual_days(full)
rep += ['## SSO·UPRO 합성 vs 실제 (실제 총수익 = 종가+분배금)', '',
        '| 자산 | 실제 구간 | 실제 누적 | 합성 누적 | 연율 괴리(합성−실제) | 일간 추적오차(연) | 상관 |', '|---|---|---|---|---|---|---|']
for t, L, fee in (('SSO', 2, 0.0089), ('UPRO', 3, 0.0091)):
    real = ya(t); a = real.index[0]
    syn = lev_synth(r_spy, rate, days, L, fee=fee, spread=0.005)
    rr = tr_ret(real).reindex(full).loc[a:].fillna(0); rr.iloc[0] = 0
    ss = syn.loc[a:].copy(); ss.iloc[0] = 0
    yrs = (full[-1] - a).days / 365.25
    cr, cs = (1 + rr).prod(), (1 + ss).prod()
    rep.append(f'| {t} | {a.date()} ~ {full[-1].date()} ({yrs:.1f}년) | {cr:.1f}배 | {cs:.1f}배 | {((cs/cr)**(1/yrs)-1)*100:+.2f}%p/년 | '
               f'{(ss-rr).std()*np.sqrt(252)*100:.2f}% | {np.corrcoef(ss, rr)[0,1]:.4f} |')
    # 가격 시계열: 실제 구간은 실측 종가, 그 이전은 합성 수익으로 거꾸로 이음 (배당 0)
    px = real['close'].reindex(idx); dv = real['div'].reindex(idx).fillna(0)
    ia = int(np.where(idx >= a)[0][0]); P = px.values.copy(); s_al = syn.reindex(idx).values
    for i in range(ia - 1, -1, -1): P[i] = P[i + 1] / (1 + s_al[i + 1])
    dv.iloc[:ia] = 0
    out[t + '_px'] = P; out[t + '_div'] = dv.values; out[t + '_syn'] = (np.arange(len(idx)) < ia).astype(int)

# 국채 대체
rep += ['', '## SHY·IEF 2002-07-30 이전 대체 (뱅가드 펀드 총수익 − 0.05%/년) — 겹치는 구간 비교', '',
        '| ETF ← 대체 | 겹치는 구간 | ETF 연수익 | 대체 연수익 | 일간 상관 | 주간 상관 | 연변동성 ETF / 대체 |', '|---|---|---|---|---|---|---|']
for t, prox in (('SHY', 'VFISX'), ('IEF', 'VFITX')):
    real = ya(t); a = real.index[0]; pr = ya(prox)
    rr = tr_ret(real).loc[a:].iloc[1:]; pp = (pr['adjclose'] / pr['adjclose'].shift(1) - 1).reindex(rr.index)
    yrs = (rr.index[-1] - rr.index[0]).days / 365.25
    wk = lambda s: (1 + s).resample('W-FRI').prod() - 1
    rep.append(f'| {t} ← {prox} | {a.date()} ~ {rr.index[-1].date()} | {((1+rr).prod()**(1/yrs)-1)*100:.2f}% | {((1+pp).prod()**(1/yrs)-1)*100:.2f}% | '
               f'{np.corrcoef(rr, pp)[0,1]:.3f} | {np.corrcoef(wk(rr), wk(pp))[0,1]:.3f} | {rr.std()*np.sqrt(252)*100:.1f}% / {pp.std()*np.sqrt(252)*100:.1f}% |')
    px = real['close'].reindex(idx); dv = real['div'].reindex(idx).fillna(0)
    ia = int(np.where(idx >= a)[0][0]); P = px.values.copy()
    vr = (pr['adjclose'] / pr['adjclose'].shift(1)).reindex(idx).values; dd = np.r_[1, np.diff(idx.values).astype('timedelta64[D]').astype(int)]
    for i in range(ia - 1, -1, -1): P[i] = P[i + 1] / (vr[i + 1] - 0.0005 * dd[i + 1] / 365)
    dv.iloc[:ia] = 0
    out[t + '_px'] = P; out[t + '_div'] = dv.values; out[t + '_syn'] = (np.arange(len(idx)) < ia).astype(int)

assert out.notna().all().all()
out.index = D.date.values; out.index.name = 'date'
out.to_csv(os.path.join(RAW, 'step2', 'assets_ext.csv'), float_format='%.8g')
rep += ['', f'저장: rawdata/step2/assets_ext.csv ({len(out)}행, {out.index[0]} ~ {out.index[-1]})',
        '자산별 시작: ' + ', '.join(f'{t} 실측 {ya(t).index[0].date()}' for t in ('SPY', 'SSO', 'UPRO', 'SHY', 'IEF', 'XLU', 'XLP', 'XLV'))]
open(os.path.join(HERE, 'out', 'assets_ext_check.md'), 'w').write('\n'.join(rep) + '\n'); print('\n'.join(rep))
