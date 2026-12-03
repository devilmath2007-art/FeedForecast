// Status transport failures are not job failures. No POST/re-submission occurs here.
export class RunMonitor{
 constructor({read,restore,update,storage,setTimer=setTimeout,clearTimer=clearTimeout}){Object.assign(this,{read,restore,update,storage,setTimer,clearTimer});this.sequence=0;this.id=null;this.last=null;this.busy=false;this.timer=null;}
 start(id){this.clearTimer(this.timer);const token=++this.sequence;if(!id)return;const last=this.id===id?this.last:null;this.id=id;this.last=last;this.busy=true;this.failures=0;this.storage.setItem('feedforecast-active-run',id);this.update({connection:'CONNECTING',id,last:this.last,busy:true});return this.tick(token);}
 async tick(token){
  let timeout;
  try{
   const data=await Promise.race([this.read(this.id),new Promise((_,reject)=>{timeout=this.setTimer(()=>reject(new Error('상태 요청 시간 초과')),10000);})]);this.clearTimer(timeout);
   if(token!==this.sequence)return;
   if(!['QUEUED','RUNNING','COMPLETED','FAILED','INTERRUPTED'].includes(data.state))throw new Error('알 수 없는 실행 상태');
   this.last=data;this.update({connection:'CONNECTED',id:this.id,last:data,busy:true});
   if(['QUEUED','RUNNING'].includes(data.state)){this.failures=0;this.timer=this.setTimer(()=>this.tick(token),500);return;}
   await this.restore(data);if(token!==this.sequence)return;
   this.busy=false;this.failures=0;this.storage.removeItem('feedforecast-active-run');this.update({connection:'RESTORED',id:this.id,last:data,busy:false});
  }catch(error){
   this.clearTimer(timeout);if(token!==this.sequence)return;
   this.failures++;const retry=this.failures<=3;this.busy=true;
   this.update({connection:retry?'RETRYING':'PAUSED',id:this.id,last:this.last,busy:true,error,attempt:this.failures});
   if(retry)this.timer=this.setTimer(()=>this.tick(token),1000*2**(this.failures-1));
  }
 }
 reconnect(){return this.start(this.id||this.storage.getItem('feedforecast-active-run'));}
}
