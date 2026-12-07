"""2-3 후보 압축 점검 (IS 안에서만): 반기 안정성 · 위기/조정 구간 · 이웃 견고성 · 룩어헤드(절단) 테스트.
사용: python3 -I shortlist.py > out/shortlist.md
"""
import os, sys, json, copy
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import explore as E
from lib import *
from engine.metrics import irr_window

E.init(); c = E.C
SEL = json.load(open(os.path.join(HERE, 'out', 'selected.json')))

LIST = [  # (표시명, 가족, 분류)
    ('S1 방어 로테이션(GLD·SCHD·현금)', 'R1_방어로테이션(GLD·SCHD·현금)', '지배'),
    ('S2 방어 로테이션(+TLT)', 'R2_방어로테이션(+TLT)', '지배'),
    ('S3 로테이션(+TLT)+변동성창', 'X1_로테이션(+TLT)+변동성창', '지배'),
    ('S4 로테이션(+TLT)+증액게이트', 'X2_로테이션(+TLT)+증액게이트', '지배'),
    ('S5 로테이션(+TLT)+리밸런싱밴드', 'X4_로테이션(+TLT)+리밸런싱밴드', '지배'),
    ('S6 기준선+변동성+밴드', 'C2_기준선+변동성+밴드', '지배'),
    ('S7 기준선 변동성상한 재설정', 'B2_기준선_변동성상한', '지배'),
    ('S8 기준선 확인기간 재설정(민감도 대조군)', 'B1f_기준선_확인기간(정밀)', '지배·톱니형'),
    ('P1 로테이션(GLD·SCHD·현금)+증액게이트', 'X3_로테이션(GLD·SCHD·현금)+증액게이트', 'MDD↓ 전용'),
    ('P2 기준선+증액게이트(10일선)', 'G2_기준선+증액게이트', 'MDD↓ 전용'),
    ('P3 SMA200+변동성(단순형)', 'C1_SMA200+변동성', 'MDD↓ 전용'),
]
OVR = {'G2_기준선+증액게이트': {'M': 10}}     # P2 는 지배점이 없어 '최소 MDD' 점(10일선)을 대표로


def build(ctx, fam, p):
    E.C = ctx; E.WB = baseline_w(ctx)
    return E.FAM[fam][2](ctx, **p)


def params_of(fam):
    return dict(OVR.get(fam, SEL[fam]['params']))


H1 = ('1999-12-22', '2007-06-29'); H2 = ('2007-07-02', '2014-12-31')
WIN = {'닷컴 2000~02': ('2000-01-01', '2002-12-31'), '횡보 2004~06': ('2004-01-01', '2006-12-31'), '금융위기 07-10~09-03': ('2007-10-31', '2009-03-09'),
       '2010~14 상승장': ('2010-01-01', '2014-12-31')}


def legs_bull(res):
    """10% 지그재그 하락 구간 중 '상승장 중 조정'(고점이 252일 고가의 95% 이상, 낙폭 < 20%)"""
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


def nav_of(res):
    r = np.r_[0, (res.val[1:] - np.diff(res.invested)) / res.val[:-1] - 1]
    return np.cumprod(1 + r)


def neighbors(fam, p, base):
    df = pd.read_csv(os.path.join(HERE, 'out', f'grid_{fam}.csv'))
    keys = list(E.FAM[fam][1]); levels = {k: list(E.FAM[fam][1][k]) for k in keys}
    nb = []
    for k in keys:
        L = levels[k]; i = L.index(p[k])
        for j in (i - 1, i + 1):
            if 0 <= j < len(L):
                q = dict(p); q[k] = L[j]
                row = df
                for kk in keys: row = row[row[kk] == q[kk]]
                if len(row): nb.append(row.iloc[0])
    if not nb: return '–'
    dom = sum((r.irr >= base['irr']) and (r.mdd >= base['mdd']) for r in nb)
    return f"{dom}/{len(nb)} (최악 이웃 IRR {min(r.irr for r in nb)*100:.1f}%, MDD {min(r.mdd for r in nb)*100:.1f}%)"


def truncate(m, k):
    mm = copy.copy(m)
    mm.dates = m.dates[:k]; mm.qqq = m.qqq[:k]
    mm.px = {a: v[:k] for a, v in m.px.items()}; mm.div = {a: v[:k] for a, v in m.div.items()}
    for f in ('cash_ret', 'cash_idx', 'fx', 'synth'): setattr(mm, f, getattr(m, f)[:k])
    return mm


def lookahead(fam, p):
    full = build(c, fam, p); bad = 0
    for cut in ('2001-06-29', '2005-03-15', '2008-10-10', '2012-08-01'):
        k = c.m.dates.index(cut) + 1
        ct = Ctx(truncate(c.m, k)); t = build(ct, fam, p)
        bad += int(not np.array_equal(full['w'][:k], t['w']))
        if full.get('defense'):
            for a in full['defense']:
                bad += int(not np.array_equal(np.asarray(full['defense'][a])[:k], np.asarray(t['defense'][a])))
    E.C = c; E.WB = baseline_w(c)
    return '통과' if bad == 0 else f'불일치 {bad}건'


base_s = evaluate(c, E.WB); base = {k: base_s[k] for k in ('irr', 'mdd')}
rows = [('기준선', None, {}, '기준', base_s)]
for name, fam, kind in LIST:
    p = params_of(fam); b = build(c, fam, p)
    s = evaluate(c, b['w'], defense=b.get('defense'), extra=b.get('extra', ()), band=b.get('band', 0.0), periodic=b.get('periodic'))
    rows.append((name, fam, p, kind, s))

