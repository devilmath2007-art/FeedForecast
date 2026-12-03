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
 if(file.endsWith('/components/graph.js'))source='export function plotGraph(){return document.createElement("svg");}';
 else source=fs.readFileSync(file,'utf8');
 const m=new vm.SourceTextModule(source,{context,identifier:file});modules.set(file,m);
 await m.link(spec=>module(path.resolve(path.dirname(file),spec)));return m;
}

Object.defineProperty(Node.prototype,'options',{get(){return this.children;}});
Object.defineProperty(Node.prototype,'selectedIndex',{set(i){this.value=this.children[i]?.value||'';}});
const basic=await module(path.join(root,'basic.js'));await basic.evaluate();
const inventory=await module(path.join(root,'inventory.js'));await inventory.evaluate();
const b=Object.create(basic.namespace.BasicPages.prototype),v=Object.create(inventory.namespace.InventoryPages.prototype);
const el=id=>document.getElementById(id), tests=[];
async function test(name,f){await f();tests.push(name);console.log('PASS',name);}
function choices(id,values,selected=values[0]){const e=el(id);e.tagName='select';e.replaceChildren(...values.map(value=>Object.assign(new Node('option'),{value})));e.value=selected;}
b.config={filters:{products:[{business_id:'1',product_id:'1',product_name:'p1'},{business_id:'1',product_id:'2',product_name:'p2'}],farms:[{business_id:'1',farm_id:'1',farm_name:'f1'}]},datasets:[]};b.table={reset(){}};
const ids=['basic_farm_statistics','basic_herd_monthly','basic_herd_mean','basic_weekday','basic_regression_saved','basic_trained_coefficients','supplement56_herd','supplement56_profiles','supplement56_availability','supplement56_training','basic_moving_average','basic_product_correlation'];
b.config.datasets=ids.map(id=>({id,filter_support:id==='basic_weekday'?['business_id','product_id']:['business_id','product_id','farm_id'],date_column:null}));
choices('basic-dataset',ids);choices('basic-plot-kind',['moving','correlation','farm-cycle','consumption','herd-regression','herd-time','weekday','none']);choices('basic-business',['','1']);choices('basic-product',['','1','2']);choices('basic-farm',['','1']);choices('basic-other-product',['1','2']);
await test('U03 entry/reset/plot normalization selects required product and comparison',()=>{
 for(const kind of ['moving','correlation']){el('basic-plot-kind').value=kind;el('basic-product').value='';el('basic-business').value='';b.normalizeConditions('plot');assert.equal(el('basic-product').value,'1');assert.equal(el('basic-business').value,'1');assert.equal(el('basic-other-product').value,'2');assert.equal(el('basic-dataset').value,kind==='moving'?'basic_moving_average':'basic_product_correlation');}
});
await test('U15 all farm tables return to a compatible kind and restore supported filters',()=>{
 for(const id of ids.slice(0,10)){el('basic-dataset').value=id;b.normalizeConditions('dataset');assert.equal(el('basic-dataset').value,id);el('basic-dataset').value='basic_farm_statistics';b.normalizeConditions('dataset');assert.ok(['farm-cycle','consumption','herd-regression'].includes(el('basic-plot-kind').value));assert.equal(el('basic-farm').disabled,false);}
 el('basic-dataset').value='basic_weekday';b.normalizeConditions('dataset');assert.equal(el('basic-plot-kind').value,'weekday');assert.equal(el('basic-farm').disabled,true);assert.equal(b.params().has('farm_id'),false);
});
await test('U15 compatible farm plot selection is retained and fixed research stays none',()=>{
 el('basic-dataset').value='basic_farm_statistics';el('basic-plot-kind').value='consumption';b.normalizeConditions('dataset');assert.equal(el('basic-plot-kind').value,'consumption');el('basic-dataset').value='basic_regression_saved';b.normalizeConditions('dataset');assert.equal(el('basic-plot-kind').value,'none');
});
const labels={BASE:'base',RECEIPT_DELAY_1D:'delay',NO_FUTURE_RECEIPTS:'none'};
choices('inventory-scenario',Object.keys(labels),'RECEIPT_DELAY_1D');v.query={current:t=>t===1};route=url=>url.endsWith('/scenarios')?{scenarios:labels}:{scope:{scenarios:['BASE','NO_FUTURE_RECEIPTS']}};
await test('U14 unsupported scenario normalizes before view and valid scenario is retained',async()=>{
 assert.equal(await v.normalizeConditions('partial',1,'RECEIPT_DELAY_1D'),true);assert.equal(el('inventory-scenario').value,'BASE');assert.deepEqual(el('inventory-scenario').options.map(o=>o.value),['BASE','NO_FUTURE_RECEIPTS']);await v.normalizeConditions('partial',1,'NO_FUTURE_RECEIPTS');assert.equal(el('inventory-scenario').value,'NO_FUTURE_RECEIPTS');await v.normalizeConditions('legacy',1,'NO_FUTURE_RECEIPTS');assert.equal(el('inventory-scenario').options.length,3);assert.equal(el('inventory-scenario').value,'NO_FUTURE_RECEIPTS');
});
await test('U14 no BASE falls back to first supported scenario and empty support fails explicitly',()=>{
 v.setScenarios(['NO_FUTURE_RECEIPTS'],labels,'BASE');assert.equal(el('inventory-scenario').value,'NO_FUTURE_RECEIPTS');assert.throws(()=>v.setScenarios([],labels),/시나리오/);assert.equal(el('inventory-scenario').disabled,true);
});
await test('U14 obsolete async metadata cannot replace newer scenario choices',async()=>{
 v.setScenarios(['BASE'],labels);let done;route=()=>new Promise(r=>done=r);const pending=v.normalizeConditions('old',1,'NO_FUTURE_RECEIPTS');v.query={current:()=>false};done({scope:{scenarios:['NO_FUTURE_RECEIPTS']}});assert.equal(await pending,false);assert.deepEqual(el('inventory-scenario').options.map(o=>o.value),['BASE']);
});
console.log(JSON.stringify({passed:tests.length,tests}));
