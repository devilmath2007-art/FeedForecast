import {api,element,QueryState} from './components/common.js?v=55';
import {DataTable} from './components/table.js?v=55';
import {plotGraph} from './components/graph.js?v=55';
export class PeriodPanel{
 constructor(config,graphs,fail){const $=id=>document.getElementById('past-'+id);this.get=$;this.config=config;this.graphs=graphs;this.fail=fail;
  for(const [id,rows,key,label]of [['business',config.filters.businesses,'business_id','business_name'],['product',config.filters.products,'product_id','product_name'],['farm',config.filters.farms,'farm_id','farm_name']]){const all=element('option','전체');all.value='';$(id).append(all,...rows.map(r=>{const o=element('option',r[label]+' · '+r[key]);o.value=r[key];return o;}));}
  $('business').onchange=()=>this.fillFilters();this.fillFilters();
  this.table=new DataTable(()=>this.params(),fail,()=>{},{prefix:'past-'});this.query=new QueryState($('filters'),()=>{this.table.invalidate();$('plot').replaceChildren();$('caption').textContent='현재 적용 결과 없음';$('expand').disabled=true;this.graph=null;});
  $('filters').onsubmit=e=>{e.preventDefault();this.refresh().catch(fail);};$('expand').onclick=()=>{if(this.graph)graphs.open(this.graph.cloneNode(true),'과거 관측기간 분석',$('caption').textContent);};
  api('/web-api/period/options').then(o=>{this.range=o;$('from').max=$('to').max=o.date_to;$('from').min=$('to').min=o.date_from;const d=new Date(o.date_to+'T00:00:00Z');d.setUTCDate(d.getUTCDate()-29);if(!$('from').value)$('from').value=d.toISOString().slice(0,10);if(!$('to').value)$('to').value=o.date_to;}).catch(fail);
 }
 fillFilters(){const b=this.get('business').value;for(const [id,rows,key,label]of [['product',this.config.filters.products,'product_id','product_name'],['farm',this.config.filters.farms,'farm_id','farm_name']]){const host=this.get(id),old=host.value,all=element('option','전체');all.value='';host.replaceChildren(all,...rows.filter(r=>!b||r.business_id===b).map(r=>{const o=element('option',r[label]+' · '+r[key]);o.value=r[key];return o;}));if([...host.options].some(o=>o.value===old))host.value=old;}}
 params(){const p=new URLSearchParams({version:'V4'});for(const k of ['business','product','farm'])if(this.get(k).value)p.set(k+'_id',this.get(k).value);for(const [id,key]of [['from','date_from'],['to','date_to']])if(this.get(id).value)p.set(key,this.get(id).value);return p;}
 cancel(){this.query.cancel();}
 async refresh(){const p=this.params(),id='period67_'+this.get('dataset').value,token=this.query.begin();this.table.apply(p,id);try{const t=await this.table.load();if(!t||!this.query.current(token))return;const d=await api('/web-api/period/plot/'+id+'?'+p);if(!this.query.current(token))return;this.graph=plotGraph(d);this.get('plot').replaceChildren(this.graph);this.get('caption').textContent=`과거 관측만: ${p} · ${d.source} · ${d.note} · 미래 예측·재고 수치는 변경하지 않습니다.`;this.get('expand').disabled=false;this.query.finish(token,t.total===0);}catch(e){if(this.query.fail(token))throw e;}}
}
