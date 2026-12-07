// index.html 의 메인 <script> 에서 백테스트에 필요한 최상위 선언만 "원문 그대로" 뽑아 app_engine_extracted.js 로 저장한다.
// 앱 코드는 한 글자도 바꾸지 않는다(문자열 슬라이스만).
const fs = require('fs');
const acorn = require('acorn');
const html = fs.readFileSync(process.argv[2], 'utf8');
// 가장 긴 인라인 <script> 블록 = 메인 앱 스크립트
const re = /<script>([\s\S]*?)<\/script>/g;
let m, main = '';
while ((m = re.exec(html))) if (m[1].length > main.length) main = m[1];
const ast = acorn.parse(main, { ecmaVersion: 'latest', sourceType: 'script' });
const want = new Set([
  'sma', 'computeSeries', 'wkKey', 'xirr', 'FFR_Y', 'SCHD_ANCH', 'synthesizeMissing', 'sanitizeRows',
  'DEFAULT_STRAT', 'PARAM_DEF', 'STRAT', 'TAXCFG', 'FXNOW',
  'SCHD_FALLBACK', 'schdPx', 'GOLD_FALLBACK', 'goldPx', 'CASH_FALLBACK', 'CASH_M0', 'CASH_MV',
  'cashIndexAt', 'attachCash', 'cashPx', 'defGoldFrac', 'schdFloorFrac', 'SCHD_DIVS', 'schdDivOn',
  'numv', 'collectStrat', 'runBacktest', 'SERIES', 'BT_RES', 'APP_VERSION'
]);
const names = n => {
  if (n.type === 'FunctionDeclaration') return [n.id.name];
  if (n.type === 'VariableDeclaration') return n.declarations.map(d => d.id && d.id.name).filter(Boolean);
  return [];
};
const out = [], found = new Set();
for (const n of ast.body) {
  const ns = names(n);
  if (ns.some(x => want.has(x))) { out.push(main.slice(n.start, n.end)); ns.forEach(x => found.add(x)); }
}
const missing = [...want].filter(x => !found.has(x));
if (missing.length) { console.error('누락:', missing); process.exit(1); }
fs.writeFileSync(process.argv[3], out.join('\n\n') + '\n');
console.log('추출 완료:', out.length, '개 선언,', found.size, '개 이름 →', process.argv[3]);
