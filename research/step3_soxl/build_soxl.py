"""SOXL 표 → rawdata/step3/soxl.csv (dataset_v2 날짜에 맞춤). 열: SOXL_px, SOXL_div, SOXL_syn
- 2010-03-11 이후: SOXL 실측(종가·분배금)
- 그 이전: 3 × 기초 − 보수 0.95%/년 − 2 × (3개월 T-bill + 0.5%) (TQQQ 합성과 같은 함수·같은 값)
  기초 = ^SOX 가격수익률 + SOXX 분배금 수익률(2001-07-13 이후, 분배일 분배금 ÷ 전일 종가)
점검표: research/step3_soxl/out/soxl_check.md (판정에 쓰지 않음, 보수·스프레드는 괴리에 맞춰 조정하지 않음)
사용: python3 -I build_soxl.py
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'step1'))
from common import tbill_bey, accrual_days, lev_synth
RAW = os.path.join(HERE, '..', '..', 'rawdata'); Y3 = os.path.join(RAW, 'step3', 'yahoo_csv')
OUTD = os.path.join(HERE, 'out'); os.makedirs(OUTD, exist_ok=True)
D = pd.read_csv(os.path.join(RAW, 'step1', 'dataset_v2.csv'), usecols=['date']); idx = pd.to_datetime(D.date)
ya = lambda t: pd.read_csv(os.path.join(Y3, t + '.csv'), parse_dates=['date']).set_index('date')

sox, soxx, soxl = ya('_SOX'), ya('SOXX'), ya('SOXL')
full = sox.index
miss = idx[~idx.isin(full)]
r_px = sox['close'].pct_change().fillna(0)
dy = (soxx['div'] / soxx['close'].shift(1)).reindex(full).fillna(0)
r_u = r_px + dy
rate = tbill_bey(full); days = accrual_days(full)
syn = lev_synth(r_u, rate, days, 3, fee=0.0095, spread=0.005)

rep = ['# SOXL 합성 점검 (판정에 쓰지 않음)', '',
       f'^SOX {full[0].date()}~{full[-1].date()}, SOXX {soxx.index[0].date()}~, SOXL 실측 {soxl.index[0].date()}~. '
       f'연구 데이터 날짜 중 ^SOX 에 없는 날: {len(miss)}일' + (f' ({", ".join(str(x.date()) for x in miss[:10])})' if len(miss) else ''), '',
       '## 합성 vs 실측 SOXL (총수익 = 종가 + 분배금)', '',
       '| 구간 | 실제 누적 | 합성 누적 | 연율 괴리(합성−실제) | 일간 추적오차(연) | 일간 상관 |', '|---|---|---|---|---|---|']
rr_all = ((soxl['close'] + soxl['div']) / soxl['close'].shift(1) - 1).reindex(full)
for a, z in (('2010-03-11', '2026-12-04'), ('2010-03-11', '2020-12-31'), ('2021-01-01', '2026-12-04')):
    rr = rr_all.loc[a:z].copy(); ss = syn.loc[a:z].copy(); rr.iloc[0] = 0; ss.iloc[0] = 0
    ok = rr.notna(); rr, ss = rr[ok], ss[ok]
    yrs = (rr.index[-1] - rr.index[0]).days / 365.25; cr, cs = (1 + rr).prod(), (1 + ss).prod()
    rep.append(f'| {a} ~ {z} | {cr:.2f}배 | {cs:.2f}배 | {((cs/cr)**(1/yrs)-1)*100:+.2f}%p/년 | {(ss-rr).std()*np.sqrt(252)*100:.2f}% | {np.corrcoef(ss, rr)[0,1]:.4f} |')

# 연구 날짜 표: 실측 구간은 실측 종가, 이전은 합성 수익으로 거꾸로 이음 (분배금 0)
a = soxl.index[0]; ia = int(np.where(idx >= a)[0][0])
px = soxl['close'].reindex(idx).values.copy(); dv = soxl['div'].reindex(idx).fillna(0).values.copy()
s_al = syn.reindex(idx).values
assert not np.isnan(s_al[1:ia + 1]).any() and not np.isnan(px[ia:]).any()
for i in range(ia - 1, -1, -1): px[i] = px[i + 1] / (1 + s_al[i + 1])
dv[:ia] = 0
out = pd.DataFrame({'SOXL_px': px, 'SOXL_div': dv, 'SOXL_syn': (np.arange(len(idx)) < ia).astype(int)}, index=D.date.values); out.index.name = 'date'
assert out.notna().all().all()
out.to_csv(os.path.join(RAW, 'step3', 'soxl.csv'), float_format='%.8g')
# 참고: 기초 지수 성격 (가격, 연구 구간)
def dd(s): return (s / s.cummax() - 1).min()
q = pd.read_csv(os.path.join(RAW, 'step1', 'yahoo_csv', 'QQQ.csv'), parse_dates=['date']).set_index('date')['close']
rep += ['', '## 참고: 가격 최대낙폭 (지수·ETF 가격, 배당 제외)', '', '| 구간 | ^SOX | QQQ |', '|---|---|---|']
for a2, z2 in (('2000-01-01', '2002-12-31'), ('2007-10-01', '2009-03-31'), ('2021-11-01', '2022-12-31')):
    rep.append(f'| {a2} ~ {z2} | {dd(sox["close"].loc[a2:z2])*100:.1f}% | {dd(q.loc[a2:z2])*100:.1f}% |')
rep += ['', f'저장: rawdata/step3/soxl.csv ({len(out)}행, 합성 구간 {D.date.iloc[0]} ~ {D.date.iloc[ia-1]})']
open(os.path.join(OUTD, 'soxl_check.md'), 'w').write('\n'.join(rep) + '\n'); print('\n'.join(rep))
