"""2-5 종목 구성 자유화 탐색 — IS(1999-12-22 ~ 2014-12-31) 전용, OOS 봉인 유지.
신호(래더 공격 비중 w)는 기준선 그대로 두고 '무엇을 들고 있느냐'만 바꾼다.
  공격 슬롯: TQQQ(기준) · QLD · TQQQ/QLD 반반 · UPRO · SSO · TQQQ/UPRO 반반 · QQQ
             변동성 상한은 자산 배수에 맞춰 환산(targetVol × 3/L) — '포트폴리오 변동성 상한' 규칙을 같게 유지
  방어 슬롯: 정적 조합(현금·SHY·IEF·TLT·GLD·SCHD·XLU·XLP·XLV·QQQ 및 혼합) + 상대모멘텀 로테이션(유니버스 2종 × L × k)
  바닥 슬롯: SCHD 10%(기준) · 없음 · SCHD 20% · QQQ/SPY/GLD/IEF/XLP 10%
자유도 계산: 기준선에서 바꾼 슬롯 1개 = 1, 로테이션 L·k 각 1. 전략당 3 이하만 '규칙 내', 초과는 참고로 표시.
산출: out/assets_*.csv, out/assets_explore.md
사용: python3 -I explore_assets.py
"""
import os, sys, itertools, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from multiprocessing import Pool
from lib import *
import signals as sg

LEV = {'TQQQ': 3, 'QLD': 2, 'QQQ': 1, 'UPRO': 3, 'SSO': 2, 'SPY': 1}
OFF = {
    'TQQQ(기준)': {'TQQQ': 1.0}, 'QLD': {'QLD': 1.0}, 'TQQQ½+QLD½': {'TQQQ': .5, 'QLD': .5},
    'UPRO': {'UPRO': 1.0}, 'SSO': {'SSO': 1.0}, 'TQQQ½+UPRO½': {'TQQQ': .5, 'UPRO': .5}, 'QQQ': {'QQQ': 1.0},
}
DEF = {
    'GLD70+현금30(기준)': {'GLD': .7, 'SGOV': .3}, '현금': {'SGOV': 1}, 'SHY': {'SHY': 1}, 'IEF': {'IEF': 1}, 'TLT': {'TLT': 1},
    'GLD': {'GLD': 1}, 'SCHD': {'SCHD': 1}, 'XLU': {'XLU': 1}, 'XLP': {'XLP': 1}, 'XLV': {'XLV': 1}, 'QQQ': {'QQQ': 1},
    'GLD50+IEF50': {'GLD': .5, 'IEF': .5}, 'GLD50+TLT50': {'GLD': .5, 'TLT': .5}, 'GLD50+SHY50': {'GLD': .5, 'SHY': .5},
    'IEF50+현금50': {'IEF': .5, 'SGOV': .5}, 'GLD⅓+IEF⅓+현금⅓': {'GLD': 1 / 3, 'IEF': 1 / 3, 'SGOV': 1 / 3},
    'GLD⅓+TLT⅓+현금⅓': {'GLD': 1 / 3, 'TLT': 1 / 3, 'SGOV': 1 / 3}, 'GLD¼+TLT¼+IEF¼+현금¼': {'GLD': .25, 'TLT': .25, 'IEF': .25, 'SGOV': .25},
    'GLD⅓+IEF⅓+XLP⅓': {'GLD': 1 / 3, 'IEF': 1 / 3, 'XLP': 1 / 3},
}
FLOOR = {'SCHD10(기준)': ('SCHD', .10), '없음': ('SCHD', 0.0), 'SCHD20': ('SCHD', .20), 'QQQ10': ('QQQ', .10), 'SPY10': ('SPY', .10),
         'GLD10': ('GLD', .10), 'IEF10': ('IEF', .10), 'XLP10': ('XLP', .10)}
UNI = {'채권·금·현금': ('SGOV', 'IEF', 'TLT', 'GLD'), '넓음(현금·SHY·IEF·TLT·GLD·SCHD·XLU·XLP)': ('SGOV', 'SHY', 'IEF', 'TLT', 'GLD', 'SCHD', 'XLU', 'XLP')}

C = None; WCACHE = {}; ROTC = {}


def init():
    global C
    C = Ctx()


def w_for(off):
    L = sum(LEV[a] * f for a, f in off.items())
    key = round(L, 6)
    if key not in WCACHE:
        WCACHE[key] = baseline_w(C, dict(targetVol=70 * 3 / L))
    return WCACHE[key]


def defense_of(d):
    if isinstance(d, tuple):                         # ('rot', 유니버스, L, k)
        if d not in ROTC: ROTC[d] = sg.def_rotation(C, d[2], d[3], UNI[d[1]])
        return ROTC[d]
    return d


KEYS = ('final', 'irr', 'cagr', 'mdd', 'mdd_app', 'calmar', 'sortino', 'ulcer', 'reb_per_yr', 'tax')


def job(a):
    off_n, def_n, flo_n = a
    off = OFF[off_n]; dfn = DEF[def_n] if isinstance(def_n, str) else defense_of(def_n)
    s = evaluate(C, w_for(off), defense=dfn, offense=off, floor=FLOOR[flo_n])
    s.pop('res')
    dn = def_n if isinstance(def_n, str) else f'로테이션[{def_n[1]}] L={def_n[2]} k={def_n[3]}'
    dof = (off_n != 'TQQQ(기준)') + (dn != 'GLD70+현금30(기준)') + (flo_n != 'SCHD10(기준)')
    if not isinstance(def_n, str): dof += 2          # 로테이션: 유니버스 선택(1, 위에서 셈) + L + k
    return dict(공격=off_n, 방어=dn, 바닥=flo_n, 자유도=dof, **{k: float(s[k]) for k in KEYS})


