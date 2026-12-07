"""V1 + 차입 스프레드 s 격자: 실제 구간 연율 괴리·추적오차 (2010 상장 첫해 포함/제외)"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from common import yahoo, tr_index, tbill_bey, accrual_days, lev_synth
q = yahoo('QQQ'); idx = q.index; rq = tr_index(q).pct_change().fillna(0); rate = tbill_bey(idx); days = accrual_days(idx)
print('| L | 스프레드 | 연율 괴리(전체) | 연율 괴리(상장 1년 후~) | 2020~26 | 추적오차 |'); print('|---|---|---|---|---|---|')
for name, L in [('TQQQ', 3), ('QLD', 2)]:
    real = yahoo(name); a = real.index[0]; rr = tr_index(real).pct_change().reindex(idx).loc[a:].fillna(0); rr.iloc[0] = 0
    for s in [0.0, 0.25, 0.5, 0.75, 1.0]:
        sy = lev_synth(rq, rate, days, L, spread=s / 100).loc[a:].copy(); sy.iloc[0] = 0
        def drift(x0):
            A, B = sy.loc[x0:], rr.loc[x0:]; y = (A.index[-1] - A.index[0]).days / 365.25
            return ((np.prod(1 + A) / np.prod(1 + B)) ** (1 / y) - 1) * 100
        print(f'| {name} | {s:.2f}% | {drift(a):+.2f}%p | {drift(a + pd.DateOffset(years=1)):+.2f}%p | {drift("2020-01-01"):+.2f}%p | {(sy - rr).std() * np.sqrt(252) * 100:.2f}% |')
