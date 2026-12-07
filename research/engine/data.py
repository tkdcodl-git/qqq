"""데이터 로더.
- load_v2(): rawdata/step1/dataset_v2.csv (연구 기본). 배당 열·현금 일수익·환율 포함.
- load_app(path): 앱 market_data 모양 CSV(date,qqq,qld,tqqq,schd,gold[,fx,cash],synthetic) — 앱 엔진과 일치 검증용.
반환: Market (numpy 배열 묶음)
"""
import os
from dataclasses import dataclass, field
import numpy as np, pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
RAW = os.path.join(ROOT, 'rawdata')


@dataclass
class Market:
    dates: list                      # 'YYYY-MM-DD' 문자열
    qqq: np.ndarray                  # 신호용 QQQ 종가
    px: dict                         # 자산 → 가격 배열 (TQQQ, GLD, SCHD, TLT, QQQ, QLD …)
    div: dict                        # 자산 → 배당락일 주당 배당 배열 (없으면 0)
    cash_ret: np.ndarray             # 현금(SGOV) 일 수익률
    cash_idx: np.ndarray             # 현금 지수(앱호환: 분배율 = cash[i]/cash[i-1]-1)
    fx: np.ndarray                   # 원/달러 (nan 이면 폴백)
    synth: np.ndarray                # 합성 구간 표시
    mode: str = 'v2'                 # 'v2' | 'app'
    extra: dict = field(default_factory=dict)

    def index_of(self, d, side='left'):
        a = np.array(self.dates)
        return int(np.searchsorted(a, d, side=side))


def load_v2(path=None, extra_tlt=True):
    path = path or os.path.join(RAW, 'step1', 'dataset_v2.csv')
    D = pd.read_csv(path)
    px = {'TQQQ': D.tqqq.values, 'GLD': D.gld.values, 'SCHD': D.schd.values, 'QQQ': D.qqq.values, 'QLD': D.qld.values}
    div = {'TQQQ': D.tqqq_div.values, 'GLD': np.zeros(len(D)), 'SCHD': D.schd_div.values, 'QQQ': D.qqq_div.values, 'QLD': D.qld_div.values}
    m = Market(dates=list(D.date), qqq=D.qqq.values.astype(float), px=px, div=div, cash_ret=D.cash_ret.values,
               cash_idx=D.cash.values, fx=D.fx.values, synth=D.synthetic.values.astype(bool), mode='v2')
    if extra_tlt:
        _attach_tlt(m)
    _attach_ext(m)
    return m


EXT = ('SPY', 'SSO', 'UPRO', 'SHY', 'IEF', 'XLU', 'XLP', 'XLV')


def _attach_ext(m):
    """2단계 종목 자유화용 추가 자산(rawdata/step2/assets_ext.csv — build_assets_ext.py 로 생성)."""
    p = os.path.join(RAW, 'step2', 'assets_ext.csv')
    if not os.path.exists(p): return
    E = pd.read_csv(p)
    assert list(E.date) == list(m.dates)
    for t in EXT:
        m.px[t] = E[t + '_px'].values.astype(float); m.div[t] = E[t + '_div'].values.astype(float)
        m.extra[t + '_syn'] = E[t + '_syn'].values.astype(bool)


def _attach_tlt(m):
    """2단계 방어자산 후보 TLT: 2002-07-30~ 실측(종가+배당), 이전은 VUSTX(뱅가드 장기국채) 총수익 − 보수차 0.05%/년, 배당 0."""
    Y = os.path.join(RAW, 'step1', 'yahoo_csv')
    idx = pd.to_datetime(pd.Series(m.dates))
    t = pd.read_csv(os.path.join(Y, 'TLT.csv'), parse_dates=['date']).set_index('date').reindex(idx)
    v = pd.read_csv(os.path.join(Y, 'VUSTX.csv'), parse_dates=['date']).set_index('date')['adjclose'].reindex(idx).ffill()
    a = t['close'].first_valid_index(); ia = list(idx).index(a)
    days = idx.diff().dt.days.fillna(1).values
    px = t['close'].values.copy(); dv = t['div'].fillna(0).values.copy()
    vr = (v / v.shift(1)).fillna(1).values
    for i in range(ia - 1, -1, -1):
        px[i] = px[i + 1] / (vr[i + 1] - 0.0005 * days[i + 1] / 365)
    dv[:ia] = 0
    m.px['TLT'] = px; m.div['TLT'] = dv


