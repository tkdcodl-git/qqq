"""1단계 원천 데이터 수집 — Yahoo Finance(chart v8) · FRED.
원본 응답을 그대로 rawdata/step1/{yahoo,fred}/ 에 저장한다(가공은 build_dataset.py).
사용: python3 -I fetch_data.py [출력 루트(기본: 저장소/rawdata/step1)]
"""
import json, os, subprocess, sys, time

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'rawdata', 'step1')
YDIR, FDIR = os.path.join(ROOT, 'yahoo'), os.path.join(ROOT, 'fred')
os.makedirs(YDIR, exist_ok=True); os.makedirs(FDIR, exist_ok=True)

# 전략 자산 · 비교지수 · 대체지표 후보 · 추가 방어자산 후보
YAHOO = [
    'QQQ', 'QLD', 'TQQQ', 'SCHD', 'SGOV', 'GLD',        # 앱 자산
    '^NDX', '^IRX', 'GC=F', 'KRW=X',                    # 지수·금리·금선물·환율
    'DVY', 'VIG', 'VDIGX', 'VEIPX', 'SDY',              # SCHD(2011-10) 이전 대체 후보
    'TLT', 'VUSTX', 'IEF', 'BIL',                       # 추가 방어자산 후보(2단계 탐색용)
]
FRED = ['DTB3', 'DEXKOUS', 'DFF']                       # 3개월 T-bill · 원/달러 · 연방기금금리(참고)


def curl(url, out, ua=None):
    cmd = ['curl', '-sS', '-m', '120', '--retry', '3', '--retry-delay', '3', '-o', out, '-w', '%{http_code}', url]
    if ua: cmd[1:1] = ['-A', ua]
    for k in range(4):
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.stdout.strip() == '200' and os.path.getsize(out) > 0: return True
        print('  재시도', k + 1, r.stdout.strip(), r.stderr.strip()[-200:]); time.sleep(2 ** (k + 1))
    return False


now = int(time.time())
for t in YAHOO:
    url = (f'https://query2.finance.yahoo.com/v8/finance/chart/{t}?period1=0&period2={now}'
           f'&interval=1d&events=div%2Csplit%2CcapitalGain&includeAdjustedClose=true')
    out = os.path.join(YDIR, t.replace('^', '_').replace('=', '_') + '.json')
    ok = curl(url, out, ua='Mozilla/5.0')
    n = '-'
    if ok:
        try:
            j = json.load(open(out)); res = j['chart']['result'][0]; n = len(res['timestamp'])
        except Exception as e:
            ok = False; n = f'파싱 실패 {e}'
    print(f'{t:7s} {"OK" if ok else "FAIL"} rows={n}')
    time.sleep(1)

for s in FRED:
    out = os.path.join(FDIR, s + '.csv')
    ok = curl(f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={s}&cosd=1995-01-01', out)   # FRED 는 curl 기본 UA 로만 응답
    print(f'{s:8s} {"OK" if ok else "FAIL"} lines={sum(1 for _ in open(out)) if ok else "-"}')