def table(df, base, title, n=None, note='', by='calmar'):
    out = [f'\n## {title}', note, '| 공격 | 방어 | 바닥 | 자유도 | IRR | ΔIRR | MDD(TWR) | ΔMDD | Calmar | Sortino | Ulcer | 매매/년 | 지배 |',
           '|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    d = df.sort_values(by, ascending=False)
    if n: d = d.head(n)
    for _, r in d.iterrows():
        dom = (r.irr >= base['irr']) and (r.mdd >= base['mdd']) and ((r.irr > base['irr'] + 1e-4) or (r.mdd > base['mdd'] + 1e-3))
        out.append(f"| {r['공격']} | {r['방어']} | {r['바닥']} | {r['자유도']}{'' if r['자유도'] <= 3 else ' ⚠️'} | {r.irr*100:.2f}% | {(r.irr-base['irr'])*100:+.2f}%p | "
                   f"{r.mdd*100:.1f}% | {(r.mdd-base['mdd'])*100:+.1f}%p | {r.calmar:.2f} | {r.sortino:.2f} | {r.ulcer:.1f} | {r.reb_per_yr:.1f} | {'✅' if dom else ''} |")
    return out


def pareto(df):
    d = df.sort_values('mdd', ascending=False).reset_index(drop=True); keep = []; best = -9
    for _, r in d.iterrows():
        if r.irr > best: keep.append(r); best = r.irr
    return pd.DataFrame(keep)


def main():
    init()
    B0 = ('TQQQ(기준)', 'GLD70+현금30(기준)', 'SCHD10(기준)')
    with Pool(4, initializer=init) as pool:
        base = pd.DataFrame(pool.map(job, [B0])).iloc[0]
        # 1) 슬롯 하나씩
        A = pd.DataFrame(pool.map(job, [(o, B0[1], B0[2]) for o in OFF]))
        Bs = pd.DataFrame(pool.map(job, [(B0[0], d, B0[2]) for d in DEF]))
        rot = [('rot', u, L, k) for u in UNI for L in (3, 6, 9, 12) for k in (1, 2, 3)]
        Br = pd.DataFrame(pool.map(job, [(B0[0], d, B0[2]) for d in rot]))
        Cf = pd.DataFrame(pool.map(job, [(B0[0], B0[1], f) for f in FLOOR]))
        # 2) 결합(자유도 ≤ 3): 공격 전부 × 방어(정적 상위 6 + 기준) × 바닥(상위 3 + 기준)
        topD = list(Bs.sort_values('calmar', ascending=False)['방어'].head(6))
        if B0[1] not in topD: topD.append(B0[1])
        topF = list(Cf.sort_values('calmar', ascending=False)['바닥'].head(3))
        if B0[2] not in topF: topF.append(B0[2])
        J = pd.DataFrame(pool.map(job, list(itertools.product(OFF, topD, topF))))
        # 3) 로테이션(IS 최고 L·k 각 유니버스) × 공격 × 바닥(기준·없음) — 자유도 4~5, 참고
        bestrot = [tuple(('rot', u, int(r.split('L=')[1].split()[0]), int(r.split('k=')[1]))) for u in UNI
                   for r in [Br[Br['방어'].str.contains(u, regex=False)].sort_values('calmar', ascending=False)['방어'].iloc[0]]]
        R = pd.DataFrame(pool.map(job, list(itertools.product(OFF, bestrot, ['SCHD10(기준)', '없음']))))
    for nm, d in (('offense', A), ('defense_static', Bs), ('defense_rotation', Br), ('floor', Cf), ('joint', J), ('rot_joint', R)):
        d.to_csv(os.path.join(HERE, 'out', f'assets_{nm}.csv'), index=False)
    allr = pd.concat([A, Bs, Br, Cf, J, R]).drop_duplicates(['공격', '방어', '바닥'])
    allr.to_csv(os.path.join(HERE, 'out', 'assets_all.csv'), index=False)
    L = ['# 2-5 종목 구성 자유화 탐색 (IS 1999-12-22 ~ 2014-12-31, 신호는 기준선 그대로)', '',
         f"기준선: IRR {base.irr*100:.2f}% · MDD(TWR) {base.mdd*100:.1f}% · Calmar {base.calmar:.2f}. 평가한 구성 {len(allr)}개.",
         '자유도 = 기준선에서 바꾼 슬롯 수 + 로테이션 L·k(각 1). ⚠️ = 3 초과(규칙 밖, 참고). ✅ = IS 에서 기준선 지배.']
    L += table(A, base, '1. 공격 슬롯만 변경 (변동성 상한은 배수 환산)')
    L += table(Bs, base, '2. 방어 슬롯만 변경 — 정적 구성')
    L += table(Br, base, '3. 방어 슬롯만 변경 — 상대모멘텀 로테이션 (상위 10)', 10)
    L += table(Cf, base, '4. 바닥 슬롯만 변경')
    L += table(J, base, f'5. 결합(공격 × 방어 상위 {len(topD)} × 바닥 상위 {len(topF)}, 자유도 ≤ 3) — Calmar 상위 20', 20,
               f'방어 후보: {", ".join(topD)} / 바닥 후보: {", ".join(topF)}')
    L += table(R, base, '6. 로테이션 × 공격 × 바닥 (자유도 4~5, 참고) — Calmar 상위 10', 10)
    P = pareto(allr[allr['자유도'] <= 3])
    L += table(P, base, '7. IS 파레토 전선 (자유도 ≤ 3, MDD 얕은 순으로 IRR 이 올라가는 점들)', by='mdd')
    open(os.path.join(HERE, 'out', 'assets_explore.md'), 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L))


if __name__ == '__main__':
    main()
