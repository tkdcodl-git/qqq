"""3-6 블록 부트스트랩 몬테카를로 (기준 5).
- 모든 자산의 일별 (가격수익률, 배당수익률), 현금 일수익, 환율 변화를 '같은 날짜 묶음'으로 함께 재표본(자산 간 상관 유지).
- 이동블록 126거래일, 블록 시작은 1999-03-10~2026-12-04 전체에서 균등 추출. 달력(주·연 경계·세금 정산일)은 실제 날짜 그대로.
- 경로마다 신호를 다시 계산(^NDX 확장 없음 → 처음 260거래일 워밍업, 261번째 날부터 시뮬레이션).
- 같은 경로에서 기준선과 후보를 모두 돌려 차이(Δ)를 본다.
사용: python3 -I bootstrap.py [경로수=500]  → out/bootstrap_paths.csv, out/bootstrap.md, out/fig/boot_dirr.png
"""
import os, sys, copy, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from multiprocessing import Pool
from common3 import *
from engine.baseline import wk_key
from engine.metrics import bm_summary

BLOCK = 126; WARM = 260; SEED = 20261207
M0 = None; WS = None; REL = None; FXR = None


def init():
    global M0, WS, REL, FXR
    M0 = load_v2(); d = M0.dates
    wk = [wk_key(x) for x in d]
    WS = np.r_[False, np.array([wk[i] != wk[i - 1] for i in range(1, len(d))])]
    REL = {}
    for a, p in M0.px.items():
        p = p.astype(float); dv = M0.div[a].astype(float)
        REL[a] = (np.r_[1.0, p[1:] / p[:-1]], np.r_[0.0, dv[1:] / p[:-1]])
    FXR = np.r_[1.0, M0.fx[1:] / M0.fx[:-1]]


def make_market(src):
    """src[i] (i ≥ 1): i 번째 날에 쓸 원 데이터 날짜 번호"""
    mm = copy.copy(M0); n = len(M0.dates)
    mm.px = {}; mm.div = {}
    for a, (pr, dy) in REL.items():
        g = pr[src]; g[0] = 1.0
        p = M0.px[a][0] * np.cumprod(g); d = np.r_[0.0, dy[src[1:]] * p[:-1]]
        mm.px[a] = p; mm.div[a] = d
    mm.qqq = mm.px['QQQ'].copy()
    cr = M0.cash_ret[src].astype(float); cr[0] = M0.cash_ret[0]; mm.cash_ret = cr
    mm.cash_idx = M0.cash_idx[0] * np.cumprod(np.r_[1.0, 1 + cr[1:]])
    fr = FXR[src]; fr[0] = 1.0; mm.fx = M0.fx[0] * np.cumprod(fr)
    mm.extra = dict(M0.extra)
    return mm


def ctx_noext(mm):
    c = Ctx.__new__(Ctx)
    c.m = mm; c.ext_dates = list(mm.dates); c.p = mm.qqq.astype(float); c.off = 0
    c.cash = mm.cash_idx.astype(float); c.N = len(c.p); c.ws = WS; c.wsi = np.where(WS)[0]; c._cache = {}
    return c


def sample_src(rng, n):
    out = [np.array([0])]; k = 1
    while k < n:
        s = int(rng.integers(1, n - BLOCK + 1)); out.append(np.arange(s, s + BLOCK)); k += BLOCK
    return np.concatenate(out)[:n]


def run_all(c):
    start = c.m.dates[WARM]; rows = []
    for cid in IDS:
        b = K.BY_ID[cid]['mk'](c); s = run_spec(c, b, start)
        rows.append(dict(id=cid, irr=s['irr'], mdd=s['mdd'], cagr=s['cagr'], calmar=s['calmar'], final=s['final']))
        if cid == 'B0':
            for bm in ('QQQ', 'TQQQ'):
                t = bm_summary(s['res'], bm); rows.append(dict(id=f'{bm} 매수보유', irr=t['irr'], mdd=t['mdd'], cagr=t['cagr'], calmar=t['calmar'], final=t['final']))
    return rows


