"""후보 신호. 모두 Ctx(확장 가격 c.p, 주간 판정) 위에서 만든다.
반환 규칙: tgt_*() → ext 길이 일별 목표 T[j] (j 종가까지 정보만), 판정일 외 nan 가능 → c.hold_weekly(T) 로 체결 비중.
방어 구성: def_*() → {자산: 시장 길이 배열} (방어 몫 안의 비율, 합 1, 주간 유지)
"""
import numpy as np, pandas as pd
from lib import r2


def runlen(mask):
    """연속 True 일수"""
    out = np.zeros(len(mask), int); k = 0
    for i, v in enumerate(mask):
        k = k + 1 if v else 0; out[i] = k
    return out


# ---------- 노출(래더 TQQQ 비중) 신호 ----------
def tgt_sma(c, N, band, confirm):
    """QQQ > N일선 → 1, 아래 → 0. 밴드(히스테리시스) ±band, 확인기간 confirm 일 연속."""
    s = c.sma(N); p = c.p
    lo = runlen(p < s * (1 - band)); hi = runlen(p > s * (1 + band)); cf = max(1, int(confirm))
    def step(j, on):
        if on is None: on = True
        if s[j] != s[j]: return 1.0, on
        if on and lo[j] >= cf: on = False
        elif (not on) and hi[j] >= cf: on = True
        return (1.0 if on else 0.0), on
    return c.weekly_state(step)


def tgt_dualma(c, f, sl, band):
    F = c.sma(f); S = c.sma(sl)
    def step(j, on):
        if on is None: on = True
        if S[j] != S[j]: return 1.0, on
        if on and F[j] < S[j] * (1 - band): on = False
        elif (not on) and F[j] > S[j] * (1 + band): on = True
        return (1.0 if on else 0.0), on
    return c.weekly_state(step)


def tgt_tsmom(c, L, skip):
    """12-1 형 시계열 모멘텀: (L개월 전 → skip개월 전) QQQ 수익 > 같은 기간 현금 수익 → 1"""
    p, C = c.p, c.cash; a, b = 21 * L, 21 * skip
    T = np.full(c.N, np.nan)
    for i in c.wsi:
        j = i - 1
        if j - a < 0: T[j] = 1.0; continue
        T[j] = 1.0 if (p[j - b] / p[j - a] - 1) > (C[j - b] / C[j - a] - 1) else 0.0
    return T


def tgt_mombreadth(c, M, skip):
    """모멘텀 폭: 룩백 1..M개월 중 QQQ 가 현금을 이긴 비율 = 비중 (점진형)"""
    p, C = c.p, c.cash; b = 21 * skip
    T = np.full(c.N, np.nan)
    for i in c.wsi:
        j = i - 1; votes = []
        for L in range(1, M + 1):
            a = 21 * (L + skip)
            if j - a < 0: continue
            votes.append((p[j - b] / p[j - a]) > (C[j - b] / C[j - a]))
        T[j] = float(np.mean(votes)) if votes else 1.0
    return r2(T)


def tgt_vol(c, tv, N):
    """변동성 타깃: min(1, tv / (3 × N일 실현변동성))"""
    v = c.rvol(N)
    T = np.where(v > 0, np.minimum(1.0, tv / (3 * v)), 1.0)
    T[np.isnan(v)] = 1.0
    return r2(T)


def tgt_ddladder(c, W, a, b):
    """낙폭 래더(위험 축소형): W일 고점 대비 낙폭 dd ≥ −a → 1, ≤ −b → 0, 사이 선형"""
    hi = c.rollmax(W); dd = c.p / hi - 1
    return r2(np.clip((dd + b) / (b - a), 0, 1))


def tgt_contrarian(c, w0, b):
    """낙폭 래더(역발상형): 사상최고가 대비 낙폭이 깊을수록 비중↑. 평시 w0, 낙폭 b 에서 1"""
    ath = np.maximum.accumulate(c.p); dd = c.p / ath - 1
    return r2(np.clip(w0 + (1 - w0) * (-dd) / b, 0, 1))


# ---------- 방어 구성 ----------
def _tr(c, a):
    m = c.m
    if a == 'SGOV': return m.cash_idx.astype(float)
    src = 'SCHD' if a == 'SCHDL' else a
    p = m.px[src].astype(float); d = m.div.get(src, np.zeros(len(p)))
    g = np.r_[1.0, (p[1:] + d[1:]) / p[:-1]]
    return np.cumprod(g)


def _hold_mkt(c, arrs_fn, default):
    """시장 구간 주간 유지: 주 첫 거래일 i 에 arrs_fn(j=i−1) 결과 채택"""
    m = c.m; n = len(m.dates); ws = c.ws[c.off:]
    keys = list(default.keys())
    out = {k: np.empty(n) for k in keys}; cur = dict(default)
    for i in range(n):
        if ws[i] and i > 0:
            r = arrs_fn(i - 1)
            if r is not None: cur = r
        for k in keys: out[k][i] = cur.get(k, 0.0)
    return out


def def_rotation(c, L, k, universe=('GLD', 'SCHDL', 'SGOV')):
    """방어 자산 상대모멘텀: L개월 총수익 상위 k개 균등. 현금(SGOV)도 순위에 포함(=절대모멘텀 기준선 역할).
    룩백 데이터가 부족한 초기에는 기준선 방어(GLD 70 / SGOV 30)."""
    TR = {a: _tr(c, a) for a in universe}; lb = 21 * L
    default = {a: 0.0 for a in universe}; default['GLD'] = 0.7; default['SGOV'] = 0.3
    def f(j):
        if j - lb < 0: return None
        mom = sorted(universe, key=lambda a: -(TR[a][j] / TR[a][j - lb]))
        r = {a: 0.0 for a in universe}
        for a in mom[:k]: r[a] = 1.0 / k
        return r
    return _hold_mkt(c, f, default)


def def_goldtrend(c, N, g=0.7):
    """금 추세 필터: GLD > N일선이면 GLD g / SGOV 1−g, 아래면 SGOV 100%"""
    gp = c.m.px['GLD'].astype(float); cs = np.cumsum(np.r_[0, gp]); s = np.full(len(gp), np.nan); s[N - 1:] = (cs[N:] - cs[:-N]) / N
    default = {'GLD': g, 'SGOV': 1 - g}
    def f(j):
        if s[j] != s[j]: return None
        return {'GLD': g, 'SGOV': 1 - g} if gp[j] > s[j] else {'GLD': 0.0, 'SGOV': 1.0}
    return _hold_mkt(c, f, default)


def def_static(**fr):
    return dict(fr)
