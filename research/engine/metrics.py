"""성과 지표 (0단계 하네스와 같은 정의).
- IRR: 금액가중(앱 xirr 와 같은 현금흐름)
- CAGR/MDD/회복/Calmar/Sortino/Ulcer/변동성: 적립 현금흐름을 뺀 시간가중(TWR) 지수
  r_t = (V_t − F_t)/V_{t−1} − 1,  F_t = 그날 입금액
- MDD(앱): 평가금액(입금 포함) 고점 대비
"""
import datetime as dt
import numpy as np


def _d(s): return dt.date(int(s[:4]), int(s[5:7]), int(s[8:10]))


def twr(val, invested):
    val = np.asarray(val, float); flow = np.diff(np.r_[0.0, invested])
    r = np.zeros(len(val))
    ok = val[:-1] > 0
    r[1:][ok] = (val[1:][ok] - flow[1:][ok]) / val[:-1][ok] - 1
    return r


def summarize(res, start=None, end=None):
    """res: sim.Result. start/end 로 잘라 볼 수 있다(그 구간 TWR 지표만; IRR 은 전체 결과값)."""
    dates = res.dates; val = res.val; inv = res.invested
    a = 0 if start is None else next(i for i, d in enumerate(dates) if d >= start)
    b = len(dates) - 1 if end is None else max(i for i, d in enumerate(dates) if d <= end)
    r = twr(val, inv)[a:b + 1].copy(); r[0] = 0.0
    nav = np.cumprod(1 + r); D = [_d(x) for x in dates[a:b + 1]]
    yrs = (D[-1] - D[0]).days / 365.25
    cagr = nav[-1] ** (1 / yrs) - 1 if yrs > 0 else np.nan
    pk = np.maximum.accumulate(nav); dd = nav / pk - 1
    it = int(dd.argmin()); mdd = float(dd[it]); ip = int(np.argmax(nav[:it + 1] == pk[it]))
    rec = np.where(nav[it:] >= pk[it])[0]; ir = it + int(rec[0]) if len(rec) else None
    longest = 0; s0 = None
    for i in range(len(nav)):
        if dd[i] < 0 and s0 is None: s0 = i - 1
        if dd[i] >= 0 and s0 is not None: longest = max(longest, (D[i] - D[s0]).days); s0 = None
    if s0 is not None: longest = max(longest, (D[-1] - D[s0]).days)
    dr = r[1:]
    vol = dr.std(ddof=1) * np.sqrt(252)
    down = np.sqrt(np.mean(np.minimum(dr, 0) ** 2)) * np.sqrt(252)
    sortino = dr.mean() * 252 / down if down > 0 else np.nan
    ulcer = float(np.sqrt(np.mean((dd * 100) ** 2)))
    v = val[a:b + 1]; pv = np.maximum.accumulate(v); mdd_app = float(np.where(pv > 0, v / np.where(pv > 0, pv, 1) - 1, 0).min())   # 앱: peak>0 일 때만
    nreb = res.rebals - (1 if (start is None and res.invested[0] > 0) else 0)
    return dict(final=float(val[b]), irr=res.irr, cagr=cagr, mdd=mdd, mdd_app=mdd_app,
                peak=dates[a + ip], trough=dates[a + it], recov=(dates[a + ir] if ir is not None else None),
                rec_days=((D[ir] - D[ip]).days if ir is not None else None), longest_uw=longest,
                calmar=(cagr / abs(mdd) if mdd < 0 else np.nan), sortino=sortino, ulcer=ulcer, vol=vol,
                reb_per_yr=nreb / yrs if yrs > 0 else np.nan, rebals=res.rebals, tax=res.tax, yrs=yrs)


def irr_window(res, start, end):
    """구간 IRR: 시작일 평가금액을 초기 투자로 보고 구간 내 적립·종료 평가금액으로 금액가중 수익률."""
    from .sim import xirr_js
    dates = res.dates
    a = next(i for i, d in enumerate(dates) if d >= start); b = max(i for i, d in enumerate(dates) if d <= end)
    t0 = _d(dates[a]); fl = [(0.0, -float(res.val[a]))]
    for i in range(a + 1, b + 1):
        f = res.invested[i] - res.invested[i - 1]
        if f > 0: fl.append(((_d(dates[i]) - t0).days / 365.25, -float(f)))
    fl.append(((_d(dates[b]) - t0).days / 365.25, float(res.val[b])))
    return xirr_js(fl)


def bm_summary(res, name):
    """동일 적립 벤치마크(세전)"""
    from types import SimpleNamespace
    from .sim import xirr_js
    v = res.bm[name]; t0 = _d(res.dates[0]); fl = []
    prev = 0.0
    for i, d in enumerate(res.dates):
        f = res.invested[i] - prev; prev = res.invested[i]
        if f > 0: fl.append(((_d(d) - t0).days * 86400000 / 31557600000, -float(f)))
    fl.append(((_d(res.dates[-1]) - t0).days * 86400000 / 31557600000, float(v[-1])))
    fake = SimpleNamespace(dates=res.dates, val=v, invested=res.invested, irr=xirr_js(fl), rebals=0, tax=0.0)
    return summarize(fake)


def fmt_pct(x, d=2): return '–' if x is None or x != x else f'{x * 100:.{d}f}%'