def job(k):
    rng = np.random.default_rng(SEED + k); src = sample_src(rng, len(M0.dates))
    rows = run_all(ctx_noext(make_market(src)))
    for r in rows: r['path'] = k
    return rows


def identity_check():
    """재표본 없이(src = 0,1,2,…) 만든 시장으로 돌린 기준선 = 실제 데이터 기준선(같은 시작일)인지"""
    init(); n = len(M0.dates); mm = make_market(np.arange(n)); c1 = ctx_noext(mm); c0 = Ctx()
    st = M0.dates[WARM]; out = []
    for cid in ('B0', 'K7', 'S4'):
        a = run_spec(c1, K.BY_ID[cid]['mk'](c1), st); b = run_spec(c0, K.BY_ID[cid]['mk'](c0), st)
        out.append((cid, a['irr'], b['irr'], a['mdd'], b['mdd']))
    return st, out


def main(npath):
    st, chk = identity_check()
    t = time.time()
    with Pool(4, initializer=init) as pool:
        rows = [r for rr in pool.imap_unordered(job, range(npath), chunksize=2) for r in rr]
    print(f'{npath}경로 {time.time()-t:.0f}s', flush=True)
    R = pd.DataFrame(rows).sort_values(['path', 'id']); R.to_csv(os.path.join(OUT, 'bootstrap_paths.csv'), index=False)
    summarize_boot(R, st, chk)


def summarize_boot(R, st, chk):
    B = R[R.id == 'B0'].set_index('path')
    L = ['# 3-6 블록 부트스트랩 몬테카를로 (기준 5)', '',
         f'경로 {R.path.nunique()}개 · 블록 {BLOCK}거래일 · 시뮬레이션 {st} ~ 2026-12-04(경로 길이는 실제와 같음) · 세금 ON · 초기 $10만 + 매주 $250. '
         '경로마다 기준선과 후보를 같은 재표본 시장에서 돌려 차이를 봤습니다.', '',
         '재현 점검(재표본 없이 원 순서 그대로 넣은 경우 = 실제 데이터, 같은 시작일): ' +
         ' · '.join(f'{c} IRR {pct(a)} vs {pct(b)}, MDD {pct(m1, 1)} vs {pct(m2, 1)}' for c, a, b, m1, m2 in chk) +
         ' (후보 신호 중 ^NDX 확장 워밍업을 쓰는 것은 시작 직후 몇 주가 조금 다를 수 있음).', '',
         '판정(지배형): P(ΔIRR>0) ≥ 0.5 · ΔIRR 중앙값 > 0 · P(ΔMDD ≥ 0) ≥ 0.5 → 통과(약), 그중 P(ΔIRR>0) ≥ 0.8 → 강. '
         'MDD↓ 전용: P(ΔMDD ≥ +5%p) ≥ 0.5 · ΔCalmar 중앙값 ≥ 0 → 통과.', '']
    bq = B[['irr', 'mdd', 'calmar']]
    L.append(f"기준선 분포: IRR 중앙값 {pct(bq.irr.median())} (10~90% {pct(bq.irr.quantile(.1))} ~ {pct(bq.irr.quantile(.9))}) · "
             f"MDD 중앙값 {pct(bq.mdd.median(), 1)} (10~90% {pct(bq.mdd.quantile(.1), 1)} ~ {pct(bq.mdd.quantile(.9), 1)})")
    L.append('')
    cols = ['ID', '구분', 'IRR 중앙값', 'ΔIRR 중앙값', 'ΔIRR 10~90%', 'P(ΔIRR>0)', 'MDD 중앙값', 'ΔMDD 중앙값', 'P(ΔMDD≥0)', 'P(ΔMDD≥+5%p)', 'ΔCalmar 중앙값', '기준 5']
    tab = []; rows = []
    for cid in [x for x in R.id.unique() if x != 'B0']:
        X = R[R.id == cid].set_index('path').loc[B.index]; d = X[['irr', 'mdd', 'calmar']] - B[['irr', 'mdd', 'calmar']]
        pi = (d.irr > 0).mean(); pm = (d.mdd >= 0).mean(); pm5 = (d.mdd >= 0.05).mean()
        if cid in MDD_IDS: v = '통과' if (pm5 >= 0.5 and d.calmar.median() >= 0) else '탈락'
        elif cid in IDS:
            v = ('통과(강)' if pi >= 0.8 else '통과(약)') if (pi >= 0.5 and d.irr.median() > 0 and pm >= 0.5) else '탈락'
        else: v = '참고'
        rows.append(dict(id=cid, p_irr=pi, p_mdd=pm, p_mdd5=pm5, dirr_med=d.irr.median(), dirr_p10=d.irr.quantile(.1), dirr_p90=d.irr.quantile(.9),
                         dmdd_med=d.mdd.median(), dcal_med=d.calmar.median(), c5=v))
        tab.append([cid, kind(cid) if cid in IDS else '벤치마크', pct(X.irr.median()), pp(d.irr.median()), f'{pp(d.irr.quantile(.1))} ~ {pp(d.irr.quantile(.9))}', f'{pi:.2f}',
                    pct(X.mdd.median(), 1), pp(d.mdd.median(), 1), f'{pm:.2f}', f'{pm5:.2f}', f'{d.calmar.median():+.3f}', v])
    L += [md_table(cols, tab), '', '벤치마크 행(QQQ·TQQQ 매수보유, 세전)은 기준선 자체를 같은 잣대로 본 참고입니다(Δ = 벤치마크 − 기준선).', '',
          '![ΔIRR 분포](fig/boot_dirr.png)', '']
    S = pd.DataFrame(rows); S.to_csv(os.path.join(OUT, 'bootstrap_summary.csv'), index=False)
    open(os.path.join(OUT, 'bootstrap.md'), 'w').write('\n'.join(L) + '\n')
    plot_dirr(S)
    print('\n'.join(L))


