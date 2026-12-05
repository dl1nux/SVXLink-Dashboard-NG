from __future__ import annotations
import os, re, json, secrets, subprocess
from pathlib import Path
from collections import deque
from datetime import datetime
from typing import Any
import psutil, yaml
from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

ROOT=Path(__file__).resolve().parent
CONFIG=Path(os.getenv("SVXLINK_DASH_CONFIG","/etc/svxlink-dashboard/config.yaml"))
auth=HTTPBasic()
app=FastAPI(title="SVXLink Dashboard NG",docs_url=None,redoc_url=None)
app.mount("/static",StaticFiles(directory=ROOT/"static"),name="static")
events=deque(maxlen=200); heard=deque(maxlen=200); stations=set(); current_tg=""
cursor=None

def config():
    p=CONFIG if CONFIG.exists() else ROOT/"config.example.yaml"
    return yaml.safe_load(p.read_text()) or {}
def require_admin(c:HTTPBasicCredentials=Depends(auth)):
    u=os.getenv("DASHBOARD_ADMIN_USER",""); p=os.getenv("DASHBOARD_ADMIN_PASSWORD","")
    if not u or not p or not (secrets.compare_digest(c.username,u) and secrets.compare_digest(c.password,p)):
        raise HTTPException(401,"Anmeldung erforderlich",headers={"WWW-Authenticate":"Basic"})
    return c.username
def tgs():
    try:return json.loads((ROOT/"data/talkgroups.json").read_text())
    except Exception:return {}
def read_conf():
    p=Path(config().get("svxlink",{}).get("config_file","/etc/svxlink/svxlink.conf"))
    out={"sections":{},"callsign":""}; section=None
    if not p.is_file():return {**out,"error":f"Nicht gefunden: {p}"}
    for raw in p.read_text(errors="replace").splitlines():
        s=raw.strip()
        if not s or s.startswith(("#",";")):continue
        m=re.match(r"^\[([^]]+)\]$",s)
        if m:section=m.group(1);out["sections"][section]={};continue
        if section and "=" in s:
            k,v=s.split("=",1);out["sections"][section][k.strip()]=v.strip()
    for vals in out["sections"].values():
        if vals.get("CALLSIGN") and not out["callsign"]:out["callsign"]=vals["CALLSIGN"]
    return out
def sysinfo():
    try:model=Path("/proc/device-tree/model").read_text(errors="ignore").replace("\0","").strip()
    except OSError:model="Unbekannt"
    try:
        osr=dict(x.split("=",1) for x in Path("/etc/os-release").read_text().splitlines() if "=" in x)
        osname=osr.get("PRETTY_NAME","Linux").strip('"')
    except OSError:osname="Linux"
    m=psutil.virtual_memory()
    return {"cpu":psutil.cpu_percent(),"ram":m.percent,"model":model,"os":osname,"arch":os.uname().machine}
def logfile():
    p=Path(config().get("svxlink",{}).get("log_file","/var/log/svxlink"))
    if p.is_file():return p
    if p.is_dir():
        fs=[x for x in p.iterdir() if x.is_file()]
        return max(fs,key=lambda x:x.stat().st_mtime) if fs else None
    return None
def parse(line):
    global current_tg
    stamp=datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S")
    m=re.search(r"(20\d\d[-/]\d\d[-/]\d\d[ T]\d\d:\d\d:\d\d|\d\d:\d\d:\d\d)",line)
    if m:stamp=m.group(1)
    mt=re.search(r"(?:talkgroup|\bTG)(?:\s*(?:ID)?\s*[:=]?\s*)(\d{1,8})",line,re.I)
    if mt:current_tg=mt.group(1)
    up=line.upper()
    if any(w in up for w in ("TALKGROUP","CONNECT","DISCONNECT","ECHOLINK","DTMF","SQUELCH","ACTIVAT","DEACTIVAT")):
        events.appendleft({"time":stamp,"message":line.strip()[-300:]})
    cm=re.search(r"\b([A-Z0-9]{1,3}\d[A-Z0-9]{1,5})\b",up)
    if cm and any(w in up for w in ("HEARD","QSO","CALLSIGN","CALL SIGN","ECHOLINK")):
        heard.appendleft({"time":stamp,"callsign":cm.group(1),"tg":current_tg,"tg_name":tgs().get(current_tg,"")})
    if "ECHOLINK" in up and cm:
        if any(w in up for w in ("DISCONNECT","LEFT","LOGOUT")):stations.discard(cm.group(1))
        elif any(w in up for w in ("CONNECT","LOGIN","LOGGED IN")):stations.add(cm.group(1))
def poll():
    global cursor
    p=logfile()
    if not p:return
    try:
        st=p.stat(); ident=(str(p),st.st_ino)
        if not cursor or cursor[:2]!=ident or st.st_size<cursor[2]:cursor=(*ident,0)
        with p.open(errors="replace") as f:
            f.seek(cursor[2])
            for line in f:parse(line)
            cursor=(*ident,f.tell())
    except OSError:pass
@app.get("/")
def index():return FileResponse(ROOT/"static/index.html")
@app.get("/api/status")
def status():
    poll(); c=config(); r=c.get("refresh",{})
    return {"config":read_conf(),"events":list(events)[:r.get("event_limit",80)],"heard":list(heard)[:r.get("heard_limit",40)],"talkgroups":tgs(),"current_tg":current_tg,"echolink":{"connected":bool(stations),"stations":sorted(stations)},"system":sysinfo(),"dtmf":c.get("dtmf",{}),"service":c.get("svxlink",{}).get("service_name","svxlink")}
@app.post("/api/dtmf")
def dtmf(body:dict[str,str],_:str=Depends(require_admin)):
    code=body.get("code","")
    if not re.fullmatch(r"[0-9A-D*#]{1,48}",code,re.I):raise HTTPException(400,"Ungültige DTMF-Sequenz")
    p=Path(config().get("dtmf",{}).get("control_pty","/dev/shm/simplex_dtmf_ctrl"))
    try:
        with p.open("w") as f:f.write(code);f.flush()
    except OSError as e:raise HTTPException(503,f"PTY nicht verfügbar: {e}")
    return {"ok":True}
@app.post("/api/admin/{action}")
def action(action:str,_:str=Depends(require_admin)):
    c=config(); opts=c.get("system_actions",{}); svc=c.get("svxlink",{}).get("service_name","svxlink")
    cmds={"restart-svxlink":(opts.get("restart_svxlink",True),["sudo","-n","/bin/systemctl","restart",svc]),"reboot":(opts.get("reboot",True),["sudo","-n","/sbin/reboot"]),"shutdown":(opts.get("shutdown",True),["sudo","-n","/sbin/shutdown","-h","now"])}
    if action not in cmds or not cmds[action][0]:raise HTTPException(404,"Aktion nicht verfügbar")
    try:subprocess.Popen(cmds[action][1],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    except OSError as e:raise HTTPException(503,str(e))
    return {"ok":True}
