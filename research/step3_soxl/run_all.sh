#!/bin/bash
# SOXL 추가 검토 전체 재실행 (순서 고정). 네트워크 필요: fetch_soxl.py
set -e
cd "$(dirname "$0")"
python3 -I fetch_soxl.py
python3 -I build_soxl.py
python3 -I is_select.py      # IS 전용 선정 (OOS 계산 없음)
python3 -I verify.py         # 기준 1~4 + 사후 참고표
python3 -I boot_soxl.py 500  # 기준 5 (3단계 out/bootstrap_paths.csv 필요)
python3 -I fig_soxl.py
