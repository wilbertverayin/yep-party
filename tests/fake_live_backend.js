(()=>{
const Q=new URLSearchParams(location.search),U=Q.get('u')||'anon',HOST=Q.get('host')==='1',NODB=Q.get('nodb')==='1';
const realLS=window.localStorage;
const fake={getItem:k=>realLS.getItem(U+':'+k),setItem:(k,v)=>realLS.setItem(U+':'+k,v),removeItem:k=>realLS.removeItem(U+':'+k),key:i=>null,get length(){return 0}};
const keysProxy=new Proxy(fake,{ownKeys:()=>Object.keys(realLS).filter(k=>k.startsWith(U+':')).map(k=>k.slice(U.length+1)),getOwnPropertyDescriptor:(t,k)=>k in t?Object.getOwnPropertyDescriptor(t,k):{enumerable:true,configurable:true,value:realLS.getItem(U+':'+k)}});
Object.defineProperty(window,'localStorage',{value:keysProxy,configurable:true});
window.__xss=0;
const peer=U+'-'+Math.random().toString(36).slice(2,6),bc=new BroadcastChannel('room');let mine={};const others=new Map();const hs=[];
const snap=()=>[{peer,by:null,isMe:true,sameTab:true,kind:'viewer',guest:false,presence:JSON.parse(JSON.stringify(mine)),updatedAt:Date.now()},...others.values()];
const fire=()=>{const ps=snap();hs.forEach(h=>h({peers:ps,joined:[],left:[],updated:[]}));};
bc.onmessage=e=>{const m=e.data;if(m.t==='p'){others.set(m.peer,{peer:m.peer,by:m.by||null,isMe:false,sameTab:false,kind:'viewer',guest:false,presence:m.p,updatedAt:Date.now()});fire();}else if(m.t==='hello'){bc.postMessage({t:'p',peer,by:U,p:mine});}else if(m.t==='bye'){others.delete(m.peer);fire();}else if(m.t==='db'){dbFire(m.path);}};
window.addEventListener('pagehide',()=>bc.postMessage({t:'bye',peer}));
const room={presence(patch){const next={...mine};for(const k in patch){if(patch[k]===null)delete next[k];else next[k]=patch[k];}const sz=new TextEncoder().encode(JSON.stringify(next)).length;window.__presSize=sz;if(sz>4096)return Promise.reject({code:'invalid_argument',message:'presence over 4 KiB ('+sz+')'});mine=JSON.parse(JSON.stringify(next));bc.postMessage({t:'p',peer,by:U,p:mine});setTimeout(fire,0);return Promise.resolve();},
  onPeers(h){hs.push(h);setTimeout(()=>{bc.postMessage({t:'hello'});fire();},0);return()=>{};},onConnection(h){setTimeout(()=>h(true),0);return()=>{};},peers:snap,connected:()=>true,emit:()=>Promise.resolve(),on:()=>()=>{}};
// db
const DBK='__db';const load=()=>JSON.parse(realLS.getItem(DBK)||'{}');const save=d=>realLS.setItem(DBK,JSON.stringify(d));
const subs=[];function dbFire(path){for(const s of subs)if(s.match(path))s.run();}
const docSnap=(path,d)=>({exists:path in d,data:()=>d[path]===undefined?undefined:JSON.parse(JSON.stringify(d[path])),id:path.split('/').pop(),metadata:{fromCache:false}});
function canWrite(path){const [col,id]=path.split('/');if(col==='party')return HOST;if(['words','truths','votes'].includes(col))return HOST||id===U;return HOST;}
const db={doc(path){return{set(v){if(!canWrite(path))return Promise.reject({code:'permission_denied',message:'not permitted'});const d=load();d[path]=JSON.parse(JSON.stringify(v));save(d);bc.postMessage({t:'db',path});dbFire(path);return Promise.resolve();},
  get(){return Promise.resolve(docSnap(path,load()));},onSnapshot(fn){const s={match:p=>p===path,run:()=>fn(docSnap(path,load()))};subs.push(s);setTimeout(s.run,0);return()=>{};}};},
  collection(col){return{onSnapshot(fn){const s={match:p=>p.startsWith(col+'/'),run:()=>{const d=load();fn({docs:Object.keys(d).filter(k=>k.startsWith(col+'/')&&k.split('/').length===2).map(k=>docSnap(k,d))});}};subs.push(s);setTimeout(s.run,0);return()=>{};}};}};
const NOACCT=Q.get('noacct')==='1';const user={canEdit:()=>Promise.resolve(HOST),isOwner:()=>Promise.resolve(HOST),id:()=>Promise.resolve(NOACCT?null:U),me:()=>Promise.resolve({id:NOACCT?null:U,name:'',email:NOACCT?null:U+'@example.com',avatarUrl:'',color:'#888',isOwner:HOST,canEdit:HOST})};
const assets={upload(blob,o){window.__uploads=(window.__uploads||0)+1;const id=('a'+Math.random().toString(36).slice(2)+'0000000000000000000000000000').slice(0,32);return Promise.resolve({id,url:'/_blob/'+id,sizeBytes:blob.size,contentType:o&&o.type});},delete:()=>Promise.resolve({deleted:true}),list:()=>Promise.resolve({assets:[],usage:{}})};
window.claude={use:n=>new Promise(r=>setTimeout(()=>r(n==='room'?room:n==='db'?(NODB?null:db):n==='user'?user:n==='assets'?assets:null),30))};
})();
