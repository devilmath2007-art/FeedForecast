import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import path from 'node:path';

// Deterministic DOM/fetch boundary tests; no browser, analysis or model execution.
class Node {
 constructor(tag='div'){this.tagName=tag;this.children=[];this.attrs={};this.listeners={};this.value='';this.disabled=false;this.classList={add(){}};}
 set textContent(s){this.text=String(s);this.children=[];}
 get textContent(){return (this.text||'')+this.children.map(c=>c.textContent||'').join('');}
 append(...nodes){this.children.push(...nodes);}
 replaceChildren(...nodes){this.text='';this.children=nodes;if(this.tagName==='select')this.value=nodes[0]?.value||'';}
 setAttribute(k,v){this.attrs[k]=v;}
 removeAttribute(k){delete this.attrs[k];if(k==='href')delete this.href;}
 addEventListener(k,f){this.listeners[k]=f;}
 after(){}
}
const nodes=new Map();
const document={createElement:t=>new Node(t),getElementById(id){if(!nodes.has(id)){const n=new Node(/(?:dataset|source|left|right|left-table|right-table)$/.test(id)?'select':'div');n.id=id;nodes.set(id,n);}return nodes.get(id);}};
let route=()=>({rows:[],columns:[],total:0,page_size:20,title:'test',note:'source'});
const context=vm.createContext({document,URLSearchParams,Intl,performance,setInterval,clearInterval,console,fetch:async url=>{
 const result=await route(url);return {ok:!result.httpError,status:result.httpError||200,json:async()=>result};
}});
const modules=new Map(),root=path.resolve('web/static/js');
async function module(file){file=file.split('?')[0];if(modules.has(file))return modules.get(file);let source;
 if(file.endsWith('/components/graph.js'))source='export function plotGraph(){return document.createElement("svg");} export function forecastGraph(){return document.createElement("svg");}';
 else source=fs.readFileSync(file,'utf8');
 const m=new vm.SourceTextModule(source,{context,identifier:file});modules.set(file,m);
 await m.link(spec=>module(path.resolve(path.dirname(file),spec)));return m;
}

const execution=await module(path.join(root,'execution.js'));await execution.evaluate();const e=Object.create(execution.namespace.Execution.prototype),el=id=>document.getElementById(id);
Object.defineProperty(Node.prototype,'options',{get(){return this.children;}});
const checked=[];document.querySelectorAll=selector=>selector.includes('execution-operation')?checked:[];
e.config={filters:{businesses:[{business_id:'1'}],products:[{business_id:'1',product_id:'1'}],farms:[{business_id:'1',farm_id:'4'}]}};e.busy=false;e.current='M07';e.filters=()=>{};e.inventorySupport=()=>{};
for(const id of ['execution-business','execution-product','execution-farm','execution-forecast-input'])el(id).tagName='select';
const tests=[];async function test(name,f){await f();tests.push(name);console.log('PASS',name);}
await test('U13 importing applied compound scope preserves string identifiers and never submits',()=>{let requests=0;route=()=>requests++;e.importScope({label:'applied',scope:{business_id:'1',product_id:'1',farm_id:'4',forecast_base_date:'2026-11-21'}});assert.equal(el('execution-business').value,'1');assert.equal(el('execution-farm').value,'4');assert.equal(el('execution-base').value,'2026-11-21');assert.match(el('execution-preview').textContent,/部分|부분/);assert.equal(requests,0);});
await test('U13 invalid ownership and missing applied result cannot overwrite valid execution scope',()=>{e.config.filters.farms.push({business_id:'2',farm_id:'5'});assert.throws(()=>e.importScope({scope:{product_id:'1',farm_id:'5'}}),/소속/);assert.equal(el('execution-farm').value,'4');assert.throws(()=>e.importScope(null),/마지막 적용/);});
await test('U13 importing all scope clears previous partial selection',()=>{e.importScope({label:'all',scope:{}});assert.equal(el('execution-business').value,'');assert.equal(el('execution-product').value,'');assert.equal(el('execution-farm').value,'');assert.match(el('execution-preview').textContent,/전체/);});
await test('U04 duplicate submit while disconnected does not POST',async()=>{let requests=0;route=()=>requests++;e.busy=true;await e.submit(true);assert.equal(requests,0);assert.throws(()=>e.importScope({scope:{}}),/복구/);});
await test('U13 research import requires a supported model and preserves an explicit origin, without training',()=>{e.busy=false;e.researchOptions={model_sources:{RF:'research55_001'}};assert.throws(()=>e.importScope({scope:{},researchModel:'UNKNOWN',researchOrigin:'2026-01-01'}),/연구 평가/);e.importScope({scope:{},researchModel:'RF',researchOrigin:'2026-01-01'});assert.equal(el('execution-research-model').value,'RF');assert.equal(el('execution-research-origin').value,'2026-01-01');});
console.log(JSON.stringify({passed:tests.length,tests}));
