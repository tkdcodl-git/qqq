"""2-3 후보 전략 탐색 — IS(1999-12-22 ~ 2014-12-31)에서만 평가·선정. 2015 이후(OOS)는 3단계까지 열지 않는다.
사용: python3 -I explore.py [가족이름 ...]   (없으면 전부)
산출: out/grid_<가족>.csv, out/explore_summary.md, out/selected.json
선정 규칙(사전 고정, lib.select): IS 에서 기준선을 지배(IRR ≥, MDD 덜 깊음)하는 격자점 중 이웃 평균 IS Calmar 최대.
"""
import os, sys, json, itertools, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from multiprocessing import Pool
from lib import *
import signals as sg

C = None


def init():
    global C, WB
    C = Ctx(); WB = baseline_w(C)


# ---------- 가족 정의: (설명, 파라미터 축 dict, 빌더) ----------
# 빌더(c, **p) → dict(w=..., defense=None, extra=(), band=0, periodic=None)
def b_sma(c, N, band, confirm): return dict(w=c.hold_weekly(sg.tgt_sma(c, N, band, confirm)))
def b_dualma(c, f, sl, band): return dict(w=c.hold_weekly(sg.tgt_dualma(c, f, sl, band)))
def b_tsmom(c, L, skip): return dict(w=c.hold_weekly(sg.tgt_tsmom(c, L, skip)))
def b_breadth(c, M, skip): return dict(w=c.hold_weekly(sg.tgt_mombreadth(c, M, skip)))
def b_vol(c, tv, N): return dict(w=c.hold_weekly(sg.tgt_vol(c, tv, N)))
def b_ddl(c, W, a, b): return dict(w=c.hold_weekly(sg.tgt_ddladder(c, W, a, b)))
def b_contra(c, w0, b): return dict(w=c.hold_weekly(sg.tgt_contrarian(c, w0, b)))
def b_B1(c, confirmDays, band): return dict(w=baseline_w(c, dict(confirmDays=confirmDays)), band=band)
def b_B2(c, targetVol, volDays): return dict(w=baseline_w(c, dict(targetVol=targetVol, volDays=volDays)))
def b_B3(c, dipStart, dipFull): return dict(w=baseline_w(c, dict(dipStart=dipStart, dipFull=dipFull)))
def b_B4(c, periodic, band): return dict(w=WB, periodic=None if periodic == '없음' else periodic, band=band)
def b_G1(c, M, cap):
    g = c.hold_weekly(np.where(c.p < c.sma(M), cap, 1.0))
    return dict(w=r2(np.minimum(WB, g)))
def b_R1(c, L, k): return dict(w=WB, defense=sg.def_rotation(c, L, k, ('GLD', 'SCHDL', 'SGOV')), extra=('SCHDL',))
def b_R2(c, L, k): return dict(w=WB, defense=sg.def_rotation(c, L, k, ('GLD', 'SCHDL', 'SGOV', 'TLT')), extra=('SCHDL', 'TLT'))
def b_R3(c, N): return dict(w=WB, defense=sg.def_goldtrend(c, N))
def b_R4(c, gold): return dict(w=WB, defense={'GLD': gold, 'SGOV': 1 - gold})
def b_C1(c, band, confirm, tv):
    t = sg.tgt_sma(c, 200, band, confirm); v = sg.tgt_vol(c, tv, 20) if tv < 1 else np.ones(c.N)
    return dict(w=c.hold_weekly(r2(np.fmin(t, v))))
def b_C2(c, tv, N, band):
    """기준선 + 변동성 상한 재설정(targetVol·volDays) + 리밸런싱 밴드"""
    return dict(w=baseline_w(c, dict(targetVol=tv, volDays=N)), band=band)

def b_B1f(c, confirmDays): return dict(w=baseline_w(c, dict(confirmDays=confirmDays)))
def b_B5(c, exitBand, confirmDays): return dict(w=baseline_w(c, dict(exitBand=exitBand, confirmDays=confirmDays)))
def b_G2(c, M):
    gate = c.to_mkt(c.p > c.sma(M))
    return dict(w=compute_series(c.m.dates, c.m.qqq, None, None, gate)['w'])

ABL = {'원문': ({}, {}), '과열트림 끔(EX3)': ({}, {3: 1}), '과열매니아 끔(EX4)': ({}, {4: 1}), '급락거버너 끔(EX5)': ({}, {5: 1}),
       '200일선 이탈 끔(EX6)': ({}, {6: 1}), '변동성상한 끔': (dict(targetVol=0), {}), '추력 재진입 끔': (dict(exitThrust=0, dipReThrust=0, thrustIn=0), {}),
       '즉시 증액(stepIn 100)': (dict(stepIn=100), {}), '트림+거버너 끔(단순화)': ({}, {3: 1, 5: 1})}
def b_ABL(c, variant):
    P, EX = ABL[variant]
    return dict(w=compute_series(c.m.dates, c.m.qqq, P, EX)['w'])
