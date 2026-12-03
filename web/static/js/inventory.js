import {FreshnessView} from './components/freshness.js?v=60-6';
import {api,element,number,QueryState} from './components/common.js?v=55';
import {DataTable} from './components/table.js?v=55';
import {plotGraph} from './components/graph.js?v=55';
const $=id=>document.getElementById('inventory-'+id);
function option(value,label){const o=element('option',label);o.value=value;return o;}
export class InventoryPages{
 constructor(config,glossary,graphs,task,fail){this.config=config;this.glossary=glossary;this.graphs=graphs;this.task=task;this.fail=fail;this.menu='M15';this.token=0;this.graph=null;this.data=null;
  this.freshness=new FreshnessView($('freshness'));this.table=new DataTable(()=>this.params(),fail,()=>glossary.bind(),{prefix:'inventory-'});this.query=new QueryState($('filters'),()=>this.clearQuery());
  $('business').append(option('','전체 사업자'),...config.filters.businesses.map(b=>option(b.business_id,b.business_name)));this.fillProducts();$('business').onchange=()=>this.fillProducts();
  $('filters').onsubmit=e=>{e.preventDefault();this.table.reset();this.refresh().catch(fail);};$('source').onchange=()=>{this.table.reset();this.refresh().catch(fail);};
  $('dataset').onchange=()=>{if(!this.data)return;this.table.apply();this.table.load().catch(fail);};$('expand').onclick=()=>{if(this.graph)this.graphs.open(this.graph.cloneNode(true),this.data.plot.title,$('scope').textContent+' · '+$('metadata').textContent);};
  $('load-document').onclick=async()=>{try{const d=await api('/web-api/document/'+$('document').value);$('document-source').textContent=`${d.data_version} · ${d.source} · 과거 연구 원문`;this.glossary.annotate($('document-text'),d.text);}catch(e){fail(e);}};
 }
 cancel(){this.token++;this.query.cancel();}
 fillProducts(){const before=$('product').value,b=$('business').value;$('product').replaceChildren(option('','전체 상품'),...this.config.filters.products.filter(p=>!b||p.business_id===b).map(p=>option(p.product_id,`${p.product_id} · ${p.product_name}`)));if([...$('product').options].some(o=>o.value===before))$('product').value=before;}
 async open(menu){const token=++this.token;this.preferTable=this.menu!==menu;this.menu=menu;$('table-search').value='';document.getElementById('error').hidden=true;const old=$('source').value;const h=await api('/web-api/execution/runs');if(token!==this.token)return;$('source').replaceChildren(option('legacy','기존40단계 전체 저장 결과'),...h.runs.filter(r=>r.state==='COMPLETED'&&r.operations.some(o=>['inventory','inventory_risk','purchase','inventory_scenarios'].includes(o))).map(r=>option(r.run_id,`${r.created_at} · ${r.scope.is_partial?'부분':'전체'} · ${r.operations.join(',')} · ${r.run_id}`)));if([...$('source').options].some(o=>o.value===old))$('source').value=old;this.table.reset();await this.refresh();}
 params(){const p=new URLSearchParams(),q=this.data?.query_scope,meta=this.data?.tables.find(t=>t.id===$('dataset').value);for(const key of ['business_id','product_id'])if(q?.[key])p.set(key,q[key]);if(meta?.scenario_support)p.set('scenario',q.scenario);return p;}
 clearQuery(){this.freshness.clear();this.graph=null;this.data=null;for(const key of ['plot','comparison','metrics'])$(key).replaceChildren();for(const key of ['scope','metadata','dependency','scenario-note'])$(key).textContent='현재 적용 결과 없음';$('expand').disabled=true;this.table.invalidate();}
 async normalizeConditions(runId,token,selected){
  if(!this.scenarioLabels)this.scenarioLabels=(await api('/web-api/inventory/scenarios')).scenarios;
  if(!this.query.current(token))return false;
  const scope=runId==='legacy'?null:(await api('/web-api/execution/runs/'+encodeURIComponent(runId))).scope;
  if(!this.query.current(token))return false;
  this.setScenarios(scope?.scenarios||Object.keys(this.scenarioLabels),this.scenarioLabels,selected);
  return true;
 }
 setScenarios(codes,labels,previous=$('scenario').value){const available=codes.filter(code=>Object.hasOwn(labels,code));
  $('scenario').replaceChildren(...available.map(code=>option(code,code+' · '+labels[code])));
  $('scenario').value=available.includes(previous)?previous:(available.includes('BASE')?'BASE':available[0]||'');
  $('scenario').disabled=available.length===0;
  if(!available.length)throw new Error('선택 실행에서 지원하는 시나리오가 없습니다.');
 }
 async refresh(){
  document.getElementById('error').hidden=true;
  const p=new URLSearchParams({menu_id:this.menu,run_id:$('source').value||'legacy'});for(const k of ['business','product'])if($(k).value)p.set(k+'_id',$(k).value);
  const selectedScenario=$('scenario').value,token=this.query.begin();
  return this.task.run('재고·위험·발주 저장 결과',async()=>{
   try{if(!await this.normalizeConditions(p.get('run_id'),token,selectedScenario))return;p.set('scenario',$('scenario').value);const d=await api('/web-api/inventory/view?'+p);if(!this.query.current(token))return;
    this.data=d;this.render(d);this.table.apply();const table=await this.table.load();if(!this.query.current(token)||!table)return;this.query.finish(token);this.freshness.select({kind:'inventory',run_id:p.get('run_id'),view_partial:String(d.query_scope.is_partial)});return {state:'READY'};
   }catch(e){if(this.query.fail(token))throw e;}
  });
 }
 render(d){const s=d.spec,m=d.metadata,q=d.query_scope;this.glossary.annotate($('purpose'),s.purpose,s.term_ids);this.glossary.annotate($('interpretation'),s.interpretation,s.term_ids);this.glossary.annotate($('limitations'),s.limitations,s.term_ids);
  $('scope').textContent=`${q.is_partial?'부분 결과':'전체 결과'} · 사업자=${q.business_id||'전체'} / 상품=${q.product_id||'전체'} · ${q.product_count}상품 · 시나리오=${q.scenario} · 저장 범위 ${JSON.stringify(m.scope)}`;
  $('metadata').textContent=`${m.data_version} · 기준일 ${m.forecast_base_date} · 재고 실행ID ${m.run_id} · 모델 ${m.model_version} · 예측 출처 ${m.forecast_dependency?.source} / ${m.forecast_dependency?.source_run_id} · 분석 상태 ${m.analysis_status||m.state} · 소요 ${m.elapsed_seconds===null?'기록 없음':number(m.elapsed_seconds,3)+'초'}`;
  $('dependency').textContent=`이 화면의 수요·재고·위험·발주는 위 입력 예측과 같은 기준일·모델을 사용합니다. 원본 연구 그림/원문은 생성 당시 조건이며 현재 필터·새 실행을 반영하지 않습니다. ${m.analysis_warnings?.join(' ')||''}`;
  this.setScenarios(m.scope.scenarios||Object.keys(d.scenarios),d.scenarios);$('scenario-note').replaceChildren();const term=element('span',d.scenarios[q.scenario]);term.dataset.term=q.scenario;$('scenario-note').append(term);
  const cards=[['available_stock_kg','현재 가용 재고','available-stock'],['book_stock_kg','장부 재고','book-stock'],['unavailable_stock_kg','가용 제외 재고','unavailable-stock'],['scheduled_receipts_kg','등록된 정상 예정 입고','receipts'],['scenario_incoming_kg','선택 시나리오 반영 입고','receipts'],['overdue_receipts_kg','기한 경과 미입고','receipts'],['safety_breach_products','안전재고 미달 상품','safety-stock'],['shortage_products','수요 미충족 상품','shortage'],['unmet_demand_kg','수요 미충족량','unmet-demand'],['first_shortage_date','최초 부족일','shortage'],['partial_purchase_kg','부분 발주 검토량','partial'],['final_recommended_qty_kg','최종 발주량 · 미확정','partial']];
  $('metrics').replaceChildren(...cards.map(([k,label,id])=>{const box=element('article',undefined,'metric'),heading=element('span',label);heading.dataset.term=id;const value=d.metrics[k],isCount=k.endsWith('_products'),text=k==='first_shortage_date'?(value||'해당 없음/미산정'):number(value,isCount?0:2)+(value!==null?(isCount?'개':' kg'):'');const strong=element('strong',text);strong.dataset.metric=k;strong.dataset.raw=value===null?'':String(value);box.append(heading,strong);return box;}));
  const before=$('dataset').value;$('dataset').replaceChildren(...d.tables.map(t=>option(t.id,t.title)));if(!this.preferTable&&d.tables.some(t=>t.id===before))$('dataset').value=before;else{const primary=d.tables.find(t=>t.inventory_role===s.roles[0]||t.id.endsWith('_'+s.roles[0]));if(primary)$('dataset').value=primary.id;}this.preferTable=false;const selectedMeta=d.tables.find(t=>t.id===$('dataset').value);const needed=['business_id','product_id'].filter(k=>q[k]);if(selectedMeta&&needed.some(k=>!selectedMeta.filter_support?.includes(k))){const compatible=d.tables.find(t=>needed.every(k=>t.filter_support?.includes(k)));if(compatible)$('dataset').value=compatible.id;}
  const spec={...d.plot,points:d.plot.points.map(p=>({x:p.x,values:Object.fromEntries(Object.entries(p.values).map(([k,v])=>[k,Number(v)]))}))};this.graph=plotGraph(spec);$('plot').replaceChildren(this.graph);$('expand').disabled=false;
  const t=element('table'),head=element('tr');for(const text of ['시나리오','미충족 수요 (kg)','부족 상품 수','최초 부족일'])head.append(element('th',text));t.append(head);for(const r of d.comparison){const tr=element('tr'),name=element('td'),label=element('span',r.scenario+' · '+r.label);label.dataset.term=r.scenario;name.append(label);tr.append(name,element('td',number(r.unmet_demand_kg)),element('td',String(r.shortage_products)),element('td',r.first_shortage_date||'해당 없음'));t.append(tr);}$('comparison').replaceChildren(t);if(!d.comparison.length)$('comparison').replaceChildren(element('p','선택 실행에 위험/시나리오 결과가 없습니다. 해당 분석을 명시 실행하세요.'));
  $('gallery').replaceChildren(...s.graphs.map(id=>{const meta=this.config.datasets.find(t=>t.id===id),b=element('button',meta.title);b.title=meta.axis+' · '+meta.legend;b.onclick=()=>this.graphs.image(id,meta);const box=element('div'),help=element('span','ⓘ');help.dataset.term='projection';box.append(b,help);return box;}));$('document').replaceChildren(...s.documents.map(id=>option(id,this.config.datasets.find(t=>t.id===id).title)));$('document-text').textContent='등록 원문 보기 버튼으로 과거 연구를 읽습니다.';$('document-source').textContent='';
  for(const p of document.querySelectorAll('#inventory-screen p:not([id])'))this.glossary.annotate(p,p.textContent);this.glossary.screen([...new Set([...s.term_ids,...Object.keys(d.scenarios),'base-date','run-id','partial-scope'])]);this.glossary.bind(document.getElementById('inventory-screen'));
 }
}
