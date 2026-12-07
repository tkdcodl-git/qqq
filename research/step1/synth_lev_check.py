"""합성 TQQQ·QLD vs 실제(총수익) 괴리 측정.
실제 = 종가 + 배당(총수익). 합성 변형:
  V1 (지침 기본안): L × QQQ 총수익 − 0.95% − (L−1) × 3개월 T-bill
  V2: L × QQQ 가격수익(배당 제외) − 0.95% − (L−1) × T-bill
  V3: L × NDX 가격지수 − 0.95% − (L−1) × T-bill
  V0 (앱 기존): L × QQQ 가격수익 − [0.95% + (L−1)(연평균 FFR + 0.4%)] / 252
사용: python3 -I synth_lev_check.py
"""
import numpy as np, pandas as pd
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import yahoo, tr_index, tbill_bey, accrual_days, lev_synth

FFR_Y = {1999: 5.0, 2000: 6.2, 2001: 3.9, 2002: 1.7, 2003: 1.1, 2004: 1.35, 2005: 3.2, 2006: 5.0, 2007: 5.0, 2008: 1.9, 2009: 0.16, 2010: 0.18,
         2011: 0.1, 2012: 0.14, 2013: 0.11, 2014: 0.09, 2015: 0.13, 2016: 0.4, 2017: 1.0, 2018: 2.0, 2019: 2.2, 2020: 0.4, 2021: 0.08, 2022: 1.7,
         2023: 5.1, 2024: 5.1, 2025: 4.3, 2026: 3.7}

q = yahoo('QQQ'); idx = q.index
rq_tr = tr_index(q).pct_change().fillna(0)
rq_px = q['close'].pct_change().fillna(0)
ndx = yahoo('^NDX')['close'].reindex(idx).ffill()
r_ndx = ndx.pct_change().fillna(0)
rate = tbill_bey(idx); days = accrual_days(idx)

out = {}
for name, L in [('TQQQ', 3), ('QLD', 2)]:
    real = yahoo(name)
    a = real.index[0]
    rr = tr_index(real).pct_change().reindex(idx).loc[a:].fillna(0)
    rr.iloc[0] = 0
    V = {
        'V1 지침안(QQQ총수익·T-bill)': lev_synth(rq_tr, rate, days, L),
        'V2 QQQ가격·T-bill': lev_synth(rq_px, rate, days, L),
        'V3 NDX가격·T-bill': lev_synth(r_ndx, rate, days, L),
        'V0 앱 기존(QQQ가격·FFR+0.4%)': L * rq_px - pd.Series([(0.0095 + (L - 1) * (FFR_Y[d.year] / 100 + 0.004)) / 252 for d in idx], index=idx),
    }
    yrs = (idx[-1] - a).days / 365.25
    print(f'\n## {name}: 실제 구간 {a.date()} ~ {idx[-1].date()} ({yrs:.2f}년) · 실제 총수익 {np.prod(1 + rr):.1f}배')
    print('| 합성안 | 합성 누적 | 연율 괴리(합성−실제) | 일간 추적오차(연율) | 일간 상관 | 최대 누적 괴리 | 2010~14 / 15~19 / 20~26 연율 괴리 |')
    print('|---|---|---|---|---|---|---|')
    for k, s in V.items():
        s = s.loc[a:].copy(); s.iloc[0] = 0
        cs, cr = (1 + s).cumprod(), (1 + rr).cumprod()
        gap = cs / cr
        drift = gap.iloc[-1] ** (1 / yrs) - 1
        te = (s - rr).std() * np.sqrt(252); corr = np.corrcoef(s, rr)[0, 1]
        sub = []
        for p0, p1 in [('2010', '2014'), ('2015', '2019'), ('2020', '2026')]:
            g = gap.loc[p0:p1]
            if len(g) > 20:
                g0 = gap.loc[:g.index[0]].iloc[-2] if len(gap.loc[:g.index[0]]) > 1 else 1.0
                sub.append(f'{((g.iloc[-1] / g0) ** (365.25 / (g.index[-1] - g.index[0]).days) - 1) * 100:+.2f}%')
        print(f'| {k} | {cs.iloc[-1]:.1f}배 | {drift * 100:+.2f}%p/년 | {te * 100:.2f}% | {corr:.4f} | {(gap.min() - 1) * 100:+.1f}% / {(gap.max() - 1) * 100:+.1f}% | {" / ".join(sub)} |')
        out[(name, k)] = dict(drift=drift, te=te, corr=corr)
    # 연도별 (V1)
    s = V['V1 지침안(QQQ총수익·T-bill)'].loc[a:].copy(); s.iloc[0] = 0   # 상장 첫날은 실제 쪽도 0 → 같은 기준
    yr = pd.DataFrame({'합성V1': (1 + s).groupby(s.index.year).prod() - 1, '실제': (1 + rr).groupby(rr.index.year).prod() - 1})
    yr['차이(%p)'] = (yr['합성V1'] - yr['실제']) * 100
    print(f'\n{name} 연도별 수익률 (V1 vs 실제, %):')
    print((yr * [100, 100, 1]).round(2).T.to_string())
