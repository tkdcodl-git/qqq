"""SOXL 대표 후보(X-B) 판정: 기준 1(OOS)·2(민감도)·3(워크포워드)·4(롤링) + 사후 참고표(전 구성 OOS, 위기 구간, 매수보유).
기준 5(부트스트랩)는 boot_soxl.py. 판정기준_SOXL.md 그대로.
사용: python3 -I verify.py → out/verify.md, out/verify.json, out/oos_all_hindsight.csv
"""
import os, sys, json, itertools, pickle
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from multiprocessing import Pool
from soxl_common import *
from grid_full import irr_fast, YEARS
from engine.sim import _benchmarks, Config

c = None


def init():
    global c
    c = soxl_ctx()


def wf_job(a):
    s, d, f = a
    res = run_spec(c, build(c, s, d, f), IS_START)['res']; tr = np.full((len(YEARS), 3), np.nan)
    for i, Y in enumerate(YEARS):
        w = window(res, IS_START, f'{Y-1}-12-31', with_irr=False); tr[i] = (irr_fast(res, IS_START, f'{Y-1}-12-31'), w['mdd'], w['calmar'])
    r = twr(res.val, res.invested); r[0] = 0.0
    return (s, d, f), tr, r


def oos_job(a):
    s, d, f = a
    r = run_spec(c, build(c, s, d, f), OOS_A)
    return dict(s=s, 공격=off_name(s), 방어=d, 바닥=f, oos_irr=r['irr'], oos_mdd=r['mdd'], oos_calmar=r['calmar'])


def roll_job(spec_name):
    sel = json.load(open(os.path.join(OUT5, 'selected.json')))['X-B']
    b = dict(w=baseline_w(c)) if spec_name == 'B0' else build(c, sel['s'], sel['d'], sel['f'])
    out = []
    for Y in range(2000, 2025):
        s = run_spec(c, b, f'{Y}-01-01'); out.append(('끝까지', Y, s['irr'], s['mdd'], s['calmar']))
    for Y in range(2000, 2023):
        s = run_spec(c, b, f'{Y}-01-01', f'{Y+4}-12-31'); out.append(('5년', Y, s['irr'], s['mdd'], s['calmar']))
    return spec_name, out


