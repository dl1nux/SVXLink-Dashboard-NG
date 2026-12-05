let credential=null;async function authFetch(url,opt){if(!credential){const u=prompt("Admin-Benutzer");if(u===null)throw Error("Abgebrochen");const p=prompt("Admin-Passwort");if(p===null)throw Error("Abgebrochen");credential="Basic "+btoa(u+":"+p)}opt.headers={...(opt.headers||{}),Authorization:credential};let r=await fetch(url,opt);if(r.status===401){credential=null;throw Error("Anmeldung fehlgeschlagen")}return r}const $=id=>document.getElementById(id),keys=["1","2","3","A","4","5","6","B","7","8","9","C","*","0","#","D"];$("keypad").innerHTML=keys.map(k=>'<button type="button" data-key="'+k+'">'+k+'</button>').join("");$("keypad").onclick=e=>{const b=e.target.closest("[data-key]");if(b)$("code").value+=b.dataset.key};$("clear").onclick=()=>$("code").value="";$("back").onclick=()=>$("code").value=$("code").value.slice(0,-1);$("send").onclick=async()=>{const code=$("code").value.trim();if(!code)return;$("msg").textContent="Sende …";try{const r=await authFetch("/api/dtmf",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({code})});const d=await r.json();if(!r.ok)throw Error(d.detail||"Senden fehlgeschlagen");$("msg").textContent="DTMF-Sequenz wurde übergeben.";$("code").value=""}catch(e){$("msg").textContent=e.message}};
async function loadQuickButtons(){
 const host=$("quick-buttons");if(!host)return;
 try{
  const r=await fetch("/api/status",{cache:"no-store"});const d=await r.json();
  const buttons=d.dtmf?.quick_buttons||[];
  host.innerHTML=buttons.length?buttons.map((b,i)=>'<button type="button" class="quick-button" data-quick="'+i+'" data-code="'+String(b.code||"").replace(/&/g,"&amp;").replace(/"/g,"&quot;")+'">'+String(b.label||b.code||"Taste").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;")+'</button>').join(""):'<span class="muted">Keine Schnellwahltasten konfiguriert.</span>';
 }catch(e){host.textContent="Schnellwahltasten konnten nicht geladen werden."}
}
$("quick-buttons")?.addEventListener("click",async e=>{
 const b=e.target.closest("[data-quick]");if(!b)return;
 $("msg").textContent="Sende "+b.dataset.code+" …";
 try{
  const r=await authFetch("/api/dtmf",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({code:b.dataset.code})});
  const d=await r.json();if(!r.ok)throw Error(d.detail||"Senden fehlgeschlagen");
  $("msg").textContent="DTMF-Sequenz "+b.dataset.code+" wurde übergeben.";
 }catch(err){$("msg").textContent=err.message}
});
loadQuickButtons();
