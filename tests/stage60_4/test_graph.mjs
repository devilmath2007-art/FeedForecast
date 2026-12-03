import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
class N{
 constructor(tag){this.tagName=tag;this.children=[];this.attrs={};this.dataset={};this.style={display:''};}
 setAttribute(k,v){this.attrs[k]=String(v);if(k.startsWith('data-'))this.dataset[k.slice(5).replace(/-([a-z])/g,(_,c)=>c.toUpperCase())]=String(v);}
 getAttribute(k){return this.attrs[k]??null;}
 append(...ns){for(const n of ns){n.parent=this;this.children.push(n);}}
 matches(selector){return selector==='svg'?this.tagName==='svg':selector.startsWith('[data-')?Object.hasOwn(this.attrs,selector.slice(1,-1)):false;}
 querySelectorAll(selector){return this.children.flatMap(n=>[...(n.matches(selector)?[n]:[]),...n.querySelectorAll(selector)]);}
 contains(n){return n===this||this.children.some(c=>c.contains(n));}
 closest(selector){return this.matches(selector)?this:this.parent?.closest(selector);}
}
const context=vm.createContext({document:{createElementNS:(_,tag)=>new N(tag)},Number,Math,Set,Object,Array,String,console});
const graph=new vm.SourceTextModule(fs.readFileSync('web/static/js/components/graph.js','utf8'),{context});
await graph.link(()=>new vm.SourceTextModule('export function element(){};export const number=(v,n)=>Number(v).toFixed(n);',{context}));await graph.evaluate();
const {plotGraph,businessGraph,forecastGraph,graphImageUrl,bindLegend}=graph.namespace;let count=0;
const test=(name,f)=>{f();count++;console.log('PASS',name);};
const data={type:'line',title:'test',x_label:'날짜',y_label:'kg',series:[{key:'a',label:'A'},{key:'b',label:'B'}],points:[{x:'2026-11-22',values:{a:2,b:8}},{x:'2026-11-23',values:{a:null,b:9}},{x:'2026-11-24',values:{a:4,b:5}}]};
test('legend toggles one series, preserves values and common axes',()=>{const before=JSON.stringify(data),s=plotGraph(data),axis=[s.dataset.yMin,s.dataset.yMax],b=s.querySelectorAll('[data-legend-key]')[0],groups=s.querySelectorAll('[data-series-key]');s.onclick({target:b,type:'click',preventDefault(){}});assert.equal(groups[0].style.display,'none');assert.equal(groups[1].style.display,'');assert.equal(b.getAttribute('aria-pressed'),'false');assert.deepEqual([s.dataset.yMin,s.dataset.yMax],axis);assert.equal(JSON.stringify(data),before);bindLegend(s);s.onkeydown({target:b,type:'keydown',key:' ',preventDefault(){}});assert.equal(groups[0].style.display,'');});
test('all short range dates and Korean weekday labels appear',()=>{assert.equal(plotGraph(data).querySelectorAll('[data-axis-label]').length,3);const weekday={...data,x_label:'요일(0=월~6=일)',points:Array.from({length:7},(_,i)=>({x:String(i),values:{a:1,b:2}}))};assert.deepEqual(Array.from(plotGraph(weekday).querySelectorAll('[data-axis-label]'),n=>n.textContent),['월요일','화요일','수요일','목요일','금요일','토요일','일요일']);});
test('one-day forecast remains visible and 7-day helper shares plotting contract',()=>{const one=forecastGraph({daily:[{date:'2026-11-22',predicted_kg:'19.75'}]});assert.equal(one.querySelectorAll('[data-series-key]')[0].children.filter(n=>n.tagName==='circle').length,1);assert.equal(one.querySelectorAll('[data-axis-label]').length,1);});
test('business filters retain supplied global kg axis and white background',()=>{const s=businessGraph([{business_id:'1',predicted_kg:'20'}],[],100);assert.equal(s.dataset.axisMax,'100');assert.ok(s.children.some(n=>n.tagName==='rect'&&n.getAttribute('fill')==='#ffffff'));});
test('long date ranges use distinct sparse ticks; negative values and null gaps retained',()=>{const s=plotGraph({...data,points:Array.from({length:30},(_,i)=>({x:String(i),values:{a:i===2?null:-i,b:i}}))});assert.equal(s.querySelectorAll('[data-axis-label]').length,5);assert.equal(s.dataset.yMin,'-29');});
test('corrected image and download URLs use the same explicit revision',()=>{assert.equal(graphImageUrl('research55_103'),'/web-api/graph/research55_103?revision=60-4');assert.equal(graphImageUrl('research55_103',true),'/web-api/graph/research55_103?revision=60-4&download=true');});
console.log('PASSED',count);
