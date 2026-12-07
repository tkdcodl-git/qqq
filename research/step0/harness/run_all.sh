#!/usr/bin/env bash
# 0단계 기준선 재현 — 앱(index.html) 엔진 원문을 그대로 추출해 rawdata 로 실행한다. 앱 파일은 수정하지 않는다.
# 필요: node 18+, python3(pandas, numpy). 사용: bash run_all.sh
set -euo pipefail
cd "$(dirname "$0")"; O=../out; mkdir -p $O
[ -d node_modules/acorn ] || npm i --silent
node extract.js ../../../index.html app_engine_extracted.js
node run_app.js '{}'                                                    > $O/A_default_tax.json
node run_app.js '{"taxOn":false,"harv":false}'                          > $O/B_default_notax.json
node run_app.js '{"init":0,"contrib":362,"cad":"monthly"}'              > $O/C_dca_tax.json
node run_app.js '{"init":0,"contrib":362,"cad":"monthly","taxOn":false,"harv":false}' > $O/D_dca_notax.json
node run_app.js '{"start":"2011-10-20","taxOn":false,"harv":false}'     > $O/E_real_notax.json
python3 make_fullprec.py
node run_app.js "{\"taxOn\":false,\"harv\":false,\"mdFile\":\"$(cd $O && pwd)/md_fullprec.csv\"}" > $O/B_fullprec.json
node run_app.js '{"taxOn":false,"harv":false,"goldFile":"defense_assets_provisional.csv"}' > $O/B_goldprov.json
cd $O
python3 ../harness/metrics.py A_default_tax.json B_default_notax.json C_dca_tax.json D_dca_notax.json E_real_notax.json B_fullprec.json B_goldprov.json 2>/dev/null > metrics.md
python3 ../harness/yearly.py B_default_notax.json 2>/dev/null > yearly_B.txt
python3 ../harness/crisis.py B_default_notax.json A_default_tax.json D_dca_notax.json 2>/dev/null > crisis.md
cd ../harness
node lookahead_test.js > $O/lookahead.txt
python3 data_check.py > $O/data_check.txt; python3 data_check2.py >> $O/data_check.txt; python3 data_check3.py >> $O/data_check.txt
python3 synth_check.py > $O/synth_check.txt
echo "완료 → research/step0/out/"
