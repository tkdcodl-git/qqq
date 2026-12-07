"""A: 단일 항목 선별 — 학습 경로 200개(씨앗 9000000+k) × 변형 90개 + 실제 역사 전체.
사용: python3 -I screen.py → out/train_paths.csv, out/actual.csv"""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from multiprocessing import Pool
from tune_common import *

V = variants()


def init():
    BT.init()


def job(k):
    rows = path_eval(TRAIN_SEED + k, V)
    for r in rows: r['path'] = k
    return rows


def actual_job(i):
    c = Ctx(); nm, ov = V[i]
    s = run_ov(c, ov, FULL_START); a = run_ov(c, ov, IS_START, IS_END); o = run_ov(c, ov, OOS_A)
    return dict(name=nm, irr=s['irr'], mdd=s['mdd'], cagr=s['cagr'], calmar=s['calmar'],
                is_irr=a['irr'], is_mdd=a['mdd'], is_calmar=a['calmar'], oos_irr=o['irr'], oos_mdd=o['mdd'], oos_calmar=o['calmar'])


if __name__ == '__main__':
    t = time.time()
    with Pool(4) as pool:
        pd.DataFrame(pool.map(actual_job, range(len(V)))).to_csv(os.path.join(OUT6, 'actual.csv'), index=False)
    print('실제 역사', time.time() - t, flush=True)
    with Pool(4, initializer=init) as pool:
        rows = []
        for i, rr in enumerate(pool.imap_unordered(job, range(NTRAIN))):
            rows += rr
            if i % 20 == 19: print(i + 1, '경로', round(time.time() - t), flush=True)
    pd.DataFrame(rows).to_csv(os.path.join(OUT6, 'train_paths.csv'), index=False)
    print('완료', time.time() - t)
