"""3-2 워크포워드: 매년 Y(2005…2026) 학습창 1999-12-22~(Y−1)-12-31 의 구간 지표로 가족 규칙을 다시 적용 → Y년에 그 설정의 TWR 일수익 사용.
기준 3 통과: 2015~2026 이어 붙인 CAGR > 기준선(같은 구간 TWR) 그리고 MDD ≥ 기준선 (MDD↓ 전용: MDD +5%p, Calmar ≥ 기준선).
사용: python3 -I walkforward.py   (grid_full.py 먼저) → out/walkforward.md, out/walkforward.csv
"""
import os, sys, pickle
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from common3 import *
from grid_full import YEARS, GD

F = {'R1': 'R1_방어로테이션(GLD·SCHD·현금)', 'R2': 'R2_방어로테이션(+TLT)', 'X1': 'X1_로테이션(+TLT)+변동성창', 'X2': 'X2_로테이션(+TLT)+증액게이트',
     'X3': 'X3_로테이션(GLD·SCHD·현금)+증액게이트', 'X4': 'X4_로테이션(+TLT)+리밸런싱밴드', 'C2': 'C2_기준선+변동성+밴드', 'B2': 'B2_기준선_변동성상한',
     'B1f': 'B1f_기준선_확인기간(정밀)', 'G2': 'G2_기준선+증액게이트', 'C1': 'C1_SMA200+변동성'}
RULE = {'S1': ('R1', 'dom'), 'S2': ('R2', 'dom'), 'S3': ('X1', 'dom'), 'S4': ('X2', 'dom'), 'S5': ('X4', 'dom'), 'S6': ('C2', 'dom'),
        'S7': ('B2', 'dom'), 'S8': ('B1f', 'dom'), 'P1': ('X3', 'dom'), 'P2': ('G2', 'minmdd'), 'P3': ('C1', 'dom'),
        'K1': ('DEF_STATIC', 'dom_calmar'), 'K2': ('DEF_STATIC', 'dom_calmar'), 'K3': ('DEF_STATIC', 'dom_calmar'), 'K4': ('ROT_BGC', 'dom'),
        'K5': ('OFF', 'calmar'), 'K6': ('JOINT', 'dom_calmar'), 'K7': ('JOINT', 'dom_calmar'), 'K8': ('JOINT', 'dom_calmar'), 'K9': ('JOINT', 'calmar')}
BASECFG = {'DEF_STATIC': {'방어': 'GLD70+현금30(기준)'}, 'JOINT': {'공격': 'TQQQ(기준)', '방어': 'GLD70+현금30(기준)', '바닥': 'SCHD10(기준)'}}
RULE_TXT = {'dom': '지배점 중 이웃평균 Calmar 최대(없으면 이웃평균 Calmar 최대)', 'dom_calmar': '지배하는 것 중 Calmar 최대(없으면 기준 구성)',
            'calmar': 'Calmar 최대', 'minmdd': 'MDD 가장 얕은 점'}


def load(fam):
    return pickle.load(open(os.path.join(GD, f'{fam if fam in ("DEF_STATIC", "ROT_BGC", "OFF", "JOINT") else F[fam]}.pkl'), 'rb'))


def choose(G, i, rule, base, fam):
    keys = G['keys']; df = G['df'][keys].copy()
    df['irr'] = G['tr'][:, i, 0]; df['mdd'] = G['tr'][:, i, 1]; df['calmar'] = G['tr'][:, i, 3]
    if rule == 'dom':
        _, best, _ = select(df, keys, base); return int(best)
    if rule == 'calmar': return int(df.calmar.idxmax())
    if rule == 'minmdd': return int(df.mdd.idxmax())
    dom = ((df.irr >= base['irr'] - 1e-12) & (df.mdd >= base['mdd'] - 1e-12) & ((df.irr > base['irr'] + 1e-4) | (df.mdd > base['mdd'] + 1e-3)))
    if dom.any(): return int(df[dom].calmar.idxmax())
    m = np.ones(len(df), bool)
    for k, v in BASECFG[fam].items(): m &= (df[k] == v).values
    return int(np.where(m)[0][0])


def label(G, j):
    return ', '.join(f"{k}={G['df'][k].iloc[j]}" for k in G['keys'])


