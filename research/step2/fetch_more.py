"""2단계 추가 자산 수집 (종목 구성 자유화) — Yahoo chart v8 원본 JSON 을 rawdata/step2/yahoo/ 에 저장.
사용: python3 -I fetch_more.py  → 이어서 python3 -I ../step1/parse_yahoo.py ../../rawdata/step2/yahoo ../../rawdata/step2/yahoo_csv
"""
import json, os, subprocess, time
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'rawdata', 'step2')
YDIR = os.path.join(ROOT, 'yahoo'); os.makedirs(YDIR, exist_ok=True)
YAHOO = [
    'SPY', 'SSO', 'UPRO',            # S&P500 1·2·3배 (공격 자산 후보)
    'SHY', 'VFISX',                  # 단기국채 1-3년 / 2002 이전 대체(뱅가드 단기국채)
    'VFITX',                         # 중기국채(IEF 2002 이전 대체, 뱅가드 중기국채)
    'XLU', 'XLP', 'XLV',             # 방어 업종(유틸리티·필수소비재·헬스케어) — 1998-12 상장
]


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
    out = os.path.join(YDIR, t + '.json'); ok = curl(url, out, ua='Mozilla/5.0'); n = '-'
    if ok:
        try: n = len(json.load(open(out))['chart']['result'][0]['timestamp'])
        except Exception as e: ok = False; n = f'파싱 실패 {e}'
    print(f'{t:6s} {"OK" if ok else "FAIL"} rows={n}'); time.sleep(1)

# 미 10년물 금리(해석용) — FRED 는 curl 기본 UA 로만 응답
FD = os.path.join(ROOT, 'fred'); os.makedirs(FD, exist_ok=True)
ok = curl('https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10&cosd=1995-01-01', os.path.join(FD, 'DGS10.csv'))
print('DGS10', 'OK' if ok else 'FAIL')
