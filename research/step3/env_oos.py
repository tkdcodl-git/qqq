"""OOS 해석용 자산 환경: IS(1999-12-22~2014-12-31) vs OOS(2015-01-02~2026-12-04) 자산 성격 · 금리 · 방어 레그.
사용: python3 -I env_oos.py → out/env_oos.md
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from common3 import *
from engine.data import RAW

c = Ctx(); m = c.m
P = {'IS': (IS_START, IS_END), 'OOS': (OOS_A, END)}


def seg(a, z):
    ia = next(i for i, d in enumerate(m.dates) if d >= a); ib = max(i for i, d in enumerate(m.dates) if d <= z)
    return ia, ib


L = ['# OOS 해석용 자산 환경 (IS vs OOS)', '', '총수익 기준(배당 재투자, 세전). 주간 = 금요일 종가 기준.', '',
     '| 자산 | IS 연수익 | OOS 연수익 | IS 변동성 | OOS 변동성 | IS QQQ 주간상관 | OOS QQQ 주간상관 | IS QQQ −2%↓ 주 평균 | OOS QQQ −2%↓ 주 평균 | OOS 최대낙폭 |',
     '|---|---|---|---|---|---|---|---|---|---|']
for a in ('SGOV', 'IEF', 'TLT', 'GLD', 'SCHD', 'QQQ', 'SPY', 'TQQQ', 'UPRO', 'QLD', 'SSO'):
    t = sg._tr(c, a); cells = {}
    for k, (x, z) in P.items():
        ia, ib = seg(x, z); idx = pd.to_datetime(pd.Series(m.dates[ia:ib + 1]))
        s = pd.Series(t[ia:ib + 1], index=idx); q = pd.Series(m.qqq[ia:ib + 1], index=idx)
        yrs = (idx.iloc[-1] - idx.iloc[0]).days / 365.25
        rw = s.resample('W-FRI').last().pct_change().dropna(); qw = q.resample('W-FRI').last().pct_change().dropna()
        cells[k] = ((s.iloc[-1] / s.iloc[0]) ** (1 / yrs) - 1, s.pct_change().std() * np.sqrt(252), rw.corr(qw), rw[qw <= -0.02].mean(),
                    (s / s.cummax() - 1).min())
    i, o = cells['IS'], cells['OOS']
    L.append(f'| {a} | {i[0]*100:+.2f}% | {o[0]*100:+.2f}% | {i[1]*100:.1f}% | {o[1]*100:.1f}% | {i[2]:+.2f} | {o[2]:+.2f} | {i[3]*100:+.2f}% | {o[3]*100:+.2f}% | {o[4]*100:.1f}% |')
g = pd.read_csv(os.path.join(RAW, 'step2', 'fred', 'DGS10.csv'), na_values='.'); g.columns = ['date', 'y']; g = g.dropna().set_index('date')['y']
yv = lambda d: g[g.index <= d].iloc[-1]
L += ['', f'미 10년물 금리(FRED DGS10): IS {IS_START} {yv(IS_START):.2f}% → {IS_END} {yv(IS_END):.2f}% / '
      f'OOS {yv(IS_END):.2f}% → 최저 {g[(g.index >= OOS_A)].min():.2f}% ({g[(g.index >= OOS_A)].idxmin()}) → {END} {yv(END):.2f}%', '']

# 방어 레그: QQQ 하락 주(래더 공격 비중 < 70%)의 방어 몫 수익
L += ['## 방어 레그: QQQ 하락 주이면서 래더 공격 비중 < 70%인 주의 방어 몫 평균 주간수익', '',
      '| ID | IS 해당 주 | IS 방어 몫 평균 | OOS 해당 주 | OOS 방어 몫 평균 | OOS 방어 몫 손실 주 비율 |', '|---|---|---|---|---|---|']
for cid in ('B0', 'S2', 'K1', 'K2', 'K3', 'K4'):
    b = K.BY_ID[cid]['mk'](c); dfn = b.get('defense') or {'GLD': 0.7, 'SGOV': 0.3}; cells = []
    for k, (x, z) in P.items():
        ia, ib = seg(x, z); idx = pd.to_datetime(pd.Series(m.dates[ia:ib + 1])); leg = np.zeros(ib - ia + 1)
        for a, v in dfn.items():
            t = sg._tr(c, a)[ia:ib + 1]; ra = np.r_[0, t[1:] / t[:-1] - 1]
            wv = np.full(len(m.dates), v) if np.isscalar(v) else np.asarray(v); leg += wv[ia:ib + 1] * ra
        qr = np.r_[0, m.qqq[ia + 1:ib + 1] / m.qqq[ia:ib] - 1]
        W = pd.DataFrame({'leg': leg, 'q': qr, 'w': b['w'][ia:ib + 1]}, index=idx).resample('W-FRI').agg(
            {'leg': lambda x: (1 + x).prod() - 1, 'q': lambda x: (1 + x).prod() - 1, 'w': 'mean'})
        Z = W[(W.w < 0.7) & (W.q < 0)]; cells.append((len(Z), Z.leg.mean(), (Z.leg < 0).mean()))
    L.append(f'| {cid} | {cells[0][0]}주 | {cells[0][1]*100:+.3f}% | {cells[1][0]}주 | {cells[1][1]*100:+.3f}% | {cells[1][2]*100:.0f}% |')

# 기준선 래더 공격 비중 분포 (IS vs OOS)
w = baseline_w(c)
L += ['', '## 기준선 래더 공격 비중(w) 분포', '', '| 구간 | 평균 w | w = 1 인 날 비율 | w < 0.5 인 날 비율 |', '|---|---|---|---|']
for k, (x, z) in P.items():
    ia, ib = seg(x, z); ww = w[ia:ib + 1]
    L.append(f'| {k} | {ww.mean():.3f} | {(ww >= 0.999).mean()*100:.1f}% | {(ww < 0.5).mean()*100:.1f}% |')
open(os.path.join(OUT, 'env_oos.md'), 'w').write('\n'.join(L) + '\n')
print('\n'.join(L))
