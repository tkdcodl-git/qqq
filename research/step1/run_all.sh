#!/usr/bin/env bash
# 1단계 데이터 정비 — 수집(선택) → CSV 변환 → 합성·대체지표 점검 → 통합 데이터셋 → 검증
# 사용: bash run_all.sh [--fetch]   (--fetch: Yahoo·FRED 에서 다시 받음. 네트워크 허용 필요)
set -euo pipefail
cd "$(dirname "$0")"; R=../../rawdata/step1
if [ "${1:-}" = "--fetch" ]; then python3 -I fetch_data.py; fi
[ -d $R/yahoo ] && python3 -I parse_yahoo.py $R/yahoo $R/yahoo_csv > out/parse_summary.txt || true
python3 -I synth_lev_check.py > out/synth_lev_check.md
python3 -I spread_grid.py     > out/spread_grid.md
python3 -I proxy_check.py 2>/dev/null > out/proxy_check.md
python3 -I build_dataset.py   > out/build_dataset.txt
python3 -I validate_dataset.py > out/validate_dataset.txt
python3 -I to_app_format.py $R/dataset_v2.csv $R/dataset_v2_appformat.csv
echo "완료 → research/step1/out/, rawdata/step1/dataset_v2.csv"
