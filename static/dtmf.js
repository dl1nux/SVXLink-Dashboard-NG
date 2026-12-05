const $=id=>document.getElementById(id);
const keys=["1","2","3","A","4","5","6","B","7","8","9","C","*","0","#","D"];
const history=$("key-history"),msg=$("msg"),keypad=$("keypad");
keypad.innerHTML=keys.map(k=>'<button type="button" class="dial-key" data-key="'+k+'">'+k+'</button>').join("");
keypad.addEventListener("click",async e=>{
 const b=e.target.closest("[data-key]");if(!b)return;
 const key=b.dataset.key;
 b.disabled=true;msg.textContent="Sende "+key+" …";msg.className="notice";
 try{
  await dashboardSendDtmf(key);
  history.value=(history.value+key).slice(-48);
  msg.textContent="DTMF "+key+" wurde an das PTY übergeben.";
  msg.className="notice success";
 }catch(err){msg.textContent=err.message;msg.className="notice error"}
 finally{b.disabled=false}
});
$("clear").addEventListener("click",()=>{history.value="";msg.textContent=""});

async function loadQuickButtons(){
 const host=$("quick-buttons");if(!host)return;
 try{
  const r=await fetch("/api/status",{cache:"no-store"});
  if(!r.ok)throw Error("Status-API HTTP "+r.status);
  const data=await r.json(),buttons=data.dtmf?.quick_buttons||[];
  host.innerHTML=buttons.length?buttons.map((b,i)=>'<button type="button" class="quick-button" data-quick="'+i+'" data-code="'+String(b.code||"").replace(/&/g,"&amp;").replace(/"/g,"&quot;")+'">'+String(b.label||b.code||"Taste").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;")+'</button>').join(""):'<span class="muted">Keine Schnellwahltasten konfiguriert.</span>';
 }catch(e){host.textContent="Schnellwahltasten konnten nicht geladen werden: "+e.message}
}
$("quick-buttons")?.addEventListener("click",async e=>{
 const b=e.target.closest("[data-quick]");if(!b)return;
 const msg=$("msg");msg.textContent="Sende "+b.dataset.code+" …";
 try{await dashboardSendDtmf(b.dataset.code);msg.textContent="DTMF-Sequenz "+b.dataset.code+" wurde übergeben.";msg.className="notice success"}
 catch(err){msg.textContent=err.message;msg.className="notice error"}
});
loadQuickButtons();
