"""포트폴리오 시뮬레이터 — index.html v18.4 runBacktest 의 이식 + 후보 전략용 일반화.

구조(앱과 동일): SCHD 바닥 f(기본 10%, 팔지 않음) + 래더 R = 1 − SCHD
  래더 안: TQQQ w, 방어 (1−w) — 방어 구성은 defense(dict 자산→비율 배열/상수, 기본 GLD .7 · SGOV .3)
체결: w[i]·방어구성[i] 는 i 일 종가에 적용되는 목표(신호는 i−1 이전 정보로 만든다 — 신호 함수의 책임).
리밸런싱: 래더 목표 벡터가 마지막 체결 목표와 band 이상 다르면(기본 0 = 바뀌면 항상) 래더 전체를 목표로.
         periodic='M'|'Q' 이면 그 주기 첫 거래일에 목표가 같아도 재조정.
적립: 주/월/일 첫 거래일 종가, 목표 대비 부족분 비례 배분(스티어링). 배당·분배금도 세후 금액을 같은 방식으로.
세금: 연 실현손익(평균단가, 체결일 환율) − 공제 × 세율, 다음 해 첫 거래일에 SCHD 밖에서 차감. 연말 비과세 한도 수확.
수수료: 모든 매수·매도 금액 × fee.
"""
import math
from dataclasses import dataclass, field
import numpy as np
from .baseline import wk_key
from .data import app_schd_div_on

SG_UNIT = 100.0


@dataclass
class Config:
    start: str = '1999-12-22'
    end: str = None
    init: float = 100000.0
    contrib: float = 250.0
    cad: str = 'weekly'
    fee: float = 0.001
    tax_on: bool = True
    harv: bool = True
    div_tax: float = 0.154
    exempt: float = 2_500_000.0
    rate: float = 0.22
    fx_fallback: float = 1380.0
    schd_floor: float = 0.10          # 바닥(팔지 않는 자산) 비율
    floor_asset: str = 'SCHD'         # 바닥 자산 (2단계 종목 자유화: QQQ·SPY·GLD … 또는 비율 0 으로 없앰)
    band: float = 0.0
    periodic: str = None
    bms: tuple = ('QQQ', 'TQQQ')


@dataclass
class Result:
    dates: list
    val: np.ndarray
    invested: np.ndarray
    flows: list
    irr: float
    final: float
    rebals: int
    hv: int
    tax: float
    traded: float
    w: np.ndarray
    bm: dict = field(default_factory=dict)
    extra: dict = field(default_factory=dict)


def xirr_js(flows):
    """앱 xirr: flows [(t년, 금액)], 이분법 100회 (-0.95, 9)"""
    def f(r): return sum(v / (1 + r) ** t for t, v in flows)
    lo, hi = -0.95, 9.0; flo, fhi = f(lo), f(hi)
    if not (math.isfinite(flo) and math.isfinite(fhi)) or flo * fhi > 0: return None
    for _ in range(100):
        m = (lo + hi) / 2; fm = f(m)
        if flo * fm <= 0: hi = m; fhi = fm
        else: lo = m; flo = fm
    return (lo + hi) / 2


def _days_between(d0, d1):
    import datetime as dt
    a = dt.date(int(d0[:4]), int(d0[5:7]), int(d0[8:10])); b = dt.date(int(d1[:4]), int(d1[5:7]), int(d1[8:10]))
    return (b - a).days


