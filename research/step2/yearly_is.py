"""IS 연도별 TWR 수익률: 기준선 vs 압축 후보 (개선이 특정 해에 몰렸는지 확인). 사용: python3 -I yearly_is.py > out/yearly_is.md"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    import shortlist as SL
from lib import *

c = SL.c
def md(df):
    h = '| 연도 | ' + ' | '.join(df.columns) + ' |\n|---' * 1 + '|---' * len(df.columns) + '|'
    return h + '\n' + '\n'.join(f'| {i} | ' + ' | '.join(f'{v:+.1f}' for v in r) + ' |' for i, r in df.iterrows())


cols = {}
for name, fam, p, kind, s in SL.rows:
    r = s['res']; nv = SL.nav_of(r); idx = pd.to_datetime(pd.Series(r.dates))
    ser = pd.Series(nv, index=idx); y = ser.groupby(ser.index.year).last()
    prev = pd.Series(np.r_[1.0, y.values[:-1]], index=y.index)
    cols[name.split(' ')[0]] = y / prev - 1
D = pd.DataFrame(cols)
print('# IS 연도별 TWR 수익률 (%) — 기준선 대비 차이(%p)는 아래 표\n')
print(md(D * 100))
diff = D.drop(columns='기준선').sub(D['기준선'], axis=0) * 100
print('\n## 기준선 대비 차이 (%p)\n'); print(md(diff))
print('\n## 개선 집중도: 가장 큰 1개 해를 빼면 연평균 차이(%p)가 얼마나 남는가')
print('| 후보 | 연평균 차이 | 최대 개선 해 | 그 해 제외 연평균 차이 | 개선된 해 수 / 15 |'); print('|---|---|---|---|---|')
for k in diff.columns:
    d = diff[k]; top = d.idxmax()
    print(f'| {k} | {d.mean():+.2f} | {top} ({d[top]:+.1f}) | {d.drop(top).mean():+.2f} | {(d > 0).sum()} |')
