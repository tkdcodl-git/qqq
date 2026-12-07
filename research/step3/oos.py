"""3-1 OOS 성과: 2015-01-02 신규 시작(주 판정) · 1999 시작 전체 실행의 OOS 구간(보조) · 전체기간 · IS 대비 감쇠 · 연도별.
사용: python3 -I oos.py   → out/oos.md, out/oos.csv
"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from common3 import *


def main():
    c = Ctx(); R = {}
    for sp in K.C:
        b = sp['mk'](c)
        fr = run_spec(c, b, OOS_A)                    # 2015 신규 시작
        full = run_spec(c, b, IS_START)               # 1999 시작 전체
        isr = run_spec(c, b, IS_START, IS_END)        # IS 실행(2단계와 동일)
        R[sp['id']] = dict(sp=sp, fr=fr, full=full, isr=isr, win=window(full['res'], OOS_A, END))
    B = R['B0']; rows = []
    L = ['# 3-1 OOS 성과 (2015-01-02 ~ 2026-12-04)', '',
         '세금 ON · 초기 $10만 + 매주 $250 · 수수료 0.1%. 판정 기준은 `판정기준.md`(OOS 계산 전 커밋 a609710).', '']
    # ---- A. 주 판정: 2015 신규 시작
    L += ['## A. 주 판정 — 2015-01-02 신규 시작 실행', '']
    cols = ['ID', '후보', '구분', '최종자산', 'IRR', 'ΔIRR', 'CAGR(TWR)', 'MDD(TWR)', 'ΔMDD', 'MDD(평가금)', 'Calmar', 'Sortino', 'Ulcer', '매매/년', '누적세금', '기준 1']
    tab = []
    for cid, r in R.items():
        s = r['fr']; k = kind(cid)
        if cid == 'B0': v = '–'
        elif k == 'MDD↓': v = '통과' if mdd_pass(s, B['fr']) else '탈락'
        else: v = '통과' if dominates(s, B['fr']) else '탈락'
        r['c1'] = v
        tab.append([cid, r['sp']['name'], k, f"${s['final']:,.0f}", pct(s['irr']), '' if cid == 'B0' else pp(s['irr'] - B['fr']['irr']),
                    pct(s['cagr']), pct(s['mdd'], 1), '' if cid == 'B0' else pp(s['mdd'] - B['fr']['mdd'], 1), pct(s['mdd_app'], 1),
                    f"{s['calmar']:.2f}", f"{s['sortino']:.2f}", f"{s['ulcer']:.1f}", f"{s['reb_per_yr']:.1f}", f"${s['tax']:,.0f}", v])
    L += [md_table(cols, tab), '']
    res = B['fr']['res']
    for bm in ('QQQ', 'TQQQ'):
        s = bm_summary(res, bm)
        L.append(f"- 참고 벤치마크(같은 적립, 세전 매수보유) {bm}: 최종 ${s['final']:,.0f} · IRR {pct(s['irr'])} · CAGR {pct(s['cagr'])} · MDD {pct(s['mdd'], 1)}")
    # ---- B. 보조: 전체 실행의 OOS 구간
    L += ['', '## B. 보조 일관성 — 1999-12-22 시작 전체 실행의 2015-01-02~2026-12-04 구간', '']
    cols = ['ID', '구간 IRR', 'ΔIRR', 'TWR CAGR', 'ΔCAGR', '구간 MDD', 'ΔMDD', 'Calmar', '주 판정과 방향']
    tab = []; bw = B['win']
    for cid, r in R.items():
        w = r['win']
        if cid == 'B0': agree = '–'
        elif kind(cid) == 'MDD↓':
            a1 = r['c1'] == '통과'; a2 = (w['mdd'] >= bw['mdd'] + 0.05 and w['calmar'] >= bw['calmar'])
            agree = '일치' if a1 == a2 else '불일치'
        else:
            a1 = r['c1'] == '통과'; a2 = (w['cagr'] >= bw['cagr'] and w['mdd'] >= bw['mdd'])
            agree = '일치' if a1 == a2 else '불일치'
        r['agree'] = agree
        tab.append([cid, pct(w['irr']), '' if cid == 'B0' else pp(w['irr'] - bw['irr']), pct(w['cagr']), '' if cid == 'B0' else pp(w['cagr'] - bw['cagr']),
                    pct(w['mdd'], 1), '' if cid == 'B0' else pp(w['mdd'] - bw['mdd'], 1), f"{w['calmar']:.2f}", agree])
    L += [md_table(cols, tab), '',
          '방향 판정: 지배형은 (CAGR ≥ 기준선 그리고 MDD ≥ 기준선) 여부, MDD↓ 전용은 (MDD +5%p 그리고 Calmar ≥ 기준선) 여부가 주 판정 결과와 같은지.']
    # ---- C. IS → OOS 감쇠
    L += ['', '## C. IS 우위가 OOS에서 유지됐나 (기준선 대비 차이)', '']
    cols = ['ID', 'IS ΔIRR', 'OOS ΔIRR(신규)', 'IS ΔMDD', 'OOS ΔMDD(신규)', 'IS Calmar', 'OOS Calmar(신규)']
    tab = []
    for cid, r in R.items():
        if cid == 'B0': continue
        tab.append([cid, pp(r['isr']['irr'] - B['isr']['irr']), pp(r['fr']['irr'] - B['fr']['irr']), pp(r['isr']['mdd'] - B['isr']['mdd'], 1),
                    pp(r['fr']['mdd'] - B['fr']['mdd'], 1), f"{r['isr']['calmar']:.2f}", f"{r['fr']['calmar']:.2f}"])
    L += [f"기준선: IS IRR {pct(B['isr']['irr'])} · MDD {pct(B['isr']['mdd'], 1)} · Calmar {B['isr']['calmar']:.2f} / "
          f"OOS IRR {pct(B['fr']['irr'])} · MDD {pct(B['fr']['mdd'], 1)} · Calmar {B['fr']['calmar']:.2f}", '', md_table(cols, tab)]
    # ---- D. 전체기간
    L += ['', '## D. 전체기간 (1999-12-22 ~ 2026-12-04, 참고)', '']
    cols = ['ID', '최종자산', 'IRR', 'ΔIRR', 'CAGR(TWR)', 'MDD(TWR)', 'ΔMDD', 'Calmar']
    tab = []
    for cid, r in R.items():
        s = r['full']
        tab.append([cid, f"${s['final']:,.0f}", pct(s['irr']), '' if cid == 'B0' else pp(s['irr'] - B['full']['irr']), pct(s['cagr']), pct(s['mdd'], 1),
                    '' if cid == 'B0' else pp(s['mdd'] - B['full']['mdd'], 1), f"{s['calmar']:.2f}"])
    L += [md_table(cols, tab)]
    # ---- E. 연도별 (신규 시작 실행 TWR, 후보 − 기준선)
    Y = {}
    for cid, r in R.items():
        ser = pd.Series(nav(r['fr']['res']), index=pd.to_datetime(pd.Series(r['fr']['res'].dates)))
        y = ser.groupby(ser.index.year).last(); Y[cid] = y / np.r_[1.0, y.values[:-1]] - 1
    Y = pd.DataFrame(Y); D = Y.drop(columns='B0').sub(Y['B0'], axis=0) * 100
    L += ['', '## E. OOS 연도별 TWR 수익 차이 (후보 − 기준선, %p; 2026은 12-04까지)', '']
    cols = ['연도', '기준선'] + list(D.columns)
    tab = [[yr, f"{Y.loc[yr, 'B0']*100:+.1f}%"] + [f'{v:+.1f}' for v in D.loc[yr]] for yr in D.index]
    tab.append(['개선 해 수', ''] + [f"{(D[k] > 0.05).sum()}/{len(D)}" for k in D.columns])
    tab.append(['최대 개선 해 제외 평균', ''] + [f"{D[k].drop(D[k].idxmax()).mean():+.2f}" for k in D.columns])
    L += [md_table(cols, tab)]
    open(os.path.join(OUT, 'oos.md'), 'w').write('\n'.join(L) + '\n')
    rows = []
    for cid, r in R.items():
        d = dict(id=cid, kind=kind(cid), c1=r.get('c1', '–'), agree=r.get('agree', '–'))
        for tag in ('fr', 'full', 'isr'):
            for k in ('final', 'irr', 'cagr', 'mdd', 'mdd_app', 'calmar', 'sortino', 'ulcer', 'reb_per_yr', 'tax'): d[f'{tag}_{k}'] = r[tag][k]
        for k, v in r['win'].items(): d[f'win_{k}'] = v
        rows.append(d)
    pd.DataFrame(rows).to_csv(os.path.join(OUT, 'oos.csv'), index=False)
    Y.to_csv(os.path.join(OUT, 'oos_yearly.csv'))
    print('\n'.join(L))


if __name__ == '__main__':
    main()