def _gate(c, M): return c.to_mkt(c.p > c.sma(M))
def b_X1(c, L, k, volDays):
    return dict(w=baseline_w(c, dict(volDays=volDays)), defense=sg.def_rotation(c, L, k, ('GLD', 'SCHDL', 'SGOV', 'TLT')), extra=('SCHDL', 'TLT'))
def b_X2(c, L, k, M):
    return dict(w=compute_series(c.m.dates, c.m.qqq, None, None, _gate(c, M))['w'], defense=sg.def_rotation(c, L, k, ('GLD', 'SCHDL', 'SGOV', 'TLT')), extra=('SCHDL', 'TLT'))
def b_X3(c, L, k, M):
    return dict(w=compute_series(c.m.dates, c.m.qqq, None, None, _gate(c, M))['w'], defense=sg.def_rotation(c, L, k, ('GLD', 'SCHDL', 'SGOV')), extra=('SCHDL',))
def b_X4(c, L, k, band):
    return dict(w=WB, defense=sg.def_rotation(c, L, k, ('GLD', 'SCHDL', 'SGOV', 'TLT')), extra=('SCHDL', 'TLT'), band=band)


FAM = {
    'T1_SMA추세': ('QQQ N일선 위 100% / 아래 0%, 밴드·확인기간', dict(N=[100, 150, 200, 250], band=[0, .01, .02, .03, .05], confirm=[1, 5, 10, 15, 20]), b_sma),
    'T2_이중이평': ('단기선/장기선 교차, 밴드', dict(f=[20, 50, 100], sl=[150, 200, 250, 300], band=[0, .01, .02, .03]), b_dualma),
    'T3_12-1모멘텀': ('L개월 수익(최근 skip개월 제외) > 현금 → 100%', dict(L=[3, 6, 9, 12], skip=[0, 1]), b_tsmom),
    'T4_모멘텀폭': ('1..M개월 룩백 중 현금을 이긴 비율만큼 보유', dict(M=[3, 6, 9, 12], skip=[0, 1]), b_breadth),
    'V1_변동성타깃': ('상시 보유, 비중 = min(1, tv/(3×N일 변동성))', dict(tv=[.2, .3, .4, .5, .6, .7, .8], N=[10, 20, 40, 60]), b_vol),
    'D1_낙폭래더': ('W일 고점 대비 낙폭 a~b 구간에서 선형 축소', dict(W=[50, 126, 252], a=[.05, .10, .15], b=[.20, .25, .30, .40]), b_ddl),
    'D2_역발상래더': ('사상최고가 대비 낙폭 깊을수록 비중 확대(평시 w0)', dict(w0=[.25, .5, .75], b=[.2, .3, .5]), b_contra),
    'B1_기준선_확인기간×밴드': ('기준선 + confirmDays 재설정 + 리밸런싱 밴드', dict(confirmDays=[8, 12, 16, 20, 25, 30], band=[0, .05, .10, .20, .30]), b_B1),
    'B2_기준선_변동성상한': ('기준선 targetVol·volDays 재설정 (0=끔)', dict(targetVol=[0, 50, 60, 70, 80, 100], volDays=[5, 10, 20, 40]), b_B2),
    'B3_기준선_급락거버너': ('기준선 dipStart·dipFull 재설정', dict(dipStart=[8, 10, 12, 14, 16, 20], dipFull=[20, 25, 30, 35, 40]), b_B3),
    'B4_기준선_정기리밸런싱': ('기준선 + 정기(월/분기) 비중 복원 + 밴드', dict(periodic=['없음', 'M', 'Q'], band=[0, .05, .10, .20]), b_B4),
    'B1f_기준선_확인기간(정밀)': ('기준선 confirmDays 만 2일 간격 정밀 스캔(민감도 확인용)', dict(confirmDays=list(range(6, 42, 2))), b_B1f),
    'B5_기준선_이탈밴드×확인기간': ('이탈 카운터를 SMA200×(1−밴드) 아래 일수로 + confirmDays', dict(exitBand=[0, 1, 2, 3, 4, 5], confirmDays=[8, 12, 16, 20, 25, 30]), b_B5),
    'G2_기준선+증액게이트': ('QQQ < M일선이면 비중 증액(stepIn·thrustIn) 보류', dict(M=[10, 20, 50, 100, 200]), b_G2),
    'G1_기준선+단기추세가드': ('기준선 비중 상한: QQQ < M일선이면 cap', dict(M=[20, 50, 100], cap=[0, .25, .5, .75]), b_G1),
    'R1_방어로테이션(GLD·SCHD·현금)': ('방어 몫: L개월 총수익 상위 k개 균등(현금 포함 순위)', dict(L=[1, 3, 6, 9, 12], k=[1, 2]), b_R1),
    'R2_방어로테이션(+TLT)': ('R1 + 장기국채 TLT 후보 추가', dict(L=[1, 3, 6, 9, 12], k=[1, 2]), b_R2),
    'R3_금추세필터': ('GLD > N일선일 때만 금 70%, 아니면 현금', dict(N=[50, 100, 150, 200, 250]), b_R3),
    'R4_방어_금비율': ('방어 몫 금 비율(나머지 현금)', dict(gold=[0, .3, .5, .7, 1.0]), b_R4),
    'A_기준선_구성요소_절제': ('기준선에서 구성요소 하나씩 끄기(추가 파라미터 0, 기여도 확인용)', dict(variant=list(ABL)), b_ABL),
    'X1_로테이션(+TLT)+변동성창': ('R2 방어 로테이션(L,k) + 변동성 상한 창 volDays', dict(L=[6, 9, 12], k=[1, 2], volDays=[5, 10, 20]), b_X1),
    'X2_로테이션(+TLT)+증액게이트': ('R2 방어 로테이션(L,k) + 증액 게이트 M일선', dict(L=[6, 9, 12], k=[1, 2], M=[10, 20, 50, 100]), b_X2),
    'X3_로테이션(GLD·SCHD·현금)+증액게이트': ('R1 방어 로테이션(L,k) + 증액 게이트 M일선', dict(L=[6, 9, 12], k=[1, 2], M=[10, 20, 50, 100]), b_X3),
    'X4_로테이션(+TLT)+리밸런싱밴드': ('R2 방어 로테이션(L,k) + 리밸런싱 밴드', dict(L=[6, 9, 12], k=[1, 2], band=[0, .05, .10, .20]), b_X4),
    'C1_SMA200+변동성': ('SMA200 추세(밴드·확인) × 변동성 상한(20일)', dict(band=[0, .01, .02, .03], confirm=[1, 5, 10], tv=[.3, .4, .5, .6, .7, 1.0]), b_C1),
    'C2_기준선+변동성+밴드': ('기준선 targetVol·volDays + 리밸런싱 밴드', dict(tv=[50, 60, 70, 80], N=[5, 10, 20], band=[0, .05, .10, .20]), b_C2),
}
# 파라미터 수 (기준선 변형은 '추가·재설정 파라미터 수')
NPARAM = {k: len(v[1]) for k, v in FAM.items()}
VALID = {'B3_기준선_급락거버너': lambda p: p['dipFull'] >= p['dipStart'] + 5}