def run(mkt, w, cfg=None, defense=None, extra_assets=(), offense=None):
    """w: 길이 n 배열(래더 안 공격 비중). defense: {자산: 상수 또는 길이 n 배열} (방어 몫 안의 비율, 합 1).
    offense: 공격 몫 구성 {자산: 비율} (기본 TQQQ 100%). 바닥 자산은 cfg.floor_asset (내부 이름 '_FLOOR').
    래더 자산 이름은 시장 데이터 이름 그대로(SCHD 를 래더에 쓰면 바닥과 별도 보유). 'SCHDL' 은 'SCHD' 별칭.
    extra_assets: 추가 자산 (예: 'TLT')"""
    cfg = cfg or Config()
    defense = defense or {'GLD': 0.7, 'SGOV': 0.3}
    offense = offense or {'TQQQ': 1.0}
    A = ['TQQQ', 'GLD', 'SGOV', '_FLOOR'] + [a for a in extra_assets if a not in ('TQQQ', 'GLD', 'SGOV')]
    for a in list(offense) + list(defense):
        if a not in A: A.append(a)
    NA = len(A); iS = A.index('_FLOOR'); iC = A.index('SGOV')
    if mkt.mode == 'app':
        assert cfg.floor_asset == 'SCHD', '앱 호환 모드는 바닥 SCHD 만'
    dates = mkt.dates; n = len(dates)
    i0 = next(i for i, d in enumerate(dates) if d >= cfg.start)
    i1 = n - 1 if cfg.end is None else max(i for i, d in enumerate(dates) if d <= cfg.end)
    app = (mkt.mode == 'app')

    def pxcol(a):
        if a == 'SGOV': return None
        return mkt.px[_src(a, cfg)]
    PX = [pxcol(a) for a in A]
    DV = [None if a == 'SGOV' else mkt.div.get(_src(a, cfg)) for a in A]
    offw = {a: (np.full(n, float(v)) if np.isscalar(v) else np.asarray(v, float)) for a, v in offense.items()}
    off_idx = [(A.index(a), arr) for a, arr in offw.items()]
    defw = {a: (np.full(n, float(v)) if np.isscalar(v) else np.asarray(v, float)) for a, v in defense.items()}
    def_idx = [(A.index(a), arr) for a, arr in defw.items()]
    fee = cfg.fee; SF = cfg.schd_floor
    TAX_ON = cfg.tax_on; HARV = TAX_ON and cfg.harv; DIV_T = cfg.div_tax if TAX_ON else 0.0
    EXM, RATE = cfg.exempt, cfg.rate

    sh = [0.0] * NA; cost = [0.0] * NA
    st = dict(realized=0.0, tax=0.0, hv=0, traded=0.0)

    def prices(i):
        return [SG_UNIT if a == 'SGOV' else float(PX[k][i]) for k, a in enumerate(A)]

    def fx_of(i):
        v = mkt.fx[i]
        return float(v) if (v == v and v > 100) else cfg.fx_fallback

    def ladder_tl(i):
        wi = float(w[i]); d = 1.0 - wi
        tl = [0.0] * NA
        for k, arr in off_idx: tl[k] += wi * float(arr[i])
        for k, arr in def_idx: tl[k] += d * float(arr[i])
        return tl

    def kg_fr(vals, tot, tl):
        S0 = vals[iS]; Sf = SF * tot; keep = S0 >= Sf; S = min(tot, S0 if keep else Sf); s0 = S / tot if tot > 0 else 0.0; rr = 1 - s0
        tf = [x * rr for x in tl]; tf[iS] = s0
        return tf, S, keep

    def steer_in(amt, p, tl):
        vals = [sh[k] * p[k] for k in range(NA)]; tot = sum(vals) + amt
        tf, S, keep = kg_fr(vals, tot, tl)
        gap = [max(0.0, tf[k] * tot - vals[k]) for k in range(NA)]; sp = sum(gap)
        alloc = [amt * g / sp for g in gap] if sp > 1e-9 else [amt * x for x in tf]
        for k in range(NA):
            a = alloc[k]
            if a > 0 and p[k] > 0 and math.isfinite(p[k]):
                sh[k] += a * (1 - fee) / p[k]; cost[k] += a; st['traded'] += a

    def settle_tax(yfx, p):
        if not TAX_ON: st['realized'] = 0.0; return
        taxK = max(0.0, st['realized'] - EXM) * RATE; st['realized'] = 0.0
        if taxK > 0:
            taxUSD = taxK / yfx; v = sum(sh[k] * p[k] for k in range(NA))
            if v > 0 and 0 < taxUSD < v:
                v5 = sh[iS] * p[iS]; vL = v - v5
                if vL > taxUSD:
                    f2 = (vL - taxUSD) / vL
                    for k in range(NA):
                        if k == iS: continue
                        sh[k] *= f2; cost[k] *= f2
                else:
                    fct = (v - taxUSD) / v
                    for k in range(NA): sh[k] *= fct; cost[k] *= fct
                st['tax'] += taxUSD

    def harvest(p, yfx):
        if not HARV: return
        room = EXM - st['realized']
        if not room > 1000: return
        ords = []
        for k in range(NA):
            avg = cost[k] / sh[k] if sh[k] > 0 else 0.0
            gf = (p[k] - avg) / p[k] if (sh[k] > 1e-9 and p[k] > 0) else 0.0
            ords.append((k, avg, gf))
        ords = [o for o in ords if o[2] > 0.01 and math.isfinite(p[o[0]])]
        ords.sort(key=lambda o: -o[2])
        did = False
        for k, avg, gf in ords:
            if not room > 1000: break
            x = min(sh[k] * 0.999, room / (yfx * (p[k] - avg)))
            if not x > 0: continue
            g = x * (p[k] - avg) * yfx; st['realized'] += g; room -= g
            proceeds = x * p[k] * (1 - fee)
            sh[k] -= x; cost[k] -= x * avg
            sh[k] += proceeds * (1 - fee) / p[k]; cost[k] += proceeds; did = True
            st['traded'] += 2 * x * p[k]
        if did: st['hv'] += 1

    def rebalance(p, tl, fxN):
        vals = [sh[k] * p[k] for k in range(NA)]; tot = sum(vals)
        if not tot > 0: return False
        tf, S, keep = kg_fr(vals, tot, tl)
        traded = sum(abs(tf[k] * tot - vals[k]) for k in range(NA))
        net = (tot - S) - traded * fee
        new = [net * tl[k] / p[k] if (p[k] > 0 and math.isfinite(p[k])) else 0.0 for k in range(NA)]
        new[iS] = sh[iS] if keep else ((S / p[iS]) if (p[iS] > 0 and math.isfinite(p[iS])) else 0.0)
        for k in range(NA):
            if not (p[k] > 0 and math.isfinite(p[k])): continue
            avg = cost[k] / sh[k] if sh[k] > 0 else 0.0
            if new[k] < sh[k]:
                st['realized'] += (sh[k] - new[k]) * (p[k] - avg) * fxN; cost[k] = avg * new[k]
            else:
                cost[k] += (new[k] - sh[k]) * p[k]
        sh[:] = new; st['traded'] += traded
        return True

    t0d = dates[i0]
    yrs = lambda d: _days_between(t0d, d) * 86400000 / 31557600000
    flows = []; invested = 0.0; rebals = 0
    vals_out = np.empty(i1 - i0 + 1); inv_out = np.empty(i1 - i0 + 1)
    lastTl = None; lastWk = lastYm = None; curYear = None; lastPer = None
    for i in range(i0, i1 + 1):
        d = dates[i]; p = prices(i); tl = ladder_tl(i)
        if i > i0 and d[:4] != curYear:
            settle_tax(fx_of(i), p); curYear = d[:4]
        if i > i0:
            dp = dates[i - 1]
            # 배당·분배금 → 세후 스티어링 재투자 (앱 순서: SCHD → SGOV → 그 밖)
            if app:
                if sh[iS] > 0 and p[iS] > 0:
                    dps = app_schd_div_on(d, dp, p[iS])
                    if dps > 0:
                        g = sh[iS] * dps; steer_in(g - g * DIV_T, p, tl)
                if sh[iC] > 0:
                    gr = mkt.cash_idx[i] / mkt.cash_idx[i - 1] - 1
                    if gr > 0:
                        g = sh[iC] * SG_UNIT * gr; steer_in(g - g * DIV_T, p, tl)
            else:
                for k in sorted(range(NA), key=lambda k: (k != iS, k != iC, k)):
                    if k == iC:
                        if sh[iC] > 0:
                            gr = float(mkt.cash_ret[i])
                            if gr > 0:
                                g = sh[iC] * SG_UNIT * gr; steer_in(g - g * DIV_T, p, tl)
                            elif gr < 0:
                                sh[iC] *= (1 + gr)
                        continue
                    dv = DV[k]
                    if dv is None or sh[k] <= 0: continue
                    dps = float(dv[i])
                    if dps > 0:
                        g = sh[k] * dps; steer_in(g - g * DIV_T, p, tl)
        if i == i0:
            if cfg.init > 0:
                invested += cfg.init; flows.append((yrs(d), -cfg.init)); steer_in(cfg.init, p, tl); rebals += 1
            lastTl = tl; lastWk = wk_key(d); lastYm = d[:7]; curYear = d[:4]; lastPer = _per_key(d, cfg.periodic)
        else:
            ym = d[:7]; wk = wk_key(d)
            due = cfg.cad == 'daily' or (cfg.cad == 'weekly' and wk != lastWk) or (cfg.cad == 'monthly' and ym != lastYm)
            if due and cfg.contrib > 0:
                invested += cfg.contrib; flows.append((yrs(d), -cfg.contrib)); steer_in(cfg.contrib, p, tl)
            lastWk = wk; lastYm = ym
            dmax = max(abs(tl[k] - lastTl[k]) for k in range(NA))
            per = _per_key(d, cfg.periodic); per_due = cfg.periodic is not None and per != lastPer
            if (dmax >= cfg.band - 1e-9 and dmax > 0) or per_due:
                if rebalance(p, tl, fx_of(i)): rebals += 1
                lastTl = tl
            lastPer = per
        nx = dates[i + 1][:4] if i < i1 else None
        if (nx and nx != d[:4]) or i == i1: harvest(p, fx_of(i))
        if i == i1: settle_tax(fx_of(i), p)
        vals_out[i - i0] = sum(sh[k] * p[k] for k in range(NA)); inv_out[i - i0] = invested
    flows.append((yrs(dates[i1]), float(vals_out[-1])))
    res = Result(dates=dates[i0:i1 + 1], val=vals_out, invested=inv_out, flows=flows, irr=xirr_js(flows), final=float(vals_out[-1]),
                 rebals=rebals, hv=st['hv'], tax=st['tax'], traded=st['traded'], w=np.asarray(w[i0:i1 + 1], float))
    res.bm = _benchmarks(mkt, cfg, i0, i1)
    return res


