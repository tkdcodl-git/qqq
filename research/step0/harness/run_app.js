// 앱 원문 엔진(app_engine_extracted.js)을 vm 에서 그대로 실행한다. DOM 은 입력값만 돌려주는 스텁.
// 사용: node run_app.js '<json 옵션>' > out.json
//   옵션: start,end,fee(%),init,contrib,cad(weekly|monthly|daily),taxOn,harv,div(%),params{},ex{},goldFile,noGold
const fs = require('fs'), vm = require('vm'), path = require('path');
const R = path.join(__dirname, '..', '..', '..', 'rawdata') + '/';
const opt = Object.assign({ fee: 0.1, init: 100000, contrib: 250, cad: 'weekly', taxOn: true, harv: true, div: 15.4,
  params: {}, ex: {}, goldFile: 'defense_assets.csv', bms: ['QQQ', 'QLD', 'TQQQ', 'GLD'] }, JSON.parse(process.argv[2] || '{}'));

function csvAbs(p) { const L = fs.readFileSync(p, 'utf8').trim().split(/\r?\n/), h = L[0].split(','); return L.slice(1).map(l => { const v = l.split(','), o = {}; h.forEach((k, i) => o[k] = v[i]); return o; }); }
function csv(f) {
  const L = fs.readFileSync(R + f, 'utf8').trim().split(/\r?\n/), h = L[0].split(',');
  return L.slice(1).map(l => { const v = l.split(','), o = {}; h.forEach((k, i) => o[k] = v[i]); return o; });
}
// market_data 행 모양으로 조립: date, qqq, qld, tqqq, schd, gold, synthetic  (fx·cash 열 없음 → 앱 폴백 1380 / 내장 현금지수)
const md = opt.mdFile ? csvAbs(opt.mdFile) : csv('market_data_full_synth.csv');
const gold = new Map(opt.noGold ? [] : csv(opt.goldFile).map(r => [r.date, +r.gold]));
const rows = md.map(r => ({ date: r.date, qqq: +r.qqq, qld: +r.qld, tqqq: +r.tqqq, schd: +r.schd,
  gold: r.gold != null && r.gold !== '' ? +r.gold : (gold.has(r.date) ? gold.get(r.date) : null), synthetic: r.synthetic === 'true',
  ...(r.fx != null && r.fx !== '' ? { fx: +r.fx } : {}), ...(r.cash != null && r.cash !== '' ? { cash: +r.cash } : {}) }));   // 새 데이터셋: gold·fx·cash 열이 있으면 그대로

// DOM 스텁: 백테스트 탭 입력칸 + 전략 샌드박스 입력칸
const P = {};
const el = {};
const doc = { getElementById: id => el[id] || null };
const ctx = vm.createContext({ document: doc, window: {}, console, flash: m => { throw new Error('flash: ' + m); },
  renderBtResults: () => {}, Math, Date, JSON, Object, Array, Set, Map, isFinite, isNaN, parseFloat, Number, String });
vm.runInContext(fs.readFileSync(path.join(__dirname, 'app_engine_extracted.js'), 'utf8'), ctx, { filename: 'app_engine_extracted.js' });

// 전략 파라미터: 앱 기본값(DEFAULT_STRAT) 위에 옵션 덮어쓰기
const defP = vm.runInContext('DEFAULT_STRAT.params', ctx);
for (const k in defP) el['p_bt_' + k] = { value: String(opt.params[k] != null ? opt.params[k] : defP[k]) };
for (const reg of [3, 4, 5, 6]) el['ex_bt_' + reg] = { checked: !opt.ex[reg] };
ctx.__rows = rows; ctx.__opt = opt;
vm.runInContext(`
  TAXCFG = {exempt:2500000, rate:22, fee:__opt.fee, on:__opt.taxOn, harv:__opt.harv, div:__opt.div};
  RAW_MD = attachCash(synthesizeMissing(sanitizeRows(__rows.map(r=>({...r})))));   // init(): attachCash(synthesizeMissing(getMarketData()))
  SERIES = computeSeries(RAW_MD, DEFAULT_STRAT.params, DEFAULT_STRAT.ex);
`, ctx);
const SER = vm.runInContext('SERIES', ctx);
if (opt.dumpMd) {   // 검증용: 앱이 실제로 쓰는 시장데이터(정제·합성·현금 부착 후)를 CSV 로
  const M = vm.runInContext('RAW_MD', ctx), f = v => (v == null || (typeof v === 'number' && isNaN(v))) ? '' : String(v);
  fs.writeFileSync(opt.dumpMd, 'date,qqq,qld,tqqq,schd,gold,fx,cash,synthetic\n' + M.map(r => [r.date, r.qqq, r.qld, r.tqqq, r.schd, r.gold, r.fx, r.cash, r.synth ? 'true' : 'false'].map(f).join(',')).join('\n') + '\n');
}
// initBtDefaults(): 시작 = SERIES[200].date, 종료 = 마지막
el.bt_start = { value: opt.start || SER[Math.min(200, SER.length - 1)].date };
el.bt_end = { value: opt.end || SER[SER.length - 1].date };
el.bt_fee = { value: String(opt.fee) };
el.bt_init = { value: String(opt.init) };
el.bt_contrib = { value: String(opt.contrib) };
el.bt_cad = { value: opt.cad };
for (const k of ['QQQ', 'QLD', 'TQQQ', 'GLD']) el['bt_bm_' + k] = { checked: opt.bms.includes(k) };
vm.runInContext('runBacktest()', ctx);
const B = vm.runInContext('BT_RES', ctx);
const res = {
  appVersion: vm.runInContext('APP_VERSION', ctx), opt, start: B.days[0].date, end: B.days[B.days.length - 1].date,
  final: B.final, invested: B.invested, irr: B.irr, mddApp: B.mdd, rebals: B.rebals, harvests: B.hv, taxUSD: B.tax,
  div: B.div, bm: B.bm, bmMdd: B.bmMdd, warns: B.warns,
  days: B.days.map(d => [d.date, d.val, d.invested, d.regime, d.bm.QQQ, d.bm.QLD, d.bm.TQQQ, d.bm.GLD]),
  w: B.s.map(r => [r.date, r.w, r.wBase, r.regime, r.synth ? 1 : 0]),
};
process.stdout.write(JSON.stringify(res));
