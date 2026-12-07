"""out/selected.json → out/explore_summary.md (가족별 IS 결과 요약)"""
import os, json
HERE = os.path.dirname(os.path.abspath(__file__))
S = json.load(open(os.path.join(HERE, 'out', 'selected.json'))); B = S.pop('_baseline')
L = ['# 2-3 후보 가족별 IS 탐색 요약 (1999-12-22 ~ 2014-12-31)', '',
     f"기준선 IS: IRR {B['irr']*100:.2f}% · CAGR {B['cagr']*100:.2f}% · MDD(TWR) {B['mdd']*100:.1f}% · Calmar {B['calmar']:.2f} · 매매 {B['reb_per_yr']:.1f}회/년", '',
     '선정 규칙(사전 고정): IS 에서 기준선을 지배(IRR ≥, MDD 덜 깊음, 하나 이상 개선)하는 격자점 중 이웃 평균 IS Calmar 최대. 지배점이 없으면 이웃 평균 Calmar 최대점(참고).', '',
     '| 가족 | 내용 | 조정 파라미터 수 | 격자 | 지배점 | 대표 파라미터 | IRR | MDD(TWR) | Calmar | 매매/년 | 격자 최고 IRR | 격자 최소 MDD |',
     '|---|---|---|---|---|---|---|---|---|---|---|---|']
tot = 0
for k, v in S.items():
    tot += v['n_grid']
    ps = ', '.join(f'{a}={b}' for a, b in v['params'].items())
    mark = '✅' if v['dominates'] else '✗'
    L.append(f"| {k} | {v['desc']} | {v['nparam']} | {v['n_grid']} | {mark} {v['n_dom']} | {ps} | {v['irr']*100:.2f}% | {v['mdd']*100:.1f}% | {v['calmar']:.2f} | "
             f"{v['reb_per_yr']:.1f} | {v['grid_best_irr']*100:.2f}% | {v['grid_best_mdd']*100:.1f}% |")
L += ['', f'평가한 격자점 합계: {tot}개 (모두 IS 만). 다중검정 효과로 IS 우위의 일부는 우연일 수 있음 → 3단계 OOS·민감도·부트스트랩으로 판정.']
open(os.path.join(HERE, 'out', 'explore_summary.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
