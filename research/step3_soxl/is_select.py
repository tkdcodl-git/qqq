"""SOXL IS 탐색·선정 — IS(1999-12-22 ~ 2014-12-31) 실행만 한다(OOS 계산 없음).
가족 A: 공격 TQQQ(1−s)+SOXL s (s=25·50·75·100%), 방어·바닥 기준 / 가족 B: 공격 4 × 방어 7 × 바닥 3
선정: 각 가족에서 기준선을 지배하는 구성 중 IS Calmar 최대 (판정기준_SOXL.md 3절)
사용: python3 -I is_select.py → out/is_grid.csv, out/is_select.md, out/selected.json
"""
import os, sys, itertools, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from multiprocessing import Pool
from soxl_common import *

c = None
KEYS = ('final', 'irr', 'cagr', 'mdd', 'mdd_app', 'calmar', 'sortino', 'ulcer', 'reb_per_yr')


def init():
    global c
    c = soxl_ctx()


def job(a):
    s, d, f = a
    r = run_spec(c, build(c, s, d, f), IS_START, IS_END)
    return dict(s=s, 공격=off_name(s), 방어=d, 바닥=f, 자유도=dof(s, d, f), **{k: float(r[k]) for k in KEYS})


def main():
    init()
    grid = [(0, BASE_D, BASE_F)] + [(s, BASE_D, BASE_F) for s in SVALS] + \
           [(s, d, f) for s, d, f in itertools.product(SVALS, TOPD, TOPF) if not (d == BASE_D and f == BASE_F)]
    with Pool(4, initializer=init) as pool:
        rows = pool.map(job, grid)
    G = pd.DataFrame(rows); G.to_csv(os.path.join(OUT5, 'is_grid.csv'), index=False)
    b = G.iloc[0]; base = dict(irr=b.irr, mdd=b.mdd)
    G['지배'] = [dominates_is(r, base) for _, r in G.iterrows()]
    A = G[(G.s > 0) & (G['방어'] == BASE_D) & (G['바닥'] == BASE_F)]
    Bf = G[G.s > 0]
    sel = {}
    L = ['# SOXL IS 탐색·선정 (IS 1999-12-22 ~ 2014-12-31, OOS 미계산)', '',
         f"기준선 IS: IRR {b.irr*100:.2f}% · MDD {b.mdd*100:.1f}% · Calmar {b.calmar:.2f}. 평가 구성 {len(G)-1}개(가족 A {len(A)} · 가족 B {len(Bf)}, A ⊂ B).", '']
    def tab(df):
        out = ['| 공격 | 방어 | 바닥 | 자유도 | IRR | ΔIRR | MDD | ΔMDD | Calmar | 지배 |', '|---|---|---|---|---|---|---|---|---|---|']
        for _, r in df.iterrows():
            out.append(f"| {r['공격']} | {r['방어']} | {r['바닥']} | {r['자유도']} | {r.irr*100:.2f}% | {(r.irr-b.irr)*100:+.2f}%p | {r.mdd*100:.1f}% | "
                       f"{(r.mdd-b.mdd)*100:+.1f}%p | {r.calmar:.2f} | {'✅' if r['지배'] else ''} |")
        return out
    for fam, df in (('A', A), ('B', Bf)):
        dom = df[df['지배']]
        if len(dom):
            r = dom.loc[dom.calmar.idxmax()]
            sel[f'X-{fam}'] = dict(s=float(r.s), d=r['방어'], f=r['바닥'], is_irr=float(r.irr), is_mdd=float(r.mdd), is_calmar=float(r.calmar))
        else:
            sel[f'X-{fam}'] = None
    L += ['## 가족 A — 공격 슬롯만 (방어 금70·현금30, 바닥 SCHD10)', ''] + tab(A)
    L += ['', f"→ 대표 X-A: " + (f"{off_name(sel['X-A']['s'])} (IS IRR {sel['X-A']['is_irr']*100:.2f}%, MDD {sel['X-A']['is_mdd']*100:.1f}%)" if sel['X-A'] else '**지배하는 구성 없음 → IS 규칙 미선택(탈락)**'), '']
    L += [f"## 가족 B — 결합 (공격 4 × 방어 {len(TOPD)} × 바닥 {len(TOPF)}): 지배 {int(Bf['지배'].sum())}개 / {len(Bf)}개", '',
          '### 기준선을 지배하는 구성 (Calmar 순)', ''] + (tab(Bf[Bf['지배']].sort_values('calmar', ascending=False)) if Bf['지배'].any() else ['(없음)'])
    L += ['', '### Calmar 상위 15 (지배 여부 무관, 참고)', ''] + tab(Bf.sort_values('calmar', ascending=False).head(15))
    L += ['', f"→ 대표 X-B: " + (f"{off_name(sel['X-B']['s'])} · 방어 {sel['X-B']['d']} · 바닥 {sel['X-B']['f']} (IS IRR {sel['X-B']['is_irr']*100:.2f}%, MDD {sel['X-B']['is_mdd']*100:.1f}%, Calmar {sel['X-B']['is_calmar']:.2f})" if sel['X-B'] else '**지배하는 구성 없음 → IS 규칙 미선택(탈락)**')]
    # 참고: 같은 방어·바닥에서 TQQQ 만(s=0, 2-5 결합 격자 값)과 비교
    L += ['', '## 참고: 공격 SOXL 비율별 IS 평균 (가족 B 전체, 방어·바닥 21조합 평균)', '', '| SOXL 비율 | 평균 IRR | 평균 MDD | 평균 Calmar | 지배 수 |', '|---|---|---|---|---|']
    for s in SVALS:
        x = Bf[Bf.s == s]; L.append(f"| {int(s*100)}% | {x.irr.mean()*100:.2f}% | {x.mdd.mean()*100:.1f}% | {x.calmar.mean():.2f} | {int(x['지배'].sum())}/{len(x)} |")
    json.dump(sel, open(os.path.join(OUT5, 'selected.json'), 'w'), ensure_ascii=False, indent=1)
    open(os.path.join(OUT5, 'is_select.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))


if __name__ == '__main__':
    main()
