"""2-2 Python 엔진 ↔ 앱(JS) 원문 엔진 일치 검증.
각 사례: run_app.js 로 앱 엔진을 돌리면서 앱이 실제 쓴 시장데이터(정제·합성·현금 부착 후)를 덤프 →
같은 데이터를 Python(app 모드)에 넣고 일별 w·평가금액·최종값·IRR·리밸런싱 횟수를 비교.
사용: python3 -I verify_engine.py
"""
import os, sys, json, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..'))
import numpy as np
from engine.data import load_app
from engine.baseline import compute_series
from engine.sim import run, Config
from engine.metrics import summarize

H = os.path.join(HERE, '..', 'step0', 'harness'); OUT = os.path.join(HERE, 'out'); TMP = os.path.join(OUT, 'verify_tmp')
os.makedirs(TMP, exist_ok=True)
RAW = os.path.abspath(os.path.join(HERE, '..', '..', 'rawdata'))
CASES = [
    ('A 기존 rawdata · 세금 ON (0단계 기준)', {}),
    ('B 기존 rawdata · 세금 OFF', {'taxOn': False, 'harv': False}),
    ('C 기존 rawdata · 월 $362 적립만 · 세금 ON', {'init': 0, 'contrib': 362, 'cad': 'monthly'}),
    ('D 새 데이터셋(v2 앱형식) · 세금 ON (1단계 확정 기준선)', {'mdFile': os.path.join(RAW, 'step1', 'dataset_v2_appformat.csv')}),
    ('E 새 데이터셋 · 파라미터 변경(confirmDays 10, targetVol 0, rebBand 5)', {'mdFile': os.path.join(RAW, 'step1', 'dataset_v2_appformat.csv'),
                                                                     'params': {'confirmDays': 10, 'targetVol': 0, 'rebBand': 5}}),
    ('F 새 데이터셋 · 일 적립 · 2011-10-20 시작', {'mdFile': os.path.join(RAW, 'step1', 'dataset_v2_appformat.csv'), 'cad': 'daily', 'contrib': 50, 'start': '2011-10-20'}),
]
lines = ['# 2-2 Python 엔진 ↔ 앱(JS) 엔진 일치 검증', '',
         '| 사례 | 앱 최종자산 | Python 최종자산 | 상대차 | 앱 IRR | Python IRR | 앱 MDD | Python MDD | 리밸런싱 앱/Py | w 불일치일 | 일별 평가금액 최대 상대차 |',
         '|---|---|---|---|---|---|---|---|---|---|---|']
ok_all = True
for k, (name, opt) in enumerate(CASES):
    dump = os.path.join(TMP, f'md_{k}.csv'); o = dict(opt, dumpMd=dump)
    js = json.loads(subprocess.run(['node', os.path.join(H, 'run_app.js'), json.dumps(o)], capture_output=True, text=True, check=True).stdout)
    m = load_app(dump)
    P = dict(opt.get('params', {}))
    S = compute_series(m.dates, m.qqq, P)
    cfg = Config(start=js['start'], end=js['end'], init=o.get('init', 100000), contrib=o.get('contrib', 250), cad=o.get('cad', 'weekly'),
                 tax_on=o.get('taxOn', True), harv=o.get('harv', True), band=P.get('rebBand', 0) / 100)
    r = run(m, S['w'], cfg)
    jw = np.array([x[1] for x in js['w']]); pw = r.w
    nmis = int((np.abs(jw - pw) > 1e-12).sum()) if len(jw) == len(pw) else -1
    jv = np.array([x[1] for x in js['days']])
    rel = float(np.max(np.abs(r.val - jv) / np.maximum(jv, 1))) if len(jv) == len(r.val) else float('nan')
    sm = summarize(r)
    fin_rel = r.final / js['final'] - 1
    ok = nmis == 0 and abs(fin_rel) < 1e-9 and r.rebals == js['rebals'] and abs(r.irr - js['irr']) < 1e-10
    ok_all &= ok
    lines.append(f"| {name} | ${js['final']:,.2f} | ${r.final:,.2f} | {fin_rel:.2e} | {js['irr']*100:.6f}% | {r.irr*100:.6f}% | "
                 f"{js['mddApp']*100:.4f}% | {sm['mdd_app']*100:.4f}% | {js['rebals']}/{r.rebals} | {nmis} | {rel:.2e} |")
    print(lines[-1], flush=True)
lines += ['', f"판정: {'전 사례 일치 (최종자산 상대차 < 1e-9, IRR 차 < 1e-10, 리밸런싱 횟수·일별 w 동일)' if ok_all else '불일치 있음 — 위 표 확인'}"]
open(os.path.join(OUT, 'verify_engine.md'), 'w').write('\n'.join(lines) + '\n')
print(lines[-1])
