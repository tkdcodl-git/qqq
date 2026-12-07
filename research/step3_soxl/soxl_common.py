"""SOXL 검토 공통: 3단계 도구(common3) + SOXL 을 붙인 시장 데이터 + 구성 빌더."""
import os, sys
S5 = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(S5, '..', 'step3'))
from common3 import *                       # noqa  (Ctx, run_spec, window, IS_START, OOS_A, END, K, sg, np, pd …)
from engine.data import load_v2, RAW
import explore_assets as EA

OUT5 = os.path.join(S5, 'out'); os.makedirs(OUT5, exist_ok=True)
SVALS = (0.25, 0.5, 0.75, 1.0)
BASE_D, BASE_F = 'GLD70+현금30(기준)', 'SCHD10(기준)'
_J = pd.read_csv(os.path.join(S2, 'out', 'assets_joint.csv'))
TOPD = list(dict.fromkeys(_J['방어'])); TOPF = list(dict.fromkeys(_J['바닥']))


def attach_soxl(m):
    S = pd.read_csv(os.path.join(RAW, 'step3', 'soxl.csv'))
    assert list(S.date) == list(m.dates)
    m.px['SOXL'] = S.SOXL_px.values.astype(float); m.div['SOXL'] = S.SOXL_div.values.astype(float)
    m.extra['SOXL_syn'] = S.SOXL_syn.values.astype(bool)
    return m


def soxl_ctx():
    return Ctx(attach_soxl(load_v2()))


def off_of(s):
    return {'TQQQ': 1.0} if s == 0 else {'TQQQ': 1 - s, 'SOXL': s}


def off_name(s):
    return 'TQQQ' if s == 0 else ('SOXL' if s == 1 else f'TQQQ {int(round((1-s)*100))} + SOXL {int(round(s*100))}')


_WB = {}
def build(c, s, d=BASE_D, f=BASE_F, defense=None, floor=None):
    """s: SOXL 비율, d/f: 2-5 방어·바닥 이름(또는 defense/floor 직접 지정)"""
    if id(c) not in _WB: _WB.clear(); _WB[id(c)] = baseline_w(c)
    return dict(w=_WB[id(c)], offense=off_of(s), defense=defense if defense is not None else EA.DEF[d],
                floor=floor if floor is not None else EA.FLOOR[f])


def dof(s, d, f):
    return int(s > 0) + int(d != BASE_D) + int(f != BASE_F)


def dominates_is(r, b):
    """2단계 지배 정의(IS 선정용): IRR ≥, MDD ≥, IRR +0.01%p 또는 MDD +0.1%p"""
    return bool(r['irr'] >= b['irr'] - 1e-12 and r['mdd'] >= b['mdd'] - 1e-12 and (r['irr'] > b['irr'] + 1e-4 or r['mdd'] > b['mdd'] + 1e-3))
