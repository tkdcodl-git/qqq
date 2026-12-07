import pandas as pd, numpy as np
import os; R=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','..','rawdata')+'/'
raw=pd.read_csv(R+'market_data_full_synth.csv',dtype=str)
for c in ['qqq','qld','tqqq','schd']:
    dec=raw[c].str.split('.').str[1].str.len().fillna(0)
    yr=raw['date'].str[:4]
    print(c, 'max decimals by synthetic flag:', dec.groupby(raw['synthetic']).max().to_dict())
def yf(f):
    d=pd.read_csv(R+f); d['Date']=pd.to_datetime(d['Date'].str[:10]); return d.set_index('Date')
md=pd.read_csv(R+'market_data_full_synth.csv',parse_dates=['date']).set_index('date')
t=yf('TQQQ.csv')['Close']; m=md.tqqq.reindex(t.index)
rt=t.pct_change(); rm=m.pct_change(); e=(rm-rt)
print('TQQQ daily-return error (md 2dp vs yahoo) std by year:'); print((e.groupby(e.index.year).std()*100).round(3).to_dict())
# cumulative effect 2010-02-11 -> 2015-12-31 buy & hold
for a,b in [('2010-02-11','2012-12-31'),('2010-02-11','2015-12-31'),('2010-02-11','2026-06-22')]:
    print(a,b,'B&H md',round(m[b]/m[a],3),' yahoo',round(t[b]/t[a],3))
# realised vol of md vs yahoo in 2010-2011
print('ann vol 2010-11 md',round(rm['2010':'2011'].std()*np.sqrt(252),3),' yahoo',round(rt['2010':'2011'].std()*np.sqrt(252),3))
# synth tqqq vs QQQ*3 sanity: pre-2010 real daily
