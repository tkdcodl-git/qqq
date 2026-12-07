"""3-3 파라미터·구성 민감도 (기준 2) + 히트맵.
- 파라미터형 후보: 2단계 격자에서 각 축 ±1칸 이웃. IS 실행으로 급락 판정, 2015 신규 시작 실행으로 OOS 고원 판정.
- 종목 구성형 후보(K1~K9): 비율 ±25%p·비슷한 자산 이웃(판정기준.md 표)을 직접 실행.
- 기준선도 같은 잣대: 기준선 점을 지나는 B1f·B2·B3·B5·C2 격자에서 같은 판정.
사용: python3 -I sensitivity.py  (grid_full.py 먼저) → out/sensitivity.md, out/sensitivity.csv, out/sensitivity_slices.md, out/fig/sens_*.png
"""
import os, sys, pickle, itertools
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from common3 import *
from grid_full import GD, K_FAMS
import explore as E
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, Normalize, to_rgb

FIG = os.path.join(OUT, 'fig'); os.makedirs(FIG, exist_ok=True)
plt.rcParams['font.family'] = 'WenQuanYi Zen Hei'; plt.rcParams['axes.unicode_minus'] = False
INK, INK2 = '#191919', '#666666'
SEQ = LinearSegmentedColormap.from_list('seq', ['#cce3fd', '#9dc8f7', '#6aabf1', '#338ced', '#2370cd', '#1757ac', '#0e3d7e'])
DIV = LinearSegmentedColormap.from_list('div', ['#b52a2b', '#ec4647', '#efefef', '#338ced', '#1757ac'])

FAMN = {'R1': 'R1_방어로테이션(GLD·SCHD·현금)', 'R2': 'R2_방어로테이션(+TLT)', 'X1': 'X1_로테이션(+TLT)+변동성창', 'X2': 'X2_로테이션(+TLT)+증액게이트',
        'X3': 'X3_로테이션(GLD·SCHD·현금)+증액게이트', 'X4': 'X4_로테이션(+TLT)+리밸런싱밴드', 'C2': 'C2_기준선+변동성+밴드', 'B2': 'B2_기준선_변동성상한',
        'B1f': 'B1f_기준선_확인기간(정밀)', 'G2': 'G2_기준선+증액게이트', 'C1': 'C1_SMA200+변동성', 'B3': 'B3_기준선_급락거버너',
        'B5': 'B5_기준선_이탈밴드×확인기간', 'ROT_BGC': 'ROT_BGC'}
CH = {'S1': ('R1', dict(L=12, k=2)), 'S2': ('R2', dict(L=12, k=2)), 'S3': ('X1', dict(L=12, k=2, volDays=5)), 'S4': ('X2', dict(L=9, k=2, M=50)),
      'S5': ('X4', dict(L=12, k=2, band=0.05)), 'S6': ('C2', dict(tv=70, N=5, band=0.2)), 'S7': ('B2', dict(targetVol=60, volDays=5)),
      'S8': ('B1f', dict(confirmDays=32)), 'P1': ('X3', dict(L=12, k=2, M=50)), 'P2': ('G2', dict(M=10)), 'P3': ('C1', dict(band=0.03, confirm=10, tv=0.3)),
      'K4': ('ROT_BGC', dict(L=12, k=3)),
      # 기준선 점(같은 잣대)
      'B0@B1f': ('B1f', dict(confirmDays=16)), 'B0@B2': ('B2', dict(targetVol=70, volDays=10)), 'B0@B3': ('B3', dict(dipStart=16, dipFull=30)),
      'B0@B5': ('B5', dict(exitBand=0, confirmDays=16)), 'B0@C2': ('C2', dict(tv=70, N=10, band=0))}
AXN = {'L': '룩백 L(개월)', 'k': '상위 k', 'volDays': 'volDays', 'M': '게이트 M일선', 'band': '밴드', 'tv': 'tv', 'N': 'volDays(N)',
       'targetVol': 'targetVol', 'confirmDays': 'confirmDays', 'confirm': '확인기간', 'dipStart': 'dipStart', 'dipFull': 'dipFull', 'exitBand': 'exitBand(%)'}


def levels(fam):
    f = FAMN[fam]
    return dict(E.FAM[f][1]) if f in E.FAM else dict(K_FAMS[f][1])


