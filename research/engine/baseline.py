"""기준선 신호 — index.html v18.4 computeSeries 의 줄 단위 이식.
반환 dict: w(실효 TQQQ 래더 비중), wBase, regime, rsiW … (모두 길이 n 배열)
판정은 새 주 첫 거래일에 직전 거래일(전 주 마지막) 종가 지표로 — 원문과 같다.
"""
import math, datetime as dt
import numpy as np

DEFAULT_PARAMS = dict(rsiHi=70, matDays=360, matATH=98, maniaExt=28, confirmDays=16, stepOut=30, stepIn=10, dipStart=16, dipFull=30,
                      exitThrust=22, thrustIn=35, dipReWeeks=12, dipReDD=26, dipReThrust=15, targetVol=70, volDays=10, defGold=70,
                      schdFloor=10, rebBand=0)


def js_round2(x):
    """JS Math.round(x*100)/100 (0.5 는 +∞ 방향)"""
    return math.floor(x * 100 + 0.5) / 100


def wk_key(d):
    t = dt.date(int(d[:4]), int(d[5:7]), int(d[8:10]))
    return (t - dt.timedelta(days=t.weekday())).isoformat()


def indicators(q, vol_days):
    n = len(q)
    sma50 = np.full(n, np.nan); sma200 = np.full(n, np.nan)
    cs = np.cumsum(np.r_[0.0, q])
    for N, arr in ((50, sma50), (200, sma200)):
        for i in range(N - 1, n):
            # 원문 sma 는 매번 앞에서부터 더한다 — 부동소수 순서까지 맞추려고 같은 방식으로 합산
            s = 0.0
            for k in range(i - N + 1, i + 1): s += q[k]
            arr[i] = s / N
    ath = np.maximum.accumulate(q); dd = q / ath - 1
    ext200 = np.where(np.isnan(sma200), 0.0, q / np.where(np.isnan(sma200), 1, sma200) - 1)
    hi50 = np.empty(n); lo50 = np.empty(n)
    for i in range(n):
        h = q[i]; lo = q[i]
        for k in range(max(0, i - 49), i):
            if q[k] > h: h = q[k]
            if q[k] < lo: lo = q[k]
        hi50[i] = h; lo50[i] = min(lo, q[i])
    ddr50 = q / hi50 - 1
    VD = max(2, int(math.floor((vol_days or 20) + 0.5)))
    rvol = np.full(n, np.nan)
    for i in range(VD, n):
        m = 0.0
        for k in range(i - VD + 1, i + 1): m += (q[k] / q[k - 1] - 1)
        m /= VD
        v = 0.0
        for k in range(i - VD + 1, i + 1):
            rr = q[k] / q[k - 1] - 1; v += (rr - m) * (rr - m)
        v /= VD
        rvol[i] = math.sqrt(v) * math.sqrt(252)
    return dict(sma50=sma50, sma200=sma200, ath=ath, dd=dd, ext200=ext200, hi50=hi50, ddr50=ddr50, lo50=lo50, rvol=rvol)


