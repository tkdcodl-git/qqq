"""dataset_v2 검증: 기존 rawdata 대조, 접합 연속성, 이상치, 기존 합성과의 차이."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from common import RAW, yahoo, tr_index
D = pd.read_csv(os.path.join(RAW, 'step1', 'dataset_v2.csv'), parse_dates=['date']).set_index('date')
old = pd.read_csv(os.path.join(RAW, 'market_data_full_synth.csv'), parse_dates=['date']).set_index('date')
da = pd.read_csv(os.path.join(RAW, 'defense_assets.csv'), parse_dates=['date']).set_index('date')
print('행', len(D), '결측', int(D.isna().sum().sum()), '기간', D.index[0].date(), '~', D.index[-1].date(), '· 최대 달력 공백', D.index.to_series().diff().dt.days.max(), '일')
print('\n[1] 실측 구간: 새 데이터 vs 기존 rawdata(소수 2자리) 최대 상대차')
for c, a in [('qqq', '1999-03-10'), ('qld', '2006-06-21'), ('tqqq', '2010-02-11'), ('schd', '2011-10-20')]:
    x = pd.concat([D[c], old[c]], axis=1, join='inner').loc[a:]
    rel = (x.iloc[:, 0] / x.iloc[:, 1] - 1).abs()
    print(f'  {c:5s} 겹침 {len(x)}일 최대 {rel.max()*100:.2f}% (반올림 한계 0.005/가격) · 0.5% 초과 {int((rel>0.005).sum())}일')
x = pd.concat([D['gld'], da['gold']], axis=1, join='inner')
r = x.pct_change().dropna(); print(f'  gld vs defense_assets.gold 일간수익 최대차 {((r.iloc[:,0]-r.iloc[:,1]).abs().loc["2004-11-19":]).max()*100:.4f}%p (2004-11 이후)')
print('\n[2] 접합 지점 일간 총수익 (앞뒤 3일, %)')
def trr(c):
    return ((D[c] + D.get(c + '_div', 0)) / D[c].shift(1) - 1) * 100
for c, a, ref in [('tqqq', '2010-02-11', None), ('qld', '2006-06-21', None), ('schd', '2011-10-20', 'VEIPX'), ('gld', '2004-11-18', None), ('gld', '2000-08-30', None)]:
    i = D.index.get_loc(pd.Timestamp(a)); w = trr(c).iloc[i - 3:i + 3].round(3)
    print(f'  {c} {a}:', dict(zip(w.index.strftime('%m-%d'), w.values)), ' QQQ:', list(((D.qqq / D.qqq.shift(1) - 1) * 100).iloc[i - 3:i + 3].round(2).values))
print('\n[3] 비레버리지 자산 |일간 총수익| > 15% / 레버리지 > 45%')
for c, th in [('qqq', .15), ('schd', .15), ('gld', .15), ('qld', .35), ('tqqq', .45)]:
    rr = trr(c) / 100; big = rr[rr.abs() > th]; print(f'  {c}: {len(big)}건', {k.date().isoformat(): round(v * 100, 1) for k, v in big.items()})
print('\n[4] 연도별 총수익: 새 합성 vs 기존 앱 합성 (상장 전 구간, %)')
def yr(s): return (s.resample('YE').last().pct_change() * 100).round(1)
o_t = old['tqqq']; o_s = old['schd'] * (1 + 0.033 / 252) ** np.arange(len(old))
n_t = (D.tqqq + D.tqqq_div).div(D.tqqq.shift(1)).fillna(1).cumprod(); n_s = (D.schd + D.schd_div).div(D.schd.shift(1)).fillna(1).cumprod()
n_g = D.gld; o_g = da['gold']
T = pd.DataFrame({'TQQQ 새': yr(n_t), 'TQQQ 기존': yr(o_t), 'SCHD 새': yr(n_s), 'SCHD 기존(+3.3%)': yr(o_s), 'GLD 새': yr(n_g), 'GLD 기존': yr(o_g)}).loc['2000':'2011']
T.index = T.index.year; print(T.to_string())
print('\n[5] 현금지수: 연 수익 1999-12-22~, 앱 내장 CASH_MV 대비')
c = D['cash']; y = (D.index[-1] - pd.Timestamp('1999-12-22')).days / 365.25
print(f'  새 현금(T-bill−0.09%) 연 {((c.iloc[-1]/c.loc["1999-12-22"])**(1/y)-1)*100:.2f}% · 음수 일수익 일수 {int((D.cash_ret<0).sum())} (T-bill < 0.09% 구간)')
print('\n[6] SCHD 합성 구간 배당: 연간 합/연평균가 (%):', ((D.schd_div.groupby(D.index.year).sum() / D.schd.groupby(D.index.year).mean()) * 100).round(2).loc[1999:2012].to_dict())
print('\n[7] 환율 범위', D.fx.min(), '~', D.fx.max(), ' 마지막 5일', D.fx.tail(5).round(1).tolist())
