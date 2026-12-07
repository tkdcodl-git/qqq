"""3단계 공통 도구. 2단계 엔진·신호·후보 등록부(candidates.py, 동결)를 그대로 가져다 쓴다."""
import os, sys, datetime as dt
S3 = os.path.dirname(os.path.abspath(__file__))
S2 = os.path.join(S3, '..', 'step2'); sys.path.insert(0, S2)
from lib import *                      # noqa: F401,F403  (Ctx, evaluate, baseline_w, compute_series, r2, np, pd, IS_START …)
from engine.metrics import irr_window, twr, bm_summary
import candidates as K
import signals as sg

OOS_A = '2015-01-01'                   # 첫 거래일 2015-01-02
END = '2026-12-04'
OUT = os.path.join(S3, 'out'); os.makedirs(OUT, exist_ok=True)
MDD_IDS = ('P1', 'P2', 'P3', 'K5', 'K9')          # MDD↓ 전용
IDS = [x['id'] for x in K.C]


def kind(cid): return '기준' if cid == 'B0' else ('MDD↓' if cid in MDD_IDS else '지배형')


def run_spec(c, b, start=IS_START, end=None):
    return evaluate(c, b['w'], defense=b.get('defense'), extra=b.get('extra', ()), band=b.get('band', 0.0), periodic=b.get('periodic'),
                    offense=b.get('offense'), floor=b.get('floor'), start=start, end=end)


def nav(res):
    r = twr(res.val, res.invested); r[0] = 0.0
    return np.cumprod(1 + r)


def _ix(dates, a, z):
    ia = next(i for i, d in enumerate(dates) if d >= a); ib = max(i for i, d in enumerate(dates) if d <= z)
    return ia, ib


def window(res, a, z, with_irr=True):
    """같은 실행의 구간 지표: TWR 수익·CAGR·MDD·Calmar (+ 구간 IRR)"""
    ia, ib = _ix(res.dates, a, z); nv = nav(res)[ia:ib + 1]; nv = nv / nv[0]
    d0 = dt.date.fromisoformat(res.dates[ia]); d1 = dt.date.fromisoformat(res.dates[ib]); yrs = (d1 - d0).days / 365.25
    dd = nv / np.maximum.accumulate(nv) - 1; mdd = float(dd.min())
    cagr = nv[-1] ** (1 / yrs) - 1 if yrs > 0.05 else np.nan
    o = dict(ret=float(nv[-1] - 1), cagr=cagr, mdd=mdd, calmar=(cagr / abs(mdd) if mdd < 0 and cagr == cagr else np.nan))
    if with_irr: o['irr'] = irr_window(res, a, z)
    return o


def daily_ret(res):
    r = twr(res.val, res.invested); r[0] = 0.0
    return pd.Series(r, index=pd.to_datetime(pd.Series(res.dates)).values)


def stats_from_ret(r):
    """일수익 시계열 → CAGR·MDD·Calmar"""
    nv = np.cumprod(1 + r.values); yrs = (r.index[-1] - r.index[0]).days / 365.25
    cagr = nv[-1] ** (1 / yrs) - 1; mdd = float((nv / np.maximum.accumulate(nv) - 1).min())
    return dict(cagr=cagr, mdd=mdd, calmar=cagr / abs(mdd), ret=nv[-1] - 1)


def dominates(s, b, irr_tol=0.0025, mdd_tol=0.01):
    """기준 1 지배형: IRR ≥, MDD 덜 깊음(≥), IRR +0.25%p 또는 MDD +1%p 개선"""
    return bool(s['irr'] >= b['irr'] and s['mdd'] >= b['mdd'] and (s['irr'] >= b['irr'] + irr_tol or s['mdd'] >= b['mdd'] + mdd_tol))


def mdd_pass(s, b):
    """기준 1 MDD↓ 전용: MDD 5%p 이상 얕음 + Calmar ≥ 기준선"""
    return bool(s['mdd'] >= b['mdd'] + 0.05 and s['calmar'] >= b['calmar'])


def pct(x, d=2): return '–' if x is None or x != x else f'{x*100:.{d}f}%'
def pp(x, d=2): return '–' if x is None or x != x else f'{x*100:+.{d}f}%p'


def md_table(cols, rows):
    out = ['| ' + ' | '.join(cols) + ' |', '|' + '---|' * len(cols)]
    out += ['| ' + ' | '.join(str(v) for v in r) + ' |' for r in rows]
    return '\n'.join(out)