def job(args):
    fam, p = args
    b = FAM[fam][2](C, **p)
    s = evaluate(C, b['w'], defense=b.get('defense'), extra=b.get('extra', ()), band=b.get('band', 0.0), periodic=b.get('periodic'))
    s.pop('res')
    return dict(p, **{k: s[k] for k in ('final', 'irr', 'cagr', 'mdd', 'mdd_app', 'calmar', 'sortino', 'ulcer', 'reb_per_yr', 'tax')})


def main(fams):
    init()
    base = evaluate(C, WB); base.pop('res')
    os.makedirs(os.path.join(HERE, 'out'), exist_ok=True)
    selp = os.path.join(HERE, 'out', 'selected.json')
    sel = json.load(open(selp)) if os.path.exists(selp) else {}
    with Pool(4, initializer=init) as pool:
        for fam in fams:
            t = time.time(); desc, axes, _ = FAM[fam]; keys = list(axes)
            combos = [dict(zip(keys, v)) for v in itertools.product(*axes.values())]
            if fam in VALID: combos = [p for p in combos if VALID[fam](p)]
            rows = pool.map(job, [(fam, p) for p in combos])
            df = pd.DataFrame(rows)
            df, best, dom = select(df, keys, base)
            df.to_csv(os.path.join(HERE, 'out', f'grid_{fam}.csv'), index=False)
            r = df.loc[best]
            sel[fam] = dict(desc=desc, params={k: (r[k].item() if hasattr(r[k], 'item') else r[k]) for k in keys}, dominates=bool(dom),
                            n_grid=len(df), n_dom=int(df.dom.sum()), nparam=NPARAM[fam],
                            **{k: float(r[k]) for k in ('final', 'irr', 'cagr', 'mdd', 'mdd_app', 'calmar', 'sortino', 'ulcer', 'reb_per_yr', 'score_nb')},
                            grid_best_calmar=float(df.calmar.max()), grid_best_irr=float(df.irr.max()), grid_best_mdd=float(df.mdd.max()))
            print(f"{fam}: {len(df)}점 {time.time()-t:.1f}s → {sel[fam]['params']} 지배={dom} (지배점 {sel[fam]['n_dom']}개) "
                  f"IRR {r.irr*100:.2f}% MDD {r.mdd*100:.1f}% Calmar {r.calmar:.2f} 매매 {r.reb_per_yr:.1f}/년", flush=True)
            json.dump(dict(sel, _baseline={k: float(base[k]) for k in ('final', 'irr', 'cagr', 'mdd', 'mdd_app', 'calmar', 'sortino', 'ulcer', 'reb_per_yr')}),
                      open(selp, 'w'), ensure_ascii=False, indent=1)
            sel = json.load(open(selp))


if __name__ == '__main__':
    fams = sys.argv[1:] or list(FAM)
    main(fams)
