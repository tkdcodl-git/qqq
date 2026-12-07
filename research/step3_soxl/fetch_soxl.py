"""SOXL 검토용 원천 데이터 수집 — Yahoo chart v8 원본 JSON 을 rawdata/step3/yahoo/ 에 저장.
SOXL(반도체 3배), ^SOX(필라델피아 반도체지수, 가격), SOXX·SMH(반도체 ETF, 합성 기초자산 총수익 대용 후보)
사용: python3 -I fetch_soxl.py → python3 -I ../step1/parse_yahoo.py ../../rawdata/step3/yahoo ../../rawdata/step3/yahoo_csv
"""
import json, os, subprocess, time
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'rawdata', 'step3')
YDIR = os.path.join(ROOT, 'yahoo'); os.makedirs(YDIR, exist_ok=True)


def curl(url, out, ua=None):
    cmd = ['curl', '-sS', '-m', '120', '--retry', '3', '--retry-delay', '3', '-o', out, '-w', '%{http_code}', url]
    if ua: cmd[1:1] = ['-A', ua]
    for k in range(4):
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.stdout.strip() == '200' and os.path.getsize(out) > 0: return True
        print('  재시도', k + 1, r.stdout.strip(), r.stderr.strip()[-200:]); time.sleep(2 ** (k + 1))
    return False


now = int(time.time())
for t in ('SOXL', '^SOX', 'SOXX', 'SMH'):
    url = (f'https://query2.finance.yahoo.com/v8/finance/chart/{t}?period1=0&period2={now}'
           f'&interval=1d&events=div%2Csplit%2CcapitalGain&includeAdjustedClose=true')
    out = os.path.join(YDIR, t.replace('^', '_') + '.json'); ok = curl(url, out, ua='Mozilla/5.0'); n = '-'
    if ok:
        try:
            r = json.load(open(out))['chart']['result'][0]; n = len(r['timestamp'])
            n = f"{n}행, 첫날 {time.strftime('%Y-%m-%d', time.gmtime(r['timestamp'][0]))}"
        except Exception as e: ok = False; n = f'파싱 실패 {e}'
    print(f'{t:6s} {"OK" if ok else "FAIL"} {n}'); time.sleep(1)
