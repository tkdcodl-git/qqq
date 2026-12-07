"""4단계: 파레토(x=MDD, y=IRR) — IS·OOS·부트스트랩 중앙값. 숫자는 3단계·SOXL 산출물에서만 읽음."""
import os, json
import numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
H = os.path.dirname(os.path.abspath(__file__)); S3 = os.path.join(H, '..', 'step3', 'out'); SX = os.path.join(H, '..', 'step3_soxl', 'out'); O = os.path.join(H, 'out')
plt.rcParams['font.family'] = 'WenQuanYi Zen Hei'; plt.rcParams['axes.unicode_minus'] = False
D = pd.read_csv(os.path.join(S3, 'oos.csv')).set_index('id'); V = pd.read_csv(os.path.join(S3, 'verdict.csv')).set_index('id')
BP = pd.read_csv(os.path.join(S3, 'bootstrap_paths.csv')); BM = BP.groupby('id')[['irr', 'mdd']].median()
X = pd.read_csv(os.path.join(SX, 'boot_soxl_paths.csv')).groupby('id')[['irr', 'mdd']].median()
XV = json.load(open(os.path.join(SX, 'verify.json'))); G = pd.read_csv(os.path.join(SX, 'is_grid.csv'))
XB = G[(G.s == .25) & (G['방어'] == 'TLT') & (G['바닥'] == 'SCHD20')].iloc[0]
REF = ['K5', 'P1', 'S7']
pts = {'is': {i: (D.loc[i, 'isr_mdd'], D.loc[i, 'isr_irr']) for i in D.index},
       'oos': {i: (D.loc[i, 'fr_mdd'], D.loc[i, 'fr_irr']) for i in D.index},
       'boot': {i: (BM.loc[i, 'mdd'], BM.loc[i, 'irr']) for i in D.index}}
pts['is']['X-B'] = (XB.mdd, XB.irr); pts['oos']['X-B'] = (XV['oos']['mdd'], XV['oos']['irr']); pts['boot']['X-B'] = tuple(X.loc['X-B', ['mdd', 'irr']])
def front(p):
    k = list(p); return [a for a in k if not any(p[b][0] >= p[a][0] and p[b][1] >= p[a][1] and p[b] != p[a] for b in k)]
fig, axs = plt.subplots(1, 3, figsize=(15, 5))
T = {'is': 'IS 1999~2014 (선정 구간)', 'oos': 'OOS 2015~2026 (신규 시작)', 'boot': '부트스트랩 500경로 중앙값'}
L = ['# 4단계 — 파레토 (x = MDD, y = IRR)', '', '모든 숫자는 3단계(`research/step3/out`)·SOXL(`research/step3_soxl/out`) 산출물에서 읽었습니다. 세금 ON, 초기 $10만 + 매주 $250.', '']
for ax, k in zip(axs, T):
    p = pts[k]; f = front(p); bx, by = p['B0']
    dom = [i for i in p if i != 'B0' and p[i][0] >= bx and p[i][1] >= by]
    L += [f'## {T[k]}', f"- 파레토 경계: {', '.join(sorted(f))}", f"- 기준선을 IRR·MDD 둘 다에서 앞선 전략: {', '.join(dom) or '없음'}", '']
    ax.axvline(bx * 100, color='#c2c2c2', lw=1); ax.axhline(by * 100, color='#c2c2c2', lw=1)
    fp = sorted(p[i] for i in f); ax.plot([a * 100 for a, _ in fp], [b * 100 for _, b in fp], color='#84b9f3', lw=1.2, zorder=1)
    for i, (x, y) in p.items():
        c, s, z = ('#191919', 60, 5) if i == 'B0' else ('#b52a2b', 46, 4) if i in REF else ('#e07b2a', 46, 4) if i == 'X-B' else ('#4a9bee', 26, 3)
        ax.scatter(x * 100, y * 100, s=s, color=c, edgecolor='white', lw=.6, zorder=z, marker='D' if i == 'B0' else 'o')
        ax.annotate('기준선' if i == 'B0' else i, (x * 100, y * 100), xytext=(4, 3), textcoords='offset points', fontsize=7.5, color=c)
    ax.set_title(T[k], loc='left', fontsize=10.5, color='#191919'); ax.set_xlabel('MDD (%) · 오른쪽일수록 얕음', fontsize=9, color='#666666'); ax.set_ylabel('IRR (%)', fontsize=9, color='#666666')
    for sp in ('top', 'right'): ax.spines[sp].set_visible(False)
    for sp in ('left', 'bottom'): ax.spines[sp].set_color('#c2c2c2')
    ax.tick_params(colors='#666666', labelsize=8, length=0); ax.grid(color='#efefef', lw=.8); ax.set_axisbelow(True)
fig.suptitle('전략 21개 + SOXL X-B: 오른쪽 위 사분면(회색선 기준) = 기준선보다 IRR 높고 MDD 얕음 · 빨강 = 참고 대안 3개', x=.01, ha='left', fontsize=11, color='#191919')
fig.tight_layout(); fig.savefig(os.path.join(O, 'pareto.png'), dpi=170, facecolor='white'); plt.close(fig)
B = D.loc['B0']; bb = BM.loc['B0']
L += ['## 참고 대안 3개 (기준선을 지배하지는 못함)', '', '| ID | 이름 | 구분 | IS IRR / MDD | OOS IRR / MDD | OOS ΔIRR / ΔMDD | 부트 IRR / MDD 중앙값 | 3단계 등급 |', '|---|---|---|---|---|---|---|---|']
f = lambda v: f'{v*100:.2f}%'; g = lambda v: f'{v*100:.1f}%'
rows = [('B0', '기준선', '기준', '')] + [(i, V.loc[i, 'name'], V.loc[i, 'kind'], V.loc[i].get('grade', V.loc[i].iloc[-1])) for i in REF]
for i, n, kd, gr in rows:
    r = D.loc[i]; L.append(f"| {i} | {n} | {kd} | {f(r.isr_irr)} / {g(r.isr_mdd)} | {f(r.fr_irr)} / {g(r.fr_mdd)} | {(r.fr_irr-B.fr_irr)*100:+.2f}%p / {(r.fr_mdd-B.fr_mdd)*100:+.1f}%p | {f(BM.loc[i,'irr'])} / {g(BM.loc[i,'mdd'])} | {gr} |")
open(os.path.join(O, 'pareto.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L)); print(V.columns.tolist())
