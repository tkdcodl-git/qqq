"""가족 격자를 전체기간으로 다시 실행 → 워크포워드·민감도의 재료.
설정마다: IS 실행(2단계와 동일) · 2015 신규 시작 실행 · 1999 시작 전체 실행(학습창 지표 2005…2026, 일별 TWR 수익).
사용: python3 -I grid_full.py   → out/grid_full/<가족>.pkl (git 제외), out/grid_full_summary.csv
"""
import os, sys, itertools, pickle, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from multiprocessing import Pool
from common3 import *
import explore as E
import explore_assets as EA

YEARS = list(range(2005, 2027))
GD = os.path.join(OUT, 'grid_full'); os.makedirs(GD, exist_ok=True)

S_FAMS = ['R1_방어로테이션(GLD·SCHD·현금)', 'R2_방어로테이션(+TLT)', 'X1_로테이션(+TLT)+변동성창', 'X2_로테이션(+TLT)+증액게이트',
          'X3_로테이션(GLD·SCHD·현금)+증액게이트', 'X4_로테이션(+TLT)+리밸런싱밴드', 'C2_기준선+변동성+밴드', 'B2_기준선_변동성상한',
          'B1f_기준선_확인기간(정밀)', 'G2_기준선+증액게이트', 'C1_SMA200+변동성',
          # 기준선 자체 민감도(같은 잣대) · 구성요소 절제(참고)
          'B3_기준선_급락거버너', 'B5_기준선_이탈밴드×확인기간', 'B1_기준선_확인기간×밴드', 'A_기준선_구성요소_절제']
UNI_BGC = EA.UNI['채권·금·현금']
_J = pd.read_csv(os.path.join(S2, 'out', 'assets_joint.csv'))
TOPD = list(dict.fromkeys(_J['방어'])); TOPF = list(dict.fromkeys(_J['바닥']))
K_FAMS = {
    'DEF_STATIC': ('정적 방어 19종(공격 TQQQ, 바닥 SCHD10)', dict(방어=list(EA.DEF))),
    'ROT_BGC': ('방어 로테이션[현금·IEF·TLT·GLD] L×k', dict(L=[3, 6, 9, 12], k=[1, 2, 3])),
    'OFF': ('공격 7종(방어·바닥 기준)', dict(공격=list(EA.OFF))),
    'JOINT': (f'결합 공격 7 × 방어 {len(TOPD)} × 바닥 {len(TOPF)} (2-5 결합 격자)', dict(공격=list(EA.OFF), 방어=TOPD, 바닥=TOPF)),
}
c = None


def init():
    global c
    c = Ctx(); E.C = c; E.WB = baseline_w(c); EA.C = c; EA.WCACHE.clear()


def build(fam, p):
    if fam in E.FAM: return E.FAM[fam][2](c, **p)
    if fam == 'DEF_STATIC': return dict(w=E.WB, defense=EA.DEF[p['방어']])
    if fam == 'ROT_BGC': return dict(w=E.WB, defense=sg.def_rotation(c, p['L'], p['k'], UNI_BGC))
    if fam == 'OFF': o = EA.OFF[p['공격']]; return dict(w=EA.w_for(o), offense=o)
    if fam == 'JOINT':
        o = EA.OFF[p['공격']]; return dict(w=EA.w_for(o), offense=o, defense=EA.DEF[p['방어']], floor=EA.FLOOR[p['바닥']])
    raise KeyError(fam)


def irr_fast(res, a, z, _cache={}):
    """metrics.irr_window 과 같은 현금흐름·같은 이분법(−0.95~9, 100회)을 numpy 로"""
    key = id(res.dates)
    if key not in _cache:
        _cache.clear(); _cache[key] = np.array([dt.date.fromisoformat(d).toordinal() for d in res.dates])
    od = _cache[key]; dates = res.dates
    ia = int(np.searchsorted(dates, a)); ib = int(np.searchsorted(dates, z, side='right')) - 1
    f = np.diff(res.invested[ia:ib + 1]); k = np.where(f > 0)[0] + ia + 1
    t = np.r_[0.0, (od[k] - od[ia]) / 365.25, (od[ib] - od[ia]) / 365.25]
    v = np.r_[-res.val[ia], -f[k - ia - 1], res.val[ib]]
    F = lambda r: float(np.sum(v / (1 + r) ** t))
    lo, hi = -0.95, 9.0; flo, fhi = F(lo), F(hi)
    if not (np.isfinite(flo) and np.isfinite(fhi)) or flo * fhi > 0: return np.nan
    for _ in range(100):
        m = (lo + hi) / 2; fm = F(m)
        if flo * fm <= 0: hi = m; fhi = fm
        else: lo = m; flo = fm
    return (lo + hi) / 2


def job(a):
    fam, p = a
    b = build(fam, p)
    isr = run_spec(c, b, IS_START, IS_END); fr = run_spec(c, b, OOS_A); full = run_spec(c, b, IS_START)
    res = full['res']; tr = np.full((len(YEARS), 4), np.nan)
    for i, Y in enumerate(YEARS):
        w = window(res, IS_START, f'{Y-1}-12-31', with_irr=False)
        tr[i] = (irr_fast(res, IS_START, f'{Y-1}-12-31'), w['mdd'], w['cagr'], w['calmar'])
    r = twr(res.val, res.invested); r[0] = 0.0
    K3 = ('irr', 'mdd', 'cagr', 'calmar', 'mdd_app', 'reb_per_yr')
    row = dict(p, **{f'is_{k}': isr[k] for k in K3}, **{f'oos_{k}': fr[k] for k in K3}, **{f'full_{k}': full[k] for k in K3})
    ow = window(res, OOS_A, END); row.update({f'win_{k}': v for k, v in ow.items()})
    return row, tr, r.astype(np.float64)


def fam_axes(fam):
    if fam in E.FAM:
        axes = E.FAM[fam][1]; combos = [dict(zip(axes, v)) for v in itertools.product(*axes.values())]
        if fam in E.VALID: combos = [q for q in combos if E.VALID[fam](q)]
        return list(axes), combos
    axes = K_FAMS[fam][1]
    return list(axes), [dict(zip(axes, v)) for v in itertools.product(*axes.values())]


def main(fams):
    init(); t0 = time.time()
    b0 = job(('A_기준선_구성요소_절제', {'variant': '원문'}))     # 기준선
    pickle.dump(dict(row=b0[0], tr=b0[1], ret=b0[2], dates=c.m.dates[c.m.dates.index(IS_START):]), open(os.path.join(GD, '_baseline.pkl'), 'wb'))
    summ = []
    with Pool(4, initializer=init) as pool:
        for fam in fams:
            t = time.time(); keys, combos = fam_axes(fam)
            out = pool.map(job, [(fam, q) for q in combos], chunksize=2)
            df = pd.DataFrame([o[0] for o in out])
            pickle.dump(dict(keys=keys, df=df, tr=np.stack([o[1] for o in out]), ret=np.stack([o[2] for o in out])),
                        open(os.path.join(GD, f'{fam}.pkl'), 'wb'))
            df.insert(0, 'family', fam); summ.append(df)
            print(f'{fam}: {len(df)}개 {time.time()-t:.0f}s', flush=True)
    pd.concat(summ).to_csv(os.path.join(OUT, 'grid_full_summary.csv'), index=False)
    print(f'합계 {time.time()-t0:.0f}s')


if __name__ == '__main__':
    main(sys.argv[1:] or (S_FAMS + list(K_FAMS)))