def rowof(df, keys, p):
    m = np.ones(len(df), bool)
    for k in keys: m &= np.isclose(df[k].astype(float).values, float(p[k]))
    w = np.where(m)[0]
    return df.iloc[w[0]] if len(w) else None


def neighbors(fam, p):
    lv = levels(fam); out = []
    for k, L in lv.items():
        i = [j for j, v in enumerate(L) if np.isclose(float(v), float(p[k]))][0]
        for j in (i - 1, i + 1):
            if 0 <= j < len(L): q = dict(p); q[k] = L[j]; out.append((f'{k}={L[j]}', q))
    return out


def judge(ch, nbs, base, is_mdd_group):
    """nbs: [(이름, dict(is_irr, is_calmar, oos_irr, oos_mdd))]"""
    drop = [n for n, s in nbs if s['is_calmar'] < 0.75 * ch['is_calmar'] or s['is_irr'] < ch['is_irr'] - 0.03]
    ok = [n for n, s in nbs if (s['oos_mdd'] > base['oos_mdd'] if is_mdd_group else s['oos_irr'] >= base['oos_irr'])]
    plateau = len(ok) >= len(nbs) / 2 if nbs else False
    return drop, ok, plateau


# ---------- 히트맵 ----------
def lum(c):
    r, g, b = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in to_rgb(c)]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def panel(ax, M, rl, cl, cmap, norm, fmt, title, ylab, xlab, mark, base_mark=None):
    ax.imshow(M, cmap=cmap, norm=norm, aspect='auto')
    for (i, j), v in np.ndenumerate(M):
        if v != v: continue
        col = cmap(norm(v)); ax.text(j, i, fmt(v), ha='center', va='center', fontsize=8, color='white' if lum(col) < 0.33 else INK)
    for (i, j), ls in ((mark, '-'), (base_mark, '--')):
        if i is None: continue
        ax.add_patch(plt.Rectangle((j - .5, i - .5), 1, 1, fill=False, ec=INK, lw=2.4, ls=ls))
    ax.set_xticks(range(len(cl))); ax.set_xticklabels(cl, fontsize=8, color=INK2)
    ax.set_yticks(range(len(rl))); ax.set_yticklabels(rl, fontsize=8, color=INK2)
    ax.set_xlabel(xlab, fontsize=9, color=INK2); ax.set_ylabel(ylab, fontsize=9, color=INK2)
    ax.set_title(title, fontsize=10, color=INK, loc='left')
    for s in ax.spines.values(): s.set_visible(False)
    ax.tick_params(length=0)


def fmtv(v):
    return str(int(v)) if float(v).is_integer() else f'{v:g}'


