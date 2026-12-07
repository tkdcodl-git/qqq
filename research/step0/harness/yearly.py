import sys, json, numpy as np, pandas as pd
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from metrics import analyze
o=analyze(sys.argv[1]); m=o['전략']
nav=pd.Series(m['nav'],index=m['dates']); q=pd.Series(o['QQQ']['nav'],index=m['dates']); t=pd.Series(o['TQQQ']['nav'],index=m['dates'])
d=json.load(open(sys.argv[1])); W=pd.DataFrame(d['w'],columns=['date','w','wBase','reg','synth']); W['date']=pd.to_datetime(W['date']); W=W.set_index('date')
yr=pd.DataFrame({'전략':nav.resample('YE').last().pct_change(),'QQQ':q.resample('YE').last().pct_change(),'TQQQ':t.resample('YE').last().pct_change()})
yr.iloc[0]=[nav.resample('YE').last().iloc[0]/nav.iloc[0]-1, q.resample('YE').last().iloc[0]/q.iloc[0]-1, t.resample('YE').last().iloc[0]/t.iloc[0]-1]
yr['평균w']=W['w'].resample('YE').mean(); yr['w변경']=(W['w'].diff()!=0).resample('YE').sum()
yr['연중MDD']=[ (lambda x:(x/x.cummax()-1).min())(nav[str(y.year)]) for y in yr.index]
yr.index=yr.index.year
print((yr*[100,100,100,100,1,100]).round(1).to_string())
