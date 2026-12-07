"""설정 변형 89개: 실제 역사 ΔCalmar vs 학습 경로 ΔCalmar 중앙값 (설명용)."""
import os
import numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
H = os.path.dirname(os.path.abspath(__file__)); O = os.path.join(H, 'out'); os.makedirs(os.path.join(O, 'fig'), exist_ok=True)
plt.rcParams['font.family'] = 'WenQuanYi Zen Hei'; plt.rcParams['axes.unicode_minus'] = False
S = pd.read_csv(os.path.join(O, 'screen.csv')).set_index('name'); A = pd.read_csv(os.path.join(O, 'actual.csv')).set_index('name')
S['act'] = A.calmar.loc[S.index] - A.loc['기본', 'calmar']
S = S[S.index != '이탈 끔']          # 축 범위를 망가뜨리는 극단값 1개 제외(본문 표에 있음)
fig, ax = plt.subplots(figsize=(8.6, 5.6))
ax.axhline(0, color='#c2c2c2', lw=1); ax.axvline(0, color='#c2c2c2', lw=1)
o = S[~S['pass']]; p = S[S['pass']]
ax.scatter(o.act, o.dcal, s=22, color='#94c4f8', edgecolor='white', lw=.5, label='탈락 변형')
ax.scatter(p.act, p.dcal, s=46, color='#1757ac', edgecolor='white', lw=.6, label='선별 통과 (①②③)', zorder=3)
for n in ['confirmDays=30', 'targetVol=60', 'targetVol=50', 'schdFloor=20', 'schdFloor=30', '과열 끔', 'defGold=100', 'stepIn=8', 'targetVol=0', 'rsiHi=60']:
    if n in S.index:
        r = S.loc[n]; ax.annotate(n, (r.act, r.dcal), xytext=(5, 3), textcoords='offset points', fontsize=8, color='#b52a2b' if n == 'confirmDays=30' else '#191919')
ax.set_xlabel('실제 역사 1999~2026 Calmar 차이 (변형 - 기본)', fontsize=9, color='#666666')
ax.set_ylabel('학습 경로 200개 Calmar 차이 중앙값', fontsize=9, color='#666666')
ax.set_title('실제 역사에서 좋아 보이는 설정과 다른 역사에서도 좋은 설정은 다르다', loc='left', fontsize=11, color='#191919')
for sp in ('top', 'right'): ax.spines[sp].set_visible(False)
for sp in ('left', 'bottom'): ax.spines[sp].set_color('#c2c2c2')
ax.tick_params(colors='#666666', labelsize=8.5, length=0); ax.grid(color='#efefef', lw=.8); ax.set_axisbelow(True)
ax.legend(frameon=False, fontsize=8.5, loc='lower left', labelcolor='#666666')
fig.tight_layout(); fig.savefig(os.path.join(O, 'fig', 'tune_scatter.png'), dpi=170, facecolor='white'); plt.close(fig)
