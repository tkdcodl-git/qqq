#!/usr/bin/env bash
# 3단계 전체 재실행 (약 15분, 4코어). 판정 기준은 판정기준.md (OOS 계산 전 커밋).
set -euo pipefail
cd "$(dirname "$0")"
python3 -I oos.py > /dev/null            # 3-1 OOS (2015 신규 시작 · 전체 실행 구간)
python3 -I grid_full.py > out/grid_full.log   # 가족 격자 전체기간 재실행 (워크포워드·민감도 재료)
python3 -I walkforward.py > /dev/null    # 3-2 워크포워드
python3 -I sensitivity.py > /dev/null    # 3-3 민감도 + 히트맵
python3 -I crisis_rolling.py > /dev/null # 3-4 위기 구간 · 3-5 롤링
python3 -I bootstrap.py 500 > out/bootstrap.log   # 3-6 블록 부트스트랩 (약 12분)
python3 -I env_oos.py > /dev/null        # OOS 해석용 자산 환경
python3 -I verdict.py                    # 3-7 종합 판정