def _src(a, cfg):
    if a == '_FLOOR': return cfg.floor_asset
    if a == 'SCHDL': return 'SCHD'
    return a


def _per_key(d, per):
    if per is None: return None
    if per == 'M': return d[:7]
    if per == 'Q': return d[:4] + str((int(d[5:7]) - 1) // 3)
    if per == 'Y': return d[:4]
    raise ValueError(per)


def _benchmarks(mkt, cfg, i0, i1):
    """동일 적립 매수보유(세전, 수수료 적용). v2 모드는 배당 재투자(총수익), 앱 모드는 가격만(앱과 동일)."""
    out = {}
    for b in cfg.bms:
        p = mkt.px[b]; dv = mkt.div.get(b); shb = 0.0; v = np.empty(i1 - i0 + 1); lastWk = lastYm = None
        for i in range(i0, i1 + 1):
            d = mkt.dates[i]
            if i > i0 and dv is not None and mkt.mode == 'v2' and dv[i] > 0: shb += shb * dv[i] / p[i]
            if i == i0:
                if cfg.init > 0: shb += cfg.init * (1 - cfg.fee) / p[i]
                lastWk = wk_key(d); lastYm = d[:7]
            else:
                wk = wk_key(d); ym = d[:7]
                due = cfg.cad == 'daily' or (cfg.cad == 'weekly' and wk != lastWk) or (cfg.cad == 'monthly' and ym != lastYm)
                if due and cfg.contrib > 0: shb += cfg.contrib * (1 - cfg.fee) / p[i]
                lastWk = wk; lastYm = ym
            v[i - i0] = shb * p[i]
        out[b] = v
    return out
