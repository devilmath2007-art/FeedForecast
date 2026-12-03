import {api,element} from './common.js?v=55';
const labels={SAME:'동일',CHANGED:'변경',UNKNOWN:'확인 불가'},scopes={FULL:'전체',PARTIAL:'부분',UNKNOWN:'범위 확인 불가'};
export class FreshnessView{
 constructor(host){this.sequence=0;this.host=host;this.scope=null;this.text=element('p','최신성 확인 전 · 확인 불가');this.text.setAttribute('role','status');this.button=element('button','선택 결과 최신성 다시 확인');this.button.type='button';this.button.disabled=true;this.button.onclick=()=>this.refresh();host.append(this.text,this.button);}
 clear(){this.sequence++;this.scope=null;this.button.disabled=true;this.text.setAttribute('data-freshness','UNKNOWN');this.text.textContent='현재 선택 결과 없음 · 최신성 확인 불가';}
 select(scope){this.scope={...scope};return this.refresh();}
 async refresh(){if(!this.scope)return;const token=++this.sequence,p=new URLSearchParams(this.scope);this.text.setAttribute('data-freshness','UNKNOWN');this.text.textContent='선택 결과의 현재 데이터 지문·모델 버전 비교 중…';this.button.disabled=true;
  try{const d=await api('/web-api/freshness?'+p);if(token!==this.sequence)return;
   this.text.textContent=`선택 결과 ${d.selected_run_id||d.selected_id} · 저장 범위 ${scopes[d.stored_scope]} / 현재 조회 ${scopes[d.view_scope]} · 최신성 비교 ${labels[d.state]} · 데이터 ${labels[d.data.state]} (${d.data.compared_files}/${d.data.current_files}개 비교): ${d.data.reason} · 모델 ${labels[d.model.state]} (${d.model.recorded_version||'기록 없음'} → ${d.model.current_version||'확인 불가'}) · ${d.model.reason} · 확인 ${d.checked_at} · ${d.note}`;
   this.text.setAttribute('data-freshness',d.state);
  }catch(e){if(token!==this.sequence)return;this.text.textContent='선택 결과 최신성 확인 불가 · '+e.message;this.text.setAttribute('data-freshness','UNKNOWN');}
  finally{if(token===this.sequence)this.button.disabled=false;}
 }
}
