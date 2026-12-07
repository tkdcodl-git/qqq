"""dataset_v2 → 앱 market_data 행 모양 CSV (date,qqq,qld,tqqq,schd,gold,fx,cash,synthetic).
앱 엔진은 SCHD 배당을 내장 표(2011-12~)·연 3.3% 추정(이전)으로 넣고, TQQQ·QQQ 배당은 쓰지 않는다(종가만)."""
import os, sys
import pandas as pd
src, dst = sys.argv[1], sys.argv[2]
D = pd.read_csv(src)
A = pd.DataFrame({'date': D.date, 'qqq': D.qqq, 'qld': D.qld, 'tqqq': D.tqqq, 'schd': D.schd, 'gold': D.gld, 'fx': D.fx,
                  'cash': D.cash, 'synthetic': D.synthetic.map({1: 'true', 0: 'false'})})
A.to_csv(dst, index=False, float_format='%.10g'); print('저장', dst, A.shape)