print('# 2단계 후보 압축 점검 (IS 1999-12-22 ~ 2014-12-31, OOS 미개봉)\n')
print('## 1. IS 성과 (세금 ON · 초기 $10만 + 매주 $250 · 수수료 0.1%)')
print(HDR.replace('| 전략 |', '| 전략 | 분류 | 파라미터 |').replace('|---|', '|---|---|---|', 1))
for name, fam, p, kind, s in rows:
    ps = ', '.join(f'{k}={v}' for k, v in p.items()) or '원문'
    print(fmt_row(name, s, base_s).replace(f'| {name} |', f'| {name} | {kind} | {ps} |', 1))

print('\n## 2. IS 전·후반 안정성 (같은 실행의 구간 지표: 전반 1999-12~2007-06 / 후반 2007-07~2014-12)')
print('| 전략 | 전반 IRR | 전반 MDD | 후반 IRR | 후반 MDD | 전·후반 모두 기준선 이상(IRR) | 이웃 지배 비율 |'); print('|---|---|---|---|---|---|---|')
bh = {}
for name, fam, p, kind, s in rows:
    r = s['res']; out = []
    for a, b in (H1, H2):
        out.append((irr_window(r, a, b), summarize(r, a, b)['mdd']))
    if fam is None: bh = out
    both = '–' if fam is None else ('예' if out[0][0] >= bh[0][0] and out[1][0] >= bh[1][0] else '아니오')
    nb = '–' if fam is None else neighbors(fam, p, base)
    print(f'| {name} | {out[0][0]*100:.2f}% | {out[0][1]*100:.1f}% | {out[1][0]*100:.2f}% | {out[1][1]*100:.1f}% | {both} | {nb} |')

print('\n## 3. IS 위기·조정 구간 (TWR 수익률 / 구간 MDD)')
print('| 전략 | ' + ' | '.join(WIN) + ' | 상승장 중 조정 평균(최악) |'); print('|---' * (len(WIN) + 2) + '|')
for name, fam, p, kind, s in rows:
    r = s['res']; cells = []
    for a, b in WIN.values():
        sm = summarize(r, a, b); nv = nav_of(r); ia = next(i for i, d in enumerate(r.dates) if d >= a); ib = max(i for i, d in enumerate(r.dates) if d <= b)
        cells.append(f'{(nv[ib]/nv[ia]-1)*100:+.1f}% / {sm["mdd"]*100:.1f}%')
    nv = nav_of(r); L = legs_bull(r); rr = [nv[b] / nv[a] - 1 for a, b in L]
    cells.append(f'{np.mean(rr)*100:+.1f}% ({min(rr)*100:+.1f}%) · {len(L)}회')
    print(f'| {name} | ' + ' | '.join(cells) + ' |')

print('\n## 4. 방어 레그: QQQ 하락 주의 방어 자산 수익 (방어 비중 30%↑ 주, IS)')
print('| 전략 | 해당 주 | 방어 레그 평균 주간수익 | 방어 레그 손실 주 비율 | 금(GLD) 같은 주 평균 |'); print('|---|---|---|---|---|')
for name, fam, p, kind, s in rows:
    if fam is not None and fam not in ('R1_방어로테이션(GLD·SCHD·현금)', 'R2_방어로테이션(+TLT)', 'X2_로테이션(+TLT)+증액게이트'): continue
    b = build(c, fam, p) if fam else dict(w=E.WB)
    dfn = b.get('defense') or {'GLD': 0.7, 'SGOV': 0.3}
    i0 = c.m.dates.index(IS_START); i1 = c.m.dates.index('2014-12-31')
    idx = pd.to_datetime(pd.Series(c.m.dates[i0:i1 + 1]))
    ret = {}
    for a in dfn:
        tr = E.sg._tr(c, a)[i0:i1 + 1]; ret[a] = np.r_[0, tr[1:] / tr[:-1] - 1]
    legr = sum(np.asarray(dfn[a] if np.ndim(dfn[a]) else np.full(len(c.m.dates), dfn[a]))[i0:i1 + 1] * ret[a] for a in dfn)
    D = pd.DataFrame({'leg': legr, 'q': np.r_[0, c.m.qqq[i0 + 1:i1 + 1] / c.m.qqq[i0:i1] - 1], 'g': ret.get('GLD', np.r_[0, c.m.px['GLD'][i0 + 1:i1 + 1] / c.m.px['GLD'][i0:i1] - 1]),
                      'w': b['w'][i0:i1 + 1]}, index=idx)
    W = D.resample('W-FRI').agg({'leg': lambda x: (1 + x).prod() - 1, 'q': lambda x: (1 + x).prod() - 1, 'g': lambda x: (1 + x).prod() - 1, 'w': 'mean'})
    Z = W[(W.w < 0.7) & (W.q < 0)]
    print(f'| {name} | {len(Z)}주 | {Z.leg.mean()*100:+.3f}% | {(Z.leg < 0).mean()*100:.0f}% | {Z.g.mean()*100:+.3f}% |')

print('\n## 5. 룩어헤드(절단) 테스트 — 데이터를 2001-06·2005-03·2008-10·2012-08 에서 잘라 다시 계산해도 그 이전 비중·방어 구성이 같은지')
print('| 전략 | 결과 |'); print('|---|---|')
for name, fam, p, kind, s in rows[1:]:
    print(f'| {name} | {lookahead(fam, p)} |')
