const $=id=>document.getElementById(id);
function esc(x){
 return String(x??"").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;").replace(/'/g,"&#39;");
}

async function dashboardSendDtmf(code){
 code=String(code||"").trim();
 if(!/^[0-9A-D*#]{1,48}$/i.test(code))throw Error("Ungültige DTMF-Sequenz.");
 const r=await fetch("/api/dtmf",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({code})});
 let d={};try{d=await r.json()}catch{}
 if(!r.ok)throw Error(d.detail||"DTMF-Senden fehlgeschlagen");
 return d;
}
function rows(id,items,empty="Keine Angaben erkannt"){const el=$(id);if(!el)return;el.innerHTML=items?.length?items.map(x=>'<div>'+esc(x)+'</div>').join(""):'<div>'+empty+'</div>'}
function showDiagnostics(items){
 const el=$("system-diagnostics");if(!el)return;
 el.innerHTML=(items||[]).map(x=>'<div class="diagnostic '+(x.level==="error"?"error":x.level==="info"?"info":"warning")+'"><b>'+esc(x.source)+':</b> '+esc(x.message)+'</div>').join("");
 el.hidden=!(items||[]).length;
}
function setTalkgroupValue(id,value){
 const el=$(id);if(!el)return;
 el.replaceChildren();
 const parts=String(value??"–").split(",");
 parts.forEach((part,index)=>{
  const token=document.createElement("span");
  token.className="tg-status-token";
  token.textContent=part.trim()+(index<parts.length-1?",":"");
  el.appendChild(token);
  if(index<parts.length-1)el.appendChild(document.createElement("wbr"));
 });
}

const HEARD_MODE_KEY="svxlink-heard-view";
function getHeardMode(){
 try{return localStorage.getItem(HEARD_MODE_KEY)==="all"?"all":"unique"}catch{return "unique"}
}
function setHeardMode(mode){
 try{localStorage.setItem(HEARD_MODE_KEY,mode)}catch{}
}
function renderHeardList(items){
 const body=$("heard");if(!body)return;
 const mode=getHeardMode();
 const toggle=$("heard-view-toggle");
 if(toggle){
  toggle.textContent=mode==="unique"?"Alle Einträge":"Zusammengefasst";
  toggle.title=mode==="unique"?"Vollständigen Verlauf anzeigen":"Zusammengefasste Ansicht anzeigen";
  toggle.setAttribute("aria-pressed",mode==="all"?"true":"false");
 }
 let visible=items;
 if(mode==="unique"){
  const seen=new Set();
  visible=items.filter(h=>{
   const raw=String(h.callsign||"").trim();
   const source=String(h.source||"").toUpperCase();
   const key=raw.toUpperCase()+"|"+source;
   if(!key||seen.has(key))return false;
   seen.add(key);return true;
  });
 }
 const highlightedRows=new Set();
 body.innerHTML=visible.map(h=>{
  const raw=String(h.callsign||"").trim();
  const base=raw.split(/[-#]/,1)[0].toUpperCase();
  const link=base&&/^[A-Z0-9]+$/.test(base)?'<a class="qrz-link" href="https://www.qrz.com/db/'+encodeURIComponent(base)+'" target="_blank" rel="noopener noreferrer" title="Rufzeichen auf QRZ.com öffnen">'+esc(base)+'</a>':esc(raw);
  const tg=String(h.tg||"").trim();
  const tgButton=/^\d{1,8}$/.test(tg)?'<button type="button" class="heard-tg-button" data-heard-tg="'+esc(tg)+'" title="Zu Talkgroup '+esc(tg)+' wechseln">↪</button>':"";
  const sourceBadge=h.source==="EchoLink"?' <span class="heard-source-badge echolink">EchoLink</span>':h.source==="Funk"?' <span class="heard-source-badge radio">Funk</span>':"";
  const source=String(h.source||"");
  const speakingKey=raw.toUpperCase()+"|"+source.toUpperCase();
  const currentlySpeaking=source
   ? (window.__svxStatus?.speaking_sources||[]).some(x=>String(x.callsign||"").toUpperCase()===raw.toUpperCase()&&String(x.source||"")===source)
   : String(window.__svxStatus?.speaking_station||"").toUpperCase()===raw.toUpperCase();
  const speaking=currentlySpeaking&&!highlightedRows.has(speakingKey);
  if(speaking)highlightedRows.add(speakingKey);
  return '<tr'+(speaking?' class="heard-speaking"':'')+'><td>'+esc(h.time)+'</td><td>'+link+sourceBadge+(speaking?' <span class="heard-speaking-badge">SPRICHT</span>':"")+'</td><td><span class="heard-tg-value">'+esc(tg)+'</span>'+tgButton+'</td><td>'+esc(h.tg_name)+'</td></tr>';
 }).join("")||'<tr><td colspan="4">Noch keine Stationen erkannt</td></tr>';
}
const heardToggle=$("heard-view-toggle");
if(heardToggle)heardToggle.addEventListener("click",()=>{
 const next=getHeardMode()==="unique"?"all":"unique";
 setHeardMode(next);
 renderHeardList(window.__svxStatus?.heard||[]);
});

function draw(d){
 window.__svxStatus=d;
 const c=d.config||{},s=d.system||{},v=d.summary||{};
 const stationCallsign=String(c.callsign||"SVXLink").trim();
 if($("callsign"))$("callsign").textContent=stationCallsign;
 document.title="SVXLink Dashboard "+stationCallsign;
 rows("logics",v.logics);rows("modules",v.modules);
 setTalkgroupValue("tg-default",v.tg_default||"–");
 setTalkgroupValue("tg-monitor",v.tg_monitor||"–");
 setTalkgroupValue("tg-active",v.tg_active||d.current_tg||"–");
 const rep=$("repeater");if(rep){const repeaterStatus=String(v.repeater||"");const transmitting=/^TX$/i.test(repeaterStatus.trim())||/\bTX\s+ON\b|TRANSMITTER\s+ON|TX START|TRANSMITTING/i.test(repeaterStatus);rep.textContent=repeaterStatus||"Status nicht erkannt";rep.classList.toggle("tx",transmitting);rep.classList.toggle("off",!repeaterStatus||/unknown|unbekannt|stopped|idle/i.test(repeaterStatus))}
 const ref=$("reflector");if(ref){ref.textContent=v.reflector||"Status nicht erkannt";ref.classList.toggle("off",!/connected|verbunden/i.test(v.reflector||""))}
 const el=$("echolink");if(el){el.textContent=d.echolink?.connected?"Aktiv / verbunden":"Nicht verbunden";el.classList.toggle("off",!d.echolink?.connected)}
 if($("echo-users")){
  const active=String(d.echolink?.active_station||"").toUpperCase();
  $("echo-users").innerHTML=(d.echolink?.stations||[]).map(s=>{
   const call=typeof s==="string"?s:s.callsign;
   const name=typeof s==="string"?"":s.name;
   const label=name&&name!==call?call+" ("+name+")":call;
   return '<span class="echo-station'+(active===String(call).toUpperCase()?' speaking':'')+'">'+esc(label)+(active===String(call).toUpperCase()?' · spricht':'')+'</span>';
  }).join("")||"Keine User verbunden";
 }
 if($("system"))$("system").innerHTML=esc(s.model||"Raspberry Pi")+"<br>CPU "+esc(s.cpu)+"% · RAM "+esc(s.ram)+"%<br>"+esc(s.os||"Linux")+" · "+esc(s.arch||"");
 renderHeardList(d.heard||[]);

 if($("updated"))$("updated").textContent="Aktualisiert "+new Date().toLocaleTimeString();
 renderQuickButtons(d.dtmf?.quick_buttons||[]);
 showDiagnostics(d.diagnostics);
}
const sidebarDtmfForm=$("sidebar-dtmf-form");
if(sidebarDtmfForm)sidebarDtmfForm.addEventListener("submit",async e=>{
 e.preventDefault();const input=$("sidebar-dtmf-code"),button=sidebarDtmfForm.querySelector("button");
 const status=$("sidebar-dtmf-message");
 try{button.disabled=true;await dashboardSendDtmf(input.value);input.value="";if(status){status.textContent="DTMF wurde gesendet.";status.className="sidebar-dtmf-message success";}}
 catch(err){if(status){status.textContent=err.message;status.className="sidebar-dtmf-message error";}}
 finally{button.disabled=false}
});
let refreshTimer=null;
async function refresh(){let delay=1000;try{const r=await fetch("/api/status",{cache:"no-store"});if(!r.ok)throw Error("Status-API antwortet mit HTTP "+r.status);const data=await r.json();draw(data);const configured=Number(data.refresh?.status_seconds);if(Number.isFinite(configured))delay=Math.max(500,Math.min(30000,configured*1000))}catch(e){if($("callsign"))$("callsign").textContent="Backend nicht erreichbar";showDiagnostics([{level:"error",source:"Dashboard",message:e.message}])}finally{clearTimeout(refreshTimer);refreshTimer=setTimeout(refresh,delay)}}
refresh();

function renderQuickButtons(buttons){
 const host=$("global-quick-buttons");if(!host)return;
 host.innerHTML=(buttons||[]).map((b,i)=>{
  const bg=/^#[0-9a-f]{6}$/i.test(String(b.color||""))?String(b.color):"";
  const fg=/^#[0-9a-f]{6}$/i.test(String(b.text_color||""))?String(b.text_color):"";
  const style=(bg?'--quick-button-color:'+bg+';':'')+(fg?'--quick-button-text:'+fg+';':'');
  return '<button type="button" class="quick-button" data-quick="'+i+'" data-code="'+esc(b.code||"")+'"'+(style?' style="'+style+'"':'')+'>'+esc(b.label||b.code||"Taste")+'</button>';
 }).join("");
 host.hidden=!(buttons||[]).length;
}
document.addEventListener("click",async e=>{
 const b=e.target.closest("#global-quick-buttons [data-quick]");if(!b)return;
 const msg=$("quick-button-message");
 try{
  b.disabled=true;
  if(msg){msg.textContent="Sende "+b.dataset.code+" …";msg.className="notice";}
  await dashboardSendDtmf(b.dataset.code);
  if(msg){msg.textContent="DTMF-Sequenz "+b.dataset.code+" wurde übergeben.";msg.className="notice success";}
 }catch(err){if(msg){msg.textContent=err.message;msg.className="notice error";}}
 finally{b.disabled=false;}
});

document.addEventListener("click",async e=>{
 const b=e.target.closest("[data-heard-tg]");if(!b)return;
 const d=window.__svxStatus||{};
 const t=d.dtmf?.talkgroup||{};
 const code=String(t.start??"*")+String(t.prefix??"")+b.dataset.heardTg+String(t.suffix??"#");
 try{
  b.disabled=true;
  const r=await fetch("/api/dtmf",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({code})});
  let result={};try{result=await r.json()}catch{}
  if(!r.ok)throw Error(result.detail||"Talkgroup-Wechsel fehlgeschlagen");
  const msg=$("quick-button-message");
  if(msg){msg.textContent="Talkgroup "+b.dataset.heardTg+" wurde an SVXLink übergeben.";msg.className="notice success";}
 }catch(err){
  const msg=$("quick-button-message");
  if(msg){msg.textContent=err.message;msg.className="notice error";}
 }finally{b.disabled=false}
});
