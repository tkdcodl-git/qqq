"""Yahoo chart JSON → 정돈된 CSV (거래소 현지 날짜 기준).
열: date, open, high, low, close(분할조정·배당 미조정), adjclose(배당·분배 조정), volume, div, split, capgain
사용: python3 -I parse_yahoo.py <yahoo json 폴더> <csv 출력 폴더>
"""
import json, os, sys
import pandas as pd

src, dst = sys.argv[1], sys.argv[2]
os.makedirs(dst, exist_ok=True)
rows = []
for f in sorted(os.listdir(src)):
    if not f.endswith('.json'): continue
    r = json.load(open(os.path.join(src, f)))['chart']['result'][0]
    m = r['meta']; off = m.get('gmtoffset', 0)
    q = r['indicators']['quote'][0]
    d = pd.DataFrame({'ts': r['timestamp'], 'open': q['open'], 'high': q['high'], 'low': q['low'], 'close': q['close'],
                      'volume': q['volume']})
    d['adjclose'] = r['indicators'].get('adjclose', [{}])[0].get('adjclose', d['close'])
    # 거래소 현지 날짜 (일봉 타임스탬프는 장 시작 시각 → 현지 오프셋을 더한 날짜)
    tz = m.get('exchangeTimezoneName', 'America/New_York')
    d['date'] = pd.to_datetime(d['ts'], unit='s', utc=True).dt.tz_convert(tz).dt.strftime('%Y-%m-%d')
    ev = r.get('events', {})
    def evmap(key, fn):
        out = {}
        for v in ev.get(key, {}).values():
            dd = pd.to_datetime(v['date'], unit='s', utc=True).tz_convert(tz).strftime('%Y-%m-%d'); out[dd] = out.get(dd, 0) + fn(v)
        return out
    dv = evmap('dividends', lambda v: v['amount']); cg = evmap('capitalGains', lambda v: v['amount'])
    sp = evmap('splits', lambda v: v['numerator'] / v['denominator'])
    d['div'] = d['date'].map(dv).fillna(0.0); d['capgain'] = d['date'].map(cg).fillna(0.0); d['split'] = d['date'].map(sp).fillna(1.0)
    # 이벤트 날짜가 거래일에 없으면 경고
    miss = [x for x in list(dv) + list(cg) + list(sp) if x not in set(d['date'])]
    d = d.drop(columns='ts').drop_duplicates('date', keep='last')
    nan = int(d['close'].isna().sum())
    d = d.dropna(subset=['close'])
    name = f[:-5]
    d[['date', 'open', 'high', 'low', 'close', 'adjclose', 'volume', 'div', 'split', 'capgain']].to_csv(os.path.join(dst, name + '.csv'), index=False, float_format='%.8g')
    rows.append(dict(ticker=name, first=d['date'].iloc[0], last=d['date'].iloc[-1], rows=len(d), nan_close_dropped=nan,
                     divs=int((d['div'] > 0).sum()), capg=int((d['capgain'] > 0).sum()), splits=int((d['split'] != 1).sum()),
                     ev_not_on_tradingday=len(miss), tz=tz, max_abs_ret=round(float(d['close'].pct_change().abs().max()), 4)))
print(pd.DataFrame(rows).to_string(index=False))