def plot_dirr(S):
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    plt.rcParams['font.family'] = 'WenQuanYi Zen Hei'; plt.rcParams['axes.unicode_minus'] = False
    S = S[S.id.isin(IDS)].iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 6.4))
    y = np.arange(len(S))
    ax.axvline(0, color='#c2c2c2', lw=1)
    ax.hlines(y, S.dirr_p10 * 100, S.dirr_p90 * 100, color='#84b9f3', lw=4, capstyle='round')
    ax.scatter(S.dirr_med * 100, y, s=46, color='#257de0', zorder=3, edgecolor='white', linewidth=1.5)
    for yi, (_, r) in zip(y, S.iterrows()):
        ax.text(max(r.dirr_p90 * 100, 0) + 0.4, yi, f"P(Δ>0) {r.p_irr:.2f}", va='center', fontsize=8, color='#666666')
    ax.set_yticks(y); ax.set_yticklabels(S.id, fontsize=9, color='#191919')
    ax.set_xlabel('IRR 차이: 후보 - 기준선 (%p) · 점 = 중앙값, 막대 = 10~90%', fontsize=9, color='#666666')
    ax.set_title('블록 부트스트랩 경로별 IRR 차이 분포', loc='left', fontsize=11, color='#191919')
    for s in ('top', 'right', 'left'): ax.spines[s].set_visible(False)
    ax.spines['bottom'].set_color('#c2c2c2'); ax.tick_params(length=0, colors='#666666')
    ax.grid(axis='x', color='#e7e7e7', lw=0.8); ax.set_axisbelow(True)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, 'fig', 'boot_dirr.png'), dpi=170, facecolor='white'); plt.close(fig)


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'check':
        print(identity_check())
    elif len(sys.argv) > 1 and sys.argv[1] == 'time':
        init(); t = time.time(); job(0); print('1경로', time.time() - t)
    else:
        main(int(sys.argv[1]) if len(sys.argv) > 1 else 500)
