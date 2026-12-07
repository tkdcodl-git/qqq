"""3단계로 넘길 후보 등록부 — 2단계에서 IS(1999-12~2014-12)만 보고 동결한 구성.
각 후보: id, 이름, 묶음, 자유도(IS 에서 고른 선택의 수), 설명, mk(ctx) → dict(w, defense, offense, floor, extra, band, periodic)
3단계는 이 파일을 그대로 가져다 OOS·워크포워드·민감도·롤링·부트스트랩을 돌린다(여기 값을 바꾸면 안 됨).
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from lib import baseline_w, compute_series, r2
import signals as sg

LEV = {'TQQQ': 3, 'QLD': 2, 'QQQ': 1, 'UPRO': 3, 'SSO': 2, 'SPY': 1}
ROT3 = ('GLD', 'SCHDL', 'SGOV'); ROT4 = ('GLD', 'SCHDL', 'SGOV', 'TLT'); RBG = ('SGOV', 'IEF', 'TLT', 'GLD')


def _wL(c, off, P=None):
    L = sum(LEV[a] * f for a, f in off.items())
    return baseline_w(c, dict(P or {}, targetVol=(P or {}).get('targetVol', 70) * 3 / L)) if L != 3 else baseline_w(c, P)


def _gate(c, M): return c.to_mkt(c.p > c.sma(M))


def _base(c): return dict(w=baseline_w(c))


C = []


def add(id_, name, group, dof, desc, mk):
    C.append(dict(id=id_, name=name, group=group, dof=dof, desc=desc, mk=mk))


add('B0', '기준선(앱 v18.4)', '기준', 0, '원문 그대로', _base)
# ---- 2-3 신호·방어 변형 (보고서_2단계 5절) ----
add('S1', '방어 로테이션(GLD·SCHD·현금)', '신호·방어', 2, 'L=12, k=2',
    lambda c: dict(w=baseline_w(c), defense=sg.def_rotation(c, 12, 2, ROT3), extra=('SCHDL',)))
add('S2', '방어 로테이션(+TLT)', '신호·방어', 2, 'L=12, k=2',
    lambda c: dict(w=baseline_w(c), defense=sg.def_rotation(c, 12, 2, ROT4), extra=('SCHDL', 'TLT')))
add('S3', '로테이션(+TLT)+변동성창', '신호·방어', 3, 'L=12, k=2, volDays=5',
    lambda c: dict(w=baseline_w(c, dict(volDays=5)), defense=sg.def_rotation(c, 12, 2, ROT4), extra=('SCHDL', 'TLT')))
add('S4', '로테이션(+TLT)+증액게이트', '신호·방어', 3, 'L=9, k=2, M=50',
    lambda c: dict(w=compute_series(c.m.dates, c.m.qqq, None, None, _gate(c, 50))['w'], defense=sg.def_rotation(c, 9, 2, ROT4), extra=('SCHDL', 'TLT')))
add('S5', '로테이션(+TLT)+리밸런싱밴드', '신호·방어', 3, 'L=12, k=2, band=5%',
    lambda c: dict(w=baseline_w(c), defense=sg.def_rotation(c, 12, 2, ROT4), extra=('SCHDL', 'TLT'), band=0.05))
add('S6', '기준선+변동성+밴드', '신호', 3, 'targetVol=70, volDays=5, band=20%',
    lambda c: dict(w=baseline_w(c, dict(targetVol=70, volDays=5)), band=0.20))
add('S7', '기준선 변동성상한 재설정', '신호', 2, 'targetVol=60, volDays=5',
    lambda c: dict(w=baseline_w(c, dict(targetVol=60, volDays=5))))
add('S8', '기준선 확인기간 재설정(민감도 대조군)', '신호', 1, 'confirmDays=32',
    lambda c: dict(w=baseline_w(c, dict(confirmDays=32))))
add('P1', '로테이션(GLD·SCHD·현금)+증액게이트', 'MDD↓ 전용', 3, 'L=12, k=2, M=50',
    lambda c: dict(w=compute_series(c.m.dates, c.m.qqq, None, None, _gate(c, 50))['w'], defense=sg.def_rotation(c, 12, 2, ROT3), extra=('SCHDL',)))
add('P2', '기준선+증액게이트(10일선)', 'MDD↓ 전용', 1, 'M=10',
    lambda c: dict(w=compute_series(c.m.dates, c.m.qqq, None, None, _gate(c, 10))['w']))
add('P3', 'SMA200+변동성(단순형)', 'MDD↓ 전용', 3, 'band=3%, confirm=10, tv=30%',
    lambda c: dict(w=c.hold_weekly(r2(__import__('numpy').fmin(sg.tgt_sma(c, 200, .03, 10), sg.tgt_vol(c, .3, 20))))))
# ---- 2-5 종목 구성 (신호는 기준선, 공격 배수에 맞춰 변동성 상한 환산) ----
add('K1', '방어=TLT', '종목 구성', 1, '방어 TLT 100%', lambda c: dict(w=baseline_w(c), defense={'TLT': 1.0}))
add('K2', '방어=GLD½+TLT½', '종목 구성', 1, '방어 GLD 50 / TLT 50', lambda c: dict(w=baseline_w(c), defense={'GLD': .5, 'TLT': .5}))
add('K3', '방어=GLD·TLT·IEF·현금 균등', '종목 구성', 1, '방어 각 25%',
    lambda c: dict(w=baseline_w(c), defense={'GLD': .25, 'TLT': .25, 'IEF': .25, 'SGOV': .25}))
add('K4', '방어 로테이션(채권·금·현금)', '종목 구성', 3, '유니버스 현금·IEF·TLT·GLD, L=12, k=3',
    lambda c: dict(w=baseline_w(c), defense=sg.def_rotation(c, 12, 3, RBG)))
add('K5', '공격=TQQQ½+UPRO½', '종목 구성', 1, '공격 나스닥3배·S&P3배 반반',
    lambda c: dict(w=_wL(c, {'TQQQ': .5, 'UPRO': .5}), offense={'TQQQ': .5, 'UPRO': .5}))
add('K6', 'TQQQ + 방어 TLT + 바닥 GLD10', '종목 구성', 2, '방어 TLT, 바닥 GLD 10%',
    lambda c: dict(w=baseline_w(c), defense={'TLT': 1.0}, floor=('GLD', .10)))
add('K7', 'TQQQ½+UPRO½ + TLT + 바닥 GLD10', '종목 구성', 3, '공격 반반, 방어 TLT, 바닥 GLD 10%',
    lambda c: dict(w=_wL(c, {'TQQQ': .5, 'UPRO': .5}), offense={'TQQQ': .5, 'UPRO': .5}, defense={'TLT': 1.0}, floor=('GLD', .10)))
add('K8', 'QLD + TLT + 바닥 GLD10', '종목 구성', 3, '공격 QLD(2배), 방어 TLT, 바닥 GLD 10%',
    lambda c: dict(w=_wL(c, {'QLD': 1.0}), offense={'QLD': 1.0}, defense={'TLT': 1.0}, floor=('GLD', .10)))
add('K9', 'SSO + TLT + 바닥 GLD10 (저위험)', 'MDD↓ 전용', 3, '공격 SSO(S&P 2배), 방어 TLT, 바닥 GLD 10%',
    lambda c: dict(w=_wL(c, {'SSO': 1.0}), offense={'SSO': 1.0}, defense={'TLT': 1.0}, floor=('GLD', .10)))

BY_ID = {x['id']: x for x in C}
