import pandas as pd, numpy as np
import os; R=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','..','rawdata')+'/'
def yf(f):
    d=pd.read_csv(R+f); d['Date']=pd.to_datetime(d['Date'].str[:10]); return d.set_index('Date')
FFR={1999:5.0,2000:6.2,2001:3.9,2002:1.7,2003:1.1,2004:1.35,2005:3.2,2006:5.0,2007:5.0,2008:1.9,2009:0.16,2010:0.18,2011:0.1,2012:0.14,2013:0.11,2014:0.09,2015:0.13,2016:0.4,2017:1.0,2018:2.0,2019:2.2,2020:0.4,2021:0.08,2022:1.7,2023:5.1,2024:5.1,2025:4.3,2026:3.7}
q=yf('QQQ.csv'); t=yf('TQQQ.csv'); l=yf('QLD.csv')
for name,real,L in [('TQQQ',t,3),('QLD',l,2)]:
    idx=real.index; qq=q.Close.reindex(idx); rq=qq.pct_change()
    fee=np.array([(0.0095+(L-1)*(FFR[d.year]/100+0.004))/252 for d in idx])
    syn=(1+L*rq-fee).fillna(1).cumprod()
    for col in ['Close','Adj Close']:
        rr=real[col]/real[col].iloc[0]
        yrs=(idx[-1]-idx[0]).days/365.25
        te=(syn.pct_change()-rr.pct_change()).std()*np.sqrt(252)
        print(f"{name} 합성(앱 공식) vs 실제 {col}: 누적 {syn.iloc[-1]:.1f}x vs {rr.iloc[-1]:.1f}x · 연율 괴리 {((syn.iloc[-1]/rr.iloc[-1])**(1/yrs)-1)*100:+.2f}%p/년 · 일간 추적오차 연율 {te*100:.2f}%")
    a=(syn/(real['Adj Close']/real['Adj Close'].iloc[0]))
    print('   연도별 합성/실제(Adj) 누적비율 변화 %:', [round(float(x),2) for x in (a.resample('YE').last().pct_change()*100).dropna().values])
# SCHD synth: price anchors vs TR
md=pd.read_csv(R+'market_data_full_synth.csv',parse_dates=['date']).set_index('date')
da=pd.read_csv(R+'defense_assets.csv',parse_dates=['date']).set_index('date')
a,b='1999-12-22','2011-10-19'
yrs=(pd.Timestamp(b)-pd.Timestamp(a)).days/365.25
print(f"SCHD 합성가격 {a}~{b}: 연 {((md.schd[b]/md.schd[a])**(1/yrs)-1)*100:.2f}%  (앱은 여기에 연 3.3% 추정배당 추가) · defense_assets.schdtr 연 {((da.schdtr[b]/da.schdtr[a])**(1/yrs)-1)*100:.2f}%")
print("SCHD 합성 구간 최대낙폭: price %.1f%%"%(((md.schd[a:b]/md.schd[a:b].cummax())-1).min()*100))
print("QQQ 동기간 최대낙폭 %.1f%%"%(((q.Close[a:b]/q.Close[a:b].cummax())-1).min()*100))
