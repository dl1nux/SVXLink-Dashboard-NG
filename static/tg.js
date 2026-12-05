let statusData=null;
function esc(x){return String(x??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
async function load(){
 try{const r=await fetch("/api/status",{cache:"no-store"});if(!r.ok)throw Error("Status-API HTTP "+r.status);statusData=await r.json();render()}
 catch(e){$("msg").textContent="Backend nicht erreichbar: "+e.message}
}
function render(){
 const q=$("search").value.toLowerCase(),t=statusData.talkgroups||{};
 const entries=Object.entries(t).sort((a,b)=>Number(a[0])-Number(b[0])).filter(([id,n])=>(id+" "+n).toLowerCase().includes(q));
 const custom=new Set((statusData.custom_talkgroups||[]).map(String));
 const formatParts=value=>String(value??"").split(",").map((part,index)=>'<span class="tg-no-break">'+esc(part.trim())+'</span>'+(index<String(value??"").split(",").length-1?', ':'')).join("");
 $("tgs").innerHTML=entries.map(([id,n])=>'<div class="data-row"><span class="tg-entry"><b class="tg-no-break">'+esc(id)+'</b> — '+formatParts(n)+(custom.has(String(id))?' <span class="own-tg-badge">Eigene TG</span>':'')+'</span><button data-tg="'+esc(id)+'">Aufrufen</button></div>').join("")||'<div class="data-row">Keine Treffer</div>';
 const m=statusData.talkgroup_sources||{};
 $("tgmeta").textContent=entries.length+" angezeigt · "+(m.official_count||0)+" offiziell · "+(m.custom_count||0)+" eigene";
}
$("search").oninput=()=>statusData&&render();
$("tgs").onclick=async e=>{
 const b=e.target.closest("[data-tg]");if(!b)return;
 const t=statusData?.dtmf?.talkgroup||{};
 const code=String(t.start??"*")+String(t.prefix??"")+b.dataset.tg+String(t.suffix??"#");
 try{
  b.disabled=true;
  const r=await fetch("/api/dtmf",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({code})});
  let d={};try{d=await r.json()}catch{}
  if(!r.ok)throw Error(d.detail||"DTMF-Aktion fehlgeschlagen");
  $("msg").textContent="Talkgroup "+b.dataset.tg+" wurde an SVXLink übergeben.";
  $("msg").className="notice success";
 }catch(err){$("msg").textContent=err.message;$("msg").className="notice error"}
 finally{b.disabled=false}
};
load();setInterval(load,5000);
