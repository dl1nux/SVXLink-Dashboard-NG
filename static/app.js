const $=id=>document.getElementById(id);
let dashboardCredential=null;
function esc(x){return String(x??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
async function dashboardSendDtmf(code){
 code=String(code||"").trim();
 if(!/^[0-9A-D*#]{1,48}$/i.test(code))throw Error("Ungültige DTMF-Sequenz.");
 if(!dashboardCredential){
  const u=prompt("Admin-Benutzer");if(u===null)throw Error("Abgebrochen");
  const p=prompt("Admin-Passwort");if(p===null)throw Error("Abgebrochen");
  dashboardCredential="Basic "+btoa(u+":"+p);
 }
 let r=await fetch("/api/dtmf",{method:"POST",headers:{"Content-Type":"application/json","Authorization":dashboardCredential},body:JSON.stringify({code})});
 let d={};try{d=await r.json()}catch{}
 if(r.status===401){dashboardCredential=null;throw Error("Anmeldung fehlgeschlagen. Bitte erneut anmelden.")}
 if(!r.ok)throw Error(d.detail||"DTMF-Senden fehlgeschlagen");
 return d;
}
function rows(id,items,empty="Keine Angaben erkannt"){const el=$(id);if(!el)return;el.innerHTML=items?.length?items.map(x=>'<div>'+esc(x)+'</div>').join(""):'<div>'+empty+'</div>'}
function showDiagnostics(items){
 const el=$("system-diagnostics");if(!el)return;
 el.innerHTML=(items||[]).map(x=>'<div class="diagnostic '+(x.level==="error"?"error":x.level==="info"?"info":"warning")+'"><b>'+esc(x.source)+':</b> '+esc(x.message)+'</div>').join("");
 el.hidden=!(items||[]).length;
}
function draw(d){
 const c=d.config||{},s=d.system||{},v=d.summary||{};
 if($("callsign"))$("callsign").textContent=c.callsign||"SVXLink";
 rows("logics",v.logics);rows("modules",v.modules);
 if($("tg-default"))$("tg-default").textContent=v.tg_default||"–";
 if($("tg-monitor"))$("tg-monitor").textContent=v.tg_monitor||"–";
 if($("tg-active"))$("tg-active").textContent=v.tg_active||d.current_tg||"–";
 const rep=$("repeater");if(rep){rep.textContent=v.repeater||"Status nicht erkannt";rep.classList.toggle("off",!v.repeater||/unknown|unbekannt|stopped|idle/i.test(v.repeater))}
 const ref=$("reflector");if(ref){ref.textContent=v.reflector||"Status nicht erkannt";ref.classList.toggle("off",!/connected|verbunden/i.test(v.reflector||""))}
 const el=$("echolink");if(el){el.textContent=d.echolink?.connected?"Aktiv / verbunden":"Nicht verbunden";el.classList.toggle("off",!d.echolink?.connected)}
 if($("echo-users"))$("echo-users").textContent=(d.echolink?.stations||[]).join(", ")||"Keine User verbunden";
 if($("system"))$("system").innerHTML=esc(s.model||"Raspberry Pi")+"<br>CPU "+esc(s.cpu)+"% · RAM "+esc(s.ram)+"%<br>"+esc(s.os||"Linux")+" · "+esc(s.arch||"");
 if($("heard"))$("heard").innerHTML=(d.heard||[]).slice(0,18).map(h=>'<tr><td>'+esc(h.time)+'</td><td>'+esc(h.callsign)+'</td><td>'+esc(h.tg)+'</td><td>'+esc(h.tg_name)+'</td></tr>').join("")||'<tr><td colspan="4">Noch keine Stationen erkannt</td></tr>';
 if($("updated"))$("updated").textContent="Aktualisiert "+new Date().toLocaleTimeString();
 showDiagnostics(d.diagnostics);
}
const sidebarDtmfForm=$("sidebar-dtmf-form");
if(sidebarDtmfForm)sidebarDtmfForm.addEventListener("submit",async e=>{
 e.preventDefault();const input=$("sidebar-dtmf-code"),button=sidebarDtmfForm.querySelector("button");
 try{button.disabled=true;await dashboardSendDtmf(input.value);input.value="";input.placeholder="Gesendet";}catch(err){const box=$("system-diagnostics");if(box){box.hidden=false;box.innerHTML='<div class="diagnostic error">'+esc(err.message)+'</div>'}}finally{button.disabled=false}
});
async function refresh(){try{const r=await fetch("/api/status",{cache:"no-store"});if(!r.ok)throw Error("Status-API antwortet mit HTTP "+r.status);draw(await r.json())}catch(e){if($("callsign"))$("callsign").textContent="Backend nicht erreichbar";showDiagnostics([{level:"error",source:"Dashboard",message:e.message}])}}
refresh();setInterval(refresh,3000);
