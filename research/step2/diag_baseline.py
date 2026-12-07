"""기준선 약점 진단 (IS 1999-12-22 ~ 2014-12-31 만 사용).
1) QQQ 조정 구간(고점→저점 −10% 이상)별 기준선 수익: 중간 조정(−10~−20%)에서의 레버리지 손실
2) 방어 레그 손익: 방어 비중이 있는 주에 금이 하락한 정도(금 동반 하락)
3) 이탈·재진입 왕복(휩쏘) 횟수와 왕복당 손익
4) 기준선 TWR 최대낙폭 구간 분해
사용: python3 -I diag_baseline.py > out/diag_baseline.md
"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *

c = Ctx(); m = c.m
S = compute_series(m.dates, m.qqq); w = S['w']
s = evaluate(c, w); res = s['res']
dates = res.dates; i0 = m.dates.index(dates[0]); n = len(dates)
q = m.qqq[i0:i0 + n]; nav = np.cumprod(1 + np.r_[0, (res.val[1:] - np.diff(res.invested)) / res.val[:-1] - 1])
gld = m.px['GLD'][i0:i0 + n]; tq = m.px['TQQQ'][i0:i0 + n]; W = w[i0:i0 + n]

print('# 기준선 약점 진단 (IS 1999-12-22 ~ 2014-12-31)\n')
print(HDR.split('\n')[0].rsplit('| ΔIRR', 1)[0] + '|'); print('|---' * 10 + '|')
print(fmt_row('기준선 IS', s).rsplit(' |', 0)[0])

# 1) QQQ 조정 구간 — 10% 지그재그(고점에서 10% 하락하면 하락 구간 시작, 저점에서 10% 반등하면 종료)
print('\n## 1. QQQ 하락 구간(10% 지그재그)별 성과')
print('| 고점 | 저점 | QQQ 낙폭 | 구분 | 기준선(TWR) 고점→저점 | TQQQ | 평균 래더 TQQQ 비중 | 고점 시 비중 | 저점 시 비중 |')
print('|---|---|---|---|---|---|---|---|---|')
legs = []; up = True; ex = 0
for i in range(1, n):
    if up:
        if q[i] > q[ex]: ex = i
        elif q[i] <= q[ex] * 0.90: pk_ = ex; up = False; ex = i
    else:
        if q[i] < q[ex]: ex = i
        elif q[i] >= q[ex] * 1.10: legs.append((pk_, ex)); up = True; ex = i
if not up: legs.append((pk_, ex))
hi252 = pd.Series(c.p).rolling(252, min_periods=1).max().values[c.off + i0: c.off + i0 + n]
rows = []
for pk_, tr_ in legs:
    dd = q[tr_] / q[pk_] - 1
    bull = q[pk_] >= hi252[pk_] * 0.95
    kind = '약세장 구간' if (dd <= -0.20 or not bull) else '상승장 중 조정'
    sr = nav[tr_] / nav[pk_] - 1; tr_r = tq[tr_] / tq[pk_] - 1
    print(f'| {dates[pk_]} | {dates[tr_]} | {dd*100:.1f}% | {kind} | {sr*100:+.1f}% | {tr_r*100:+.1f}% | {W[pk_:tr_+1].mean()*100:.0f}% | {W[pk_]*100:.0f}% | {W[tr_]*100:.0f}% |')
    rows.append((kind, dd, sr))
mid = [r for r in rows if r[0] == '상승장 중 조정']
if mid:
    print(f'\n상승장 중 조정 {len(mid)}회: QQQ 평균 {np.mean([r[1] for r in mid])*100:.1f}% → 기준선 평균 {np.mean([r[2] for r in mid])*100:.1f}% '
          f'(기준선/QQQ 낙폭 배수 평균 {np.mean([r[2]/r[1] for r in mid]):.2f}배, 최악 {min(r[2] for r in mid)*100:.1f}%)')

# 2) 방어 레그 · 금 동반 하락
print('\n## 2. 방어 레그(금) 손익')
dfn = pd.DataFrame({'date': pd.to_datetime(dates), 'w': W, 'gld': gld, 'q': q})
dfn['gr'] = dfn.gld.pct_change().fillna(0); dfn['qr'] = dfn.q.pct_change().fillna(0)
dfn['defw'] = 0.9 * (1 - dfn.w.shift(1).fillna(dfn.w.iloc[0])) * 0.7          # 전체 대비 GLD 비중(근사: 바닥 10% 제외)
dfn['gold_contrib'] = dfn.defw * dfn.gr
y = dfn.groupby(dfn.date.dt.year).agg(gold_contrib=('gold_contrib', lambda x: (1 + x).prod() - 1), gld=('gr', lambda x: (1 + x).prod() - 1),
                                        avg_def=('defw', 'mean'), qqq=('qr', lambda x: (1 + x).prod() - 1))
print('| 연도 | 평균 GLD 비중(전체 대비) | GLD 수익 | 금 레그 기여(근사) | QQQ |'); print('|---|---|---|---|---|')
for yr, r in y.iterrows():
    print(f'| {yr} | {r.avg_def*100:.0f}% | {r.gld*100:+.1f}% | {r.gold_contrib*100:+.2f}%p | {r.qqq*100:+.1f}% |')
# 방어 중 QQQ 하락 & 금 하락이 겹친 주
wk = dfn.set_index('date').resample('W-FRI').agg({'gr': lambda x: (1 + x).prod() - 1, 'qr': lambda x: (1 + x).prod() - 1, 'defw': 'mean'})
dz = wk[wk.defw > 0.3]
both = dz[(dz.gr < 0) & (dz.qr < 0)]
print(f'\n방어 비중 30%↑ 주 {len(dz)}주 중 QQQ·금 동반 하락 {len(both)}주 ({len(both)/max(1,len(dz))*100:.0f}%), '
      f'그 주 금 평균 {both.gr.mean()*100:.2f}% · QQQ 평균 {both.qr.mean()*100:.2f}%. 방어 주 금 평균 주간수익 {dz.gr.mean()*100:+.3f}% vs 현금 ≈ +0.05%')

# 3) 휩쏘: 이탈(w→0) 후 재진입 왕복
print('\n## 3. 이탈·재진입 왕복 (래더 TQQQ 비중 0 구간)')
reg = S['regime'][i0:i0 + n]
out_spans = []; k = 0
while k < n:
    if W[k] == 0:
        a = k
        while k < n and W[k] == 0: k += 1
        out_spans.append((a, k - 1))
    k += 1
print('| 이탈 시작 | 재진입 | 기간(일) | 이탈 중 QQQ | 재진입 가격 / 이탈 가격 | 판정 |'); print('|---|---|---|---|---|---|')
bad = 0
for a, b in out_spans:
    qa = q[a - 1] if a > 0 else q[a]; qb = q[min(b + 1, n - 1)]
    ratio = qb / qa; verdict = '손해(더 비싸게 재진입)' if ratio > 1 else '이득'
    bad += ratio > 1
    print(f'| {dates[a]} | {dates[min(b+1,n-1)]} | {(pd.Timestamp(dates[min(b+1,n-1)]) - pd.Timestamp(dates[a])).days} | {q[a:b+1].min()/qa*100-100:+.1f}% 저점 | {ratio:.3f} | {verdict} |')
print(f'\n왕복 {len(out_spans)}회 중 더 비싸게 재진입 {bad}회')

# 4) 최대낙폭 분해
pkv = np.maximum.accumulate(nav); dd = nav / pkv - 1; it = int(dd.argmin()); ip = int(np.argmax(nav[:it + 1] == pkv[it]))
print(f'\n## 4. 기준선 TWR 최대낙폭 {dd[it]*100:.1f}%: {dates[ip]} → {dates[it]}')
seg = pd.DataFrame({'date': pd.to_datetime(dates[ip:it + 1]), 'nav': nav[ip:it + 1], 'q': q[ip:it + 1], 'w': W[ip:it + 1]}).set_index('date')
hy = seg.resample('QE').last()
hy['전략 분기'] = hy.nav.pct_change(); hy['QQQ 분기'] = hy.q.pct_change()
print('| 분기말 | 전략 누적(고점=100) | QQQ(고점=100) | 래더 TQQQ 비중 |'); print('|---|---|---|---|')
for d_, r in hy.iterrows():
    print(f'| {d_.date()} | {r.nav/nav[ip]*100:.1f} | {r.q/q[ip]*100:.1f} | {r.w*100:.0f}% |')