def compute_series(dates, q, P=None, EX=None, step_gate=None):
    """연구용 확장(기본값이면 원문과 동일): P['exitBand'](%) — 이탈 카운터를 SMA200×(1−밴드) 아래 일수로;
    step_gate — 길이 n bool 배열, 판정일 j 에 False 면 비중 증액(stepIn·thrustIn) 보류"""
    P = dict(DEFAULT_PARAMS, **(P or {})); EX = EX or {}
    xb = 1 - (P.get('exitBand') or 0) / 100
    q = np.asarray(q, float); n = len(q)
    I = indicators(q, P['volDays'])
    sma50, sma200, ath, dd, ext200, ddr50, lo50, rvol = (I[k] for k in ('sma50', 'sma200', 'ath', 'dd', 'ext200', 'ddr50', 'lo50', 'rvol'))
    W = np.empty(n); WB = np.empty(n); REG = np.empty(n, int); ABOVE = np.zeros(n, int); BELOW = np.zeros(n, int)
    cur = 1.0; curEff = 1.0; on = True; sticky = False; tP = 0.0; tL = 1e18; above = 0; below = 0; eLow = 1e18; fast = False
    exitWk = 0; exitAth = 0.0
    curWk = None; prevClose = None; g = 0.0; l = 0.0; nWk = 0; rsiW = math.nan

    def trim_sig(j, qi):
        if EX.get(3): return False
        return ((not math.isnan(rsiW)) and rsiW >= P['rsiHi']) or (ABOVE[j] >= P['matDays'] and qi >= ath[j] * (P['matATH'] / 100))

    for i in range(n):
        if math.isnan(sma200[i]):
            W[i] = cur; WB[i] = cur; REG[i] = 2; continue
        above = above + 1 if q[i] >= sma200[i] else 0
        below = below + 1 if q[i] < sma200[i] * xb else 0
        ABOVE[i] = above; BELOW[i] = below
        wk = wk_key(dates[i])
        if curWk is None: curWk = wk
        if wk != curWk:
            j = i - 1; pc = q[j]
            # pushWeek
            if prevClose is not None:
                ch = pc - prevClose; up = max(ch, 0.0); dn = max(-ch, 0.0); nWk += 1
                if nWk <= 14: g += up / 14; l += dn / 14
                else: g = (g * 13 + up) / 14; l = (l * 13 + dn) / 14
                rsiW = (100.0 if l == 0 else 100 - 100 / (1 + g / l)) if nWk >= 14 else math.nan
            prevClose = pc
            if sticky:
                tP = max(tP, pc); tL = min(tL, pc)
                if pc >= tP * 0.97: sticky = False
                elif pc > sma200[j] * 1.01 and sma50[j] >= sma200[j] * 0.99: sticky = False
            elif (not EX.get(4)) and ext200[j] >= P['maniaExt'] / 100 and dd[j] >= -0.03:
                sticky = True; tP = pc; tL = pc; cur = 0.0
            if on and (not EX.get(6)) and BELOW[j] >= P['confirmDays']:
                on = False; eLow = lo50[j]; fast = False; exitWk = 0; exitAth = ath[j]
            elif not on:
                exitWk += 1; eLow = min(eLow, pc)
                shallow = (P['dipReWeeks'] > 0) and (exitWk < P['dipReWeeks']) and (eLow / exitAth - 1 > -P['dipReDD'] / 100)
                thrPct = P['dipReThrust'] if shallow else P['exitThrust']
                if pc > sma200[j] * 1.01 and sma50[j] >= sma200[j] * 0.99: on = True
                elif thrPct > 0 and pc >= eLow * (1 + thrPct / 100) and pc > sma50[j]:
                    on = True; below = 0; fast = True
            if sticky or not on:
                cur = 0.0; fast = False
            else:
                if trim_sig(j, pc):
                    cur = max(0.0, cur - P['stepOut'] / 100); fast = False
                elif step_gate is None or step_gate[j]:
                    cur = min(1.0, cur + (P['thrustIn'] if (fast and P['thrustIn'] > 0) else P['stepIn']) / 100)
                if cur >= 1: fast = False
                if P['dipStart'] > 0 and not EX.get(5):
                    cap = min(1.0, max(0.0, (P['dipFull'] + ddr50[j] * 100) / (P['dipFull'] - P['dipStart'])))
                    cur = min(cur, cap)
            cur = js_round2(cur)
            volCap = 1.0
            if (P['targetVol'] or 0) > 0 and (not math.isnan(rvol[j])) and rvol[j] > 0:
                volCap = min(1.0, (P['targetVol'] / 100) / (3 * rvol[j]))
            curEff = js_round2(min(cur, volCap))
            curWk = wk
        W[i] = curEff; WB[i] = cur
        trim_now = on and (not sticky) and trim_sig(i, q[i])
        dip_now = on and (not sticky) and (not EX.get(5)) and P['dipStart'] > 0 and ddr50[i] <= -P['dipStart'] / 100
        REG[i] = 4 if sticky else (6 if not on else (5 if dip_now else (3 if trim_now else (1 if cur < 1 else 2))))
    return dict(w=W, wBase=WB, regime=REG, **I)
