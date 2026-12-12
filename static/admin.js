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
  if(r.headers.get("X-Admin-Session")==="revoked"){
   window.location.replace("/");
   throw Error("Du wurdest abgemeldet.");
  }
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

const adminLogoutButton=document.getElementById("admin-logout");
if(adminLogoutButton)adminLogoutButton.onclick=async()=>{
 adminLogoutButton.disabled=true;
 try{
  const response=await fetch("/api/admin/logout",{method:"POST",credentials:"same-origin"});
  if(!response.ok){let data={};try{data=await response.json()}catch{}throw Error(data.detail||"Abmeldung fehlgeschlagen");}
  window.location.replace("/");
 }catch(error){
  alert(error.message);
  adminLogoutButton.disabled=false;
 }
};

let quickButtons=[];
function renderQuickButtonsEditor(){
 const host=$("quick-buttons-editor");if(!host)return;
 host.innerHTML=quickButtons.map((b,i)=>'<div class="quick-button-edit-row" data-index="'+i+'"><div class="quick-button-edit-fields"><label>Name<input data-field="label" maxlength="40" value="'+esc(b.label)+'" required></label><label>DTMF-Code<input data-field="code" maxlength="48" value="'+esc(b.code)+'" required></label><label>Buttonfarbe<input data-field="color" type="color" value="'+esc(/^#[0-9a-f]{6}$/i.test(b.color||"")?b.color:"#1769aa")+'"></label><label>Textfarbe<input data-field="text_color" type="color" value="'+esc(/^#[0-9a-f]{6}$/i.test(b.text_color||"")?b.text_color:"#ffffff")+'"></label></div><div class="quick-button-edit-actions"><button type="button" class="secondary" data-move="-1" '+(i===0?"disabled":"")+'>↑</button><button type="button" class="secondary" data-move="1" '+(i===quickButtons.length-1?"disabled":"")+'>↓</button><button type="button" class="danger" data-remove>Entfernen</button></div></div>').join("")||'<div class="muted">Noch keine Schnellwahltasten angelegt.</div>';
}
async function loadQuickButtons(){
 try{const d=await req("/api/admin/quick-buttons");quickButtons=Array.isArray(d.buttons)?d.buttons:[];renderQuickButtonsEditor()}
 catch(e){$("quick-buttons-message").textContent=e.message;$("quick-buttons-message").className="notice error"}
}
function readQuickButtonsEditor(){
 return [...document.querySelectorAll(".quick-button-edit-row")].map(row=>{
  const value=field=>row.querySelector('[data-field="'+field+'"]').value.trim();
  return {label:value("label"),code:value("code").toUpperCase(),color:value("color"),text_color:value("text_color")};
 });
}
const quickEditor=$("quick-buttons-editor");
if(quickEditor)quickEditor.addEventListener("click",e=>{
 const row=e.target.closest(".quick-button-edit-row");if(!row)return;
 const index=Number(row.dataset.index);
 if(e.target.closest("[data-remove]")){quickButtons=readQuickButtonsEditor();quickButtons.splice(index,1);renderQuickButtonsEditor();return}
 const move=e.target.closest("[data-move]");if(move){quickButtons=readQuickButtonsEditor();const next=index+Number(move.dataset.move);if(next>=0&&next<quickButtons.length){[quickButtons[index],quickButtons[next]]=[quickButtons[next],quickButtons[index]];renderQuickButtonsEditor()}}
});
const addQuickButton=$("quick-button-add");
if(addQuickButton)addQuickButton.onclick=()=>{quickButtons=readQuickButtonsEditor();if(quickButtons.length>=30){$("quick-buttons-message").textContent="Maximal 30 Buttons möglich.";return}quickButtons.push({label:"Neuer Button",code:"",color:"#1769aa",text_color:"#ffffff"});renderQuickButtonsEditor()};
const saveQuickButtons=$("quick-buttons-save");
if(saveQuickButtons)saveQuickButtons.onclick=async()=>{
 const buttons=readQuickButtonsEditor();
 if(buttons.some(b=>!b.label||b.label.length>40||!/^[0-9A-D*#]{1,48}$/i.test(b.code))){$("quick-buttons-message").textContent="Bitte alle Namen und DTMF-Codes prüfen (0–9, A–D, * und #).";$("quick-buttons-message").className="notice error";return}
 saveQuickButtons.disabled=true;
 try{const d=await req("/api/admin/quick-buttons",{method:"PUT",body:JSON.stringify({buttons})});quickButtons=d.buttons;renderQuickButtonsEditor();$("quick-buttons-message").textContent="Schnellwahltasten gespeichert."; $("quick-buttons-message").className="notice success"}
 catch(e){$("quick-buttons-message").textContent=e.message;$("quick-buttons-message").className="notice error"}
 finally{saveQuickButtons.disabled=false}
};


// Personal settings backup: browser download and file picker upload.
const settingsExport = $("settings-export");
const settingsImport = $("settings-import");
const settingsFile = $("settings-file");
const settingsMessage = $("settings-transfer-message");
if (settingsExport) settingsExport.onclick = async () => {
 settingsExport.disabled = true;
 settingsMessage.textContent = "Export wird vorbereitet …"; settingsMessage.className = "notice";
 try {
  const payload = await req("/api/admin/settings/export");
  const blob = new Blob([JSON.stringify(payload, null, 2) + "\n"], {type:"application/json;charset=utf-8"});
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a"); link.href = url; link.download = "svxlink-dashboard-einstellungen.json";
  document.body.appendChild(link); link.click(); link.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000);
  settingsMessage.textContent = "Exportdatei wurde erstellt. Bewahre sie für den Gerätewechsel sicher auf.";
  settingsMessage.className = "notice success";
 } catch (e) { settingsMessage.textContent = e.message; settingsMessage.className = "notice error"; }
 finally { settingsExport.disabled = false; }
};
if (settingsImport && settingsFile) {
 settingsImport.onclick = () => { settingsFile.value = ""; settingsFile.click(); };
 settingsFile.onchange = async () => {
  const file = settingsFile.files && settingsFile.files[0]; if (!file) return;
  if (file.size > 1024 * 1024) { settingsMessage.textContent = "Die Datei ist größer als 1 MiB."; settingsMessage.className = "notice error"; return; }
  try {
   const payload = JSON.parse(await file.text());
   if (!payload || payload.format !== "svxlink-dashboard-personal-settings" || payload.schema_version !== 1 || !Array.isArray(payload.quick_buttons) || !payload.custom_talkgroups || typeof payload.custom_talkgroups !== "object" || Array.isArray(payload.custom_talkgroups)) throw Error("Die Datei ist kein gültiger SVXLink-Dashboard-Einstellungenexport.");
   const buttonCount = payload.quick_buttons.length, tgCount = Object.keys(payload.custom_talkgroups).length;
   if (buttonCount > 30 || tgCount > 1000) throw Error("Die Datei enthält zu viele Einträge.");
   const ok = confirm("Import aus " + file.name + "?\n\n" + buttonCount + " DTMF-Schnellwahltasten\n" + tgCount + " eigene Talkgroups\n\nDie aktuell gespeicherten eigenen Einstellungen werden vollständig ersetzt. Offizielle Talkgroups und SVXLink-Konfiguration bleiben unverändert.");
   if (!ok) return;
   settingsImport.disabled = true; settingsMessage.textContent = "Einstellungen werden importiert …"; settingsMessage.className = "notice";
   const result = await req("/api/admin/settings/import", {method:"POST", body:JSON.stringify(payload)});
   settingsMessage.textContent = "Import erfolgreich: " + result.quick_button_count + " Schnellwahltasten und " + result.talkgroup_count + " eigene Talkgroups übernommen.";
   settingsMessage.className = "notice success";
   await loadQuickButtons(); await load();
  } catch (e) { settingsMessage.textContent = e.message; settingsMessage.className = "notice error"; }
  finally { settingsImport.disabled = false; settingsFile.value = ""; }
 };
}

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
const dashboardRestartButton=$("dashboard-restart"),dashboardRestartStatus=$("dashboard-restart-status");
if(dashboardRestartButton)dashboardRestartButton.onclick=async()=>{
 if(!confirm("Dashboard-Dienst jetzt neu starten? Die Admin-Seite wird danach automatisch neu geladen."))return;
 dashboardRestartButton.disabled=true;
 if(dashboardRestartStatus)dashboardRestartStatus.textContent="Neustart wird vorbereitet …";
 try{
  const d=await req("/api/admin/restart-dashboard",{method:"POST",body:"{}"});
  if(dashboardRestartStatus){dashboardRestartStatus.textContent=d.message||"Dashboard wird neu gestartet …";dashboardRestartStatus.className="notice success"}
  setTimeout(()=>window.location.reload(),5000);
 }catch(e){
  if(dashboardRestartStatus){dashboardRestartStatus.textContent=e.message;dashboardRestartStatus.className="notice error"}
  dashboardRestartButton.disabled=false;
 }
};

document.querySelectorAll("[data-action]").forEach(b=>b.onclick=async()=>{
 if(!confirm("Aktion wirklich ausführen?"))return;
 b.disabled=true;
 try{
  const d=await req("/api/admin/"+b.dataset.action,{method:"POST",body:"{}"});
  // Successful system actions intentionally stay silent; errors remain visible.
 }catch(e){alert("Systemaktion fehlgeschlagen:\n"+e.message)}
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
const systemUpdateButton=$("system-update-start"),systemUpdateOutputButton=$("system-update-output");
const systemUpdateStatus=$("system-update-status"),systemUpdateDialog=$("system-update-dialog");
const systemUpdateLog=$("system-update-log");
let systemUpdatePoll=null;
function showSystemUpdate(d){
 if(!systemUpdateStatus)return;
 const labels={idle:"Noch kein Systemupdate ausgeführt.",running:"🟡 Update läuft",success:"🟢 Update erfolgreich abgeschlossen",error:"🔴 Update mit Fehler abgebrochen",reboot_required:"🟠 Neustart erforderlich",rebooted:"🟢 Neustart durchgeführt"};
 let statusText=labels[d.state]||d.message||"Status unbekannt";
 if(d.updated_at&&d.state!=="idle")statusText+=" · "+new Date(d.updated_at).toLocaleString();
 systemUpdateStatus.textContent=statusText;
 systemUpdateStatus.className="notice "+(d.state==="error"?"error":["success","rebooted"].includes(d.state)?"success":"");
 if(systemUpdateButton)systemUpdateButton.disabled=d.state==="running";
 if(systemUpdateLog&&typeof d.output==="string"){
  const wasAtBottom=systemUpdateLog.scrollHeight-systemUpdateLog.scrollTop-systemUpdateLog.clientHeight<40;
  systemUpdateLog.textContent=d.output||"Noch keine Ausgabe vorhanden.";
  if(wasAtBottom)systemUpdateLog.scrollTop=systemUpdateLog.scrollHeight;
 }
}
async function refreshSystemUpdate(){
 try{const d=await req("/api/admin/system-update");showSystemUpdate(d);return d}
 catch(e){if(systemUpdateStatus)systemUpdateStatus.textContent=e.message;return null}
}
async function pollSystemUpdate(){
 const d=await refreshSystemUpdate();
 if(d&&d.state==="running")systemUpdatePoll=setTimeout(pollSystemUpdate,2000);
}
if(systemUpdateButton)systemUpdateButton.onclick=async()=>{
 if(!confirm("Systempakete jetzt mit apt update und apt upgrade aktualisieren? Das kann einige Minuten dauern. SVXLink- und andere Systempakete können dabei ebenfalls aktualisiert werden."))return;
 systemUpdateButton.disabled=true;
 try{await req("/api/admin/system-update",{method:"POST",body:"{}"});if(systemUpdatePoll)clearTimeout(systemUpdatePoll);pollSystemUpdate()}
 catch(e){if(systemUpdateStatus)systemUpdateStatus.textContent=e.message;systemUpdateButton.disabled=false}
};
if(systemUpdateOutputButton)systemUpdateOutputButton.onclick=async()=>{
 await refreshSystemUpdate();
 if(systemUpdateDialog&&typeof systemUpdateDialog.showModal==="function")systemUpdateDialog.showModal();
};
const systemUpdateClose=$("system-update-close");
if(systemUpdateClose)systemUpdateClose.onclick=()=>systemUpdateDialog.close();
refreshSystemUpdate().then(d=>{if(d&&d.state==="running")pollSystemUpdate()});
load();
loadQuickButtons();
