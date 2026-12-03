import {api,element,QueryState} from './components/common.js?v=55';
import {DataTable} from './components/table.js?v=55';
import {plotGraph} from './components/graph.js?v=55';
const $=id=>document.getElementById('basic-'+id);
const kinds={M02:[['none','전용 그림 없음 · 저장 검증/원문 확인']],M03:[['timeline','일별·월별·연도별 수요']],M04:[['none','기초 통계 표와 기존 로그 확인']],M05:[['moving','MA7·MA14·MA30'],['correlation','상품쌍 상관 산점도']],M06:[['farm-cycle','주문 간격·주문량'],['consumption','소비량·주문량'],['herd-regression','두수×주기·주문량 산점도'],['herd-time','두수·성장 단계 시계열'],['weekday','요일별 주문 패턴'],['none','저장 회귀표·로그 확인']]};
function option(v,t){const o=element('option',t);o.value=v;return o;}
export class BasicPages{
 constructor(config,glossary,graphs,task,fail){this.config=config;this.glossary=glossary;this.graphs=graphs;this.task=task;this.fail=fail;this.token=0;this.graph=null;this.table=new DataTable(()=>this.params(),fail,()=>{this.glossary.screen(this.termIds());this.glossary.bind();},{prefix:'basic-'});$('business').append(option('','전체 사업자'),...config.filters.businesses.map(b=>option(b.business_id,`${b.business_id} · ${b.business_name}`)));this.query=new QueryState($('filters'),()=>this.clearQuery());this.fillFilters();$('business').onchange=()=>this.fillFilters();$('dataset').onchange=()=>{this.table.reset();this.normalizeConditions('dataset');this.refresh().catch(fail);};$('plot-kind').onchange=()=>{this.normalizeConditions('plot');this.refresh().catch(fail);};$('filters').onsubmit=e=>{e.preventDefault();this.table.reset();this.refresh().catch(fail);};$('reset').onclick=()=>{$('filters').reset();this.fillFilters();this.normalizeConditions('plot');this.table.reset();this.refresh().catch(fail);};$('refresh-plot').onclick=()=>this.refresh().catch(fail);$('expand-plot').onclick=()=>{if(this.graph)this.graphs.open(this.graph.cloneNode(true),this.plotData.title,$('plot-caption').textContent);};$('load-document').onclick=()=>this.loadDocument().catch(fail);}
 cancel(){this.token++;this.query.cancel();}
 termIds(){return [...new Set([...(this.spec?.term_ids||[]),'descriptive-statistics',...Object.values(this.meta()?.column_terms||{})])];}
 meta(){return this.config.datasets.find(d=>d.id===$('dataset').value);}
 fillFilters(){const b=$('business').value;for(const [name,rows,key,label]of [['product',this.config.filters.products,'product_id','product_name'],['farm',this.config.filters.farms,'farm_id','farm_name']]){const before=$(name).value;$(name).replaceChildren(option('',name==='product'?'전체 상품':'전체 농가'),...rows.filter(r=>!b||r.business_id===b).map(r=>option(r[key],`${r[key]} · ${r[label]}`)));$(name).value=[...$(name).options].some(o=>o.value===before)?before:'';}$('other-product').replaceChildren(...this.config.filters.products.filter(p=>!b||p.business_id===b).map(p=>option(p.product_id,`${p.product_id} · ${p.product_name}`)));if($('other-product').options.length>1)$('other-product').selectedIndex=1;}
 supports(){const meta=this.meta(),filters=meta?.filter_support||[];for(const [id,key]of [['business','business_id'],['product','product_id'],['farm','farm_id']])$(id).disabled=!filters.includes(key);$('date-from').disabled=$('date-to').disabled=!meta?.date_column;$('version').textContent=meta?.data_version||'V4';}
 params(){const p=new URLSearchParams(),meta=this.meta();for(const [id,key]of [['business','business_id'],['product','product_id'],['farm','farm_id']])if(meta?.filter_support?.includes(key)&&$(id).value)p.set(key,$(id).value);if(meta?.date_column){if($('date-from').value)p.set('date_from',$('date-from').value);if($('date-to').value)p.set('date_to',$('date-to').value);}return p;}
 async open(menu){const token=++this.token;const spec=await api('/web-api/basic/screen/'+menu);if(token!==this.token)return;this.spec=spec;$('filters').reset();$('business').value='';$('product').value='';$('farm').value='';this.fillFilters();$('purpose').textContent=spec.purpose;$('version-note').textContent=`V4 관측기간 ${spec.view_meta.source_from}~${spec.view_meta.source_to} · 원본 두수/버전 비교는 선택 자료의 버전·날짜 의미를 따릅니다. ${spec.view_meta.current_input_verification}`;$('interpretation').textContent=spec.interpretation;$('limitations').textContent=spec.limitations;$('execution').textContent=spec.execution;$('dataset').replaceChildren(...spec.datasets.map(id=>option(id,this.config.datasets.find(d=>d.id===id).title)));$('document').replaceChildren(...spec.documents.map(id=>option(id,this.config.datasets.find(d=>d.id===id).title)));$('document-text').textContent='원문은 등록 원문 보기 버튼을 누를 때만 읽습니다.';$('document-source').textContent='';$('plot-kind').replaceChildren(...kinds[menu].map(([id,title])=>option(id,title)));$('gallery').replaceChildren(...spec.graphs.map(id=>{const meta=this.config.datasets.find(d=>d.id===id),b=element('button',meta.title);b.type='button';b.onclick=()=>this.graphs.image(id,meta);return b;}));if(!spec.graphs.length)$('gallery').append(element('p','이 항목에는 기존 저장 PNG가 없습니다. 표와 원문을 확인하세요.'));this.supports();this.glossary.screen(this.termIds());for(const [id,text]of [['purpose',spec.purpose],['interpretation',spec.interpretation],['limitations',spec.limitations],['execution',spec.execution]])this.glossary.annotate($(id),text,this.termIds());this.glossary.bind(document.getElementById('basic-screen'));this.table.reset();$('table-search').value='';this.normalizeConditions('plot');await this.refresh();}
 normalizeConditions(source='dataset'){if(source==='dataset')this.syncKind();this.syncDataset();}
 syncKind(){const id=$('dataset').value,previous=$('plot-kind').value;
  const compatible={basic_moving_average:['moving'],basic_product_correlation:['correlation'],basic_farm_statistics:['farm-cycle','consumption','herd-regression'],basic_herd_monthly:['herd-time'],basic_weekday:['weekday'],basic_daily:['timeline'],basic_monthly:['timeline'],basic_yearly:['timeline']}[id]||['none'];
  $('plot-kind').value=compatible.includes(previous)?previous:compatible[0];
 }
 syncDataset(){const kind=$('plot-kind').value;const target={moving:'basic_moving_average',correlation:'basic_product_correlation','farm-cycle':'basic_farm_statistics',consumption:'basic_farm_statistics','herd-regression':'basic_farm_statistics','herd-time':'basic_herd_monthly',weekday:'basic_weekday'}[kind];if(target&&[...$('dataset').options].some(o=>o.value===target))$('dataset').value=target;this.supports();$('other-label').hidden=kind!=='correlation';if(['moving','correlation'].includes(kind)&&!$('product').value){const first=this.config.filters.products.find(p=>!$('business').value||p.business_id===$('business').value);if(first){$('business').value=first.business_id;this.fillFilters();$('product').value=first.product_id;}}this.table.reset();}
 clearQuery(){this.graph=null;$('plot-host').replaceChildren();$('plot-caption').textContent='현재 적용 결과 없음';$('expand-plot').disabled=true;this.table.invalidate();}
 async refresh(){
  document.getElementById('error').hidden=true;
  const params=this.params(),id=$('dataset').value,kind=$('plot-kind').value;
  const plotParams=new URLSearchParams(params);
  if(kind==='timeline')plotParams.set('dataset_id',['basic_daily','basic_monthly','basic_yearly'].includes(id)?id:'basic_daily');
  if(kind==='correlation')plotParams.set('other_product_id',$('other-product').value);
  const token=this.query.begin();this.table.apply(params,id);
  return this.task.run('기초 통계·농가 저장 자료',async()=>{
   try{const table=await this.table.load();if(!this.query.current(token)||!table)return;
    const empty=await this.draw(kind,plotParams,token);if(!this.query.current(token))return;
    this.query.finish(token,table.total===0||empty);return {state:table.total===0||empty?'EMPTY':'READY'};
   }catch(e){if(this.query.fail(token))throw e;}
  });
 }
 async draw(kind,p,token){
  if(kind==='none'){$('plot-caption').textContent='고정 연구 표·원문/PNG의 생성 당시 범위를 유지합니다. 현재 표 검색/페이지는 원본 그림을 바꾸지 않습니다.';return false;}
  try{const d=await api(`/web-api/basic/plot/${encodeURIComponent(kind)}?${p}`);if(!this.query.current(token))return;
   this.plotData=d;this.graph=plotGraph(d);$('plot-host').replaceChildren(this.graph);$('expand-plot').disabled=false;
   const scope=Object.entries(d.scope).filter(([,v])=>v!==null).map(([k,v])=>`${k}=${v}`).join(' · ')||'전체 지원 범위';
   $('plot-caption').textContent=`${d.title} · ${d.x_label} / ${d.y_label} · ${d.points.length}개 실제 점 · 마지막 적용: ${scope} · ${d.source} · ${JSON.stringify(d.stats)} · ${d.note}`;return d.points.length===0;
  }catch(e){if(!this.query.current(token))return;if(e.code==='EMPTY_RESULT'){$('plot-caption').textContent='조건에 맞는 그래프 자료가 없습니다. 수량 0을 뜻하지 않습니다.';return true;}throw e;}
 }
 async loadDocument(){const id=$('document').value;if(!id)return;const d=await api('/web-api/document/'+encodeURIComponent(id));$('document-source').textContent=`${d.data_version} · ${d.source} · 원문을 수정 없이 표시`;this.glossary.annotate($('document-text'),d.text);}
}
