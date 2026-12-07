"""2단계 후보 전략 라이브러리.

공통 규칙 (기준선과 동일하게 맞춤)
- 포트폴리오 틀: SCHD 바닥 10%(팔지 않음) + 래더(TQQQ w, 방어 1−w). 방어 기본 GLD 70 / SGOV 30.
- 판정: 새 주 첫 거래일 i 에 직전 거래일 j = i−1 종가까지의 정보로 목표를 정하고 그 주 내내 유지(룩어헤드 없음).
  → 모든 신호는 '일별 목표 T[j] (j 까지의 정보만 사용)' 를 만들고 hold_weekly 로 주간 체결 비중으로 바꾼다.
- 신호 가격: QQQ 종가. 장기 룩백의 워밍업을 위해 1999-03-10 이전은 ^NDX 가격지수를 QQQ 에 연결(1995-01-03~).
  (기준선 신호는 앱 원문 그대로 QQQ 만 사용)
- 비중은 기준선처럼 0.01 단위 반올림(작은 변동으로 매일 리밸런싱되는 것 방지).
- 비용·세금·적립: 기준선과 같은 시뮬레이터(engine.sim, v2 모드: 실제 배당·T-bill 현금).
"""
import os, sys, math
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..'))
from engine.data import load_v2, RAW
from engine.baseline import compute_series, wk_key, js_round2
from engine.sim import run, Config
from engine.metrics import summarize

IS_START, IS_END = '1999-12-22', '2014-12-31'
OOS_START = '2015-01-01'
EXT_START = '1995-01-03'


class Ctx:
    """시장 데이터 + 신호용 확장 가격(ext) + 주 시작 표시. ext 배열의 off 번째가 시장 첫날(1999-03-10)."""

    def __init__(self, m=None):
        self.m = m or load_v2()
        m = self.m
        nd = pd.read_csv(os.path.join(RAW, 'step1', 'yahoo_csv', '_NDX.csv'), usecols=['date', 'close'])
        nd = nd[(nd.date >= EXT_START) & (nd.date < m.dates[0])]
        q0 = float(m.qqq[0]); nd0 = float(pd.read_csv(os.path.join(RAW, 'step1', 'yahoo_csv', '_NDX.csv')).set_index('date').loc[m.dates[0], 'close'])
        self.ext_dates = list(nd.date) + list(m.dates)
        self.p = np.r_[nd.close.values * q0 / nd0, m.qqq].astype(float)      # 신호용 가격
        self.off = len(nd)
        # 확장 현금지수(T-bill BEY 일할, 1995~) — 시장 구간은 데이터셋 cash 를 그대로 이어 붙임
        tb = pd.read_csv(os.path.join(RAW, 'step1', 'fred', 'DTB3.csv'), names=['date', 'r'], header=0)
        tb = tb[tb.r != '.'].copy(); tb['r'] = tb.r.astype(float) / 100; tb = tb.set_index('date')['r']
        ed = pd.to_datetime(pd.Series(self.ext_dates[:self.off]))
        r = tb.reindex(self.ext_dates[:self.off]).ffill().bfill().values
        bey = 365 * r / (360 - 91 * r); dd = np.r_[1, ed.diff().dt.days.values[1:]] if self.off else np.array([])
        c_pre = np.cumprod(1 + bey * dd / 365) if self.off else np.array([])
        scale = (c_pre[-1] if self.off else 1.0) / m.cash_idx[0]
        self.cash = np.r_[c_pre, m.cash_idx * scale * (1 + (bey[-1] if self.off else 0) / 365)]
        self.N = len(self.p)
        wk = [wk_key(d) for d in self.ext_dates]
        self.ws = np.r_[False, np.array([wk[i] != wk[i - 1] for i in range(1, self.N)])]   # 주 첫 거래일
        self.wsi = np.where(self.ws)[0]
        self._cache = {}

    # ---------- 공통 도구 ----------
    def to_mkt(self, a):
        return np.asarray(a)[self.off:]

    def sma(self, N, x=None):
        x = self.p if x is None else x
        key = ('sma', N, id(x))
        if key in self._cache: return self._cache[key]
        cs = np.cumsum(np.r_[0.0, x]); s = np.full(len(x), np.nan)
        s[N - 1:] = (cs[N:] - cs[:-N]) / N
        self._cache[key] = s; return s

    def rvol(self, N):
        key = ('rvol', N)
        if key in self._cache: return self._cache[key]
        r = np.r_[np.nan, self.p[1:] / self.p[:-1] - 1]
        v = pd.Series(r).rolling(N).std(ddof=0).values * math.sqrt(252)
        self._cache[key] = v; return v

    def rollmax(self, N):
        return pd.Series(self.p).rolling(N, min_periods=1).max().values

    def hold_weekly(self, T, init=1.0):
        """T[j]: j 일 종가까지 정보로 만든 목표(ext 길이). 주 첫 거래일 i 에 T[i−1] 채택, 그 주 유지. → 시장 구간 w"""
        w = np.empty(self.N); cur = init
        T = np.asarray(T, float)
        for i in range(self.N):
            if self.ws[i]:
                t = T[i - 1]
                if t == t: cur = t
            w[i] = cur
        return self.to_mkt(w)

    def weekly_state(self, step):
        """상태 기계형 신호: step(j, state) → (target, state) 를 주 마지막 거래일 j 마다 호출. 반환 T(ext 길이; 판정일 외 nan)"""
        T = np.full(self.N, np.nan); st = None
        for i in self.wsi:
            j = i - 1
            t, st = step(j, st)
            T[j] = t
        return T


