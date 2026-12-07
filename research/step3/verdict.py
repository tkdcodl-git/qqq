"""3-7 종합 판정: 기준 1~5 결과를 모아 판정기준.md 의 최종 등급 규칙을 그대로 적용.
사용: python3 -I verdict.py → out/verdict.md, out/verdict.csv
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from common3 import *

O = pd.read_csv(os.path.join(OUT, 'oos.csv')).set_index('id')
S = pd.read_csv(os.path.join(OUT, 'sensitivity.csv')).drop_duplicates('id', keep='last').set_index('id')
W = pd.read_csv(os.path.join(OUT, 'walkforward.csv')).set_index('id')
R = pd.read_csv(os.path.join(OUT, 'rolling_summary.csv')).set_index('id')
B = pd.read_csv(os.path.join(OUT, 'bootstrap_summary.csv')).set_index('id')
ok = lambda v: str(v).startswith('통과')
rows = []
for cid in IDS[1:]:
    c1, ag, c2, c3, c4, c5 = O.loc[cid, 'c1'], O.loc[cid, 'agree'], S.loc[cid, 'c2'], W.loc[cid, 'c3'], R.loc[cid, 'c4'], B.loc[cid, 'c5']
    n_rest = sum(ok(x) for x in (c2, c3, c4, c5))
    if ok(c1) and ok(c2) and (ok(c3) or ok(c4)) and ok(c5) and ag == '일치':
        g = '파레토 후보' if cid in MDD_IDS else '채택 후보'
    elif (ok(c1) and n_rest >= 2) or (not ok(c1) and ok(c3) and ok(c4) and ok(c5)):
        g = '조건부'
    else:
        g = '탈락'
    rows.append(dict(id=cid, name=K.BY_ID[cid]['name'], kind=kind(cid), c1=c1, agree=ag, c2=c2, c3=c3, c4=c4, c5=c5, n_pass=sum(ok(x) for x in (c1, c2, c3, c4, c5)), grade=g,
                     oos_dirr=O.loc[cid, 'fr_irr'] - O.loc['B0', 'fr_irr'], oos_dmdd=O.loc[cid, 'fr_mdd'] - O.loc['B0', 'fr_mdd']))
V = pd.DataFrame(rows); V.to_csv(os.path.join(OUT, 'verdict.csv'), index=False)
cols = ['ID', '후보', '구분', 'OOS ΔIRR', 'OOS ΔMDD', '①OOS', '보조 일관성', '②민감도', '③워크포워드', '④롤링', '⑤부트스트랩', '통과 수', '최종 등급']
tab = [[r['id'], r['name'], r['kind'], pp(r['oos_dirr']), pp(r['oos_dmdd'], 1), r['c1'], r['agree'], r['c2'], r['c3'], r['c4'], r['c5'], f"{r['n_pass']}/5", f"**{r['grade']}**"] for r in rows]
L = ['# 3-7 종합 판정', '', '규칙(판정기준.md): 채택 후보 = ①·②·(③ 또는 ④)·⑤ 통과 + 보조 일관성 일치. 조건부 = ① 통과 + ②~⑤ 중 2개 이상, 또는 ① 탈락이지만 ③·④·⑤ 모두 통과. 그 밖은 탈락.', '',
     md_table(cols, tab), '', f"등급 집계: " + ' · '.join(f'{g} {n}개' for g, n in V.grade.value_counts().items())]
open(os.path.join(OUT, 'verdict.md'), 'w').write('\n'.join(L) + '\n')
print('\n'.join(L))
