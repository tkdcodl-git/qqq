import pandas as pd, numpy as np
import os; R=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','..','rawdata')+'/'
def yf(f):
    d=pd.read_csv(R+f); d['Date']=pd.to_datetime(d['Date'].str[:10]); return d.set_index('Date')
md=pd.read_csv(R+'market_data_full_synth.csv',parse_dates=['date']).set_index('date')
da=pd.read_csv(R+'defense_assets.csv',parse_dates=['date']).set_index('date')
dp=pd.read_csv(R+'defense_assets_provisional.csv',parse_dates=['date']).set_index('date')
mt=pd.read_csv(R+'master_daily_total_return.csv',parse_dates=['Date']).set_index('Date')
print('rows md/da/dp/mt:',len(md),len(da),len(dp),len(mt))
print('index equal md/da:',md.index.equals(da.index),' md/mt:',md.index.equals(mt.index))
print('synthetic flag counts:\n',md['synthetic'].value_counts())
print('last synthetic date:',md.index[md['synthetic']==True].max())
for tk,col in [('QQQ','qqq'),('QLD','qld'),('TQQQ','tqqq'),('SCHD','schd')]:
    y=yf(tk+'.csv')['Close']; j=md[col].reindex(y.index)
    diff=(j/y-1).abs()
    print(f'{tk}: yahoo rows {len(y)} from {y.index[0].date()}; md vs Close max rel diff {diff.max():.2e}; md NaN in yahoo span {j.isna().sum()}')
# missing / gaps
d=md.index.to_series().diff().dt.days
print('max calendar gap days:',d.max(), d.idxmax())
print('NaN per col md:',md.isna().sum().to_dict())
print('NaN per col da:',da.isna().sum().to_dict())
# daily return extremes
for c in ['qqq','qld','tqqq','schd']:
    r=md[c].pct_change()
    print(c,'min/max daily ret',round(r.min(),4),r.idxmin().date(),round(r.max(),4),r.idxmax().date())
for c in ['gold','tlt','schdtr']:
    r=da[c].pct_change()
    print('def',c,'min/max',round(r.min(),4),r.idxmin().date(),round(r.max(),4),r.idxmax().date(),' ann vol by era:',
          {k: round(float(r[str(a):str(b)].std()*np.sqrt(252)),3) for k,(a,b) in {'99-04':(1999,2004),'05-10':(2005,2010),'11-26':(2011,2026)}.items()})
print('gold da vs provisional max rel diff:',(da.gold/dp.gold-1).abs().max(), ' first diff date:',(da.gold!=dp.gold).idxmax().date())
# schd synth smoothness
r=md['schd'].pct_change()
print('schd ann vol 1999-2011-10 (synth):',round(r[:'2011-10-19'].std()*np.sqrt(252),4),'  2012-2026 (real):',round(r['2012':].std()*np.sqrt(252),4))
r=md['qqq'].pct_change(); print('qqq ann vol', round(r.std()*np.sqrt(252),3))
# zero-return runs
for c in ['qqq','tqqq','schd']:
    z=(md[c].diff()==0).astype(int); print(c,'zero-change days',z.sum())
