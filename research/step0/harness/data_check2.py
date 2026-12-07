import pandas as pd, numpy as np
import os; R=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','..','rawdata')+'/'
def yf(f):
    d=pd.read_csv(R+f); d['Date']=pd.to_datetime(d['Date'].str[:10]); return d.set_index('Date')
md=pd.read_csv(R+'market_data_full_synth.csv',parse_dates=['date']).set_index('date')
for tk,col in [('QLD','qld'),('TQQQ','tqqq')]:
    y=yf(tk+'.csv')['Close']; j=md[col].reindex(y.index); diff=(j/y-1).abs()
    print(tk,'top diffs:'); print(pd.DataFrame({'md':j,'yahoo':y,'rel':diff}).sort_values('rel',ascending=False).head(4))
z=md['tqqq'].diff()==0
print('tqqq zero-change by year:',z.groupby(md.index.year).sum()[lambda s:s>0].to_dict())
print(md.loc['2010-02-08':'2010-02-16'])
# app synthesis check: recompute tqqq backward from first real
FFR={1999:5.0,2000:6.2,2001:3.9,2002:1.7,2003:1.1,2004:1.35,2005:3.2,2006:5.0,2007:5.0,2008:1.9,2009:0.16,2010:0.18}
q=md.qqq.values; t=md.tqqq.values.copy(); dates=md.index
fi=np.argmax(~md.synthetic.values | (dates>=pd.Timestamp('2010-02-11')))
fi=list(dates).index(pd.Timestamp('2010-02-11'))
syn=np.full(len(q),np.nan); syn[fi]=t[fi]
for i in range(fi-1,-1,-1):
    r=q[i+1]/q[i]-1; fee=(0.0095+2*(FFR[dates[i+1].year]/100+0.004))/252; g=1+3*r-fee
    syn[i]=syn[i+1]/g if g>0.01 else syn[i+1]
rel=np.abs(syn[:fi]/t[:fi]-1)
print('app-formula synth vs csv tqqq pre-2010: max rel diff',rel.max(), 'median',np.median(rel))
# QQQ close vs adj: dividends ignored in signal & qqq benchmark?
y=yf('QQQ.csv'); print('QQQ close CAGR vs adj CAGR 1999-2026:', (y.Close.iloc[-1]/y.Close.iloc[0])**(1/27.3)-1, (y['Adj Close'].iloc[-1]/y['Adj Close'].iloc[0])**(1/27.3)-1)
t=yf('TQQQ.csv'); print('TQQQ close vs adj total ratio:', (t.Close.iloc[-1]/t.Close.iloc[0])/(t['Adj Close'].iloc[-1]/t['Adj Close'].iloc[0]))
s=yf('SCHD.csv'); print('SCHD close vs adj total ratio:', (s.Close.iloc[-1]/s.Close.iloc[0])/(s['Adj Close'].iloc[-1]/s['Adj Close'].iloc[0]))
print('TQQQ dividends sum:',t.Dividends.sum(), ' count', (t.Dividends>0).sum())
