export function element(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;}
export async function api(url){const response=await fetch(url,{headers:{Accept:'application/json'},cache:'no-cache'});let data;try{data=await response.json();}catch{throw new Error('서버 응답 형식을 확인하세요.');}if(!response.ok){const error=new Error(typeof data.error==='string'?data.error:data.error?.message||'요청 조건 또는 지원 범위를 확인하세요.');error.code=data.code;error.status=response.status;throw error;}return data;}
export function number(value,digits=2){if(value===null||value===undefined||value==='')return '—';if(!Number.isFinite(Number(value)))return String(value);return new Intl.NumberFormat('ko-KR',{maximumFractionDigits:digits,minimumFractionDigits:digits}).format(Number(value));}
export function cellValue(column,value){if(value===null)return '—';if(column==='feeding_stage')return ({GROWING:'육성기',EARLY_FATTENING:'비육 전기',LATE_FATTENING:'비육 후기',ALL:'전체 단계'})[value]||String(value);if(column.endsWith('_id')||column.includes('number')||column.includes('code'))return String(value);if(column.endsWith('_kg'))return number(value);return String(value);}
export class TaskState{
 constructor(host,badge){this.host=host;this.badge=badge;this.sequence=0;}
 cancel(){this.sequence++;this.host.textContent='저장 조회 대기 · 신규 분석 미실행';this.badge.textContent='저장 조회 대기';}
 async run(label,fn){const token=++this.sequence;const start=performance.now();const update=()=>{if(token!==this.sequence)return;this.host.textContent=`${label} · 조회 중 · 경과 ${((performance.now()-start)/1000).toFixed(1)}초`;this.badge.textContent='저장 결과 조회 중';};update();const timer=setInterval(update,100);try{const result=await fn();if(token===this.sequence){this.host.textContent=`${label} · ${result?.state==='EMPTY'?'자료 없음':'완료'} · 경과 ${((performance.now()-start)/1000).toFixed(2)}초 · 신규 분석 미실행`;this.badge.textContent=result?.state==='EMPTY'?'조건에 맞는 자료 없음':'저장 결과 조회 완료';}return result;}catch(error){if(token===this.sequence){this.host.textContent=`${label} · 실패 · 경과 ${((performance.now()-start)/1000).toFixed(2)}초`;this.badge.textContent='조회 실패';}throw error;}finally{clearInterval(timer);}}
}

// A query owns its applied conditions and response generation. Draft controls never own results.
export class QueryState{
 constructor(form,clear){this.sequence=0;this.clear=clear;this.dirty=false;this.status='IDLE';this.node=element('p','','notice');this.node.setAttribute('role','status');this.node.id=form.id+'-query-state';form.after(this.node);for(const event of ['input','change'])form.addEventListener(event,()=>{this.dirty=true;this.paint();});}
 paint(){const labels={IDLE:'조회 조건을 적용하세요.',LOADING:'적용한 조건의 저장 자료 조회 중…',READY:'마지막 적용 조건의 결과입니다.',EMPTY:'마지막 적용 조건에 맞는 자료가 없습니다. 수량 0을 뜻하지 않습니다.',FAILED:'현재 조회는 실패했습니다. 이전 결과는 비활성화했습니다.'};this.node.textContent=(this.dirty?'입력 변경 미적용 · 조회 버튼으로 적용하세요. ':'')+labels[this.status];}
 begin(){const token=++this.sequence;this.dirty=false;this.status='LOADING';this.clear();this.paint();return token;}
 current(token){return token===this.sequence;}
 finish(token,empty=false){if(!this.current(token))return;this.status=empty?'EMPTY':'READY';this.paint();}
 fail(token){if(!this.current(token))return false;this.clear();this.status='FAILED';this.paint();return true;}
 cancel(){this.sequence++;this.clear();this.status='IDLE';this.paint();}
}
