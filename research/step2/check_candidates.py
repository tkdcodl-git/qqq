"""등록부(candidates.py) 전체를 IS 안에서만 점검: 성과 · 전/후반 · 위기/조정 · 연도별 집중도 · 방어 레그 · 룩어헤드 · IS 자산 환경.
사용: python3 -I check_candidates.py > out/candidates_check.md
"""
import os, sys, copy
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from lib import *
from engine.metrics import irr_window
import candidates as K
import signals as sg

c = Ctx()
H1 = ('1999-12-22', '2007-06-29'); H2 = ('2007-07-02', '2014-12-31')
WIN = {'닷컴 2000~02': ('2000-01-01', '2002-12-31'), '횡보 2004~06': ('2004-01-01', '2006-12-31'),
       '금융위기 07-10~09-03': ('2007-10-31', '2009-03-09'), '2010~14 상승장': ('2010-01-01', '2014-12-31')}


def ev(b, ctx=c, **kw):
    return evaluate(ctx, b['w'], defense=b.get('defense'), extra=b.get('extra', ()), band=b.get('band', 0.0), periodic=b.get('periodic'),
                    offense=b.get('offense'), floor=b.get('floor'), **kw)


def nav_of(res):
    return np.cumprod(1 + np.r_[0, (res.val[1:] - np.diff(res.invested)) / res.val[:-1] - 1])


def legs_bull(res):
    dates = res.dates; i0 = c.m.dates.index(dates[0]); n = len(dates); q = c.m.qqq[i0:i0 + n]
    hi = pd.Series(c.p).rolling(252, min_periods=1).max().values[c.off + i0:c.off + i0 + n]
    legs = []; up = True; ex = 0
    for i in range(1, n):
        if up:
            if q[i] > q[ex]: ex = i
            elif q[i] <= q[ex] * 0.9: pk = ex; up = False; ex = i
        else:
            if q[i] < q[ex]: ex = i
            elif q[i] >= q[ex] * 1.1: legs.append((pk, ex)); up = True; ex = i
    return [(a, b) for a, b in legs if q[b] / q[a] - 1 > -0.2 and q[a] >= hi[a] * 0.95]


def truncate(m, k):
    mm = copy.copy(m)
    mm.dates = m.dates[:k]; mm.qqq = m.qqq[:k]
    mm.px = {a: v[:k] for a, v in m.px.items()}; mm.div = {a: v[:k] for a, v in m.div.items()}
    for f in ('cash_ret', 'cash_idx', 'fx', 'synth'): setattr(mm, f, getattr(m, f)[:k])
    return mm


def lookahead(spec, full):
    bad = 0
    for cut in ('2001-06-29', '2005-03-15', '2008-10-10', '2012-08-01'):
        k = c.m.dates.index(cut) + 1; t = spec['mk'](Ctx(truncate(c.m, k)))
        bad += int(not np.array_equal(full['w'][:k], t['w']))
        for key in ('defense', 'offense'):
            for a, v in (full.get(key) or {}).items():
                if not np.isscalar(v): bad += int(not np.array_equal(np.asarray(v)[:k], np.asarray(t[key][a])))
    return '통과' if bad == 0 else f'불일치 {bad}건'


def tr(a):
    return sg._tr(c, a)


rows = []
for sp in K.C:
    b = sp['mk'](c); s = ev(b); rows.append((sp, b, s))
base = rows[0][2]
i0 = c.m.dates.index(IS_START); i1 = c.m.dates.index('2014-12-31')

