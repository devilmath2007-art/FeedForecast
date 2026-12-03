import {api,element,QueryState} from './components/common.js?v=55';
import {DataTable} from './components/table.js?v=55';
import {plotGraph} from './components/graph.js?v=55';
const $=id=>document.getElementById('research-'+id);
const option=(id,text)=>{const o=element('option',text);o.value=id;return o;};
export class ResearchPages{
 constructor(config,glossary,graphs,task,fail){Object.assign(this,{config,glossary,graphs,task,fail});this.token=0;this.data=null;this.graph=null;$('health').onclick=()=>api('/health').then(d=>{$('system-result').textContent=JSON.stringify(d,null,2);}).catch(fail);$('ready').onclick=()=>api('/api/v1/status').then(d=>{$('system-result').textContent=JSON.stringify(d,null,2);}).catch(fail);
  this.table=new DataTable(()=>this.params(),fail,()=>glossary.bind(),{prefix:'research-'});this.query=new QueryState($('filters'),()=>this.clearQuery());
  $('business').append(option('','전체 사업자'),...config.filters.businesses.map(b=>option(b.business_id,b.business_name)));this.fill();$('business').onchange=()=>this.fill();
  $('dataset').onchange=()=>{this.conditions();this.table.reset();this.refresh().catch(fail);};$('filters').onsubmit=e=>{e.preventDefault();this.table.reset();this.refresh().catch(fail);};
  $('expand').onclick=()=>{if(this.graph)graphs.open(this.graph.cloneNode(true),this.plotData.title,$('plot-note').textContent+' · '+$('conditions').textContent);};
  $('load-document').onclick=async()=>{try{const d=await api('/web-api/document/'+$('document').value);$('document-source').textContent=d.data_version+' · '+d.source;glossary.annotate($('document-text'),d.text);}catch(e){fail(e);}};
 }
 cancel(){this.token++;this.query.cancel();}
 fill(){const b=$('business').value;for(const [id,rows,key,label]of [['product',this.config.filters.products,'product_id','product_name'],['farm',this.config.filters.farms,'farm_id','farm_name']]){const old=$(id).value;$(id).replaceChildren(option('','전체'),...rows.filter(r=>!b||r.business_id===b).map(r=>option(r[key],r[key]+' · '+r[label])));if([...$(id).options].some(o=>o.value===old))$(id).value=old;}}
 async open(menu){const token=++this.token;document.getElementById('error').hidden=true;const page=await api('/web-api/research/page/'+menu);if(token!==this.token)return;this.data=page;const s=this.data.spec;$('system').hidden=menu!=='M21';this.evaluation=await api('/web-api/research/evaluation/options');if(token!==this.token)return;for(const key of ['purpose','hypothesis','interpretation','limitations','execution'])this.glossary.annotate($(key),s[key],s.term_ids);$('dataset').replaceChildren(...this.data.datasets.map(t=>option(t.id,(t.streaming?'대용량 상세 · ':'')+t.title)));$('document').replaceChildren(...s.documents.map(id=>option(id,this.config.datasets.find(d=>d.id===id).title)));$('document-text').textContent='선택한 연구 원문을 명시 조회합니다.';$('document-source').textContent='';$('gallery').replaceChildren(...s.graphs.map(id=>{const m=this.config.datasets.find(d=>d.id===id),b=element('button',m.title);b.onclick=()=>this.graphs.image(id,m);return b;}));this.conditions();this.glossary.screen([...new Set([...s.term_ids,'forecast','base-date','run-id','partial-scope','kg'])]);this.glossary.bind();this.table.reset();$('table-search').value='';$('table-panel').hidden=!this.data.datasets.length;$('plot-panel').hidden=!this.data.datasets.length&&!s.graphs.length;if(this.data.datasets.length)await this.refresh();}
 meta(){return this.data?.datasets.find(t=>t.id===$('dataset').value);}
 conditions(){const m=this.meta();const importance=m?.columns?.includes('importance');$('metric').disabled=!!importance;if(importance)$('metric').value='importance';else if($('metric').value==='importance')$('metric').value='MAE';if(!m){for(const k of ['business','product','farm','model','scope','origin'])$(k).disabled=true;$('conditions').textContent='현재 화면에는 연결된 CSV 표가 없습니다. 등록된 시스템 문서와 명시 조회 기능을 이용하세요.';$('system-result').textContent='아직 실행하지 않았습니다.';this.graph=null;$('plot').replaceChildren();$('plot-note').textContent='';$('expand').disabled=true;return;}for(const k of ['business','product','farm']){const supported=m.filter_support?.includes(k+'_id');$(k).disabled=!supported;if(!supported)$(k).value='';}$('model').replaceChildren(option('','전체 모델'),...(m.model_values||[]).map(v=>option(v,v)));$('model').disabled=!m.model_column;$('scope').replaceChildren(option('','전체 집계 범위'),...(m.scope_values||[]).map(v=>option(v,v)));$('scope').disabled=!m.scope_support;if(m.scope_values?.includes('product_macro_mean'))$('scope').value='product_macro_mean';$('origin').disabled=!m.origin_support;$('origin').value='';if(m.streaming&&m.origin_support){$('model').selectedIndex=Math.min(1,$('model').options.length-1);const d=new Date(this.evaluation.actual_from+'T00:00:00Z');d.setUTCDate(d.getUTCDate()-1);$('origin').value=d.toISOString().slice(0,10);}$('conditions').textContent=`${m.data_version} · ${m.path} · ${m.streaming?'사용자가 선택한 대용량 상세만 서버에서 필터 조회합니다. 모델·평가 기준일을 확인하세요.':'작은 저장 요약을 우선 조회합니다.'} · 운영 신규 예측/학습 미실행`;}
 params(){const p=new URLSearchParams(),m=this.meta();for(const k of ['business','product','farm'])if(m?.filter_support?.includes(k+'_id')&&$(k).value)p.set(k+'_id',$(k).value);if(m?.model_column&&$('model').value)p.set('model',$('model').value);if(m?.scope_support&&$('scope').value)p.set('scope',$('scope').value);if(m?.origin_support&&$('origin').value)p.set('origin_date',$('origin').value);return p;}
 clearQuery(){this.graph=null;$('plot').replaceChildren();$('plot-note').textContent='현재 적용 결과 없음';$('expand').disabled=true;this.table.invalidate();}
 async refresh(){
  document.getElementById('error').hidden=true;
  const id=$('dataset').value,p=this.params(),metric=$('metric').value,token=this.query.begin();this.table.apply(p,id);
  return this.task.run('기존 AI 연구 결과',async()=>{
   try{const data=await this.table.load();if(!this.query.current(token)||!data)return;let empty=data.total===0;
    const plotParams=new URLSearchParams(p);plotParams.set('metric',metric);
    try{const d=await api('/web-api/research/plot/'+id+'?'+plotParams);if(!this.query.current(token))return;
     this.plotData=d;this.graph=plotGraph(d);$('plot').replaceChildren(this.graph);$('plot-note').textContent=d.note+' · 마지막 적용: '+p.toString();$('expand').disabled=false;
    }catch(e){if(!this.query.current(token))return;if(e.code==='EMPTY_RESULT'){empty=true;$('plot-note').textContent='조건에 맞는 그래프 자료가 없습니다. 수량 0을 뜻하지 않습니다.';}
     else if(e.status===400){$('plot-note').textContent=e.message+' 기존 원본 그림은 생성 당시 범위이며 현재 필터를 반영하지 않습니다.';}
     else throw e;
    }
    this.query.finish(token,empty);this.glossary.bind();return {state:empty?'EMPTY':'READY'};
   }catch(e){if(this.query.fail(token))throw e;}
  });
 }
}
