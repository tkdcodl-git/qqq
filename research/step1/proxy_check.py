"""SCHD·GLD 대체지표 선정, 현금(T-bill) vs SGOV, 환율 점검.
사용: python3 -I proxy_check.py
"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from common import yahoo, tr_index, tbill_bey, accrual_days, fred, RAW

q = yahoo('QQQ'); idx = q.index


def cmp(a, b, a0=None, a1=None):
    """두 총수익 지수의 겹치는 구간 비교 (일간·주간 상관, 추적오차, 연수익 차, 베타)"""
    x = pd.concat([a, b], axis=1, join='inner').dropna()
    if a0: x = x.loc[a0:]
    if a1: x = x.loc[:a1]
    r = x.pct_change().dropna(); w = x.resample('W-FRI').last().pct_change().dropna()
    yrs = (x.index[-1] - x.index[0]).days / 365.25
    cagr = (x.iloc[-1] / x.iloc[0]) ** (1 / yrs) - 1
    beta = np.cov(w.iloc[:, 0], w.iloc[:, 1])[0, 1] / w.iloc[:, 1].var()
    mdd = lambda s: (s / s.cummax() - 1).min()
    return dict(start=x.index[0].date(), d_corr=r.corr().iloc[0, 1], w_corr=w.corr().iloc[0, 1],
                w_te=(w.iloc[:, 0] - w.iloc[:, 1]).std() * np.sqrt(52), cagr_a=cagr.iloc[0], cagr_b=cagr.iloc[1],
                beta=beta, vol_a=w.iloc[:, 0].std() * np.sqrt(52), vol_b=w.iloc[:, 1].std() * np.sqrt(52),
                mdd_a=mdd(x.iloc[:, 0]), mdd_b=mdd(x.iloc[:, 1]))


print('## SCHD 대체 후보 (겹치는 구간: SCHD 상장 2011-10-20 ~ 2026-12-04, 총수익)')
schd = yahoo('SCHD'); schd_tr = tr_index(schd)
print('| 후보 | 데이터 시작 | 일간 상관 | 주간 상관 | 주간 추적오차 | 베타 | CAGR 후보/SCHD | 변동성 후보/SCHD | MDD 후보/SCHD |')
print('|---|---|---|---|---|---|---|---|---|')
for t in ['VEIPX', 'VDIGX', 'DVY', 'SDY', 'VIG']:
    d = yahoo(t); tr = d['adjclose'] / d['adjclose'].iloc[0]          # 뮤추얼펀드는 분배금(자본이득 포함)이 배당 열에 섞여 수정종가 사용
    c = cmp(tr.rename(t), schd_tr.rename('SCHD'), '2011-10-20')
    print(f"| {t} | {d.index[0].date()} | {c['d_corr']:.3f} | {c['w_corr']:.3f} | {c['w_te']*100:.1f}% | {c['beta']:.2f} | "
          f"{c['cagr_a']*100:.2f}% / {c['cagr_b']*100:.2f}% | {c['vol_a']*100:.1f}% / {c['vol_b']*100:.1f}% | {c['mdd_a']*100:.1f}% / {c['mdd_b']*100:.1f}% |")
# 위기 구간 성과(대체 후보끼리, 1999~2011 — SCHD 없음) + 기존 앱 합성 SCHD
md = pd.read_csv(os.path.join(RAW, 'market_data_full_synth.csv'), parse_dates=['date']).set_index('date')
old = md['schd'] * (1 + 0.033 / 252) ** np.arange(len(md))          # 앱 기존 합성 + 연 3.3% 배당 근사
print('\n대체 후보의 1999-12~2011-10 구간 (SCHD 없는 구간) 위기 성과:')
print('| 후보 | 1999-12~2011-10 CAGR | 연변동성 | 최대낙폭 | 닷컴 2000-03~2002-10 | 금융위기 2007-10~2009-03 |')
print('|---|---|---|---|---|---|')
for t in ['VEIPX', 'VDIGX', '앱기존합성']:
    s = (old if t == '앱기존합성' else yahoo(t)['adjclose']).loc['1999-12-22':'2011-10-19']
    yrs = (s.index[-1] - s.index[0]).days / 365.25
    w = s.resample('W-FRI').last().pct_change().dropna()
    p = lambda a, b: (s.loc[a:b].iloc[-1] / s.loc[a:b].iloc[0] - 1) * 100
    print(f"| {t} | {((s.iloc[-1]/s.iloc[0])**(1/yrs)-1)*100:.2f}% | {w.std()*np.sqrt(52)*100:.1f}% | {(s/s.cummax()-1).min()*100:.1f}% | {p('2000-03-24','2002-10-09'):+.1f}% | {p('2007-10-31','2009-03-09'):+.1f}% |")
yld = schd['div'].groupby(schd.index.year).sum() / schd['close'].groupby(schd.index.year).mean()
print('\nSCHD 연 배당수익률(배당합 / 연평균가):', {k: round(v * 100, 2) for k, v in yld.loc[2012:2025].items()}, ' 평균 %.2f%%' % (yld.loc[2012:2025].mean() * 100))

print('\n## 금(GLD 2004-11-18 이전)')
gld = yahoo('GLD')['close']; gcf = yahoo('GC=F')['close']
da = pd.read_csv(os.path.join(RAW, 'defense_assets.csv'), parse_dates=['date']).set_index('date')['gold']
dp = pd.read_csv(os.path.join(RAW, 'defense_assets_provisional.csv'), parse_dates=['date']).set_index('date')['gold']
for nm, s in [('GC=F(선물 연속)', gcf), ('rawdata defense_assets.gold', da), ('rawdata provisional.gold', dp)]:
    c = cmp(s.rename('a'), gld.rename('GLD'), '2004-11-18')
    print(f"{nm:30s} vs GLD 2004-11~: 일간상관 {c['d_corr']:.3f} 주간상관 {c['w_corr']:.3f} 주간TE {c['w_te']*100:.1f}% CAGR {c['cagr_a']*100:.2f}% vs GLD {c['cagr_b']*100:.2f}%")
c = cmp(gcf.rename('a'), da.rename('b'), '2000-08-30', '2004-11-17')
print(f"GC=F vs defense_assets.gold 2000-08~2004-11: 일간상관 {c['d_corr']:.3f} 주간상관 {c['w_corr']:.3f} CAGR {c['cagr_a']*100:.2f}% vs {c['cagr_b']*100:.2f}%")
print('GC=F 일간 수익 |r|>5% 횟수(2000-08~2004-11):', int((gcf.loc[:'2004-11-17'].pct_change().abs() > 0.05).sum()),
      ' defense_assets:', int((da.loc['2000-08-30':'2004-11-17'].pct_change().abs() > 0.05).sum()))

print('\n## 현금: 3개월 T-bill(BEY) 누적 vs SGOV 총수익 (2020-06-01~)')
rate = tbill_bey(idx); days = accrual_days(idx)
sg = yahoo('SGOV'); sg_tr = tr_index(sg)
for fee in [0.0, 0.0009]:
    cash = (1 + (rate - fee) * days / 365).cumprod()
    c = cmp(cash.rename('tb'), sg_tr.rename('SGOV'), '2020-06-01')
    print(f"T-bill−{fee*100:.2f}%: CAGR {c['cagr_a']*100:.3f}% vs SGOV {c['cagr_b']*100:.3f}% (차 {(c['cagr_a']-c['cagr_b'])*100:+.3f}%p) · 주간상관 {c['w_corr']:.3f}")
bil = yahoo('BIL'); c = cmp((1 + (rate - 0.00136) * days / 365).cumprod().rename('tb'), tr_index(bil).rename('BIL'), '2007-06-01')
print(f"T-bill−0.136% vs BIL 2007-06~: CAGR {c['cagr_a']*100:.3f}% vs {c['cagr_b']*100:.3f}% (차 {(c['cagr_a']-c['cagr_b'])*100:+.3f}%p)")
cash = (1 + rate * days / 365).cumprod()
y = (cash.index[-1] - pd.Timestamp('1999-12-22')).days / 365.25
print(f"T-bill 누적 1999-12-22~: 연 {((cash.iloc[-1]/cash.loc['1999-12-22'])**(1/y)-1)*100:.2f}%")

print('\n## 환율: FRED DEXKOUS vs Yahoo KRW=X (겹치는 구간)')
fx = fred('DEXKOUS').dropna(); ky = yahoo('KRW=X')['close']
x = pd.concat([fx, ky], axis=1, join='inner').dropna(); rel = (x.iloc[:, 1] / x.iloc[:, 0] - 1)
print(f"겹치는 {len(x)}일: 평균 차 {rel.mean()*100:+.2f}%, |차|>3% 일수 {int((rel.abs()>0.03).sum())}, DEXKOUS 마지막 {fx.index[-1].date()}={fx.iloc[-1]}")
print('KRW=X 이상치(|일간변화|>5%):', ky[ky.pct_change().abs() > 0.05].round(1).to_dict())