def load_app(path):
    """앱 market_data 모양. SCHD 배당·SGOV 분배는 시뮬레이터의 앱호환 규칙(내장 배당표·3.3% 추정, cash 비율)으로."""
    D = pd.read_csv(path)
    n = len(D)
    gold = D['gold'].values.astype(float) if 'gold' in D else np.full(n, np.nan)
    gold = np.where(np.isnan(gold), 413.8, gold)            # 앱 GOLD_FALLBACK (금 시세 없는 날 고정가)
    schd = np.where(np.isnan(D.schd.values.astype(float)), 32.3, D.schd.values.astype(float))   # 앱 SCHD_FALLBACK
    px = {'TQQQ': D.tqqq.values.astype(float), 'GLD': gold, 'SCHD': schd,
          'QQQ': D.qqq.values.astype(float), 'QLD': D.qld.values.astype(float)}
    div = {k: np.zeros(n) for k in px}
    fx = D['fx'].values.astype(float) if 'fx' in D else np.full(n, np.nan)
    cash = D['cash'].values.astype(float) if 'cash' in D else np.array([app_cash_index(d) for d in D.date])
    syn = D['synthetic'].astype(str).str.lower().eq('true').values
    return Market(dates=list(D.date), qqq=D.qqq.values.astype(float), px=px, div=div,
                  cash_ret=np.r_[0, cash[1:] / cash[:-1] - 1], cash_idx=cash, fx=fx, synth=syn, mode='app')


# ---- 앱 내장 상수 (index.html v18.4 원문 값) ----
CASH_MV = None


def _load_app_consts():
    """앱의 CASH_MV · SCHD_DIVS 를 index.html 에서 그대로 읽는다(복붙 오류 방지)."""
    global CASH_MV, SCHD_DIVS
    import re, json
    h = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    CASH_MV = json.loads(re.search(r'CASH_MV=(\[[^\]]+\])', h).group(1))
    s = re.search(r'const SCHD_DIVS=(\[\[.*?\]\]);', h).group(1).replace("'", '"')
    SCHD_DIVS = json.loads(s)


SCHD_DIVS = None


def app_cash_index(dstr):
    if CASH_MV is None: _load_app_consts()
    y, mth, d = int(dstr[:4]), int(dstr[5:7]), int(dstr[8:10])
    mi = max(0, (y - 1999) * 12 + (mth - 3))
    n = len(CASH_MV)
    import calendar
    dim = calendar.monthrange(y, mth)[1]; f = (d - 1) / dim
    if mi >= n - 1:
        g = CASH_MV[n - 1] / CASH_MV[n - 2]; v0 = CASH_MV[n - 1] * g ** (mi - (n - 1)); return v0 * g ** f
    return CASH_MV[mi] * (CASH_MV[mi + 1] / CASH_MV[mi]) ** f


def app_schd_div_on(d, dprev, px):
    """앱 schdDivOn: (dPrev, d] 사이 배당락이 있으면 주당 배당. 2011-12 이전 연 3.3% 추정, 마지막 이후 마지막 배당 반복."""
    if SCHD_DIVS is None: _load_app_consts()
    F = SCHD_DIVS[0][0]; L = SCHD_DIVS[-1]
    if d >= F and dprev < L[0]:
        return sum(v for x, v in SCHD_DIVS if dprev < x <= d)
    qm = int(d[5:7])
    cross = (qm % 3 == 0) and d[:7] == dprev[:7] and int(dprev[8:10]) < 20 and int(d[8:10]) >= 20
    if not cross: return 0.0
    return px * 0.033 / 4 if d < F else L[1]