print('# 후보 등록부 IS 점검 (1999-12-22 ~ 2014-12-31, OOS 미개봉)\n')
print('세금 ON · 초기 $10만 + 매주 $250 · 수수료 0.1%. 자유도 = IS 에서 고른 선택 수(파라미터 + 바꾼 종목 슬롯).\n')
print('## 1. IS 성과')
print('| ID | 후보 | 묶음 | 자유도 | 설정 | IRR | ΔIRR | CAGR | MDD(TWR) | ΔMDD | MDD(평가금) | Calmar | Sortino | Ulcer | 매매/년 | IS 지배 |')
print('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
for sp, b, s in rows:
    dom = s['irr'] >= base['irr'] and s['mdd'] >= base['mdd'] and (s['irr'] > base['irr'] + 1e-4 or s['mdd'] > base['mdd'] + 1e-3)
    print(f"| {sp['id']} | {sp['name']} | {sp['group']} | {sp['dof']} | {sp['desc']} | {s['irr']*100:.2f}% | {(s['irr']-base['irr'])*100:+.2f}%p | {s['cagr']*100:.2f}% | "
          f"{s['mdd']*100:.1f}% | {(s['mdd']-base['mdd'])*100:+.1f}%p | {s['mdd_app']*100:.1f}% | {s['calmar']:.2f} | {s['sortino']:.2f} | {s['ulcer']:.1f} | {s['reb_per_yr']:.1f} | {'✅' if dom else ''} |")

print('\n## 2. IS 전·후반 (전반 1999-12~2007-06 / 후반 2007-07~2014-12, 같은 실행의 구간 지표)')
print('| ID | 전반 IRR | 전반 MDD | 후반 IRR | 후반 MDD | 두 구간 모두 IRR ≥ 기준선 |'); print('|---|---|---|---|---|---|')
bh = None
for sp, b, s in rows:
    r = s['res']; o = [(irr_window(r, a, z), summarize(r, a, z)['mdd']) for a, z in (H1, H2)]
    if bh is None: bh = o
    both = '–' if sp['id'] == 'B0' else ('예' if o[0][0] >= bh[0][0] and o[1][0] >= bh[1][0] else '아니오')
    print(f"| {sp['id']} | {o[0][0]*100:.2f}% | {o[0][1]*100:.1f}% | {o[1][0]*100:.2f}% | {o[1][1]*100:.1f}% | {both} |")

print('\n## 3. IS 위기·조정 구간 (TWR 수익률 / 구간 MDD)')
print('| ID | ' + ' | '.join(WIN) + ' | 상승장 중 조정 평균(최악) |'); print('|---' * (len(WIN) + 2) + '|')
for sp, b, s in rows:
    r = s['res']; nv = nav_of(r); cells = []
    for a, z in WIN.values():
        ia = next(i for i, d in enumerate(r.dates) if d >= a); ib = max(i for i, d in enumerate(r.dates) if d <= z)
        cells.append(f"{(nv[ib]/nv[ia]-1)*100:+.1f}% / {summarize(r, a, z)['mdd']*100:.1f}%")
    rr = [nv[z] / nv[a] - 1 for a, z in legs_bull(r)]
    cells.append(f'{np.mean(rr)*100:+.1f}% ({min(rr)*100:+.1f}%)')
    print(f"| {sp['id']} | " + ' | '.join(cells) + ' |')

print('\n## 4. 연도별 TWR 수익 차이 (후보 − 기준선, %p) 와 집중도')
Y = {}
for sp, b, s in rows:
    r = s['res']; ser = pd.Series(nav_of(r), index=pd.to_datetime(pd.Series(r.dates))); y = ser.groupby(ser.index.year).last()
    Y[sp['id']] = y / np.r_[1.0, y.values[:-1]] - 1
Y = pd.DataFrame(Y); D = (Y.drop(columns='B0').sub(Y['B0'], axis=0) * 100)
print('| 연도 | 기준선 수익 | ' + ' | '.join(D.columns) + ' |'); print('|---' * (len(D.columns) + 2) + '|')
for yr in D.index:
    print(f'| {yr} | {Y.loc[yr, "B0"]*100:+.1f}% | ' + ' | '.join(f'{v:+.1f}' for v in D.loc[yr]) + ' |')
print('\n| ID | 연평균 차이 | 최대 개선 해 | 그 해 제외 연평균 | 개선된 해 / 16 |'); print('|---|---|---|---|---|')
for k in D.columns:
    d = D[k]; t = d.idxmax()
    print(f'| {k} | {d.mean():+.2f}%p | {t} ({d[t]:+.1f}) | {d.drop(t).mean():+.2f}%p | {(d > 0.05).sum()} |')

print('\n## 5. 방어 레그: QQQ 하락 주(래더 공격 비중 < 70%)의 방어 몫 수익 (IS)')
print('| ID | 해당 주 | 방어 몫 평균 주간수익 | 방어 몫 손실 주 비율 |'); print('|---|---|---|---|')
idx = pd.to_datetime(pd.Series(c.m.dates[i0:i1 + 1]))
qr = np.r_[0, c.m.qqq[i0 + 1:i1 + 1] / c.m.qqq[i0:i1] - 1]
for sp, b, s in rows:
    dfn = b.get('defense') or {'GLD': 0.7, 'SGOV': 0.3}; leg = np.zeros(i1 - i0 + 1)
    for a, v in dfn.items():
        t = tr(a)[i0:i1 + 1]; ra = np.r_[0, t[1:] / t[:-1] - 1]
        wv = np.full(len(c.m.dates), v) if np.isscalar(v) else np.asarray(v)
        leg += wv[i0:i1 + 1] * ra
    Wk = pd.DataFrame({'leg': leg, 'q': qr, 'w': b['w'][i0:i1 + 1]}, index=idx).resample('W-FRI').agg(
        {'leg': lambda x: (1 + x).prod() - 1, 'q': lambda x: (1 + x).prod() - 1, 'w': 'mean'})
    Z = Wk[(Wk.w < 0.7) & (Wk.q < 0)]
    print(f"| {sp['id']} | {len(Z)}주 | {Z.leg.mean()*100:+.3f}% | {(Z.leg < 0).mean()*100:.0f}% |")

print('\n## 6. IS 자산 환경 (방어·공격 후보 자산의 IS 성격 — 3단계 해석용)')
print('| 자산 | IS 연수익(총수익) | 연변동성 | QQQ 와 주간 상관 | QQQ −2% 이하 주 평균 |'); print('|---|---|---|---|---|')
qw = pd.Series(c.m.qqq[i0:i1 + 1], index=idx).resample('W-FRI').last().pct_change().dropna()
for a in ('SGOV', 'SHY', 'IEF', 'TLT', 'GLD', 'SCHD', 'XLP', 'QQQ', 'SPY', 'TQQQ', 'UPRO'):
    t = pd.Series(tr(a)[i0:i1 + 1], index=idx); yrs = (idx.iloc[-1] - idx.iloc[0]).days / 365.25
    rw = t.resample('W-FRI').last().pct_change().dropna()
    print(f'| {a} | {(t.iloc[-1]/t.iloc[0])**(1/yrs)*100-100:+.2f}% | {t.pct_change().std()*np.sqrt(252)*100:.1f}% | {rw.corr(qw):+.2f} | {rw[qw <= -0.02].mean()*100:+.2f}% |')
g = pd.read_csv(os.path.join(RAW, 'step2', 'fred', 'DGS10.csv'), na_values='.'); g.columns = ['date', 'y']; g = g.dropna().set_index('date')['y']
y0 = g[g.index <= IS_START].iloc[-1]; y1 = g[g.index <= '2014-12-31'].iloc[-1]
def ddw(a, z0='2000-01-01', z1='2002-12-31'):
    p = c.m.px[a][c.m.dates.index(next(d for d in c.m.dates if d >= z0)):max(i for i, d in enumerate(c.m.dates) if d <= z1) + 1]
    return (p / np.maximum.accumulate(p) - 1).min()
print(f"\n참고(FRED DGS10·가격 데이터로 계산): IS 동안 미 10년물 금리 {IS_START} {y0:.2f}% → 2014-12-31 {y1:.2f}% (채권 강세장). "
      f"2000~02년 가격 최대낙폭 QQQ {ddw('QQQ')*100:.1f}% vs SPY {ddw('SPY')*100:.1f}%.")

print('\n## 7. 룩어헤드(절단) 테스트 — 2001-06·2005-03·2008-10·2012-08 에서 자른 데이터로 다시 계산해도 그 이전 비중·구성이 같은지')
print('| ID | 결과 |'); print('|---|---|')
for sp, b, s in rows[1:]:
    print(f"| {sp['id']} | {lookahead(sp, b)} |")