def heatmap(cid, fam, p, df, base, norms, base_p=None):
    lv = levels(fam); keys = list(lv)
    pairs = list(itertools.combinations(keys, 2)) if len(keys) >= 2 else [(None, keys[0])]
    fig, axs = plt.subplots(len(pairs), 2, figsize=(11, 2.0 + 2.3 * len(pairs)) if len(keys) >= 2 else (11, 2.2), squeeze=False)
    slices = []
    for r, (a, b) in enumerate(pairs):
        rl = lv[a] if a else ['']; cl = lv[b]
        Mi = np.full((len(rl), len(cl)), np.nan); Mo = Mi.copy(); mk = bm = (None, None)
        for i, va in enumerate(rl):
            for j, vb in enumerate(cl):
                q = dict(p); q[b] = vb
                if a: q[a] = va
                row = rowof(df, keys, q)
                if row is None: continue
                Mi[i, j] = row['is_calmar']; Mo[i, j] = (row['oos_irr'] - base['oos_irr']) * 100
                if all(np.isclose(float(q[k]), float(p[k])) for k in keys): mk = (i, j)
                if base_p and all(k in base_p and np.isclose(float(q[k]), float(base_p[k])) for k in keys): bm = (i, j)
        ylab = AXN.get(a, a) if a else ''
        panel(axs[r, 0], Mi, [fmtv(v) for v in rl] if a else [''], [fmtv(v) for v in cl], SEQ, norms[0], lambda v: f'{v:.2f}',
              'IS Calmar (1999-12~2014-12)', ylab, AXN.get(b, b), mk, bm)
        panel(axs[r, 1], Mo, [fmtv(v) for v in rl] if a else [''], [fmtv(v) for v in cl], DIV, norms[1], lambda v: f'{v:+.1f}',
              'OOS IRR 차이: 후보 - 기준선 (%p, 2015 신규 시작)', ylab, AXN.get(b, b), mk, bm)
        slices.append((a, b, rl, cl, Mi, Mo))
    other = ''
    fig.suptitle(f'{cid} 민감도: 실선 테두리 = ' + ('기준선 값' if cid.startswith('B0') else '선택점') + (', 점선 = 기준선 값' if base_p else ''), x=0.01, ha='left', fontsize=11, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fn = f'sens_{cid.replace("@", "_")}.png'; fig.savefig(os.path.join(FIG, fn), dpi=170, facecolor='white'); plt.close(fig)
    return fn, slices


def main():
    c = Ctx(); B = pickle.load(open(os.path.join(GD, '_baseline.pkl'), 'rb'))['row']
    base = dict(is_irr=B['is_irr'], is_calmar=B['is_calmar'], oos_irr=B['oos_irr'], oos_mdd=B['oos_mdd'])
    G = {fam: pickle.load(open(os.path.join(GD, f'{FAMN[fam]}.pkl'), 'rb'))['df'] for fam in set(v[0] for v in CH.values())}
    norms = (Normalize(0.15, 0.55), Normalize(-8, 8))
    BASEP = {'B1f': dict(confirmDays=16), 'B2': dict(targetVol=70, volDays=10), 'C2': dict(tv=70, N=10, band=0), 'B3': dict(dipStart=16, dipFull=30),
             'B5': dict(exitBand=0, confirmDays=16)}
    rows = []; L = []; SL = ['# 3-3 민감도 단면 표 (히트맵의 표 보기)', '']
    L += ['# 3-3 파라미터·구성 민감도 (기준 2)', '',
          '급락(IS): 이웃 중 하나라도 IS Calmar < 선택점의 75% 또는 IS IRR < 선택점 − 3%p. OOS 고원: 이웃 절반 이상이 OOS(2015 신규 시작)에서 '
          '지배형은 IRR ≥ 기준선, MDD↓ 전용은 MDD가 기준선보다 얕음. 기준 2 통과 = 급락 없음 + OOS 고원.', '',
          f"기준선: IS IRR {pct(base['is_irr'])} · IS Calmar {base['is_calmar']:.2f} · OOS IRR {pct(base['oos_irr'])} · OOS MDD {pct(base['oos_mdd'], 1)}", '',
          '## 1. 파라미터형 후보 (2단계 격자 ±1칸)', '']
    figs = []
    for cid, (fam, p) in CH.items():
        df = G[fam]; keys = list(levels(fam)); ch = rowof(df, keys, p)
        nbs = []
        for n, q in neighbors(fam, p):
            r = rowof(df, keys, q)
            if r is not None: nbs.append((n, dict(is_irr=r['is_irr'], is_calmar=r['is_calmar'], oos_irr=r['oos_irr'], oos_mdd=r['oos_mdd'])))
        grp = cid in MDD_IDS
        drop, ok, plateau = judge(ch, nbs, base, grp)
        res = '통과' if (not drop and plateau) else '탈락'
        rows.append(dict(id=cid, family=fam, params=', '.join(f'{k}={fmtv(v)}' for k, v in p.items()), is_irr=ch['is_irr'], is_calmar=ch['is_calmar'],
                         oos_irr=ch['oos_irr'], oos_mdd=ch['oos_mdd'], n_nb=len(nbs), n_drop=len(drop), drop=' · '.join(drop), n_ok=len(ok), plateau=plateau, c2=res,
                         nb_is_calmar_min=min(s['is_calmar'] for _, s in nbs), nb_is_irr_min=min(s['is_irr'] for _, s in nbs),
                         nb_oos_irr_med=float(np.median([s['oos_irr'] for _, s in nbs])), nb_oos_irr_max=max(s['oos_irr'] for _, s in nbs)))
        fn, slices = heatmap(cid, fam, p, df, base, norms, BASEP.get(fam) if not cid.startswith('B0') else None)
        figs.append((cid, fn))
        SL += [f'## {cid} ({fam}, 선택 {rows[-1]["params"]})', '']
        for a, b, rl, cl, Mi, Mo in slices:
            SL += [f'IS Calmar / OOS ΔIRR(%p) — 행 {a or "-"} × 열 {b}', '']
            SL += [md_table([a or '', *[fmtv(v) for v in cl]], [[fmtv(va) if a else '', *[f'{Mi[i, j]:.2f} / {Mo[i, j]:+.1f}' if Mi[i, j] == Mi[i, j] else '–' for j in range(len(cl))]]
                                                              for i, va in enumerate(rl)]), '']
    cols = ['ID', '가족', '선택점', 'IS IRR', 'IS Calmar', 'OOS IRR', '이웃 수', '이웃 최저 IS Calmar', '이웃 최저 IS IRR', '급락 이웃', '이웃 OOS IRR 중앙값(최고)', 'OOS 방향 만족 이웃', '기준 2']
    tab = []
    for r in rows:
        tab.append([r['id'], r['family'], r['params'], pct(r['is_irr']), f"{r['is_calmar']:.2f}", pct(r['oos_irr']), r['n_nb'], f"{r['nb_is_calmar_min']:.2f}",
                    pct(r['nb_is_irr_min']), r['drop'] or '없음', f"{pct(r['nb_oos_irr_med'])} ({pct(r['nb_oos_irr_max'])})", f"{r['n_ok']}/{r['n_nb']}", r['c2']])
    L += [md_table(cols, tab), '',
          'B0@… 행은 기준선 자신을 같은 잣대로 본 것입니다(기준선 값이 그 격자의 한 점일 때 ±1칸 이웃). 기준선 행의 "OOS 방향 만족"은 이웃이 기준선 OOS IRR 이상인지입니다.', '']
    # ---------- K 종목 구성형 ----------
    TL = {'TLT': 1.0}
    NB = {'K1': [('TLT75+현금25', dict(defense={'TLT': .75, 'SGOV': .25})), ('TLT75+GLD25', dict(defense={'TLT': .75, 'GLD': .25})), ('IEF100', dict(defense={'IEF': 1.0}))],
          'K2': [('GLD25+TLT75', dict(defense={'GLD': .25, 'TLT': .75})), ('GLD75+TLT25', dict(defense={'GLD': .75, 'TLT': .25})), ('GLD50+IEF50', dict(defense={'GLD': .5, 'IEF': .5}))],
          'K3': [(f'{x} 제외', dict(defense={a: 1 / 3 for a in ('GLD', 'TLT', 'IEF', 'SGOV') if a != x})) for x in ('GLD', 'TLT', 'IEF', 'SGOV')],
          'K4': [('L=9', dict(rot=(9, 3))), ('k=2', dict(rot=(12, 2)))],
          'K5': [('공격 25/75', dict(offense={'TQQQ': .25, 'UPRO': .75})), ('공격 75/25', dict(offense={'TQQQ': .75, 'UPRO': .25}))]}
    def jn(off, extra_off):
        return [*extra_off, ('바닥 GLD 5%', dict(offense=off, defense=TL, floor=('GLD', .05))), ('바닥 GLD 15%', dict(offense=off, defense=TL, floor=('GLD', .15))),
                ('방어 TLT75+현금25', dict(offense=off, defense={'TLT': .75, 'SGOV': .25}, floor=('GLD', .10)))]
    NB['K6'] = jn({'TQQQ': 1.0}, [])
    NB['K7'] = jn({'TQQQ': .5, 'UPRO': .5}, [('공격 25/75', dict(offense={'TQQQ': .25, 'UPRO': .75}, defense=TL, floor=('GLD', .10))),
                                             ('공격 75/25', dict(offense={'TQQQ': .75, 'UPRO': .25}, defense=TL, floor=('GLD', .10)))])
    NB['K8'] = jn({'QLD': 1.0}, [('공격 TQQQ½+QLD½', dict(offense={'TQQQ': .5, 'QLD': .5}, defense=TL, floor=('GLD', .10)))])
    NB['K9'] = jn({'SSO': 1.0}, [('공격 SSO½+UPRO½', dict(offense={'SSO': .5, 'UPRO': .5}, defense=TL, floor=('GLD', .10)))])
    krows = []; KL = []
    for cid, nbl in NB.items():
        sp = K.BY_ID[cid]; b = sp['mk'](c)
        s_is = run_spec(c, b, IS_START, IS_END); s_oo = run_spec(c, b, OOS_A)
        ch = dict(is_irr=s_is['irr'], is_calmar=s_is['calmar'], oos_irr=s_oo['irr'], oos_mdd=s_oo['mdd'])
        nbs = []
        for n, q in nbl:
            if 'rot' in q:
                bb = dict(w=baseline_w(c), defense=sg.def_rotation(c, q['rot'][0], q['rot'][1], K.RBG))
            else:
                off = q.get('offense', {'TQQQ': 1.0}); bb = dict(w=K._wL(c, off), offense=off, defense=q.get('defense'), floor=q.get('floor'))
                if cid in ('K1', 'K2', 'K3'): bb['offense'] = None
            a1 = run_spec(c, bb, IS_START, IS_END); a2 = run_spec(c, bb, OOS_A)
            s = dict(is_irr=a1['irr'], is_calmar=a1['calmar'], oos_irr=a2['irr'], oos_mdd=a2['mdd'], is_mdd=a1['mdd']); nbs.append((n, s))
            KL.append([cid, n, pct(s['is_irr']), pct(s['is_mdd'], 1), f"{s['is_calmar']:.2f}", pct(s['oos_irr']), pp(s['oos_irr'] - base['oos_irr']), pct(s['oos_mdd'], 1)])
        drop, ok, plateau = judge(ch, nbs, base, cid in MDD_IDS)
        res = '통과' if (not drop and plateau) else '탈락'
        krows.append(dict(id=cid, family='종목 구성', params=sp['desc'], is_irr=ch['is_irr'], is_calmar=ch['is_calmar'], oos_irr=ch['oos_irr'], oos_mdd=ch['oos_mdd'],
                          n_nb=len(nbs), n_drop=len(drop), drop=' · '.join(drop), n_ok=len(ok), plateau=plateau, c2=res,
                          nb_is_calmar_min=min(s['is_calmar'] for _, s in nbs), nb_is_irr_min=min(s['is_irr'] for _, s in nbs),
                          nb_oos_irr_med=float(np.median([s['oos_irr'] for _, s in nbs])), nb_oos_irr_max=max(s['oos_irr'] for _, s in nbs)))
    L += ['## 2. 종목 구성형 후보 (비율 ±25%p · 비슷한 자산)', '']
    tab = [[r['id'], r['params'], pct(r['is_irr']), f"{r['is_calmar']:.2f}", pct(r['oos_irr']), r['n_nb'], f"{r['nb_is_calmar_min']:.2f}", pct(r['nb_is_irr_min']),
            r['drop'] or '없음', f"{pct(r['nb_oos_irr_med'])} ({pct(r['nb_oos_irr_max'])})", f"{r['n_ok']}/{r['n_nb']}", r['c2']] for r in krows]
    L += [md_table(['ID', '구성', 'IS IRR', 'IS Calmar', 'OOS IRR', '이웃 수', '이웃 최저 IS Calmar', '이웃 최저 IS IRR', '급락 이웃', '이웃 OOS IRR 중앙값(최고)', 'OOS 방향 만족 이웃', '기준 2'], tab), '',
          '### 이웃별 값', '', md_table(['ID', '이웃', 'IS IRR', 'IS MDD', 'IS Calmar', 'OOS IRR', 'OOS ΔIRR', 'OOS MDD'], KL), '']
    L += ['## 3. 히트맵', '', '왼쪽 = IS Calmar(파랑 진할수록 높음, 0.15~0.55 공통 눈금), 오른쪽 = OOS IRR − 기준선(파랑 = 기준선보다 높음, 빨강 = 낮음, ±8%p 공통 눈금, 칸 숫자가 실제 값). '
          '실선 테두리 = 선택점, 점선 = 기준선 값(그 격자에 있을 때). 표 보기는 `sensitivity_slices.md`.', '']
    L += [f'### {cid}\n\n![{cid}](fig/{fn})\n' for cid, fn in figs]
    allr = pd.DataFrame(rows + krows); allr.to_csv(os.path.join(OUT, 'sensitivity.csv'), index=False)
    open(os.path.join(OUT, 'sensitivity.md'), 'w').write('\n'.join(L) + '\n')
    open(os.path.join(OUT, 'sensitivity_slices.md'), 'w').write('\n'.join(SL) + '\n')
    print('\n'.join(L[:60]))


if __name__ == '__main__':
    main()
