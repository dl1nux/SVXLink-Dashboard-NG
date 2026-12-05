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
