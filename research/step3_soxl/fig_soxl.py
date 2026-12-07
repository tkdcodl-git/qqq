"""IS(1999~2014) vs OOS(2015~2026, 사후) — SOXL 구성 84개의 MDD·IRR 산점도. 판정에 쓰지 않는 설명용 그림."""
import os, json
import numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__)); O = os.path.join(HERE, 'out')
plt.rcParams['font.family'] = 'WenQuanYi Zen Hei'; plt.rcParams['axes.unicode_minus'] = False
G = pd.read_csv(os.path.join(O, 'is_grid.csv')); A = pd.read_csv(os.path.join(O, 'oos_all_hindsight.csv'))
V = json.load(open(os.path.join(O, 'verify.json'))); S = json.load(open(os.path.join(O, 'selected.json')))['X-B']
b_is = G.iloc[0]; G = G[G.s > 0]
COL = {0.25: '#94c4f8', 0.5: '#4a9bee', 0.75: '#1c6cc8', 1.0: '#0e3d7e'}
fig, axs = plt.subplots(1, 2, figsize=(11, 4.8), sharey=False)
for ax, df, xi, yi, bx, by, ttl in ((axs[0], G, 'mdd', 'irr', b_is.mdd, b_is.irr, 'IS 1999~2014 (선정에 쓴 구간)'),
                                    (axs[1], A, 'oos_mdd', 'oos_irr', V['oos']['b_mdd'], V['oos']['b_irr'], 'OOS 2015~2026 (사후 확인, 판정 외)')):
    for s, cl in COL.items():
        x = df[df.s == s]; ax.scatter(x[xi] * 100, x[yi] * 100, s=26, color=cl, edgecolor='white', linewidth=0.6, label=f'SOXL {int(s*100)}%', zorder=2)
    ax.axvline(bx * 100, color='#c2c2c2', lw=1, zorder=1); ax.axhline(by * 100, color='#c2c2c2', lw=1, zorder=1)
    ax.scatter([bx * 100], [by * 100], marker='D', s=48, color='#191919', zorder=4)
    ax.annotate('기준선', (bx * 100, by * 100), xytext=(6, -12), textcoords='offset points', fontsize=8.5, color='#191919')
    xb = df[(df.s == S['s']) & (df['방어'] == S['d']) & (df['바닥'] == S['f'])].iloc[0]
    ax.scatter([xb[xi] * 100], [xb[yi] * 100], s=110, facecolor='none', edgecolor='#b52a2b', linewidth=1.6, zorder=5)
    ax.annotate('X-B', (xb[xi] * 100, xb[yi] * 100), xytext=(7, 4), textcoords='offset points', fontsize=8.5, color='#b52a2b')
    ax.set_title(ttl, loc='left', fontsize=10.5, color='#191919')
    ax.set_xlabel('MDD (%) · 오른쪽일수록 얕음', fontsize=9, color='#666666'); ax.set_ylabel('IRR (%)', fontsize=9, color='#666666')
    for sp in ('top', 'right'): ax.spines[sp].set_visible(False)
    for sp in ('left', 'bottom'): ax.spines[sp].set_color('#c2c2c2')
    ax.tick_params(colors='#666666', labelsize=8.5, length=0); ax.grid(color='#efefef', lw=0.8); ax.set_axisbelow(True)
axs[1].legend(frameon=False, fontsize=8.5, loc='lower left', labelcolor='#666666')
fig.suptitle('SOXL 구성 84개: IS에서 좋던 구성이 OOS에서는 나쁨 (회색선 = 기준선, 오른쪽 위 사분면 = 기준선 지배)', x=0.01, ha='left', fontsize=11, color='#191919')
fig.tight_layout(); fig.savefig(os.path.join(O, 'fig', 'soxl_is_oos.png'), dpi=170, facecolor='white'); plt.close(fig)
