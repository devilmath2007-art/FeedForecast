import {element,number} from './common.js?v=55';
const NS='http://www.w3.org/2000/svg';
function svgNode(tag,attributes={},text){const n=document.createElementNS(NS,tag);for(const [k,v]of Object.entries(attributes))n.setAttribute(k,String(v));if(text!==undefined)n.textContent=text;return n;}
// Delegation is rebound in expanded clones; series state and fixed axes are preserved.
export function graphImageUrl(id,download=false){return `/web-api/graph/${encodeURIComponent(id)}?revision=60-4${download?'&download=true':''}`;}
export function bindLegend(svg){
 const toggle=event=>{const button=event.target.closest('[data-legend-key]');if(!button||!svg.contains(button))return;
  if(event.type==='keydown'&&!['Enter',' '].includes(event.key))return;
  event.preventDefault();const key=button.dataset.legendKey,visible=button.getAttribute('aria-pressed')!=='true';
  button.setAttribute('aria-pressed',String(visible));button.setAttribute('opacity',visible?'1':'.45');
  for(const group of svg.querySelectorAll('[data-series-key]'))if(group.dataset.seriesKey===key)group.style.display=visible?'':'none';
 };
 svg.onclick=toggle;svg.onkeydown=toggle;
}
function pointLabel(data,value){if(data.tick_labels?.[String(value)])return data.tick_labels[String(value)];if(data.x_label?.startsWith('요일'))return ['월요일','화요일','수요일','목요일','금요일','토요일','일요일'][Number(value)]??String(value);return String(value);}
export function forecastGraph(data){return plotGraph({type:'line',title:'날짜별 예상 주문량',x_label:'예측 대상일',y_label:'kg',series:[{key:'predicted_kg',label:'예상 주문량'}],points:data.daily.map(r=>({x:r.date,values:{predicted_kg:Number(r.predicted_kg)}}))});}
export function plotGraph(data){
 const scatter=data.type==='scatter',points=data.points,series=scatter?[]:data.series;
 const legendRows=Math.ceil(series.length/4),height=365+Math.max(1,legendRows)*25;
 const svg=svgNode('svg',{viewBox:`0 0 850 ${height}`,role:'img','aria-label':data.title,'data-chart':'plot'});
 svg.append(svgNode('title',{},data.title),svgNode('rect',{x:0,y:0,width:850,height,fill:'#ffffff'}));
 const left=88,top=28,width=680,plotHeight=280;
 const keys=scatter?['y']:series.map(s=>s.key),xs=scatter?points.map(p=>p.x):points.map((_,i)=>i),ys=scatter?points.map(p=>p.y):points.flatMap(p=>keys.map(k=>p.values[k]).filter(v=>v!==null));
 if(!points.length||!ys.length){svg.append(svgNode('text',{x:50,y:80,fill:'#213a56'},'선택 범위에 표시할 실제 자료가 없습니다.'));return svg;}
 let xmin=Math.min(...xs),xmax=Math.max(...xs),ymin=Math.min(0,...ys),ymax=Math.max(...ys);if(xmax===xmin)xmax=xmin+1;if(ymax===ymin)ymax=ymin+1;
 const px=x=>left+(x-xmin)/(xmax-xmin)*width,py=y=>top+plotHeight-(y-ymin)/(ymax-ymin)*plotHeight;
 svg.dataset.yMin=String(ymin);svg.dataset.yMax=String(ymax);
 for(let i=0;i<=4;i++){const y=ymin+(ymax-ymin)*i/4;svg.append(svgNode('line',{x1:left,y1:py(y),x2:left+width,y2:py(y),stroke:'#e2e8ef'}),svgNode('text',{x:left-12,y:py(y)+5,'text-anchor':'end','font-size':12,fill:'#213a56'},number(y,2)));}
 const ticks=scatter?Array.from({length:5},(_,i)=>xmin+(xmax-xmin)*i/4):points.length<=14?points.map((_,i)=>i):[...new Set(Array.from({length:5},(_,i)=>Math.round((points.length-1)*i/4)))];
 for(const x of ticks){const label=scatter?number(x,2):pointLabel(data,points[x].x);const tick=svgNode('text',{x:px(x),y:top+plotHeight+25,'text-anchor':'middle','font-size':points.length>10?9:11,fill:'#213a56','data-axis-label':'x'},label);if(data.tick_labels)tick.append(svgNode('title',{},String(points[x].x)));svg.append(tick);}
 const colors=['#246bbb','#dd7d23','#22856a','#8855a5'];
 if(scatter){for(const p of points){const dot=svgNode('circle',{cx:px(p.x),cy:py(p.y),r:3.5,fill:colors[0],opacity:.65});dot.append(svgNode('title',{},`${p.label}: ${number(p.x,4)} / ${number(p.y,4)}`));svg.append(dot);}}
 else series.forEach((item,index)=>{const color=colors[index%colors.length],group=svgNode('g',{'data-series-key':item.key});let segment=[];
  const draw=()=>{if(segment.length)group.append(svgNode('polyline',{points:segment.join(' '),fill:'none',stroke:color,'stroke-width':1.8}));segment=[];};
  points.forEach((p,i)=>{const value=p.values[item.key];if(value===null){draw();return;}segment.push(`${px(i)},${py(value)}`);if(points.length<=14){const dot=svgNode('circle',{cx:px(i),cy:py(value),r:3,fill:color});dot.append(svgNode('title',{},`${pointLabel(data,p.x)} · ${item.label}: ${number(value,4)}`));group.append(dot);}});draw();svg.append(group);
  const x=left+(index%4)*170,y=360+Math.floor(index/4)*25,button=svgNode('g',{'data-legend-key':item.key,role:'button',tabindex:0,'aria-pressed':'true','aria-label':item.label+' 표시·숨기기'});
  button.append(svgNode('rect',{x,y,width:160,height:23,fill:'#ffffff'}),svgNode('rect',{x,y:y+4,width:12,height:12,fill:color}),svgNode('text',{x:x+18,y:y+15,'font-size':12,fill:'#213a56'},item.label));svg.append(button);
 });
 svg.append(svgNode('text',{x:left+width/2,y:350,'text-anchor':'middle','font-size':12,fill:'#213a56'},data.x_label),svgNode('text',{x:15,y:18,'font-size':12,fill:'#213a56'},data.y_label));bindLegend(svg);return svg;
}
export function businessGraph(rows,businesses,axisMax=null){const svg=svgNode('svg',{viewBox:'0 0 720 270',role:'img','aria-label':'사업자별 7일 예상 주문량. 상세 수치는 아래 표에서 확인할 수 있습니다.'});svg.append(svgNode('title',{},'사업자별 예상 주문량 · kg'),svgNode('rect',{x:0,y:0,width:720,height:270,fill:'#ffffff'}));const max=Math.max(axisMax??0,...rows.map(r=>Number(r.predicted_kg)),0);svg.dataset.axisMax=String(max);const width=425,left=140;svg.append(svgNode('line',{x1:left,y1:218,x2:left+width,y2:218,stroke:'#bccbdb'}));for(let i=0;i<=4;i++){const x=left+width*i/4;svg.append(svgNode('line',{x1:x,y1:18,x2:x,y2:218,stroke:'#edf1f6'}));svg.append(svgNode('text',{x,y:240,'text-anchor':'middle','font-size':12,fill:'#60758b'},number(max*i/4,0)));}rows.forEach((r,index)=>{const y=35+index*(170/Math.max(rows.length,1));const label=businesses.find(b=>b.business_id===r.business_id)?.business_name||`사업자 ${r.business_id}`;svg.append(svgNode('text',{x:left-14,y:y+23,'text-anchor':'end','font-size':13,fill:'#35506b'},label));svg.append(svgNode('rect',{x:left,y,width:max?Math.max(0,Number(r.predicted_kg)/max)*width:0,height:35,rx:4,fill:'#2b72bb'}));svg.append(svgNode('text',{x:left+(max?Number(r.predicted_kg)/max*width:0)+8,y:y+23,'font-size':12,fill:'#234968'},number(r.predicted_kg,2)));});svg.append(svgNode('text',{x:700,y:264,'text-anchor':'end','font-size':12,fill:'#60758b'},'kg'));return svg;}
export class GraphDialog{
 url(id,download=false){return graphImageUrl(id,download);}
 constructor(){this.dialog=document.getElementById('graph-dialog');this.content=document.getElementById('graph-dialog-content');this.scale=1;document.getElementById('close-graph').onclick=()=>this.dialog.close();document.getElementById('zoom-in').onclick=()=>this.zoom(.25);document.getElementById('zoom-out').onclick=()=>this.zoom(-.25);}
 zoom(delta){this.scale=Math.max(.5,Math.min(3,this.scale+delta));this.content.style.width=`${this.scale*100}%`;document.getElementById('zoom-label').textContent=`${Math.round(this.scale*100)}%`;}
 open(node,title,caption){if(node.matches?.('svg'))bindLegend(node);this.content.replaceChildren(node);document.getElementById('graph-dialog-title').textContent=title;document.getElementById('graph-dialog-caption').textContent=caption;if(this.glossary){this.glossary.annotate(document.getElementById('graph-dialog-title'),title);this.glossary.annotate(document.getElementById('graph-dialog-caption'),caption);}this.scale=1;this.zoom(0);this.dialog.showModal();}
 image(id,metadata){const img=element('img');img.src=graphImageUrl(id);img.alt=metadata.title;img.onerror=()=>{this.content.replaceChildren(element('p','그림을 읽지 못했습니다. 등록 자료를 확인하세요.','notice error'));};this.open(img,metadata.title,`${metadata.axis} · ${metadata.legend} · ${metadata.note} · 정적 PNG는 계열 표시·숨기기를 지원하지 않습니다. 조회형 그래프에서 범례를 조작하세요.`);}
}
