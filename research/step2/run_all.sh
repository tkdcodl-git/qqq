#!/usr/bin/env bash
# 2단계 전체 재현: 엔진 검증 → 기준선 진단 → 후보 탐색(IS) → 압축 점검 → 연도별 → 종목 구성 탐색 → 후보 등록부 점검
# 필요: node 18+(0단계 하네스), python3(numpy, pandas). 사용: bash research/step2/run_all.sh
set -euo pipefail
cd "$(dirname "$0")"; mkdir -p out
[ -f ../step0/harness/app_engine_extracted.js ] || (cd ../step0/harness && ([ -d node_modules/acorn ] || npm i --silent) && node extract.js ../../../index.html app_engine_extracted.js)
python3 -I verify_engine.py
python3 -I diag_baseline.py > out/diag_baseline.md
rm -f out/selected.json; python3 -I explore.py
python3 -I make_summary.py > /dev/null
python3 -I shortlist.py > out/shortlist.md
python3 -I yearly_is.py > out/yearly_is.md
# 2-5 종목 구성 자유화 (원천 재수집은 python3 -I fetch_more.py → ../step1/parse_yahoo.py, 네트워크 필요)
python3 -I build_assets_ext.py > /dev/null
python3 -I explore_assets.py > /dev/null
python3 -I check_candidates.py > out/candidates_check.md
echo "완료 → research/step2/out/"
