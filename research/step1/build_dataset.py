"""1단계 통합 데이터셋 → rawdata/step1/dataset_v2.csv
달력: QQQ 거래일(1999-03-10 ~ 최신). 모든 가격은 분할조정 종가(원정밀도), 배당은 배당락일 주당 금액(같은 가격 단위).

자산별 구성
  QQQ  : 실측 종가 + 배당
  TQQQ : 2010-02-11~ 실측(종가+배당). 이전은 합성 — 일간 3×QQQ총수익 − 0.95%/년 − 2×(3개월 T-bill BEY + 0.5%)/년 (달력일 일할)
  QLD  : 2006-06-21~ 실측. 이전 합성 — 2×QQQ총수익 − 0.95% − 1×(T-bill + 0.5%)
         (스프레드 0.5%: 실측 구간에서 TQQQ·QLD 괴리가 동시에 ≈0 이 되는 값 — synth_lev_check.py / spread_grid.py)
  SCHD : 2011-10-20~ 실측(종가+배당). 이전은 VEIPX(Vanguard Equity Income) 총수익을 따르되,
         배당은 SCHD 실측 평균 배당수익률(2012~2025, 연 3.19%)을 분기(3·6·9·12월 20일 이후 첫 거래일)로 나눠 지급.
         가격 = 직전가 × 총수익비 − 배당 → 총수익은 VEIPX 와 같다.
  GLD  : 2004-11-18~ 실측. 2000-08-30~2004-11-17 금 선물 연속(GC=F) − GLD 보수 0.40%/년.
         1999-03-10~2000-08-29 은 일간 금 시세 원천이 없어 기존 rawdata(defense_assets.gold, 월간 앵커 보간)를 그대로 사용(gold_interp=1).
  CASH : 3개월 T-bill(FRED DTB3 → 채권등가수익률) − 0.09%/년(SGOV 보수) 일할 누적. FRED 이후 날짜는 Yahoo ^IRX.
  FX   : FRED DEXKOUS(원/달러), 마지막 FRED 날짜 이후는 Yahoo KRW=X. 휴일은 직전값.
"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from common import yahoo, tr_index, tbill_bey, accrual_days, lev_synth, fred, RAW

SPREAD, FEE_LEV, GLD_ER, SGOV_ER = 0.005, 0.0095, 0.0040, 0.0009

q = yahoo('QQQ'); idx = q.index
rate = tbill_bey(idx); days = accrual_days(idx)
rq_tr = tr_index(q).pct_change().fillna(0)
D = pd.DataFrame(index=idx); D.index.name = 'date'
D['qqq'] = q['close']; D['qqq_div'] = q['div']


def lev(name, L):
    real = yahoo(name).reindex(idx)
    a = real['close'].first_valid_index()
    syn_r = lev_synth(rq_tr, rate, days, L, fee=FEE_LEV, spread=SPREAD)
    px = real['close'].copy(); dv = real['div'].fillna(0).copy()
    # 상장 전: 첫 실측 종가에서 거꾸로 — P[i-1] = P[i] / (1 + r_i)
    ia = idx.get_loc(a)
    for i in range(ia - 1, -1, -1):
        px.iloc[i] = px.iloc[i + 1] / (1 + syn_r.iloc[i + 1])
    dv.iloc[:ia] = 0.0
    flag = pd.Series(0, index=idx); flag.iloc[:ia] = 1
    return px, dv, flag


for name, L in [('TQQQ', 3), ('QLD', 2)]:
    px, dv, fl = lev(name, L)
    D[name.lower()] = px; D[name.lower() + '_div'] = dv; D[name.lower() + '_synth'] = fl

# SCHD
s = yahoo('SCHD').reindex(idx); a = s['close'].first_valid_index(); ia = idx.get_loc(a)
v = yahoo('VEIPX')['adjclose'].reindex(idx).ffill()
vr = (v / v.shift(1)).fillna(1.0)
Y_SCHD = 0.0319
qdates = set()
for y in range(idx[0].year, a.year + 1):
    for m in (3, 6, 9, 12):
        c = idx[(idx >= pd.Timestamp(y, m, 20))]
        if len(c): qdates.add(c[0])
px = s['close'].copy(); dv = s['div'].fillna(0).copy()
# 접합: a-1 일 가격 = SCHD 첫 종가 / VEIPX 당일 총수익비 (배당일이면 배당 보정)
for i in range(ia - 1, -1, -1):
    nxt = idx[i + 1]
    # P[i+1] = P[i]*vr[i+1] - D[i+1],  D[i+1] = (y/4)*P[i]  (분기 배당일)  →  P[i] = P[i+1] / (vr[i+1] - k)
    k = (Y_SCHD / 4) if (nxt in qdates and i + 1 < ia) else 0.0
    px.iloc[i] = px.iloc[i + 1] / (vr.iloc[i + 1] - k)
    if i + 1 < ia: dv.iloc[i + 1] = k * px.iloc[i]
dv.iloc[0] = 0.0
D['schd'] = px; D['schd_div'] = dv; D['schd_synth'] = (np.arange(len(idx)) < ia).astype(int)

# GLD
g = yahoo('GLD')['close'].reindex(idx); a_g = g.first_valid_index(); ig = idx.get_loc(a_g)
gc = yahoo('GC=F')['close'].reindex(idx)
da = pd.read_csv(os.path.join(RAW, 'defense_assets.csv'), parse_dates=['date']).set_index('date')['gold'].reindex(idx)
gc_start = pd.Timestamp('2000-08-30')
r_g = pd.Series(np.nan, index=idx)
# 2000-08-30~GLD 상장 전: 금 선물 일간 수익 − 보수. GC=F 결측일은 0 수익(다음 날 누적 반영)
gcf = gc.ffill()
r_g.loc[gc_start:a_g] = (gcf / gcf.shift(1) - 1).loc[gc_start:a_g] - GLD_ER * days.loc[gc_start:a_g] / 365
r_g.loc[:gc_start] = (da / da.shift(1) - 1).loc[:gc_start]
gp = g.copy()
for i in range(ig - 1, -1, -1):
    gp.iloc[i] = gp.iloc[i + 1] / (1 + r_g.iloc[i + 1])
D['gld'] = gp; D['gld_synth'] = (np.arange(len(idx)) < ig).astype(int)
D['gold_interp'] = (idx < gc_start).astype(int)

# 현금 · 금리 · 환율
D['tbill'] = rate
D['cash_ret'] = (rate - SGOV_ER) * days / 365
D.loc[idx[0], 'cash_ret'] = 0.0
D['cash'] = 100 * (1 + D['cash_ret']).cumprod()
fx = fred('DEXKOUS').dropna()
ky = yahoo('KRW=X')['close']
fx = fx.combine_first(ky[ky.index > fx.index.max()])
D['fx'] = fx.reindex(fx.index.union(idx)).ffill().reindex(idx)

D['synthetic'] = ((D[['tqqq_synth', 'qld_synth', 'schd_synth', 'gld_synth']].sum(axis=1)) > 0).astype(int)
assert D.drop(columns=[]).isna().sum().sum() == 0, D.isna().sum()[lambda x: x > 0]
out = os.path.join(RAW, 'step1', 'dataset_v2.csv')
D.reset_index().assign(date=lambda x: x['date'].dt.strftime('%Y-%m-%d')).to_csv(out, index=False, float_format='%.10g')
print('저장:', out, D.shape, D.index[0].date(), '~', D.index[-1].date())
print(D.iloc[[0, 1, idx.get_loc(pd.Timestamp('2010-02-10')), idx.get_loc(pd.Timestamp('2010-02-11')), -1]].T.to_string())
