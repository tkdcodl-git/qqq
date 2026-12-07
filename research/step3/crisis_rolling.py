"""3-4 위기 구간(참고) + 3-5 시작 시점 롤링(기준 4).
위기: 1999-12-22 시작 전체 실행의 구간 TWR 수익 / 구간 MDD.
롤링 (가) 매년 1월 첫 거래일 시작(2000…2024) → 2026-12-04, (나) 5년 창(2000…2022 시작, 시작해 끝 해 12월 말까지).
사용: python3 -I crisis_rolling.py → out/crisis.md, out/rolling.md, out/rolling.csv
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from multiprocessing import Pool
from common3 import *

WIN = {'닷컴 2000~02': ('2000-01-01', '2002-12-31'), '횡보 2004~06': ('2004-01-01', '2006-12-31'), '금융위기 07-10~09-03': ('2007-10-31', '2009-03-09'),
       '2008년': ('2008-01-01', '2008-12-31'), '코로나 20-02~03': ('2020-02-19', '2020-03-23'), '2022 하락장 21-11~22-12': ('2021-11-19', '2022-12-28'),
       '2025 관세 02~04': ('2025-02-19', '2025-04-08'), '2026 하반기 05~12': ('2026-05-29', '2026-12-04')}
TOEND = list(range(2000, 2025)); FIVE = list(range(2000, 2023))
c = None


def init():
    global c
    c = Ctx()


def job(cid):
    sp = K.BY_ID[cid]; b = sp['mk'](c)
    full = run_spec(c, b, IS_START)['res']
    cr = {k: window(full, a, z, with_irr=False) for k, (a, z) in WIN.items()}
    roll = []
    for Y in TOEND:
        s = run_spec(c, b, f'{Y}-01-01'); roll.append(dict(id=cid, kind='끝까지', start=Y, irr=s['irr'], mdd=s['mdd'], calmar=s['calmar'], cagr=s['cagr']))
    for Y in FIVE:
        s = run_spec(c, b, f'{Y}-01-01', f'{Y+4}-12-31'); roll.append(dict(id=cid, kind='5년', start=Y, irr=s['irr'], mdd=s['mdd'], calmar=s['calmar'], cagr=s['cagr']))
    return cid, cr, roll


def main():
    init()
    with Pool(4, initializer=init) as pool:
        out = pool.map(job, IDS)
    CR = {cid: cr for cid, cr, _ in out}
    R = pd.DataFrame([r for _, _, roll in out for r in roll]); R.to_csv(os.path.join(OUT, 'rolling.csv'), index=False)
    # ---- 위기 구간 ----
    q = c.m.qqq; dates = c.m.dates
    def qwin(a, z):
        ia = next(i for i, d in enumerate(dates) if d >= a); ib = max(i for i, d in enumerate(dates) if d <= z); p = q[ia:ib + 1]
        return p[-1] / p[0] - 1, (p / np.maximum.accumulate(p) - 1).min()
    L = ['# 3-4 위기 구간 (참고 — 판정에 쓰지 않음)', '', '1999-12-22 시작 전체 실행의 구간 TWR 수익 / 구간 MDD. 2015 이후 구간이 OOS입니다.', '']
    cols = ['ID'] + list(WIN)
    tab = [['QQQ 가격(참고)'] + [f'{a*100:+.1f}% / {m*100:.1f}%' for a, m in (qwin(*v) for v in WIN.values())]]
    for cid in IDS:
        tab.append([cid] + [f"{CR[cid][k]['ret']*100:+.1f}% / {CR[cid][k]['mdd']*100:.1f}%" for k in WIN])
    L += [md_table(cols, tab), '', '### 기준선 대비 구간 수익 차이 (%p)', '']
    tab = []
    for cid in IDS[1:]:
        tab.append([cid] + [f"{(CR[cid][k]['ret'] - CR['B0'][k]['ret'])*100:+.1f}" for k in WIN])
    L += [md_table(cols, tab)]
    open(os.path.join(OUT, 'crisis.md'), 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L))
    # ---- 롤링 ----
    B = R[R.id == 'B0'].set_index(['kind', 'start'])
    rows = []
    for cid in IDS[1:]:
        X = R[R.id == cid].set_index(['kind', 'start']); D = X[['irr', 'mdd', 'calmar']] - B[['irr', 'mdd', 'calmar']]
        f5 = D.loc['5년']; fe = D.loc['끝까지']
        f5o = f5[f5.index >= 2015]; feo = fe[fe.index >= 2015]
        d = dict(id=cid, kind=kind(cid),
                 five_irr_win=(f5.irr > 0).mean(), five_mdd_ok=(f5.mdd >= 0).mean(), five_mdd_better=(f5.mdd > 0).mean(), five_calmar_win=(f5.calmar > 0).mean(),
                 end_irr_win=(fe.irr > 0).mean(), five_irr_med=f5.irr.median(), five_mdd_med=f5.mdd.median(), end_irr_med=fe.irr.median(),
                 five_irr_win_oos=(f5o.irr > 0).mean(), end_irr_win_oos=(feo.irr > 0).mean(), five_mdd_ok_oos=(f5o.mdd >= 0).mean())
        if cid in MDD_IDS: ok = d['five_mdd_better'] >= 0.7 and d['five_calmar_win'] >= 0.5
        else: ok = d['five_irr_win'] >= 0.5 and d['five_mdd_ok'] >= 0.5 and d['end_irr_win'] >= 0.5
        d['c4'] = '통과' if ok else '탈락'; rows.append(d)
    pd.DataFrame(rows).to_csv(os.path.join(OUT, 'rolling_summary.csv'), index=False)
    f = lambda x: f'{x*100:.0f}%'
    L = ['# 3-5 시작 시점 롤링 (기준 4)', '',
         f'(가) 매년 1월 시작 → 2026-12-04 끝까지: {len(TOEND)}개 (2000…2024). (나) 5년 창: {len(FIVE)}개 (2000…2022 시작, 2022 시작 창은 2026-12-04에서 끝).',
         '지배형 통과: (나) IRR 승률 ≥ 50% · (나) MDD 안 깊어진 비율 ≥ 50% · (가) IRR 승률 ≥ 50%. MDD↓ 전용 통과: (나) MDD 얕아진 비율 ≥ 70% · (나) Calmar 승률 ≥ 50%.',
         '대부분의 시작점이 IS 안이라 독립 표본은 아닙니다. 2015년 이후 시작분(OOS 시대: 끝까지 10개, 5년 8개)을 따로 표시합니다.', '']
    cols = ['ID', '구분', '(나) IRR 승률', '(나) MDD 안 깊어짐', '(나) MDD 얕아짐', '(나) Calmar 승률', '(가) IRR 승률', '(나) ΔIRR 중앙값', '(나) ΔMDD 중앙값', '(가) ΔIRR 중앙값',
            'OOS 시대 (나) IRR 승률', 'OOS 시대 (가) IRR 승률', '기준 4']
    tab = [[d['id'], d['kind'], f(d['five_irr_win']), f(d['five_mdd_ok']), f(d['five_mdd_better']), f(d['five_calmar_win']), f(d['end_irr_win']),
            pp(d['five_irr_med']), pp(d['five_mdd_med'], 1), pp(d['end_irr_med']), f(d['five_irr_win_oos']), f(d['end_irr_win_oos']), d['c4']] for d in rows]
    L += [md_table(cols, tab), '']
    # 시작 연도별 ΔIRR (5년 창)
    P = R[R.kind == '5년'].pivot(index='start', columns='id', values='irr')[IDS]; DP = P.drop(columns='B0').sub(P['B0'], axis=0) * 100
    L += ['## 5년 창 시작 연도별 IRR 차이 (후보 − 기준선, %p)', '', md_table(['시작', '기준선 IRR'] + list(DP.columns),
          [[y, f"{P.loc[y, 'B0']*100:.1f}%"] + [f'{v:+.1f}' for v in DP.loc[y]] for y in DP.index]), '']
    P = R[R.kind == '5년'].pivot(index='start', columns='id', values='mdd')[IDS]; DP = P.drop(columns='B0').sub(P['B0'], axis=0) * 100
    L += ['## 5년 창 시작 연도별 MDD 차이 (후보 − 기준선, %p; + = 덜 깊음)', '', md_table(['시작', '기준선 MDD'] + list(DP.columns),
          [[y, f"{P.loc[y, 'B0']*100:.1f}%"] + [f'{v:+.1f}' for v in DP.loc[y]] for y in DP.index]), '']
    P = R[R.kind == '끝까지'].pivot(index='start', columns='id', values='irr')[IDS]; DP = P.drop(columns='B0').sub(P['B0'], axis=0) * 100
    L += ['## 끝까지 실행: 시작 연도별 IRR 차이 (후보 − 기준선, %p)', '', md_table(['시작', '기준선 IRR'] + list(DP.columns),
          [[y, f"{P.loc[y, 'B0']*100:.1f}%"] + [f'{v:+.1f}' for v in DP.loc[y]] for y in DP.index])]
    open(os.path.join(OUT, 'rolling.md'), 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L[:30]))


if __name__ == '__main__':
    main()
