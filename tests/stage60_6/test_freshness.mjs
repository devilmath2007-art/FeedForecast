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

const fresh=await module(path.join(root,'components/freshness.js'));await fresh.evaluate();const {FreshnessView}=fresh.namespace;const tests=[];async function test(name,f){await f();tests.push(name);console.log('PASS',name);}
const data=(id,state='SAME')=>({selected_id:id,state,stored_scope:'FULL',view_scope:'PARTIAL',data:{state,compared_files:2,current_files:2,reason:'fixture'},model:{state:'SAME',recorded_version:'v1',current_version:'v1',reason:'version'},checked_at:'test',note:'no reference update'});
await test('selected ID and view scope are requested; full/partial freshness is explicit',async()=>{let url;route=u=>(url=u,data('run'));const v=new FreshnessView(new Node());await v.select({kind:'forecast',run_id:'run',view_partial:'true'});assert.match(url,/run_id=run/);assert.match(v.text.textContent,/저장 범위 전체 \/ 현재 조회 부분/);assert.equal(v.text.getAttribute?.('data-freshness')||v.text.attrs['data-freshness'],'SAME');});
await test('late response from old selected result is ignored',async()=>{let done;route=()=>new Promise(r=>done=r);const v=new FreshnessView(new Node());const old=v.select({kind:'history',run_id:'old'});route=()=>data('new','CHANGED');await v.select({kind:'history',run_id:'new'});done(data('old'));await old;assert.match(v.text.textContent,/선택 결과 new/);assert.match(v.text.textContent,/비교 변경/);});
await test('clear removes old freshness and invalidates pending request',async()=>{let done;route=()=>new Promise(r=>done=r);const v=new FreshnessView(new Node());const pending=v.select({kind:'inventory',run_id:'run'});v.clear();done(data('run'));await pending;assert.match(v.text.textContent,/현재 선택 결과 없음/);assert.equal(v.button.disabled,true);assert.equal(v.text.attrs['data-freshness'],'UNKNOWN');});
await test('transport error is unknown rather than changed and manual check can recover',async()=>{route=()=>({httpError:503,error:'unavailable'});const v=new FreshnessView(new Node());await v.select({kind:'inventory',run_id:'run'});assert.equal(v.text.attrs['data-freshness'],'UNKNOWN');assert.equal(v.button.disabled,false);route=()=>data('run');await v.refresh();assert.equal(v.text.attrs['data-freshness'],'SAME');});
await test('late execution result metadata cannot select old freshness after a newer run',async()=>{
 const mod=await module(path.join(root,'execution.js'));await mod.evaluate();const e=Object.create(mod.namespace.Execution.prototype);let done;const selected=[];e.resultFreshness={clear(){},select:p=>selected.push(p.run_id)};route=url=>url.endsWith('/old')?new Promise(r=>done=r):{run_id:'new',state:'COMPLETED',tables:[],scope:{},elapsed_seconds:1};const old=e.showRun('old');await e.showRun('new');done({run_id:'old',state:'COMPLETED',tables:[],scope:{},elapsed_seconds:1});await old;assert.deepEqual(selected,['new']);
});
console.log(JSON.stringify({passed:tests.length,tests}));
