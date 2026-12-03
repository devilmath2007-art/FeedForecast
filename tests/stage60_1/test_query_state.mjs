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
const common=await module(path.join(root,'components/common.js'));await common.evaluate();
const tables=await module(path.join(root,'components/table.js'));await tables.evaluate();
const histories=await module(path.join(root,'history.js'));await histories.evaluate();
const {QueryState,TaskState}=common.namespace,{DataTable}=tables.namespace,{HistoryPages}=histories.namespace;
const el=id=>document.getElementById(id),deferred=()=>{let resolve;return {promise:new Promise(r=>resolve=r),resolve:v=>resolve(v)};};
const tests=[];async function test(name,fn){await fn();tests.push(name);console.log('PASS',name);}
const response={rows:[],columns:[],total:0,page_size:20,title:'test',note:'source'};

await test('U01 table sort/search/page/export keep applied scope and source',async()=>{
 let draft='1',urls=[];route=url=>{urls.push(url);return response;};el('t-dataset').value='original';el('t-page-size').value='20';
 const t=new DataTable(()=>new URLSearchParams({business_id:draft}),()=>{},()=>{},{prefix:'t-'});el('t-table-search').value='needle';t.apply();draft='2';el('t-dataset').value='draft-source';t.page=2;t.sort='business_id';await t.load();
 assert.match(urls[0],/table\/original\?/);assert.match(urls[0],/business_id=1/);assert.match(urls[0],/q=needle/);assert.match(el('t-download').href,/business_id=1/);assert.doesNotMatch(el('t-download').href,/draft-source/);
});
await test('U02 invalidation removes old results/export and prevents implicit draft reload',async()=>{
 const t=new DataTable(()=>new URLSearchParams(),()=>{},()=>{},{prefix:'c-'});el('c-dataset').value='a';el('c-page-size').value='20';t.apply();route=()=>response;await t.load();t.invalidate('failed');let called=false;route=()=>{called=true;return response;};assert.equal(await t.load(),null);assert.equal(called,false);assert.equal(el('c-table-refresh').disabled,true);assert.equal(el('c-download').attrs.href,undefined);assert.equal(el('c-page-info').textContent,'');
});
await test('U01/U02 obsolete table failure cannot clear a newer successful result',async()=>{
 const d=deferred();let calls=0;route=()=>++calls===1?d.promise:response;el('r-dataset').value='a';el('r-page-size').value='20';const t=new DataTable(()=>new URLSearchParams(),()=>{},()=>{},{prefix:'r-'});t.apply();const old=t.load();t.apply(new URLSearchParams({product_id:'2'}),'b');await t.load();d.resolve({httpError:503,error:'old failure'});await old;assert.match(el('r-download').href,/\/b\?/);
});
await test('query generations ignore obsolete completion/failure and label uncommitted inputs',async()=>{
 let clear=0;const form=new Node();form.id='form';const q=new QueryState(form,()=>clear++);const a=q.begin(),b=q.begin();assert.equal(q.fail(a),false);q.finish(a);assert.equal(q.status,'LOADING');q.finish(b);form.listeners.input();assert.match(q.node.textContent,/미적용/);assert.equal(q.status,'READY');q.cancel();assert.equal(q.current(b),false);assert.equal(clear,3);
});
await test('U12 empty is distinct from error in task state; error metadata is preserved',async()=>{
 const host=new Node(),badge=new Node(),task=new TaskState(host,badge);await task.run('test',async()=>({state:'EMPTY'}));assert.match(host.textContent,/자료 없음/);assert.doesNotMatch(host.textContent,/실패/);
 route=()=>({httpError:404,error:'empty',code:'EMPTY_RESULT'});await assert.rejects(()=>common.namespace.api('/x'),e=>e.code==='EMPTY_RESULT'&&e.status===404);
 await assert.rejects(()=>task.run('test',async()=>{throw Error('real error');}));assert.match(host.textContent,/실패/);
});
const glossary={bind(){},screen(){},annotate(){}},h=new HistoryPages({menus:[],datasets:[]},glossary,{},()=>{});
await test('U07 late comparison cannot overwrite changed selection or re-enable CSV',async()=>{
 el('history-left').value='A';el('history-right').value='A';el('history-left-table').value='lot';el('history-right-table').value='lot';const d=deferred();route=url=>url.includes('/compare?')?d.promise:{tables:[]};const old=h.compare();el('history-right').value='B';await h.compareTables('right');d.resolve({same_conditions:true,rows:[{quantity:'1'}],conditions:[],total:8475});await old;assert.equal(h.compared,null);assert.equal(el('history-compare-download').disabled,true);assert.equal(el('history-differences').children.length,0);
});
await test('U07 refresh clears previous comparison even when option replacement emits no change',async()=>{
 h.compared={rows:[{x:1}]};el('history-compare-download').disabled=false;route=()=>({runs:[]});await h.open();assert.equal(h.compared,null);assert.equal(el('history-compare-download').disabled,true);assert.equal(el('history-compare-page').textContent,'');
});
await test('U07 export validates the current conditions even without a change event',async()=>{
 el('history-left').value='A';el('history-right').value='A';h.compared={rows:[{x:1}]};h.comparedKey=h.comparisonParams().toString();el('history-right').value='B';h.downloadCompare();assert.equal(h.compared,null);assert.equal(el('history-compare-download').disabled,true);
});
await test('U02 late history graph cannot be attached to a different run',async()=>{
 h.detail={info:{id:'old'}};el('history-dataset').value='old-table';el('history-plot-scenario').value='BASE';const d=deferred();route=()=>d.promise;const old=h.plot();h.detail={info:{id:'new'}};h.clearPlot();d.resolve({points:[],note:'old'});await old;assert.equal(h.graph,null);assert.equal(el('history-plot-expand').disabled,true);
});
await test('U02 obsolete history detail failure is ignored after selection changes',async()=>{
 const d=deferred();el('history-source').value='old';route=()=>d.promise;const old=h.load();el('history-source').value='new';h.loadSequence++;d.resolve({httpError:503,error:'obsolete'});await old;assert.equal(h.detail,null);
});
await test('U01 sorting and paging do not commit draft table search text',async()=>{
 const urls=[];route=url=>{urls.push(url);return response;};el('s-dataset').value='a';el('s-page-size').value='20';el('s-table-search').value='applied';const t=new DataTable(()=>new URLSearchParams({product_id:'1'}),()=>{},()=>{},{prefix:'s-'});t.apply();el('s-table-search').value='draft';t.sort='product_id';await t.load();assert.match(urls.at(-1),/q=applied/);assert.match(el('s-table-note').textContent,/검색 입력 미적용/);await t.applySearch();assert.match(urls.at(-1),/q=draft/);
});
console.log(JSON.stringify({passed:tests.length,tests}));
