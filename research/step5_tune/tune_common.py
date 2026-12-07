"""설정값 최적화 공통: 앱 설정(파라미터 19개 + 단계 끄기) → 시뮬레이션 사양."""
import os, sys
S6 = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(S6, '..', 'step3'))
from common3 import *                                   # noqa
from engine.baseline import compute_series, DEFAULT_PARAMS
import bootstrap as BT
OUT6 = os.path.join(S6, 'out'); os.makedirs(OUT6, exist_ok=True)
FULL_START = IS_START
TRAIN_SEED = 9000000; NTRAIN = 200

GRID = {'rsiHi': [60, 65, 75, 80, 90], 'matDays': [240, 300, 420, 500], 'matATH': [95, 97, 99, 100], 'maniaExt': [20, 24, 32, 40],
        'confirmDays': [8, 12, 20, 25, 30], 'stepOut': [15, 20, 40, 50], 'stepIn': [5, 8, 15, 20], 'dipStart': [0, 10, 13, 19, 22],
        'dipFull': [22, 26, 35, 40], 'exitThrust': [0, 15, 18, 26, 30], 'thrustIn': [20, 25, 45, 60], 'dipReWeeks': [0, 6, 9, 16, 20],
        'dipReDD': [18, 22, 30, 35], 'dipReThrust': [10, 12, 18, 22], 'targetVol': [0, 50, 60, 80, 90, 100], 'volDays': [5, 15, 20, 30],
        'defGold': [0, 30, 50, 85, 100], 'schdFloor': [0, 5, 15, 20, 30], 'rebBand': [3, 5, 10, 20]}
EXS = {3: '과열 끔', 4: '광기 끔', 5: '급락 끔', 6: '이탈 끔'}
LABEL = {'rsiHi': '과열 트림 ① 주간 RSI', 'matDays': '과열 트림 ② 성숙 천장 기간', 'matATH': '과열 트림 ② 성숙 천장 고점권', 'stepOut': '트림 속도',
         'maniaExt': '광기 이격', 'confirmDays': '추세 이탈 확인', 'stepIn': '복귀 속도', 'dipStart': '급락 거버너 시작', 'dipFull': '급락 거버너 전량',
         'exitThrust': '이탈 회복 ② 추력', 'thrustIn': '추력 복귀 속도', 'dipReWeeks': '얕은급락 판정 주수', 'dipReDD': '얕은급락 판정 낙폭',
         'dipReThrust': '얕은급락 추력', 'targetVol': '변동성 상한', 'volDays': '변동성 측정 일수', 'defGold': '방어자산 내 GLD 비율',
         'schdFloor': 'SCHD 바닥 비중', 'rebBand': '리밸런싱 밴드'}


def variants():
    """[(이름, 설정 덮어쓰기 dict)] — 첫 행은 기본"""
    V = [('기본', {})]
    for k, vals in GRID.items():
        for v in vals: V.append((f'{k}={v}', {k: v}))
    for e, n in EXS.items(): V.append((n, {'EX': {e: 1}}))
    return V


def apply_band(w, i0, band):
    """앱 rebBand: TQQQ 목표 비중이 마지막 체결 비중과 band 이상 다를 때만 반영"""
    if band <= 0: return w
    w2 = np.array(w, float).copy(); last = w2[i0]
    for i in range(i0 + 1, len(w2)):
        x = w[i]
        if abs(x - last) >= band - 1e-9 and x != last: last = x
        w2[i] = last
    return w2


def spec(c, ov, start):
    """ov: 설정 덮어쓰기(앱 파라미터 키 + 'EX') → run_spec 사양"""
    P = dict(DEFAULT_PARAMS); EX = {}
    for k, v in ov.items():
        if k == 'EX': EX = dict(v)
        else: P[k] = v
    w = compute_series(c.m.dates, c.m.qqq, P, EX)['w']
    if P['rebBand']:
        i0 = next(i for i, d in enumerate(c.m.dates) if d >= start); w = apply_band(w, i0, P['rebBand'] / 100)
    g = P['defGold'] / 100; dfn = {a: x for a, x in (('GLD', g), ('SGOV', 1 - g)) if x > 0}
    return dict(w=w, defense=dfn, floor=('SCHD', P['schdFloor'] / 100))


def run_ov(c, ov, start, end=None):
    return run_spec(c, spec(c, ov, start), start, end)


def merge(*ovs):
    out = {}
    for o in ovs:
        for k, v in o.items():
            if k == 'EX': out['EX'] = {**out.get('EX', {}), **v}
            else: out[k] = v
    return out


def valid(ov):
    P = dict(DEFAULT_PARAMS, **{k: v for k, v in ov.items() if k != 'EX'})
    return P['dipStart'] == 0 or P['dipStart'] < P['dipFull']


# ---------- 부트스트랩 경로 ----------
def path_ctx(seed):
    rng = np.random.default_rng(seed); src = BT.sample_src(rng, len(BT.M0.dates))
    c = BT.ctx_noext(BT.make_market(src)); return c, c.m.dates[BT.WARM]


def path_eval(seed, ovs):
    c, st = path_ctx(seed); out = []
    for nm, ov in ovs:
        s = run_ov(c, ov, st); out.append(dict(name=nm, irr=s['irr'], mdd=s['mdd'], cagr=s['cagr'], calmar=s['calmar']))
    return out