def main():
    B = pickle.load(open(os.path.join(GD, '_baseline.pkl'), 'rb'))
    idx = pd.to_datetime(pd.Series(B['dates'])).values; yr = pd.DatetimeIndex(idx).year
    bret = pd.Series(B['ret'], index=idx)
    o15 = idx >= np.datetime64('2015-01-01'); o05 = (idx >= np.datetime64('2005-01-01')) & ~o15
    bs15 = stats_from_ret(bret[o15]); bs05 = stats_from_ret(bret[o05])
    cache = {}; rows = []; L = []; picks_txt = []
    for cid, (fam, rule) in RULE.items():
        G = cache.setdefault(fam, load(fam)); picks = []
        st = np.full(len(idx), np.nan)
        for i, Y in enumerate(YEARS):
            base = dict(irr=B['tr'][i, 0], mdd=B['tr'][i, 1], calmar=B['tr'][i, 3])
            j = choose(G, i, rule, base, fam); picks.append(j)
            m = yr == Y; st[m] = G['ret'][j][m]
        s = pd.Series(st, index=idx)
        w15 = stats_from_ret(s[o15]); w05 = stats_from_ret(s[o05])
        if cid in MDD_IDS: ok = w15['mdd'] >= bs15['mdd'] + 0.05 and w15['calmar'] >= bs15['calmar']
        else: ok = w15['cagr'] > bs15['cagr'] and w15['mdd'] >= bs15['mdd']
        p15 = [picks[i] for i, Y in enumerate(YEARS) if Y >= 2015]
        rows.append(dict(id=cid, family=fam, rule=rule, wf15_cagr=w15['cagr'], wf15_mdd=w15['mdd'], wf15_calmar=w15['calmar'],
                         wf05_cagr=w05['cagr'], wf05_mdd=w05['mdd'], n_distinct=len(set(picks)), n_distinct15=len(set(p15)),
                         pick2015=label(G, picks[YEARS.index(2015)]), c3='통과' if ok else '탈락'))
        if cid in ('K2', 'K3', 'K7', 'K8'): continue          # 같은 가족·규칙(K1·K6 와 동일 결과) 중복 표시 생략
        seq = []; prev = None
        for i, Y in enumerate(YEARS):
            if picks[i] != prev: seq.append(f'{Y}~: {label(G, picks[i])}'); prev = picks[i]
        picks_txt.append(f"- **{cid}** ({fam}, {RULE_TXT[rule]}): " + ' → '.join(seq))
    D = pd.DataFrame(rows); D.to_csv(os.path.join(OUT, 'walkforward.csv'), index=False)
    L += ['# 3-2 워크포워드 (앵커드 확장창, 매년 재선정)', '',
          '학습창 1999-12-22 ~ (Y−1)-12-31 의 구간 IRR·MDD·Calmar(1999 시작 전체 실행에서 잘라 계산 — 시뮬레이터는 인과적)로 각 후보의 가족 규칙을 다시 적용하고, '
          'Y년(2005…2026) 한 해 동안 그 설정의 TWR 일수익을 이어 붙였습니다. 설정 교체 시의 매매비용·세금은 빠져 있습니다(한계).', '',
          f"기준선(같은 실행의 TWR): 2015~2026 CAGR {pct(bs15['cagr'])} · MDD {pct(bs15['mdd'], 1)} · Calmar {bs15['calmar']:.2f} / "
          f"2005~2014 CAGR {pct(bs05['cagr'])} · MDD {pct(bs05['mdd'], 1)}", '',
          '## 1. 결과 (판정은 2015~2026 구간)', '']
    cols = ['ID', '가족', '규칙', '2015~26 CAGR', 'ΔCAGR', '2015~26 MDD', 'ΔMDD', 'Calmar', '2005~14 CAGR', '2005~14 MDD', '고른 설정 수(전체/2015~)', '2015년 선택', '기준 3']
    tab = []
    for r in rows:
        tab.append([r['id'], r['family'], r['rule'], pct(r['wf15_cagr']), pp(r['wf15_cagr'] - bs15['cagr']), pct(r['wf15_mdd'], 1), pp(r['wf15_mdd'] - bs15['mdd'], 1),
                    f"{r['wf15_calmar']:.2f}", pct(r['wf05_cagr']), pct(r['wf05_mdd'], 1), f"{r['n_distinct']}/{r['n_distinct15']}", r['pick2015'], r['c3']])
    L += [md_table(cols, tab), '', 'K1·K2·K3 은 같은 가족(정적 방어 19종)·같은 규칙이라 결과가 같고, K6·K7·K8 도 같습니다(선정 "과정"의 재현성을 보는 검사).', '',
          '## 2. 해마다 고른 설정 (바뀐 해만 표시)', ''] + picks_txt
    open(os.path.join(OUT, 'walkforward.md'), 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L))


if __name__ == '__main__':
    main()