def main():
    init()
    sel = json.load(open(os.path.join(OUT5, 'selected.json')))['X-B']; s0, d0, f0 = sel['s'], sel['d'], sel['f']
    XB = build(c, s0, d0, f0); B0 = dict(w=baseline_w(c))
    R = {}
    # ---------- 기준 1 ----------
    fr, frb = run_spec(c, XB, OOS_A), run_spec(c, B0, OOS_A)
    full, fullb = run_spec(c, XB, IS_START), run_spec(c, B0, IS_START)
    isr, isb = run_spec(c, XB, IS_START, IS_END), run_spec(c, B0, IS_START, IS_END)
    w1, wb = window(full['res'], OOS_A, END), window(fullb['res'], OOS_A, END)
    c1 = dominates(fr, frb); a2 = (w1['cagr'] >= wb['cagr'] and w1['mdd'] >= wb['mdd'])
    R['c1'] = '통과' if c1 else '탈락'; R['agree'] = '일치' if c1 == a2 else '불일치'
    # ---------- 기준 2 ----------
    dfn = dict(EA.DEF[d0]); d75 = {a: v * .75 for a, v in dfn.items()}; d75['SGOV'] = d75.get('SGOV', 0) + .25
    fa, ff = EA.FLOOR[f0]
    NB = [('SOXL 0% (TQQQ만)', build(c, 0, d0, f0)), ('SOXL 50%', build(c, min(1.0, s0 + .25), d0, f0))]
    if s0 - .25 > 0: NB[0] = ('SOXL −25%p', build(c, s0 - .25, d0, f0))
    if d0 != BASE_D: NB.append((f'방어 {d0} 75% + 현금 25%', build(c, s0, defense=d75, floor=EA.FLOOR[f0])))
    if f0 != BASE_F:
        NB += [(f'바닥 {fa} {int(round((ff-.05)*100))}%', build(c, s0, d0, floor=(fa, ff - .05))), (f'바닥 {fa} {int(round((ff+.05)*100))}%', build(c, s0, d0, floor=(fa, ff + .05)))]
    nbrows = []
    for n, b in NB:
        a1, a2_ = run_spec(c, b, IS_START, IS_END), run_spec(c, b, OOS_A)
        nbrows.append(dict(n=n, is_irr=a1['irr'], is_mdd=a1['mdd'], is_calmar=a1['calmar'], oos_irr=a2_['irr'], oos_mdd=a2_['mdd']))
    drop = [r['n'] for r in nbrows if r['is_calmar'] < .75 * isr['calmar'] or r['is_irr'] < isr['irr'] - .03]
    okn = [r['n'] for r in nbrows if r['oos_irr'] >= frb['irr']]
    R['c2'] = '통과' if (not drop and len(okn) >= len(nbrows) / 2) else '탈락'
    # ---------- 기준 3 (워크포워드) + 사후 참고: 전 구성 OOS ----------
    fam = [(s, d, f) for s, d, f in itertools.product((0,) + SVALS, TOPD, TOPF)]
    allcfg = [(s, d, f) for s, d, f in itertools.product(SVALS, TOPD, TOPF)]
    with Pool(4, initializer=init) as pool:
        WF = pool.map(wf_job, fam, chunksize=2)
        OA = pd.DataFrame(pool.map(oos_job, allcfg, chunksize=2))
        RL = dict(pool.map(roll_job, ['B0', 'X-B']))
    keys = [k for k, _, _ in WF]; TR = np.stack([t for _, t, _ in WF]); RET = np.stack([r for _, _, r in WF])
    ib = keys.index((0, BASE_D, BASE_F)); dates = full['res'].dates
    idx = pd.to_datetime(pd.Series(dates)).values; yr = pd.DatetimeIndex(idx).year
    st = np.full(len(idx), np.nan); picks = []
    for i, Y in enumerate(YEARS):
        b = dict(irr=TR[ib, i, 0], mdd=TR[ib, i, 1])
        dom = [j for j in range(len(keys)) if dominates_is(dict(irr=TR[j, i, 0], mdd=TR[j, i, 1]), b)]
        j = max(dom, key=lambda j: TR[j, i, 2]) if dom else ib
        picks.append(j); m = yr == Y; st[m] = RET[j][m]
    o15 = idx >= np.datetime64('2015-01-01')
    wf = stats_from_ret(pd.Series(st, index=idx)[o15]); wfb = stats_from_ret(pd.Series(RET[ib], index=idx)[o15])
    R['c3'] = '통과' if (wf['cagr'] > wfb['cagr'] and wf['mdd'] >= wfb['mdd']) else '탈락'
    seq = []; prev = None
    for i, Y in enumerate(YEARS):
        if picks[i] != prev:
            s, d, f = keys[picks[i]]; seq.append(f'{Y}~: {off_name(s)} · {d} · {f}'); prev = picks[i]
    # ---------- 기준 4 ----------
    rb = pd.DataFrame(RL['B0'], columns=['k', 'Y', 'irr', 'mdd', 'calmar']).set_index(['k', 'Y'])
    rx = pd.DataFrame(RL['X-B'], columns=['k', 'Y', 'irr', 'mdd', 'calmar']).set_index(['k', 'Y']); D = rx - rb
    f5, fe = D.loc['5년'], D.loc['끝까지']
    R4 = dict(five_irr=(f5.irr > 0).mean(), five_mdd=(f5.mdd >= 0).mean(), end_irr=(fe.irr > 0).mean(),
              five_irr_oos=(f5[f5.index >= 2015].irr > 0).mean(), end_irr_oos=(fe[fe.index >= 2015].irr > 0).mean())
    R['c4'] = '통과' if (R4['five_irr'] >= .5 and R4['five_mdd'] >= .5 and R4['end_irr'] >= .5) else '탈락'
    # ---------- 사후 참고: 매수보유·위기 ----------
    i0 = c.m.dates.index(fr['res'].dates[0]); i1 = len(c.m.dates) - 1
    bm = _benchmarks(c.m, Config(start=OOS_A, bms=('QQQ', 'TQQQ', 'SOXL')), i0, i1)
    from engine.metrics import bm_summary
    fake = fr['res']; fake.bm = bm
    BM = {k: bm_summary(fake, k) for k in ('QQQ', 'TQQQ', 'SOXL')}
    WIN = {'닷컴 2000~02': ('2000-01-01', '2002-12-31'), '금융위기 07-10~09-03': ('2007-10-31', '2009-03-09'), '2008년': ('2008-01-01', '2008-12-31'),
           '코로나': ('2020-02-19', '2020-03-23'), '2022 하락장': ('2021-11-19', '2022-12-28'), '2025 관세': ('2025-02-19', '2025-04-08'), '2026 하반기': ('2026-05-29', '2026-12-04')}
    CR = {}
    for nm, b in [('기준선', B0), ('X-B', XB), ('X-B의 TQQQ판(SOXL 0%)', build(c, 0, d0, f0))] + [(f'A: {off_name(s)}', build(c, s)) for s in SVALS]:
        rr = run_spec(c, b, IS_START)['res']; CR[nm] = {k: window(rr, a, z, with_irr=False) for k, (a, z) in WIN.items()}
    OA.to_csv(os.path.join(OUT5, 'oos_all_hindsight.csv'), index=False)
    # ---------- 출력 ----------
    nm = f'{off_name(s0)} · 방어 {d0} · 바닥 {f0}'
    L = ['# SOXL 대표 후보 X-B 판정 (기준 1~4) + 사후 참고', '', f'X-B = {nm} (IS 규칙으로 선정, 자유도 {dof(s0, d0, f0)})', '',
         '## 기준 1 — OOS (2015-01-02 신규 시작)', '', md_table(['전략', 'IRR', 'MDD(TWR)', 'Calmar', '최종자산'], [
             ['기준선', pct(frb['irr']), pct(frb['mdd'], 1), f"{frb['calmar']:.2f}", f"${frb['final']:,.0f}"],
             ['X-B', pct(fr['irr']), pct(fr['mdd'], 1), f"{fr['calmar']:.2f}", f"${fr['final']:,.0f}"],
             ['차이', pp(fr['irr'] - frb['irr']), pp(fr['mdd'] - frb['mdd'], 1), f"{fr['calmar']-frb['calmar']:+.2f}", '']]), '',
         f"보조(1999 시작 전체 실행의 OOS 구간): X-B CAGR {pct(w1['cagr'])} · MDD {pct(w1['mdd'], 1)} vs 기준선 {pct(wb['cagr'])} · {pct(wb['mdd'], 1)} → {R['agree']}",
         f"IS: X-B IRR {pct(isr['irr'])} · MDD {pct(isr['mdd'], 1)} vs 기준선 {pct(isb['irr'])} · {pct(isb['mdd'], 1)} / 전체기간 X-B IRR {pct(full['irr'])} · MDD {pct(full['mdd'], 1)} vs 기준선 {pct(fullb['irr'])} · {pct(fullb['mdd'], 1)}",
         f"**기준 1: {R['c1']}**", '', '## 기준 2 — 민감도', '',
         md_table(['이웃', 'IS IRR', 'IS MDD', 'IS Calmar', 'OOS IRR', 'OOS ΔIRR', 'OOS MDD'],
                  [['선택점 X-B', pct(isr['irr']), pct(isr['mdd'], 1), f"{isr['calmar']:.2f}", pct(fr['irr']), pp(fr['irr'] - frb['irr']), pct(fr['mdd'], 1)]] +
                  [[r['n'], pct(r['is_irr']), pct(r['is_mdd'], 1), f"{r['is_calmar']:.2f}", pct(r['oos_irr']), pp(r['oos_irr'] - frb['irr']), pct(r['oos_mdd'], 1)] for r in nbrows]), '',
         f"급락 이웃: {', '.join(drop) or '없음'} · OOS IRR ≥ 기준선 이웃 {len(okn)}/{len(nbrows)} → **기준 2: {R['c2']}**", '',
         '## 기준 3 — 워크포워드 (SOXL 0~100% × 방어 7 × 바닥 3 = 105개, 지배 중 Calmar 최대, 없으면 기준선)', '',
         f"2015~2026 이어 붙인 CAGR {pct(wf['cagr'])} · MDD {pct(wf['mdd'], 1)} vs 기준선 {pct(wfb['cagr'])} · {pct(wfb['mdd'], 1)} → **기준 3: {R['c3']}**", '',
         '해마다 고른 구성: ' + ' → '.join(seq), '',
         '## 기준 4 — 롤링', '',
         f"(나) 5년 창 IRR 승률 {R4['five_irr']*100:.0f}% · MDD 안 깊어짐 {R4['five_mdd']*100:.0f}% · (가) 끝까지 IRR 승률 {R4['end_irr']*100:.0f}% "
         f"(OOS 시대 시작: 5년 {R4['five_irr_oos']*100:.0f}% · 끝까지 {R4['end_irr_oos']*100:.0f}%) → **기준 4: {R['c4']}**", '',
         '---', '', '## 사후 참고 (판정에 쓰지 않음 — OOS를 알고 본 숫자)', '',
         '### 같은 적립 조건 매수보유 (2015-01-02 ~ 2026-12-04, 세전)', '',
         md_table(['자산', 'IRR', 'MDD', '최종자산'], [[k, pct(v['irr']), pct(v['mdd'], 1), f"${v['final']:,.0f}"] for k, v in BM.items()] +
                  [['기준선(세후)', pct(frb['irr']), pct(frb['mdd'], 1), f"${frb['final']:,.0f}"]]), '',
         '### SOXL 구성 84개의 OOS (2015 신규 시작) — 기준선 IRR ' + pct(frb['irr']) + ' · MDD ' + pct(frb['mdd'], 1), '']
    OA['dirr'] = OA.oos_irr - frb['irr']; OA['dmdd'] = OA.oos_mdd - frb['mdd']
    L += ['| SOXL 비율 | 구성 수 | OOS IRR 평균 | 최고 | 최저 | OOS IRR > 기준선 | OOS MDD 평균 | OOS에서 기준선 지배 |', '|---|---|---|---|---|---|---|---|']
    for s in SVALS:
        x = OA[OA.s == s]; dm = sum(dominates(dict(irr=r.oos_irr, mdd=r.oos_mdd), frb) for _, r in x.iterrows())
        L.append(f"| {int(s*100)}% | {len(x)} | {pct(x.oos_irr.mean())} | {pct(x.oos_irr.max())} | {pct(x.oos_irr.min())} | {(x.dirr > 0).sum()} | {pct(x.oos_mdd.mean(), 1)} | {dm} |")
    top = OA.sort_values('oos_irr', ascending=False).head(8)
    L += ['', 'OOS IRR 상위 8개:', '', md_table(['공격', '방어', '바닥', 'OOS IRR', 'ΔIRR', 'OOS MDD', 'ΔMDD'],
          [[r['공격'], r['방어'], r['바닥'], pct(r.oos_irr), pp(r.dirr), pct(r.oos_mdd, 1), pp(r.dmdd, 1)] for _, r in top.iterrows()]), '']
    L += ['### 위기 구간 (1999 시작 전체 실행, 구간 TWR 수익 / 구간 MDD)', '',
          md_table(['전략'] + list(WIN), [[k] + [f"{v[w]['ret']*100:+.1f}% / {v[w]['mdd']*100:.1f}%" for w in WIN] for k, v in CR.items()])]
    open(os.path.join(OUT5, 'verify.md'), 'w').write('\n'.join(L) + '\n')
    json.dump(dict(R, R4=R4, oos=dict(irr=fr['irr'], mdd=fr['mdd'], b_irr=frb['irr'], b_mdd=frb['mdd']), wf=dict(cagr=wf['cagr'], mdd=wf['mdd'], b_cagr=wfb['cagr'], b_mdd=wfb['mdd'])),
              open(os.path.join(OUT5, 'verify.json'), 'w'), ensure_ascii=False, indent=1, default=float)
    print('\n'.join(L))


if __name__ == '__main__':
    main()
