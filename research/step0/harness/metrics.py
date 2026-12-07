"""run_app.js 결과(JSON)에서 성과 지표를 계산한다.
- IRR: 앱 xirr 값(금액가중) 그대로 + 검산용으로 같은 현금흐름을 다시 풀어 비교
- CAGR/MDD/회복/Calmar/Sortino/Ulcer: 적립 현금흐름을 제거한 시간가중(TWR) 지수 기준
  r_t = (V_t - F_t) / V_{t-1} - 1,  F_t = 그날 입금액(적립금은 당일 종가에 매수되어 V_t 에 포함)
- MDD(앱 방식): 평가금액(입금 포함) 고점 대비 — 앱 화면에 표시되는 값
"""
import json, sys
import numpy as np, pandas as pd


def xirr(dates, flows):
    t = np.array([(d - dates[0]).days / 365.25 for d in dates])
    f = lambda r: np.sum(flows / (1 + r) ** t)
    lo, hi = -0.95, 9.0
    for _ in range(200):
        m = (lo + hi) / 2
        if f(lo) * f(m) <= 0: hi = m
        else: lo = m
    return (lo + hi) / 2


def nav_metrics(val, flow, dates, rf_daily=None):
    val = np.asarray(val, float); flow = np.asarray(flow, float)
    r = np.empty(len(val)); r[0] = 0.0
    r[1:] = (val[1:] - flow[1:]) / val[:-1] - 1
    nav = np.cumprod(1 + r)
    yrs = (dates[-1] - dates[0]).days / 365.25
    cagr = nav[-1] ** (1 / yrs) - 1
    peak = np.maximum.accumulate(nav); dd = nav / peak - 1
    mdd = dd.min(); it = int(dd.argmin()); ip = int(np.argmax(nav[:it + 1] == peak[it]))
    rec = np.where(nav[it:] >= peak[it])[0]
    ir = it + int(rec[0]) if len(rec) else None
    # 가장 긴 수면 아래(고점 미회복) 기간
    under, longest, start = False, (0, None, None), None
    for i in range(len(nav)):
        if dd[i] < 0 and not under: under, start = True, i - 1
        if dd[i] >= 0 and under:
            under = False; L = (dates[i] - dates[start]).days
            if L > longest[0]: longest = (L, dates[start], dates[i])
    if under:
        L = (dates[-1] - dates[start]).days
        if L > longest[0]: longest = (L, dates[start], None)
    dr = r[1:]
    ann_vol = dr.std(ddof=1) * np.sqrt(252)
    downside = np.sqrt(np.mean(np.minimum(dr, 0) ** 2)) * np.sqrt(252)
    ann_mean = dr.mean() * 252
    sortino = ann_mean / downside if downside > 0 else np.nan
    ulcer = np.sqrt(np.mean((dd * 100) ** 2))
    return dict(cagr=cagr, mdd=mdd, peak=dates[ip], trough=dates[it], recov=(dates[ir] if ir is not None else None),
                rec_days=((dates[ir] - dates[ip]).days if ir is not None else None),
                longest_uw=longest, vol=ann_vol, sortino=sortino, calmar=cagr / abs(mdd) if mdd < 0 else np.nan,
                ulcer=ulcer, nav=nav, dd=dd, dates=dates)


def analyze(path):
    d = json.load(open(path))
    D = pd.DataFrame(d['days'], columns=['date', 'val', 'inv', 'reg', 'QQQ', 'QLD', 'TQQQ', 'GLD'])
    D['date'] = pd.to_datetime(D['date'])
    D = D[D['inv'] > 0].reset_index(drop=True)          # 첫 입금 전(평가금액 0) 구간 제외
    dates = list(D['date'])
    flow = D['inv'].diff().fillna(D['inv'].iloc[0]).values
    yrs = (dates[-1] - dates[0]).days / 365.25
    out = {}
    for name, col in [('전략', 'val'), ('QQQ', 'QQQ'), ('QLD', 'QLD'), ('TQQQ', 'TQQQ')]:
        v = D[col].astype(float).values
        m = nav_metrics(v, flow, dates)
        # IRR 검산(같은 현금흐름)
        fl = -flow.copy(); fl[-1] += v[-1]
        m['irr_chk'] = xirr(dates, fl)
        pk = np.maximum.accumulate(v); m['mdd_val'] = (v / pk - 1).min()
        m['final'] = v[-1]
        out[name] = m
    out['전략']['irr_app'] = d['irr']; out['전략']['mdd_app'] = d['mddApp']
    W = pd.DataFrame(d['w'], columns=['date', 'w', 'wBase', 'reg', 'synth'])
    wchg = (W['w'].diff().fillna(0) != 0).sum()
    out['meta'] = dict(start=d['start'], end=d['end'], yrs=yrs, invested=d['invested'], rebals=d['rebals'],
                       reb_per_yr=(d['rebals'] - (1 if d['opt']['init'] > 0 else 0)) / yrs, wchg=int(wchg),
                       tax=d['taxUSD'], harv=d['harvests'], opt=d['opt'],
                       pct_w0=float((W['w'] == 0).mean()), pct_w1=float((W['w'] >= 0.999).mean()),
                       avg_w=float(W['w'].mean()))
    return out


def fmt_row(name, m):
    rd = f"{m['rec_days']}일 ({m['peak'].date()}→{m['trough'].date()}→{m['recov'].date() if m['recov'] is not None else '미회복'})"
    lu = m['longest_uw']
    return (f"| {name} | ${m['final']:,.0f} | {m.get('irr_app', m['irr_chk'])*100:.2f}% | {m['cagr']*100:.2f}% | "
            f"{m['mdd']*100:.1f}% | {m['mdd_val']*100:.1f}% | {rd} | {lu[0]}일 | {m['calmar']:.2f} | {m['sortino']:.2f} | {m['ulcer']:.1f} | {m['vol']*100:.1f}% |")


if __name__ == '__main__':
    for p in sys.argv[1:]:
        o = analyze(p); M = o['meta']
        print(f"\n### {p}\n기간 {M['start']} ~ {M['end']} ({M['yrs']:.2f}년) · 총입금 ${M['invested']:,.0f} · 옵션 {M['opt']['init']}/{M['opt']['contrib']}/{M['opt']['cad']} fee {M['opt']['fee']}% tax {M['opt']['taxOn']} harv {M['opt']['harv']}")
        print("| 구분 | 최종자산 | IRR(금액가중) | CAGR(TWR) | MDD(TWR) | MDD(평가금액·앱방식) | MDD 회복기간 | 최장 수면하 | Calmar | Sortino | Ulcer | 연변동성 |")
        print("|---|---|---|---|---|---|---|---|---|---|---|---|")
        for k in ['전략', 'QQQ', 'QLD', 'TQQQ']:
            print(fmt_row(k, o[k]))
        s = o['전략']
        print(f"IRR 앱 {s['irr_app']*100:.4f}% vs 검산 {s['irr_chk']*100:.4f}% · MDD 앱 {s['mdd_app']*100:.2f}% vs 재계산 {s['mdd_val']*100:.2f}%")
        print(f"리밸런싱 {M['rebals']}회 (연 {M['reb_per_yr']:.1f}회) · 목표비중 변경일 {M['wchg']} · 누적 양도세 ${M['tax']:,.0f} · 연말수확 {M['harv']}회 · "
              f"평균 TQQQ 래더비중 {M['avg_w']*100:.1f}% · w=0 비율 {M['pct_w0']*100:.1f}% · w=100% 비율 {M['pct_w1']*100:.1f}%")
