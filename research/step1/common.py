"""1단계 공통: 원천 CSV 로더, 총수익 지수, T-bill 일할 수익."""
import os
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, '..', '..', 'rawdata')
Y = os.path.join(RAW, 'step1', 'yahoo_csv')
F = os.path.join(RAW, 'step1', 'fred')


def yahoo(t):
    d = pd.read_csv(os.path.join(Y, t.replace('^', '_').replace('=', '_') + '.csv'), parse_dates=['date']).set_index('date')
    return d


def tr_index(d):
    """종가(분할조정) + 배당락일 배당으로 총수익 지수: TR_t = TR_{t-1} (C_t + D_t) / C_{t-1}"""
    c, dv = d['close'], d['div'].fillna(0)
    g = (c + dv) / c.shift(1)
    g.iloc[0] = 1.0
    return g.cumprod()


def fred(s):
    d = pd.read_csv(os.path.join(F, s + '.csv'))
    d.columns = ['date', s]
    d['date'] = pd.to_datetime(d['date']); d[s] = pd.to_numeric(d[s], errors='coerce')
    return d.set_index('date')[s]


def tbill_bey(idx):
    """3개월 T-bill(DTB3, 할인율 %) → 채권등가수익률(BEY, 연, 소수). 휴일·결측은 직전값.
    FRED 마지막 날짜 이후는 Yahoo ^IRX(같은 13주물 할인율)로 이어 붙인다."""
    r = fred('DTB3')
    irx = yahoo('^IRX')['close']
    r = r.combine_first(irx[irx.index > r.dropna().index.max()])
    r = r.reindex(r.index.union(idx)).ffill().reindex(idx)
    d = r / 100.0
    return 365 * d / (360 - 91 * d)


def accrual_days(idx):
    """직전 거래일 이후 경과 달력일(이자·보수는 주말·휴일에도 쌓인다). 첫날 1."""
    s = pd.Series(idx, index=idx).diff().dt.days.fillna(1)
    return s


def lev_synth(r_under, rate, days, L, fee=0.0095, spread=0.0):
    """레버리지 일간 수익률 합성: L·r − 보수 − (L−1)·(금리+스프레드), 비용은 달력일 일할."""
    return L * r_under - fee * days / 365 - (L - 1) * (rate + spread) * days / 365


def ann(x):
    return float(x)
