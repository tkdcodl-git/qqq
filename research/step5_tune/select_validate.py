"""B(결합)·C(최종 검증) + 보고 표. screen.py 산출물 필요. 판정기준_설정.md 그대로.
사용: python3 -I select_validate.py → out/screen.md, out/combine.md, out/validate.md, out/result.json"""
import os, sys, json, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from multiprocessing import Pool
from tune_common import *

V = dict(variants()); OV = None; SEEDS = None


def init():
    BT.init()


def job(seed):
    return path_eval(seed, OV)


def eval_paths(ovs, seeds):
    global OV
    OV = ovs
    with Pool(4, initializer=init) as pool:
        R = pool.map(job, seeds, chunksize=2)
    rows = []
    for k, rr in zip(seeds, R):
        for r in rr: r['path'] = k; rows.append(r)
    return pd.DataFrame(rows)


def delta(T, name, base='기본'):
    B = T[T.name == base].set_index('path'); X = T[T.name == name].set_index('path').loc[B.index]
    return X[['irr', 'mdd', 'calmar']] - B[['irr', 'mdd', 'calmar']]


def ok1(d):
    return d.calmar.median() > 0 and d.irr.median() >= -0.005


def main():
    T = pd.read_csv(os.path.join(OUT6, 'train_paths.csv')); A = pd.read_csv(os.path.join(OUT6, 'actual.csv')).set_index('name')
    a0 = A.loc['기본']
    S = []
    for nm in [n for n in V if n != '기본']:
        d = delta(T, nm); S.append(dict(name=nm, dcal=d.calmar.median(), dirr=d.irr.median(), dmdd=d.mdd.median(), p_cal=(d.calmar > 0).mean(), c1=ok1(d)))
    S = pd.DataFrame(S).set_index('name')
    S['c3'] = [(A.loc[n, 'calmar'] >= a0.calmar - 1e-12 and A.loc[n, 'irr'] >= a0.irr - 0.005) for n in S.index]
    plat = {}
    for k, vals in GRID.items():
        lv = sorted(vals + [DEFAULT_PARAMS[k]])
        for v in vals:
            i = lv.index(v); nb = [lv[j] for j in (i - 1, i + 1) if 0 <= j < len(lv) and lv[j] != DEFAULT_PARAMS[k]]
            plat[f'{k}={v}'] = all(S.loc[f'{k}={u}', 'c1'] for u in nb)
    for n in EXS.values(): plat[n] = True
    S['c2'] = [plat[n] for n in S.index]; S['pass'] = S.c1 & S.c2 & S.c3
    S['param'] = [n.split('=')[0] if '=' in n else '단계 끄기' for n in S.index]
    picks = S[S['pass']].sort_values('dcal', ascending=False).groupby('param').head(1).sort_values('dcal', ascending=False)
    # ---- 표 A ----
    f = lambda x: f'{x*100:+.2f}%p'
    L = ['# A. 단일 항목 선별 (학습 경로 200개 중앙값 + 실제 역사 1999~2026)', '',
         f"기본 설정 실제 역사: IRR {a0.irr*100:.2f}% · MDD {a0.mdd*100:.1f}% · Calmar {a0.calmar:.3f}", '',
         '| 변형 | 학습 ΔCalmar | 학습 ΔIRR | 학습 ΔMDD | P(ΔCalmar>0) | 실제 Calmar | 실제 IRR | 실제 MDD | ①효율·수익 | ②고원 | ③실제 | 통과 |', '|---|---|---|---|---|---|---|---|---|---|---|---|']
    for n, r in S.iterrows():
        x = A.loc[n]
        L.append(f"| {n} | {r.dcal:+.3f} | {f(r.dirr)} | {f(r.dmdd)} | {r.p_cal:.2f} | {x.calmar:.3f} | {x.irr*100:.2f}% | {x.mdd*100:.1f}% | "
                 f"{'○' if r.c1 else '×'} | {'○' if r.c2 else '×'} | {'○' if r.c3 else '×'} | {'**통과**' if r['pass'] else ''} |")
    L += ['', '항목별 대표(통과 값 중 학습 ΔCalmar 최대): ' + (', '.join(picks.index) or '없음')]
    open(os.path.join(OUT6, 'screen.md'), 'w').write('\n'.join(L) + '\n'); S.to_csv(os.path.join(OUT6, 'screen.csv'))
    print('\n'.join(L[-1:]), flush=True)
    # ---- B 결합 ----
    c = Ctx(); cur = {}; cur_dcal = 0.0; LB = ['# B. 결합 (탐욕적, 학습 경로 200개)', '', '| 단계 | 추가 항목 | 조합 | 학습 ΔCalmar | 학습 ΔIRR | 실제 Calmar | 채택 |', '|---|---|---|---|---|---|---|']
    seeds = [TRAIN_SEED + k for k in range(NTRAIN)]
    for st, n in enumerate(picks.index, 1):
        cand = merge(cur, V[n])
        if not valid(cand):
            LB.append(f'| {st} | {n} | (dipStart<dipFull 위반) | | | | 건너뜀 |'); continue
        if cur:
            Tc = eval_paths([('기본', {}), ('조합', cand)], seeds); d = delta(Tc, '조합')
        else:
            d = delta(T, n)
        ac = run_ov(c, cand, FULL_START)
        keep = d.calmar.median() > cur_dcal and d.irr.median() >= -0.005 and ac['calmar'] >= a0.calmar - 1e-12
        LB.append(f"| {st} | {n} | {cand} | {d.calmar.median():+.3f} | {f(d.irr.median())} | {ac['calmar']:.3f} | {'○' if keep else '×'} |")
        if keep: cur, cur_dcal = cand, d.calmar.median()
        print(LB[-1], flush=True)
    LB += ['', f'최종 조합: {cur or "없음(기본값)"}']
    open(os.path.join(OUT6, 'combine.md'), 'w').write('\n'.join(LB) + '\n')
    # ---- C 검증 ----
    res = dict(final=cur, picks=list(picks.index))
    if cur:
        vs = [BT.SEED + k for k in range(500)]
        Tv = eval_paths([('기본', {}), ('최종', cur)], vs); Tv.to_csv(os.path.join(OUT6, 'validate_paths.csv'), index=False)
        d = delta(Tv, '최종'); Bv = Tv[Tv.name == '기본']; Fv = Tv[Tv.name == '최종']
        p3 = pd.read_csv(os.path.join(OUT, 'bootstrap_paths.csv')); p3 = p3[p3.id == 'B0'].set_index('path')
        chk = float(np.abs(Bv.set_index('path').irr.values - p3.loc[range(500)].irr.values).max()) if True else None
        v1 = (d.calmar > 0).mean() >= 0.6 and d.calmar.median() > 0 and d.irr.median() >= -0.005
        roll = []
        for Y in range(2000, 2023):
            b = run_ov(c, {}, f'{Y}-01-01', f'{Y+4}-12-31'); x = run_ov(c, cur, f'{Y}-01-01', f'{Y+4}-12-31')
            roll.append(dict(Y=Y, b_cal=b['calmar'], x_cal=x['calmar'], b_irr=b['irr'], x_irr=x['irr'], b_mdd=b['mdd'], x_mdd=x['mdd']))
        R = pd.DataFrame(roll); wr = (R.x_cal > R.b_cal).mean(); v2 = wr >= 0.5
        per = {}
        for nm, (a, z) in {'전체 1999~2026': (FULL_START, None), 'IS 1999~2014': (IS_START, IS_END), 'OOS 2015~2026(신규)': (OOS_A, None)}.items():
            b = run_ov(c, {}, a, z); x = run_ov(c, cur, a, z); per[nm] = (b, x)
        ok = bool(v1 and v2)
        res.update(ok=ok, v1=bool(v1), v2=bool(v2), p_cal=float((d.calmar > 0).mean()), dcal=float(d.calmar.median()), dirr=float(d.irr.median()),
                   dmdd=float(d.mdd.median()), roll_win=float(wr), chk=chk)
        LC = ['# C. 최종 검증', '', f'최종 조합: {cur}', '',
              f'## 검증 경로 500개 (3단계 씨앗, 선정에 안 씀) — 기준선 재현 점검: 3단계 B0 와 IRR 최대 차이 {chk:.1e}', '',
              f"- IRR 중앙값 {Bv.irr.median()*100:.2f}% → {Fv.irr.median()*100:.2f}% · MDD 중앙값 {Bv.mdd.median()*100:.1f}% → {Fv.mdd.median()*100:.1f}% · Calmar 중앙값 {Bv.calmar.median():.3f} → {Fv.calmar.median():.3f}",
              f"- 짝지은 차이: ΔCalmar 중앙값 {d.calmar.median():+.3f} (10~90% {d.calmar.quantile(.1):+.3f} ~ {d.calmar.quantile(.9):+.3f}) · P(ΔCalmar>0) {(d.calmar>0).mean():.2f} · "
              f"ΔIRR 중앙값 {f(d.irr.median())} · ΔMDD 중앙값 {f(d.mdd.median())} · P(ΔIRR>0) {(d.irr>0).mean():.2f} · P(ΔMDD≥0) {(d.mdd>=0).mean():.2f}",
              f"- 판정: {'통과' if v1 else '탈락'} (P(ΔCalmar>0) ≥ 0.6 · 중앙값 > 0 · ΔIRR 중앙값 ≥ −0.5%p)", '',
              '## 실제 역사', '', '| 구간 | 기본 IRR | 기본 MDD | 기본 Calmar | 최종 IRR | 최종 MDD | 최종 Calmar |', '|---|---|---|---|---|---|---|']
        for nm, (b, x) in per.items():
            LC.append(f"| {nm} | {b['irr']*100:.2f}% | {b['mdd']*100:.1f}% | {b['calmar']:.3f} | {x['irr']*100:.2f}% | {x['mdd']*100:.1f}% | {x['calmar']:.3f} |")
        LC += ['', f"5년 롤링 창 23개 Calmar 승률 {wr*100:.0f}% (IRR 승률 {(R.x_irr>R.b_irr).mean()*100:.0f}%, MDD 안 깊어짐 {(R.x_mdd>=R.b_mdd).mean()*100:.0f}%) → {'통과' if v2 else '탈락'}", '',
               f"**최종: {'권장 설정으로 제시' if ok else '검증 실패 → 기본값 유지 권장'}**"]
        open(os.path.join(OUT6, 'validate.md'), 'w').write('\n'.join(LC) + '\n'); print('\n'.join(LC))
        res['actual'] = {k: dict(b_irr=b['irr'], b_mdd=b['mdd'], b_cal=b['calmar'], x_irr=x['irr'], x_mdd=x['mdd'], x_cal=x['calmar']) for k, (b, x) in per.items()}
    json.dump(res, open(os.path.join(OUT6, 'result.json'), 'w'), ensure_ascii=False, indent=1, default=float)


if __name__ == '__main__':
    main()
