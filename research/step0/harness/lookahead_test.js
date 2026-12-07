// 미래 데이터 차단 테스트: 데이터를 k 에서 잘라 계산한 w[0..k] == 전체로 계산한 w[0..k] 인가?
const fs=require('fs'), vm=require('vm');
const R=require('path').join(__dirname,'..','..','..','rawdata')+'/';
const csv=f=>{const L=fs.readFileSync(R+f,'utf8').trim().split(/\r?\n/),h=L[0].split(',');return L.slice(1).map(l=>{const v=l.split(','),o={};h.forEach((k,i)=>o[k]=v[i]);return o;});};
const md=csv('market_data_full_synth.csv'), g=new Map(csv('defense_assets.csv').map(r=>[r.date,+r.gold]));
const rows=md.map(r=>({date:r.date,qqq:+r.qqq,qld:+r.qld,tqqq:+r.tqqq,schd:+r.schd,gold:g.get(r.date),synthetic:r.synthetic==='true'}));
const ctx=vm.createContext({console,Math,Date,JSON,Object,Array,Set,Map,isFinite,isNaN,parseFloat,Number,String,document:{getElementById:()=>null},window:{}});
vm.runInContext(fs.readFileSync(__dirname+'/app_engine_extracted.js','utf8'),ctx);
ctx.rows=rows;
const sani=vm.runInContext('sanitizeRows(rows.map(r=>({...r}))).length',ctx);
console.log('sanitizeRows 제거 행:', rows.length-sani);
vm.runInContext('FULL=computeSeries(rows.map(r=>({...r})),DEFAULT_STRAT.params,DEFAULT_STRAT.ex)',ctx);
let bad=0, tested=0, badReg=0;
for(let k=250;k<rows.length;k+=37){
  ctx.k=k;
  const r=vm.runInContext('(()=>{const T=computeSeries(rows.slice(0,k+1).map(r=>({...r})),DEFAULT_STRAT.params,DEFAULT_STRAT.ex); let dw=0,dr=0; for(let i=0;i<=k;i++){ if(T[i].w!==FULL[i].w) dw++; if(T[i].regime!==FULL[i].regime) dr++; } return [dw,dr];})()',ctx);
  tested++; if(r[0]) bad++; if(r[1]) badReg++;
}
console.log(`절단 지점 ${tested}곳 검사: w 불일치 ${bad}곳, regime 불일치 ${badReg}곳`);
// 당일 정보 사용 여부: 마지막 날 가격만 크게 바꿔도 그날 w 가 그대로인가?
let sameDay=0, n=0;
for(let k=300;k<rows.length;k+=53){
  ctx.k=k;
  const r=vm.runInContext('(()=>{const a=rows.slice(0,k+1).map(r=>({...r})); const b=a.map(r=>({...r})); b[k].qqq*=0.7; const A=computeSeries(a,DEFAULT_STRAT.params,DEFAULT_STRAT.ex), B=computeSeries(b,DEFAULT_STRAT.params,DEFAULT_STRAT.ex); return A[k].w===B[k].w;})()',ctx);
  n++; if(r) sameDay++;
}
console.log(`당일 QQQ 종가를 -30% 바꿔도 당일 w 동일: ${sameDay}/${n}`);
