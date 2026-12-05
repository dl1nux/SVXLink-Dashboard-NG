// Admin login uses a server-validated HttpOnly cookie (12-hour lifetime).
let loginPromise=null;
function auth(){
 if(loginPromise)return loginPromise;
 loginPromise=new Promise(resolve=>{
  let modal=document.getElementById("admin-login-modal");
  if(!modal){
   modal=document.createElement("div");modal.id="admin-login-modal";modal.className="admin-login-overlay";
   modal.innerHTML='<form class="admin-login-card"><h2>Administrator-Anmeldung</h2><label for="admin-login-user">Benutzername</label><input id="admin-login-user" name="username" type="text" autocomplete="username" required><label for="admin-login-pass">Passwort</label><input id="admin-login-pass" name="password" type="password" autocomplete="current-password" required><div class="admin-login-actions"><button type="submit">Anmelden</button><button type="button" class="secondary" data-cancel>Abbrechen</button></div><div class="admin-login-error" role="alert"></div></form>';
   document.body.appendChild(modal);
  }
  const form=modal.querySelector("form"),user=modal.querySelector("#admin-login-user"),pass=modal.querySelector("#admin-login-pass"),error=modal.querySelector(".admin-login-error");
  modal.hidden=false;error.textContent="";user.value="";pass.value="";user.focus();
  const finish=value=>{modal.hidden=true;form.removeEventListener("submit",submit);modal.querySelector("[data-cancel]").removeEventListener("click",cancel);loginPromise=null;resolve(value)};
  const cancel=()=>finish(false);
  const submit=async e=>{
   e.preventDefault();
   try{
    const raw=user.value+":"+pass.value;
    const basic="Basic "+btoa(unescape(encodeURIComponent(raw)));
    const response=await fetch("/api/admin/login",{method:"POST",headers:{Authorization:basic},credentials:"same-origin"});
    let data={};try{data=await response.json()}catch{}
    if(!response.ok)throw Error(data.detail||"Anmeldung fehlgeschlagen");
    pass.value="";
    finish(true);
   }catch(err){error.textContent=err.message;pass.focus()}
  };
  form.addEventListener("submit",submit);modal.querySelector("[data-cancel]").addEventListener("click",cancel);
 });
 return loginPromise;
}
async function req(url,opt={}){
 const run=()=>fetch(url,{...opt,credentials:"same-origin",headers:{...(opt.headers||{}),...(opt.body?{"Content-Type":"application/json"}:{})}});
 let r=await run();
 if(r.status===401){
  let d={};try{d=await r.clone().json()}catch{}
  const ok=await auth();if(!ok)throw Error("Anmeldung abgebrochen");
  r=await run();
 }
 let d={};try{d=await r.json()}catch{}
 if(r.status===401)throw Error(d.detail||"Anmeldung fehlgeschlagen");
 if(!r.ok)throw Error(d.detail||"HTTP "+r.status);
 return d;
}
function esc(x){return String(x??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
async function load(){
 try{
  const d=await req("/api/admin/talkgroups");
  $("custom-list").innerHTML=Object.entries(d.custom).sort((a,b)=>Number(a[0])-Number(b[0])).map(([id,n])=>'<div class="data-row"><span><b>'+esc(id)+'</b> — '+esc(n)+(d.official[id]?' <small>(überschreibt offiziell)</small>':'')+'</span><button class="danger" data-delete="'+esc(id)+'">Löschen</button></div>').join("")||'<div class="data-row">Keine eigenen Einträge</div>';
  $("import-msg").textContent="Letzter Import: "+(d.last_import?new Date(d.last_import).toLocaleString():"noch keiner");
  try{
   const pty=await req("/api/admin/pty");
   $("admin-pty-info").textContent=pty.error||("Verwendeter PTY-Pfad: "+(pty.path||"nicht erkannt")+" ("+(pty.source||"unbekannte Quelle")+")"+(pty.writable?" · Schreibzugriff vorhanden":" · kein Schreibzugriff"));
   $("admin-pty-info").className="notice"+(pty.error||!pty.writable?" error":" success");
  }catch(e){$("admin-pty-info").textContent=e.message;$("admin-pty-info").className="notice error"}

 }catch(e){$("import-msg").textContent=e.message}
}
$("import").onclick=async()=>{
 if(!confirm("Offizielle Liste jetzt aktualisieren?"))return;
 try{const d=await req("/api/admin/talkgroups/import",{method:"POST",body:"{}"});$("import-msg").textContent=d.count+" Talkgroups importiert";await load()}
 catch(e){$("import-msg").textContent=e.message}
};
$("custom-form").onsubmit=async e=>{
 e.preventDefault();
 try{await req("/api/admin/talkgroups/custom",{method:"POST",body:JSON.stringify({id:$("tg-id").value,name:$("tg-name").value})});$("tg-id").value="";$("tg-name").value="";await load()}
 catch(err){alert(err.message)}
};
$("custom-list").onclick=async e=>{
 const b=e.target.closest("[data-delete]");if(!b||!confirm("Eigene Talkgroup löschen?"))return;
 try{await req("/api/admin/talkgroups/custom/"+encodeURIComponent(b.dataset.delete),{method:"DELETE"});await load()}
 catch(err){alert(err.message)}
};
document.querySelectorAll("[data-action]").forEach(b=>b.onclick=async()=>{
 if(!confirm("Aktion wirklich ausführen?"))return;
 b.disabled=true;
 try{
  const d=await req("/api/admin/"+b.dataset.action,{method:"POST",body:"{}"});
  // Successful system actions intentionally stay silent; errors remain visible.
 }catch(e){alert("Systemaktion fehlgeschlagen:\\n"+e.message)}
 finally{b.disabled=false}
});

const updateButton=$("dashboard-update"),updateStatus=$("dashboard-update-status");
let updatePoll=null;
function showUpdateStatus(d){
 if(!updateStatus)return;
 const labels={idle:"Noch kein Update ausgeführt.",checking:"Prüfe GitHub …",updating:"Neue Version wird installiert …",restarting:"Update installiert; Dienst startet neu …",success:d.message||"Update erfolgreich.",error:d.message||"Update fehlgeschlagen."};
 let text=labels[d.state]||d.message||"Status unbekannt";
 if(d.current_commit)text+=" · Commit "+d.current_commit.slice(0,7);
 if(d.updated_at)text+=" · "+new Date(d.updated_at).toLocaleString();
 updateStatus.textContent=text;
 updateStatus.className=d.state==="error"?"error":d.state==="success"?"success":"muted";
 if(updateButton)updateButton.disabled=["checking","updating","restarting"].includes(d.state);
}
async function refreshUpdateStatus(){try{const d=await req("/api/admin/update");showUpdateStatus(d);return d}catch(e){if(updateStatus)updateStatus.textContent=e.message;return null}}
async function pollUpdate(){const d=await refreshUpdateStatus();if(d&&["checking","updating","restarting"].includes(d.state))updatePoll=setTimeout(pollUpdate,2500)}
if(updateButton)updateButton.onclick=async()=>{
 if(!confirm("Nach einer neuen Dashboard-Version auf GitHub suchen und diese installieren?"))return;
 updateButton.disabled=true;if(updateStatus)updateStatus.textContent="Update wird gestartet …";
 try{await req("/api/admin/update",{method:"POST",body:"{}"});if(updatePoll)clearTimeout(updatePoll);pollUpdate()}
 catch(e){if(updateStatus)updateStatus.textContent=e.message;updateButton.disabled=false}
};
refreshUpdateStatus().then(d=>{if(d&&["checking","updating","restarting"].includes(d.state))pollUpdate()});
load();
