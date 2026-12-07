"""SOXL 대표 후보 X-B 기준 5 — 3단계 bootstrap.py 와 같은 방법·같은 씨앗(SEED+k), SOXL 도 같은 날짜 묶음으로 재표본.
점검: 경로별 기준선 결과가 3단계 out/bootstrap_paths.csv 의 B0 와 같아야 함.
사용: python3 -I boot_soxl.py [경로수=500] → out/boot_soxl_paths.csv, out/boot_soxl.md
"""
import os, sys, json, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from multiprocessing import Pool
from soxl_common import *
import bootstrap as BT

SEL = None


def init():
    global SEL
    BT.init(); attach_soxl(BT.M0)
    p = BT.M0.px['SOXL'].astype(float); dv = BT.M0.div['SOXL'].astype(float)
    BT.REL['SOXL'] = (np.r_[1.0, p[1:] / p[:-1]], np.r_[0.0, dv[1:] / p[:-1]])
    SEL = json.load(open(os.path.join(OUT5, 'selected.json')))['X-B']


def specs(c):
    w = baseline_w(c)
    mk = lambda s, d, f: dict(w=w, offense=off_of(s), defense=EA.DEF[d], floor=EA.FLOOR[f])
    return [('B0', K.BY_ID['B0']['mk'](c)), ('X-B', mk(SEL['s'], SEL['d'], SEL['f'])), ('X-B의 TQQQ판', mk(0, SEL['d'], SEL['f'])),
            ('A: TQQQ 75 + SOXL 25', mk(.25, BASE_D, BASE_F)), ('A: SOXL', mk(1.0, BASE_D, BASE_F))]


def job(k):
    rng = np.random.default_rng(BT.SEED + k); src = BT.sample_src(rng, len(BT.M0.dates))
    c = BT.ctx_noext(BT.make_market(src)); st = c.m.dates[BT.WARM]; rows = []
    for nm, b in specs(c):
        s = run_spec(c, b, st); rows.append(dict(path=k, id=nm, irr=s['irr'], mdd=s['mdd'], cagr=s['cagr'], calmar=s['calmar'], final=s['final']))
    return rows


def main(npath):
    t = time.time()
    with Pool(4, initializer=init) as pool:
        R = pd.DataFrame([r for rr in pool.imap_unordered(job, range(npath), chunksize=2) for r in rr]).sort_values(['path', 'id'])
    print(f'{npath}경로 {time.time()-t:.0f}s', flush=True)
    R.to_csv(os.path.join(OUT5, 'boot_soxl_paths.csv'), index=False)
    B = R[R.id == 'B0'].set_index('path')
    P3 = pd.read_csv(os.path.join(OUT, 'bootstrap_paths.csv')); P3 = P3[P3.id == 'B0'].set_index('path').loc[B.index]
    chk = (np.abs(P3.irr - B.irr).max(), np.abs(P3.mdd - B.mdd).max())
    L = ['# SOXL X-B 기준 5 — 블록 부트스트랩', '',
         f'경로 {len(B)}개 · 3단계와 같은 씨앗·블록(126거래일)·시작일 · SOXL 도 같은 날짜 묶음으로 재표본(합성 구간 포함).', '',
         f'재현 점검: 경로별 기준선 IRR·MDD 와 3단계 bootstrap_paths.csv B0 의 최대 차이 = IRR {chk[0]:.2e}, MDD {chk[1]:.2e}', '',
         '| 전략 | IRR 중앙값 | ΔIRR 중앙값 | ΔIRR 10~90% | P(ΔIRR>0) | MDD 중앙값 | ΔMDD 중앙값 | P(ΔMDD≥0) | ΔCalmar 중앙값 | 기준 5 |', '|---|---|---|---|---|---|---|---|---|---|']
    res = {}
    for nm in ['X-B', 'X-B의 TQQQ판', 'A: TQQQ 75 + SOXL 25', 'A: SOXL']:
        X = R[R.id == nm].set_index('path').loc[B.index]; d = X[['irr', 'mdd', 'calmar']] - B[['irr', 'mdd', 'calmar']]
        pi, pm = (d.irr > 0).mean(), (d.mdd >= 0).mean()
        v = ('통과(강)' if pi >= .8 else '통과(약)') if (pi >= .5 and d.irr.median() > 0 and pm >= .5) else '탈락'
        if nm != 'X-B': v = f'(참고) {v}'
        res[nm] = dict(p_irr=pi, p_mdd=pm, dirr_med=d.irr.median(), dmdd_med=d.mdd.median(), v=v)
        L.append(f"| {nm} | {pct(X.irr.median())} | {pp(d.irr.median())} | {pp(d.irr.quantile(.1))} ~ {pp(d.irr.quantile(.9))} | {pi:.2f} | "
                 f"{pct(X.mdd.median(), 1)} | {pp(d.mdd.median(), 1)} | {pm:.2f} | {d.calmar.median():+.3f} | {v} |")
    L += ['', f"기준선 분포: IRR 중앙값 {pct(B.irr.median())} · MDD 중앙값 {pct(B.mdd.median(), 1)}", '',
          '참고 행(X-B의 TQQQ판, 가족 A)은 판정 대상이 아닙니다. X-B 와 TQQQ판의 차이가 SOXL 25% 의 몫입니다.']
    open(os.path.join(OUT5, 'boot_soxl.md'), 'w').write('\n'.join(L) + '\n')
    json.dump(dict(chk=[float(x) for x in chk], **{k: {a: (float(b) if not isinstance(b, str) else b) for a, b in v.items()} for k, v in res.items()}),
              open(os.path.join(OUT5, 'boot_soxl.json'), 'w'), ensure_ascii=False, indent=1)
    print('\n'.join(L))


if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 500)
