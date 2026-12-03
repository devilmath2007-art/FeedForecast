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

const basic=await module(path.join(root,'basic.js'));await basic.evaluate();const tables=await module(path.join(root,'components/table.js'));await tables.evaluate();
Object.defineProperty(Node.prototype,'options',{get(){return this.children;}});Object.defineProperty(Node.prototype,'selectedIndex',{set(i){this.value=this.children[i]?.value||'';}});
const el=id=>document.getElementById(id),tests=[];async function test(name,f){await f();tests.push(name);console.log('PASS',name);}
await test('version response after navigation cannot replace filters or trigger hidden refresh',async()=>{const b=Object.create(basic.namespace.BasicPages.prototype);b.query={cancel(){}};b.token=0;let refreshed=0;b.refresh=async()=>refreshed++;el('basic-source-version').value='V2';let done;route=()=>new Promise(r=>done=r);const pending=b.changeVersion();b.cancel();done({version:'V2',businesses:[],products:[],farms:[]});await pending;assert.equal(b.periodFilters,undefined);assert.equal(refreshed,0);});
await test('table sorting retains applied version instead of draft version',async()=>{let version='V4',url;el('v-dataset').value='period67_daily';el('v-page-size').value='20';const t=new tables.namespace.DataTable(()=>new URLSearchParams({version}),()=>{},()=>{},{prefix:'v-'});t.apply();version='V2';route=u=>(url=u,{rows:[],columns:[],total:0,page_size:20});await t.load();assert.match(url,/version=V4/);assert.doesNotMatch(url,/version=V2/);});
await test('period correlation sends both IDs, version and actual date window',()=>{const b=Object.create(basic.namespace.BasicPages.prototype);b.meta=()=>({period_view:'correlation',date_column:'date',filter_support:['business_id','product_id','farm_id']});for(const [id,value]of [['source-version','V3'],['business','1'],['product','1'],['farm',''],['other-product','2'],['date-from','2026-11-01'],['date-to','2026-11-07']])el('basic-'+id).value=value;const p=b.params();assert.equal(p.get('version'),'V3');assert.equal(p.get('other_product_id'),'2');assert.equal(p.get('date_from'),'2026-11-01');});
await test('valid period table remains READY when an interval graph lacks enough events',async()=>{const b=Object.create(basic.namespace.BasicPages.prototype);b.params=()=>new URLSearchParams();b.meta=()=>({period_view:'farms'});let empty;b.query={begin:()=>1,current:()=>true,finish:(_,e)=>empty=e,fail:()=>true};b.table={apply(){},load:async()=>({total:1})};b.task={run:async(_,fn)=>fn()};b.draw=async()=>true;const result=await b.refresh();assert.equal(result.state,'READY');assert.equal(empty,false);});
console.log(JSON.stringify({passed:tests.length,tests}));
