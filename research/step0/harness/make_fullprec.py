"""market_data_full_synth.csv 의 실측 구간(소수 2자리)을 Yahoo 원본 Close(원정밀도)로 바꾼 사본 → ../out/md_fullprec.csv (반올림 영향 측정용)"""
import os, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(H, '..', '..', '..', 'rawdata') + '/'
md = pd.read_csv(R + 'market_data_full_synth.csv', dtype={'synthetic': str}); md['date'] = pd.to_datetime(md['date']); md = md.set_index('date')
for tk, col in [('QQQ', 'qqq'), ('QLD', 'qld'), ('TQQQ', 'tqqq'), ('SCHD', 'schd')]:
    y = pd.read_csv(R + tk + '.csv'); y['Date'] = pd.to_datetime(y['Date'].str[:10]); y = y.set_index('Date')['Close']
    md.loc[y.index, col] = y.values
md.index = md.index.strftime('%Y-%m-%d'); md.index.name = 'date'
md.to_csv(os.path.join(H, '..', 'out', 'md_fullprec.csv')); print('saved ../out/md_fullprec.csv')