def r2(x):
    x = np.asarray(x, float)
    return np.floor(x * 100 + 0.5) / 100


# ---------- 실행 ----------
def cfg_is(**kw):
    return Config(start=IS_START, end=IS_END, **kw)


def evaluate(ctx, w, defense=None, extra=(), band=0.0, periodic=None, start=IS_START, end=IS_END, offense=None, floor=None):
    """floor: (자산, 비율) — 기본 ('SCHD', 0.10)"""
    fa, ff = floor or ('SCHD', 0.10)
    cfg = Config(start=start, end=end, band=band, periodic=periodic, floor_asset=fa, schd_floor=ff)
    res = run(ctx.m, w, cfg, defense=defense, extra_assets=extra, offense=offense)
    s = summarize(res)
    s['res'] = res
    return s


def baseline_w(ctx, P=None):
    return compute_series(ctx.m.dates, ctx.m.qqq, P)['w']


# ---------- 선정 규칙 (사전 고정) ----------
def select(grid_df, keys, base, score='calmar'):
    """grid_df: 각 행 = 파라미터 조합 + irr, mdd, calmar.
    1) 이웃 평균 점수: 각 축 ±1칸 이웃(자신 포함)의 IS Calmar 평균 — 고원 우선
    2) IS 에서 기준선을 지배(IRR ≥ 기준, MDD ≥ 기준[덜 깊음], 하나 이상 개선)하는 점 중 이웃 평균 점수 최대 → 대표값
       지배점이 없으면 이웃 평균 점수 최대점을 '참고'로 돌려준다(dominates=False)."""
    df = grid_df.copy().reset_index(drop=True)
    levels = {k: sorted(df[k].unique(), key=lambda v: (isinstance(v, str), v)) for k in keys}
    pos = {k: {v: i for i, v in enumerate(levels[k])} for k in keys}
    coord = {tuple(pos[k][r[k]] for k in keys): idx for idx, r in df.iterrows()}
    sm = []
    for idx, r in df.iterrows():
        c = tuple(pos[k][r[k]] for k in keys); vals = []
        for d in range(len(keys)):
            for s in (-1, 0, 1):
                cc = list(c); cc[d] += s; j = coord.get(tuple(cc))
                if j is not None: vals.append(df.loc[j, score])
        sm.append(np.mean(vals))
    df['score_nb'] = sm
    # 지배: 둘 다 나쁘지 않고, 적어도 하나는 의미 있게 개선(IRR +0.01%p 또는 MDD +0.1%p) — 기준선과 같은 점은 제외
    df['dom'] = ((df.irr >= base['irr'] - 1e-12) & (df.mdd >= base['mdd'] - 1e-12)
                 & ((df.irr > base['irr'] + 1e-4) | (df.mdd > base['mdd'] + 1e-3)))
    pool = df[df.dom]
    if len(pool):
        return df, pool.score_nb.idxmax(), True
    return df, df.score_nb.idxmax(), False


def fmt_row(name, s, base=None, extra=''):
    d = ''
    if base is not None:
        d = f" | {(s['irr'] - base['irr']) * 100:+.2f}%p | {(s['mdd'] - base['mdd']) * 100:+.1f}%p"
    return (f"| {name} | ${s['final']:,.0f} | {s['irr'] * 100:.2f}% | {s['cagr'] * 100:.2f}% | {s['mdd'] * 100:.1f}% | "
            f"{s['mdd_app'] * 100:.1f}% | {s['calmar']:.2f} | {s['sortino']:.2f} | {s['ulcer']:.1f} | {s['reb_per_yr']:.1f}{d}{extra} |")


HDR = ('| 전략 | 최종자산 | IRR | CAGR(TWR) | MDD(TWR) | MDD(평가금) | Calmar | Sortino | Ulcer | 매매/년 | ΔIRR | ΔMDD |\n'
       '|---|---|---|---|---|---|---|---|---|---|---|---|')
