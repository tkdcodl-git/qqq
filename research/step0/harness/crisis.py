import sys, numpy as np, pandas as pd
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from metrics import analyze
W={'닷컴(2000-01~2002-12)':('2000-01-01','2002-12-31'),'금융위기(2007-10-31~2009-03-09)':('2007-10-31','2009-03-09'),
   '2008년':('2008-01-01','2008-12-31'),'코로나(2020-02-19~03-23)':('2020-02-19','2020-03-23'),'2020년':('2020-01-01','2020-12-31'),
   '2022 하락장(2021-11-19~2022-12-28)':('2021-11-19','2022-12-28'),'2025 관세(2025-02-19~04-08)':('2025-02-19','2025-04-08')}
for f in sys.argv[1:]:
    o=analyze(f); print('\n###',f); print('| 구간 | 전략 수익 | 전략 MDD | QQQ 수익 | QQQ MDD | TQQQ 수익 | TQQQ MDD |'); print('|---|---|---|---|---|---|---|')
    for k,(a,b) in W.items():
        row=[k]
        for nm in ['전략','QQQ','TQQQ']:
            s=pd.Series(o[nm]['nav'],index=o[nm]['dates'])[a:b]
            row+= [f"{(s.iloc[-1]/s.iloc[0]-1)*100:+.1f}%", f"{((s/s.cummax())-1).min()*100:.1f}%"]
        print('| '+' | '.join(row)+' |')
