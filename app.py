from __future__ import annotations

import html
import hashlib
import hmac
import json
import os
import re
import secrets
import subprocess
import tempfile
import threading
import urllib.error
import urllib.request
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import psutil
import yaml
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent
CONFIG = Path(os.getenv("SVXLINK_DASH_CONFIG", "/etc/svxlink-dashboard/config.yaml"))
OFFICIAL_URL = "https://dashboard.fm-funknetz.de/tgdb.php"
DEFAULT_TGS = ROOT / "data" / "talkgroups.json"
auth = HTTPBasic(auto_error=False)
app = FastAPI(title="SVXLink Dashboard NG", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
events = deque(maxlen=200)
heard = deque(maxlen=5000)
stations: dict[str, str] = {}
echo_info_stations: dict[str, str] = {}
echo_info_source = ""
collecting_echo_info = False
active_echo_station = ""
active_echo_tx_station = ""
active_rf_squelch = False
active_heard_station = ""
station_callsign = ""
current_tg = ""
runtime = {"repeater": "Status nicht erkannt", "reflector": "Status nicht erkannt", "tg_active": ""}
cursor = None
log_status = {"ok": False, "message": "Log noch nicht geprüft"}
state_lock = threading.RLock()
poll_lock = threading.Lock()


def config() -> dict[str, Any]:
    p = CONFIG if CONFIG.exists() else ROOT / "config.example.yaml"
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {}


def admin_credentials_valid(c: HTTPBasicCredentials | None) -> bool:
    u = os.getenv("DASHBOARD_ADMIN_USER", "")
    p = os.getenv("DASHBOARD_ADMIN_PASSWORD", "")
    return bool(c and u and p and secrets.compare_digest(c.username, u)
                and secrets.compare_digest(c.password, p))


def admin_session_token(username: str, issued: int) -> str:
    password = os.getenv("DASHBOARD_ADMIN_PASSWORD", "")
    secret = hashlib.sha256((username + ":" + password).encode("utf-8")).digest()
    message = f"{username}:{issued}".encode("utf-8")
    signature = hmac.new(secret, message, hashlib.sha256).hexdigest()
    return f"{issued}.{signature}"


ADMIN_REVOKED_SESSIONS = Path("/var/lib/svxlink-dashboard/admin-revoked-sessions.json")


def admin_session_signature_valid(token: str | None) -> bool:
    username = os.getenv("DASHBOARD_ADMIN_USER", "")
    if not token or not username:
        return False
    try:
        issued_text, signature = token.split(".", 1)
        issued = int(issued_text)
    except (ValueError, TypeError):
        return False
    now = int(datetime.now(timezone.utc).timestamp())
    if issued > now or now - issued > 12 * 60 * 60:
        return False
    expected = admin_session_token(username, issued)
    return secrets.compare_digest(token, expected)


def admin_session_valid(token: str | None) -> bool:
    if not admin_session_signature_valid(token):
        return False
    revoked = read_json(ADMIN_REVOKED_SESSIONS, {})
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    if not isinstance(revoked, dict):
        return False
    now = int(datetime.now(timezone.utc).timestamp())
    return int(revoked.get(token_hash, 0) or 0) <= now


def revoke_admin_session(token: str) -> None:
    issued = int(token.split(".", 1)[0])
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    revoked = read_json(ADMIN_REVOKED_SESSIONS, {})
    if not isinstance(revoked, dict):
        revoked = {}
    now = int(datetime.now(timezone.utc).timestamp())
    revoked = {
        key: int(expiry) for key, expiry in revoked.items()
        if isinstance(key, str) and str(expiry).isdigit() and int(expiry) > now
    }
    revoked[token_hash] = issued + 12 * 60 * 60
    write_json_atomic(ADMIN_REVOKED_SESSIONS, revoked)


@app.post("/api/admin/login")
def admin_login(response: Response, c: HTTPBasicCredentials | None = Depends(auth)):
    if not admin_credentials_valid(c):
        raise HTTPException(401, "Benutzername oder Passwort falsch")
    issued = int(datetime.now(timezone.utc).timestamp())
    response.set_cookie(
        "svxlink_admin_session", admin_session_token(c.username, issued),
        max_age=12 * 60 * 60, httponly=True, samesite="strict", path="/",
        secure=False,
    )
    return {"ok": True, "expires_in": 12 * 60 * 60}


@app.post("/api/admin/logout")
def admin_logout(request: Request, response: Response):
    token = request.cookies.get("svxlink_admin_session")
    if admin_session_signature_valid(token):
        try:
            revoke_admin_session(token)
        except OSError as exc:
            raise HTTPException(500, f"Abmeldung konnte nicht sicher gespeichert werden: {exc}") from exc
    response.delete_cookie(
        "svxlink_admin_session", path="/", httponly=True, samesite="strict", secure=False
    )
    return {"ok": True}


def require_admin(request: Request, c: HTTPBasicCredentials | None = Depends(auth)):
    token = request.cookies.get("svxlink_admin_session")
    if admin_session_valid(token):
        return os.getenv("DASHBOARD_ADMIN_USER", "")
    if admin_session_signature_valid(token):
        raise HTTPException(401, "Sitzung wurde beendet", headers={"X-Admin-Session": "revoked"})
    if admin_credentials_valid(c):
        return c.username
    # Do not send WWW-Authenticate: the dashboard displays its own login form.
    raise HTTPException(401, "Anmeldung erforderlich oder Sitzung abgelaufen")


def tg_paths() -> tuple[Path, Path, Path]:
    opts = config().get("talkgroups", {})
    state = Path(opts.get("state_dir", "/var/lib/svxlink-dashboard"))
    return (
        Path(opts.get("official_file", state / "talkgroups_official.json")),
        Path(opts.get("custom_file", state / "talkgroups_custom.json")),
        Path(opts.get("metadata_file", state / "talkgroups_metadata.json")),
    )


def read_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return default


def write_json_atomic(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(value, f, ensure_ascii=False, indent=2, sort_keys=True)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise



QUICK_BUTTONS_PATH = Path("/var/lib/svxlink-dashboard/quick-buttons.json")
DEFAULT_QUICK_BUTTONS = [
    {"label": "EchoLink", "code": "2#", "color": "#16803c", "text_color": "#ffffff"},
    {"label": "Zurück", "code": "##", "color": "#555555", "text_color": "#ffffff"},
    {"label": "TG262 DL", "code": "*91262#", "color": "#2563eb", "text_color": "#ffffff"},
]


def normalise_quick_buttons(value: Any) -> list[dict[str, str]]:
    if not isinstance(value, list):
        return []
    result = []
    for item in value[:30]:
        if not isinstance(item, dict):
            continue
        label = str(item.get("label", "")).strip()
        code = str(item.get("code", "")).strip().upper()
        color = str(item.get("color", "#1769aa")).strip()
        text_color = str(item.get("text_color", "#ffffff")).strip()
        if not label or len(label) > 40 or not re.fullmatch(r"[0-9A-D*#]{1,48}", code):
            continue
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
            color = "#1769aa"
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", text_color):
            text_color = "#ffffff"
        result.append({"label": label, "code": code, "color": color.lower(), "text_color": text_color.lower()})
    return result


def quick_buttons() -> list[dict[str, str]]:
    if QUICK_BUTTONS_PATH.exists():
        raw = read_json(QUICK_BUTTONS_PATH, None)
        if isinstance(raw, list):
            return normalise_quick_buttons(raw)
        # Beschädigte JSON-Dateien nicht überschreiben: Standardwerte nur im Speicher verwenden.
        return DEFAULT_QUICK_BUTTONS.copy()
    # Einmalige Migration vorhandener Einstellungen; danach ist ausschließlich JSON maßgeblich.
    legacy = config().get("dtmf", {}).get("quick_buttons")
    buttons = normalise_quick_buttons(legacy) if isinstance(legacy, list) else []
    # Bestehende persönliche Buttons erhalten und fehlende Standardbeispiele ergänzen.
    if not buttons:
        buttons = DEFAULT_QUICK_BUTTONS.copy()
    else:
        existing = {(item["label"].casefold(), item["code"]) for item in buttons}
        buttons.extend(item.copy() for item in DEFAULT_QUICK_BUTTONS
                       if (item["label"].casefold(), item["code"]) not in existing)
    try:
        write_json_atomic(QUICK_BUTTONS_PATH, buttons)
    except OSError:
        # Der Status-Endpunkt bleibt auch bei noch nicht eingerichteten Dateirechten nutzbar.
        pass
    return buttons


def normalise_tgs(value: Any) -> dict[str, str]:
    if not isinstance(value, dict):
        return {}
    result = {}
    for key, name in value.items():
        tg = str(key).strip()
        label = str(name).strip()
        if re.fullmatch(r"\d{1,8}", tg) and label and len(label) <= 120:
            result[tg] = label
    return result


def talkgroup_sources() -> tuple[dict[str, str], dict[str, str], dict[str, Any]]:
    official_path, custom_path, meta_path = tg_paths()
    # An empty or invalid runtime file must not hide the bundled starter list.
    official = normalise_tgs(read_json(official_path, {}))
    if not official:
        official = normalise_tgs(read_json(DEFAULT_TGS, {}))
    custom = normalise_tgs(read_json(custom_path, {}))
    metadata = read_json(meta_path, {})
    return official, custom, metadata


def tgs() -> dict[str, str]:
    official, custom, _ = talkgroup_sources()
    return {**official, **custom}


def parse_php_talkgroups(source: str) -> dict[str, str]:
    """Read TG maps from PHP source, JSON exports, serialized pairs or HTML tables."""
    source = html.unescape(source.lstrip("\ufeff"))
    found: dict[str, str] = {}

    # JSON endpoint/export (object keyed by TG, or list of {id/name} records).
    try:
        payload = json.loads(source)
        if isinstance(payload, dict):
            candidate = payload
            for key in ("talkgroups", "tgdb", "groups", "data"):
                if isinstance(payload.get(key), (dict, list)):
                    candidate = payload[key]
                    break
            if isinstance(candidate, dict):
                found.update(normalise_tgs(candidate))
            elif isinstance(candidate, list):
                for item in candidate:
                    if isinstance(item, dict):
                        tg = item.get("id", item.get("tg", item.get("number")))
                        name = item.get("name", item.get("label", item.get("title")))
                        if tg is not None and name is not None:
                            found[str(tg)] = str(name)
        elif isinstance(payload, list):
            for item in payload:
                if isinstance(item, dict):
                    tg = item.get("id", item.get("tg", item.get("number")))
                    name = item.get("name", item.get("label", item.get("title")))
                    if tg is not None and name is not None:
                        found[str(tg)] = str(name)
    except (ValueError, TypeError):
        pass

    # PHP associative arrays: 262 => 'Name', '262' => "Name".
    pair_re = re.compile(
        r"""(?:(?:['"])(\d{1,8})['"]|(\d{1,8}))\s*=>\s*(['"])((?:\\.|(?!\3).)*)\3""",
        re.DOTALL,
    )
    for match in pair_re.finditer(source):
        tg, raw_name = match.group(1) or match.group(2), match.group(4)
        name = php_unescape(raw_name)
        if name:
            found[tg] = name

    # PHP indexed assignments: $tgdb[262] = 'Name'; and $tgdb['262'] = "Name";
    assign_re = re.compile(
        r"""\[\s*(['"]?)(\d{1,8})\1\s*\]\s*=\s*(['"])((?:\\.|(?!\3).)*)\3\s*;?""",
        re.DOTALL,
    )
    for match in assign_re.finditer(source):
        name = php_unescape(match.group(4))
        if name:
            found[match.group(2)] = name

    # PHP serialized scalar pairs, e.g. i:262;s:8:"TG Name";.
    serialized_re = re.compile(r"""i:(\d{1,8});s:\d+:"((?:\\.|[^"])*)";""")
    for match in serialized_re.finditer(source):
        name = php_unescape(match.group(2))
        if name:
            found[match.group(1)] = name

    # HTML fallback: rows with data-tg/data-id attributes or two table cells (ID, name).
    row_re = re.compile(r"""<tr\b([^>]*)>(.*?)</tr>""", re.I | re.S)
    for row in row_re.finditer(source):
        attrs, body = row.group(1), row.group(2)
        id_match = re.search(r"""data-(?:tg|id)\s*=\s*['"]?(\d{1,8})""", attrs, re.I)
        cells = re.findall(r"""<t[dh]\b[^>]*>(.*?)</t[dh]>""", body, re.I | re.S)
        if id_match and cells:
            name = re.sub(r"<[^>]+>", " ", cells[-1])
            name = re.sub(r"\s+", " ", html.unescape(name)).strip()
            if name:
                found[id_match.group(1)] = name
        elif len(cells) >= 2:
            first = re.sub(r"<[^>]+>", "", cells[0]).strip()
            name = re.sub(r"<[^>]+>", " ", cells[1])
            name = re.sub(r"\s+", " ", html.unescape(name)).strip()
            if re.fullmatch(r"\d{1,8}", first) and name:
                found[first] = name

    return normalise_tgs(found)

def php_unescape(value: str) -> str:
    return (value.replace(r"\'", "'").replace(r'\"', '"')
            .replace(r"\\", "\\").replace(r"\n", " ").replace(r"\r", " ")
            .strip())


def read_conf():
    p = Path(config().get("svxlink", {}).get("config_file", "/etc/svxlink/svxlink.conf"))
    out = {"sections": {}, "callsign": ""}
    section = None
    try:
        p.stat()
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except FileNotFoundError:
        return {**out, "error": f"Konfigurationsdatei nicht gefunden: {p}"}
    except PermissionError as exc:
        return {**out, "error": f"Keine Leseberechtigung für svxlink.conf ({p}): {exc}"}
    except OSError as exc:
        return {**out, "error": f"Konfigurationsdatei kann nicht gelesen werden ({p}): {exc}"}
    for raw in lines:
        s = raw.strip()
        if not s or s.startswith(("#", ";")):
            continue
        m = re.match(r"^\[([^]]+)\]$", s)
        if m:
            section = m.group(1)
            out["sections"][section] = {}
            continue
        if section and "=" in s:
            k, v = s.split("=", 1)
            out["sections"][section][k.strip()] = v.strip()
    for vals in out["sections"].values():
        if vals.get("CALLSIGN") and not out["callsign"]:
            out["callsign"] = vals["CALLSIGN"]
    return out


def dashboard_summary(conf: dict[str, Any]) -> dict[str, Any]:
    sections = conf.get("sections", {})
    global_cfg = sections.get("GLOBAL", {})
    logic_names = [x.strip().strip(",;") for x in global_cfg.get("LOGICS", "").split(",") if x.strip().strip(",;")]
    modules: list[str] = []
    default_tg = monitor_tg = ""
    for name in logic_names:
        vals = sections.get(name, {})
        for module in vals.get("MODULES", "").split(","):
            module = module.strip()
            if module and module not in modules:
                modules.append(module)
        default_tg = default_tg or vals.get("DEFAULT_TG", "")
        monitor_tg = monitor_tg or vals.get("MONITOR_TGS", vals.get("MONITOR_TG", ""))
    for name in sections:
        if name.upper().startswith("MODULE"):
            module = name.split(":", 1)[-1].strip()
            if module and module not in modules:
                modules.append(module)
    return {
        "logics": logic_names, "modules": modules,
        "tg_default": default_tg, "tg_monitor": monitor_tg,
        "tg_active": runtime.get("tg_active") or current_tg,
        "repeater": runtime.get("repeater"), "reflector": runtime.get("reflector"),
    }


def sysinfo():
    try:
        model = Path("/proc/device-tree/model").read_text(errors="ignore").replace("\0", "").strip()
    except OSError:
        model = "Unbekannt"
    try:
        osr = dict(x.split("=", 1) for x in Path("/etc/os-release").read_text().splitlines() if "=" in x)
        osname = osr.get("PRETTY_NAME", "Linux").strip('"')
    except OSError:
        osname = "Linux"
    mem = psutil.virtual_memory()
    return {"cpu": psutil.cpu_percent(), "ram": mem.percent, "model": model,
            "os": osname, "arch": os.uname().machine}


def logfile(conf: dict[str, Any] | None = None):
    conf = conf if conf is not None else config()
    p = Path(conf.get("svxlink", {}).get("log_file", "/var/log/svxlink"))
    try:
        st = p.stat()
        if p.is_dir():
            files = [x for x in p.iterdir() if x.is_file()]
            return max(files, key=lambda x: x.stat().st_mtime) if files else None
        if p.is_file():
            return p
        return None
    except PermissionError as exc:
        raise PermissionError(f"Kein Leserecht auf SVXLink-Logpfad {p}: {exc}") from exc
    except OSError as exc:
        raise OSError(f"SVXLink-Logpfad {p} kann nicht geprüft werden: {exc}") from exc


def resolve_control_pty(conf: dict[str, Any] | None = None) -> tuple[Path | None, str, str]:
    dtmf_cfg = config().get("dtmf", {})
    configured = str(dtmf_cfg.get("control_pty", "auto")).strip()
    if configured.lower() != "auto":
        return Path(configured), "fester Pfad aus config.yaml", ""
    conf = conf if conf is not None else read_conf()
    if conf.get("error"):
        return None, "auto", f"PTY-Autoermittlung nicht möglich: {conf['error']}"
    sections = conf.get("sections", {})
    logic_names = [x.strip().strip(",;") for x in sections.get("GLOBAL", {}).get("LOGICS", "").split(",") if x.strip()]
    candidates = []
    for logic in logic_names:
        value = sections.get(logic, {}).get("DTMF_CTRL_PTY", "").strip()
        if value and value not in candidates:
            candidates.append(value)
    if not candidates:
        for values in sections.values():
            value = values.get("DTMF_CTRL_PTY", "").strip()
            if value and value not in candidates:
                candidates.append(value)
    if not candidates:
        return None, "auto", "Kein DTMF_CTRL_PTY in den konfigurierten Logics der svxlink.conf gefunden."
    if len(candidates) > 1:
        return Path(candidates[0]), "auto", f"Mehrere DTMF_CTRL_PTY gefunden; verwende zunächst {candidates[0]}."
    return Path(candidates[0]), "auto", ""


def configured_log_timestamp(line: str, log_format: str = "standard") -> datetime | None:
    """Parse a log timestamp using the selected SVXLink log format."""
    mode = str(log_format).strip().lower()
    if mode in ("iso8601", "iso-8601"):
        match = re.match(
            r"^\s*(20\d{2}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)",
            line,
        )
        if match:
            value = match.group(1)
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                if parsed.tzinfo is not None:
                    parsed = parsed.astimezone().replace(tzinfo=None)
                return parsed
            except ValueError:
                return None
        return None

    syslog_stamp = re.search(
        r"\b[A-Z][a-z]{2}\s+[A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2}\s+20\d{2}\b",
        line,
    )
    if syslog_stamp:
        try:
            return datetime.strptime(syslog_stamp.group(0), "%a %b %d %H:%M:%S %Y")
        except ValueError:
            return None
    iso_stamp = re.search(r"(20\d\d[-/]\d\d[-/]\d\d[ T]\d\d:\d\d:\d\d)", line)
    if iso_stamp:
        value = iso_stamp.group(1).replace("/", "-").replace("T", " ")
        try:
            return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            return None
    return None


def parse(line, log_format: str = "standard"):
    global current_tg, active_echo_station, active_echo_tx_station, active_rf_squelch, active_heard_station
    global echo_info_source, collecting_echo_info
    stamp = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S")

    parsed_stamp = configured_log_timestamp(line, log_format)
    if parsed_stamp is not None:
        stamp = parsed_stamp.strftime("%Y-%m-%d %H:%M:%S")

    up = line.upper()

    # EchoLink-Konferenzlisten werden als mehrzeilige Info-Nachricht ausgegeben.
    # Der Eintrag mit ">" kennzeichnet den aktuell sendenden Teilnehmer.
    info_header = re.search(
        r"EchoLink info message received from ([A-Z0-9-]{3,16})",
        line, re.I,
    )
    if info_header:
        echo_info_source = info_header.group(1).upper()
        echo_info_stations.clear()
        collecting_echo_info = True
    elif collecting_echo_info:
        message = re.split(r"svxlink\[\d+\]:\s*", line, maxsplit=1, flags=re.I)[-1]
        info_row = re.match(r"^\s*(>)?\s*([A-Z0-9-]{3,16})\s{2,}(.+?)\s*$", message)
        if info_row:
            info_call = info_row.group(2).upper()
            info_name = info_row.group(3).strip()
            echo_info_stations[info_call] = info_name or info_call
            if info_row.group(1):
                active_echo_station = info_call
        elif not re.match(r"^EchoLink\\s+\\d", message, re.I):
            collecting_echo_info = False

    # ReflectorLogic uses "Selecting TG #123" and "Talker start on TG #123".
    selected_tg = re.search(r"\bSelecting\s+TG\s*#\s*(\d{1,8})\b", line, re.I)
    talker = re.search(
        r"\bTalker\s+start\s+on\s+TG\s*#\s*(\d{1,8})\s*:\s*([A-Z0-9]+(?:-[A-Z0-9]+)*)",
        line,
        re.I,
    )
    generic_tg = re.search(r"(?:talkgroup|\bTG)\s*(?:ID\s*)?[:=#]?\s*(\d{1,8})", line, re.I)

    if selected_tg:
        current_tg = selected_tg.group(1)
        runtime["tg_active"] = current_tg

    # RF-Aktivität wird ausschließlich über den Empfänger-Squelch erkannt.
    # Tx1 ON/OFF allein sagt nicht, ob Audio von Funk oder EchoLink kommt.
    if re.search(r"\bSQUELCH\s+IS\s+OPEN\b|\bSQUELCH\s+OPEN\b", up):
        # Squelch kennzeichnet lokale RF-Aktivität. Bei TG 0 (oder noch
        # unbekannter TG) gibt es keinen Reflector-Talker-Eintrag, daher
        # wird hier das lokale Stationsrufzeichen in Heard aufgenommen.
        # Bei aktiver TG übernimmt weiterhin Talker start das Reflector-
        # Rufzeichen (z. B. DL1NUX-BS), damit keine Doppelzeile entsteht.
        was_closed = not active_rf_squelch
        active_rf_squelch = True
        if was_closed and current_tg in ("", "0") and station_callsign:
            heard.appendleft({
                "time": stamp, "callsign": station_callsign.upper(), "tg": "0",
                "tg_name": tgs().get("0", ""), "source": "RF",
            })
    elif re.search(r"\bSQUELCH\s+IS\s+CLOSED\b|\bSQUELCH\s+CLOSED\b", up):
        active_rf_squelch = False

    if re.search(r"TRANSMITTER\s+ON\b|TX\s+ON\b|TX START|TRANSMITTING", up):
        runtime["repeater"] = "TX"
        # Eine einzelne verbundene EchoLink-Station kann dem TX zugeordnet
        # werden, sofern nicht gleichzeitig ein lokales RF-Squelch offen ist.
        speaker = active_echo_station if active_echo_station in stations else (
            next(iter(stations)) if len(stations) == 1 else ""
        )
        if speaker and not active_rf_squelch:
            active_echo_tx_station = speaker
            heard.appendleft({
                "time": stamp, "callsign": speaker, "tg": "",
                "tg_name": "", "source": "EchoLink",
            })
    elif re.search(r"TRANSMITTER\s+OFF\b|TX\s+OFF\b|TX STOP", up):
        runtime["repeater"] = "RX"
        active_echo_tx_station = ""
    if any(w in up for w in ("REFLECTOR", "FUNKNETZ", "CONNECTING TO SERVER")):
        if any(w in up for w in ("DISCONNECT", "CONNECTION LOST", "NOT CONNECTED")):
            runtime["reflector"] = "Nicht verbunden"
        elif any(w in up for w in ("CONNECTED", "CONNECTION ESTABLISHED", "LOGGED IN")):
            runtime["reflector"] = "Verbunden"

    if any(w in up for w in ("TALKGROUP", "TALKER START", "TALKER STOP", "SELECTING TG", "CONNECT", "DISCONNECT", "ECHOLINK", "DTMF", "SQUELCH", "ACTIVAT", "DEACTIVAT")):
        events.appendleft({"time": stamp, "message": line.strip()[-300:]})

    # Track the active reflector talker until its matching stop event.
    talker_stop = re.search(
        r"\bTalker\s+stop\s+on\s+TG\s*#\s*(\d{1,8})\s*:\s*([A-Z0-9]+(?:-[A-Z0-9]+)*)",
        line, re.I,
    )
    # A single heard entry is created when a talker starts, never on talker stop.
    if talker:
        callsign = talker.group(2).upper()
        tg = talker.group(1)
        # Ein Reflector-Talker-Ereignis bestätigt Reflector-Betrieb. Bereits
        # angezeigte lokale TG-0-Einträge passen in diesem Betriebszustand
        # nicht zur gewünschten Heard-Darstellung und werden ausgeblendet.
        heard_copy = [
            item for item in heard
            if not (item.get("source") == "RF" and str(item.get("tg", "")) == "0")
        ]
        heard.clear()
        heard.extend(heard_copy)
        # Die eigene Station wird separat und quellenbezogen über Squelch (Funk)
        # bzw. TX bei aktiver EchoLink-Verbindung erfasst. Den parallel
        # auftauchenden Reflector-Talker-Eintrag nicht zusätzlich übernehmen.
        own_call = station_callsign.strip().upper()
        # Wenn zur lokalen Squelch-Aktivität ein Reflector-Talker-Ereignis
        # eintrifft, gehört die Aussendung zur Reflector-TG. Den zuvor
        # vorsorglich angelegten lokalen TG-0-Eintrag derselben Aktivität
        # entfernen, damit nur das Reflector-Rufzeichen sichtbar bleibt.
        if active_rf_squelch and callsign != own_call and own_call:
            local_rf_entry = next((
                item for item in list(heard)
                if str(item.get("callsign", "")).strip().upper() == own_call
                and item.get("source") == "RF"
            ), None)
            if local_rf_entry is not None:
                retained = [item for item in heard if item is not local_rf_entry]
                heard.clear()
                heard.extend(retained)
        # Reflector-Talker-Ereignisse werden auch für das eigene
        # Stationsrufzeichen angezeigt (z. B. DB0NU auf einer aktiven TG).
        # Nur ein zeitgleich bereits erfasster EchoLink-Eintrag wird dedupliziert.
        already_tracked_local = any(
            str(item.get("callsign", "")).strip().upper() == callsign
            and str(item.get("time", "")) == stamp
            and item.get("source") == "EchoLink"
            for item in list(heard)[:20]
        )
        if not already_tracked_local:
            if not current_tg or current_tg == "0" or tg == current_tg:
                active_heard_station = callsign
            heard.appendleft({
                "time": stamp,
                "callsign": callsign,
                "tg": tg,
                "tg_name": tgs().get(tg, ""),
            })
    elif talker_stop:
        stop_tg = talker_stop.group(1)
        stop_callsign = talker_stop.group(2).upper()
        if (active_heard_station == stop_callsign
                and (not current_tg or current_tg == "0" or stop_tg == current_tg)):
            active_heard_station = ""
    else:
        # EchoLink-Verbindungs- und QSO-Statuszeilen sind keine Heard-Meldungen.
        # Rufzeichen nur im Meldungstext nach dem Zeitstempel suchen, damit
        # beispielsweise die Jahreszahl 2026 nie als Rufzeichen erkannt wird.
        if "ECHOLINK" not in up:
            # Bei ISO-8601-Syslog-Zeilen den Nachrichtentext hinter
            # "svxlink[PID]:" verwenden; beim alten Format den Zeitstempel
            # wie bisher abschneiden. syslog_stamp ist hier nicht global
            # definiert, da der Zeitstempel nun zentral geparst wird.
            message = line
            process_prefix = re.search(r"\bsvxlink\[\d+\]:\s*", line, re.I)
            if process_prefix:
                message = line[process_prefix.end():]
            else:
                legacy_stamp = re.search(
                    r"\b[A-Z][a-z]{2}\s+[A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2}\s+20\d{2}\b",
                    line,
                )
                if legacy_stamp:
                    message = line[legacy_stamp.end():]
            cm = re.search(r"\b([A-Z0-9]{1,3}\d[A-Z0-9]{1,5})\b", message.upper())
            if cm and any(w in up for w in ("HEARD", "QSO", "CALLSIGN", "CALL SIGN")):
                callsign = cm.group(1)
                heard.appendleft({"time": stamp, "callsign": callsign, "tg": current_tg,
                                  "tg_name": tgs().get(current_tg, "")})

    # EchoLink-Verbindungen gezielt aus den tatsächlichen SVXLink-Logformaten lesen.
    # Die allgemeine Rufzeichen-Suche würde Zeitstempel wie "2026" fehlinterpretieren.
    incoming = re.search(
        r"\bIncoming\s+EchoLink\s+connection\s+from\s+([A-Z0-9-]{3,16})(?:\s+\(([^)]*)\))?",
        line, re.I,
    )
    if incoming:
        callsign = incoming.group(1).upper()
        name = (incoming.group(2) or "").strip()
        stations[callsign] = name or callsign

    qso_state = re.search(
        r"\b([A-Z0-9-]{3,16}):\s+EchoLink\s+QSO\s+state\s+changed\s+to\s+(CONNECTED|DISCONNECTED|CONNECTION\s+LOST|BYE_RECEIVED|BYE_SENT)\b",
        line, re.I,
    )
    if qso_state:
        callsign, state = qso_state.group(1).upper(), qso_state.group(2).upper()
        if state == "CONNECTED":
            stations.setdefault(callsign, callsign)
        else:
            stations.pop(callsign, None)
            if callsign == echo_info_source:
                echo_info_stations.clear()
                echo_info_source = ""
                collecting_echo_info = False
            if active_echo_station == callsign:
                active_echo_station = ""
            if active_echo_tx_station == callsign:
                active_echo_tx_station = ""

    # Stationsbezogene Sprach-/Sendeereignisse, sofern sie im Log vorhanden sind.
    talk_start = re.search(
        r"\b([A-Z0-9-]{3,16}):\s+(?:Starting transmission|Start(?:ing)? talk(?:ing)?|is transmitting|talker start)\b",
        line, re.I,
    )
    talk_stop = re.search(
        r"\b([A-Z0-9-]{3,16}):\s+(?:Stopping transmission|Stop(?:ping)? talk(?:ing)?|transmission ended|talker stop)\b",
        line, re.I,
    )
    if talk_start:
        candidate = talk_start.group(1).upper()
        if candidate in stations:
            active_echo_station = candidate
    elif talk_stop and talk_stop.group(1).upper() == active_echo_station:
        active_echo_station = ""
    accepted = re.search(r"^\s*([A-Z0-9-]{3,16}):\s+Accepting\s+connection\b", line, re.I)
    if accepted:
        stations.setdefault(accepted.group(1).upper(), accepted.group(1).upper())

    disconnected = re.search(
        r"^\s*([A-Z0-9-]{3,16}):\s+(?:Disconnecting|Disconnected|Connection\s+closed)\b",
        line, re.I,
    )
    if disconnected:
        disconnected_call = disconnected.group(1).upper()
        stations.pop(disconnected_call, None)
        if disconnected_call == echo_info_source:
            echo_info_stations.clear()
            echo_info_source = ""
            collecting_echo_info = False


def log_timestamp(line: str, log_format: str = "standard") -> datetime | None:
    """Extract the local wall-clock timestamp used by SVXLink log lines."""
    return configured_log_timestamp(line, log_format)


def find_history_start(path: Path, days: int, log_format: str = "standard") -> int:
    """Find the byte offset for the configured history window by scanning backward."""
    cutoff = datetime.now() - timedelta(days=days)
    position = path.stat().st_size
    pending = b""
    block_size = 64 * 1024
    with path.open("rb") as stream:
        while position > 0:
            start = max(0, position - block_size)
            stream.seek(start)
            combined = stream.read(position - start) + pending
            parts = combined.splitlines(keepends=True)
            if start > 0 and parts:
                pending = parts.pop(0)
                base_offset = start + len(pending)
            else:
                pending = b""
                base_offset = start
            offsets = []
            offset = base_offset
            for part in parts:
                offsets.append((offset, part))
                offset += len(part)
            for line_offset, part in reversed(offsets):
                stamp = log_timestamp(part.decode("utf-8", errors="replace").strip(), log_format)
                if stamp is not None and stamp < cutoff:
                    return line_offset + len(part)
            position = start
    return 0

def poll():
    # Nur ein Hintergrund-Leser gleichzeitig. Die Status-API wartet nicht auf diesen Lauf.
    if not poll_lock.acquire(blocking=False):
        return
    try:
        global cursor, log_status, station_callsign
        try:
            app_config = config()
            log_format = str(app_config.get("svxlink", {}).get("log_format", "standard"))
            callsign = str(read_conf().get("callsign", "")).strip()
            with state_lock:
                station_callsign = callsign
            p = logfile(app_config)
            if not p:
                with state_lock:
                    log_status = {"ok": False, "message": "SVXLink-Logdatei nicht gefunden oder Log-Verzeichnis ist leer."}
                return
            st = p.stat()
            ident = (str(p), st.st_ino)
            if not cursor or cursor[:2] != ident or st.st_size < cursor[2]:
                with state_lock:
                    log_status = {"ok": False, "loading": True, "message": "SVXLink-Verlauf wird eingelesen …"}
                history_days = app_config.get("refresh", {}).get("history_days", 3)
                try:
                    history_days = max(1, min(365, int(history_days)))
                except (TypeError, ValueError):
                    history_days = 3
                start_offset = find_history_start(p, history_days, log_format)
                with state_lock:
                    # Alte Einträge gehören ggf. zu einer anderen/neu gestarteten Logdatei.
                    events.clear()
                    heard.clear()
                    stations.clear()
                    echo_info_stations.clear()
                    echo_info_source = ""
                    collecting_echo_info = False
                    cursor = (*ident, start_offset)
            with p.open(errors="replace") as stream:
                stream.seek(cursor[2])
                while True:
                    batch = []
                    batch_bytes = 0
                    while len(batch) < 250 and batch_bytes < 128 * 1024:
                        line = stream.readline()
                        if not line:
                            break
                        batch.append(line)
                        batch_bytes += len(line.encode("utf-8", errors="replace"))
                    if not batch:
                        break
                    with state_lock:
                        for line in batch:
                            parse(line, log_format)
                        cursor = (*ident, stream.tell())
                    # Statusabfragen können zwischen den Batches Heard/Events ausliefern.
            with state_lock:
                log_status = {"ok": True, "loading": False, "message": f"Logdatei lesbar: {p}"}
        except PermissionError as exc:
            with state_lock:
                log_status = {"ok": False, "loading": False, "message": str(exc)}
        except OSError as exc:
            with state_lock:
                log_status = {"ok": False, "loading": False, "message": f"SVXLink-Log kann nicht gelesen werden: {exc}"}
    finally:
        poll_lock.release()


def start_log_poll():
    if not poll_lock.locked():
        threading.Thread(target=poll, name="svxlink-log-reader", daemon=True).start()


@app.get("/")
def index():
    return FileResponse(ROOT / "static/index.html")


@app.get("/talkgroups")
def talkgroup_page():
    return FileResponse(ROOT / "static" / "tg.html")


@app.get("/dtmf")
def dtmf_page():
    return FileResponse(ROOT / "static" / "dtmf.html")


@app.get("/admin")
def admin_page():
    return FileResponse(ROOT / "static" / "admin.html")


@app.get("/api/status")
def status():
    start_log_poll()
    with state_lock:
        c = config()
        r = c.get("refresh", {})
        conf = read_conf()
        official, custom, meta = talkgroup_sources()
        pty_path, pty_source, pty_error = resolve_control_pty(conf)
        diagnostics = []
        if conf.get("error"):
            diagnostics.append({"level": "error", "source": "svxlink.conf", "message": conf["error"]})
        if not log_status.get("ok"):
            diagnostics.append({"level": "warning", "source": "SVXLink-Log", "message": log_status["message"]})
        if pty_error:
            diagnostics.append({"level": "error", "source": "DTMF-PTY", "message": pty_error})
        if pty_path:
            try:
                if not pty_path.exists():
                    diagnostics.append({"level": "warning", "source": "DTMF-PTY", "message": f"PTY-Pfad existiert aktuell nicht: {pty_path}"})
                elif not os.access(pty_path, os.W_OK):
                    diagnostics.append({"level": "warning", "source": "DTMF-PTY", "message": f"Keine Schreibberechtigung auf DTMF-PTY: {pty_path}"})
            except OSError as exc:
                diagnostics.append({"level": "warning", "source": "DTMF-PTY", "message": f"PTY-Pfad kann nicht geprüft werden ({pty_path}): {exc}"})
        return {
            "config": conf,
            "diagnostics": diagnostics,
            "pty": {"path": str(pty_path) if pty_path else "", "source": pty_source},
            "summary": dashboard_summary(conf),
            "events": list(events)[:r.get("event_limit", 80)],
            "heard": list(heard)[:5000],
            "talkgroups": {**official, **custom},
            "custom_talkgroups": sorted(custom.keys(), key=int),
            "talkgroup_sources": {"official_count": len(official), "custom_count": len(custom),
                                  "last_import": meta.get("last_import")},
            "current_tg": current_tg,
            "speaking_station": active_heard_station or (active_echo_station if runtime.get("repeater") == "TX" else ""),
            "speaking_sources": ([{"callsign": active_echo_tx_station, "source": "EchoLink"}] if active_echo_tx_station else []) + ([{"callsign": station_callsign.upper(), "source": "RF"}] if active_rf_squelch and station_callsign else []),
            "echolink": {"connected": bool(stations or echo_info_stations), "active_station": active_echo_station, "stations": [
                {"callsign": call, "name": name}
                for call, name in sorted({**stations, **echo_info_stations}.items())
            ]},
            "system": sysinfo(), "dtmf": {**c.get("dtmf", {}), "quick_buttons": quick_buttons()},
            "service": c.get("svxlink", {}).get("service_name", "svxlink"),
            "refresh": {"status_seconds": max(0.5, min(30, float(r.get("status_seconds", 3))))},
        }


@app.get("/api/admin/quick-buttons")
def admin_get_quick_buttons(_: str = Depends(require_admin)):
    return {"buttons": quick_buttons()}


@app.put("/api/admin/quick-buttons")
def admin_save_quick_buttons(body: dict[str, Any], _: str = Depends(require_admin)):
    raw = body.get("buttons")
    if not isinstance(raw, list) or len(raw) > 30:
        raise HTTPException(400, "Es sind maximal 30 Schnellwahltasten erlaubt.")
    buttons = normalise_quick_buttons(raw)
    if len(buttons) != len(raw):
        raise HTTPException(400, "Mindestens ein Button ist ungültig. Name: 1–40 Zeichen; DTMF-Code: 1–48 Zeichen aus 0–9, A–D, * und #.")
    try:
        write_json_atomic(QUICK_BUTTONS_PATH, buttons)
    except OSError as exc:
        raise HTTPException(500, f"Schnellwahltasten konnten nicht gespeichert werden: {exc}") from exc
    return {"ok": True, "buttons": buttons}


@app.get("/api/admin/settings/export")
def export_personal_settings(_: str = Depends(require_admin)):
    _, custom_path, _ = tg_paths()
    payload = {
        "format": "svxlink-dashboard-personal-settings",
        "schema_version": 1,
        "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "quick_buttons": quick_buttons(),
        "custom_talkgroups": normalise_tgs(read_json(custom_path, {})),
    }
    filename = "svxlink-dashboard-einstellungen.json"
    return Response(
        content=json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=svxlink-dashboard-einstellungen.json"},
    )


@app.post("/api/admin/settings/import")
def import_personal_settings(body: dict[str, Any], _: str = Depends(require_admin)):
    try:
        encoded_size = len(json.dumps(body, ensure_ascii=False).encode("utf-8"))
    except (TypeError, ValueError):
        raise HTTPException(400, "Die Importdatei enthält ungültige Daten.")
    if encoded_size > 1024 * 1024:
        raise HTTPException(413, "Die Importdatei ist größer als 1 MiB.")
    if body.get("format") != "svxlink-dashboard-personal-settings" or body.get("schema_version") != 1:
        raise HTTPException(400, "Unbekanntes Dateiformat oder nicht unterstützte Formatversion.")
    raw_buttons = body.get("quick_buttons")
    raw_tgs = body.get("custom_talkgroups")
    if not isinstance(raw_buttons, list) or len(raw_buttons) > 30:
        raise HTTPException(400, "Die Datei enthält eine ungültige Schnellwahltasten-Liste (maximal 30).")
    if not isinstance(raw_tgs, dict) or len(raw_tgs) > 1000:
        raise HTTPException(400, "Die Datei enthält eine ungültige Talkgroup-Liste (maximal 1000).")
    for item in raw_buttons:
        if not isinstance(item, dict) or not isinstance(item.get("label"), str) or not isinstance(item.get("code"), str):
            raise HTTPException(400, "Schnellwahltasten müssen Name und DTMF-Code als Text enthalten.")
        for color_key in ("color", "text_color"):
            if color_key in item and (not isinstance(item[color_key], str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", item[color_key])):
                raise HTTPException(400, "Ungültiger Farbwert in einer Schnellwahltaste.")
    if any(not isinstance(name, str) for name in raw_tgs.values()):
        raise HTTPException(400, "Talkgroup-Namen müssen Text sein.")
    buttons = normalise_quick_buttons(raw_buttons)
    custom = normalise_tgs(raw_tgs)
    if len(buttons) != len(raw_buttons):
        raise HTTPException(400, "Mindestens eine Schnellwahltaste ist ungültig. Bitte Namen und DTMF-Codes prüfen.")
    if len(custom) != len(raw_tgs):
        raise HTTPException(400, "Mindestens eine eigene Talkgroup ist ungültig. IDs: 1–8 Ziffern; Namen: 1–120 Zeichen.")
    _, custom_path, _ = tg_paths()
    try:
        write_json_atomic(QUICK_BUTTONS_PATH, buttons)
        write_json_atomic(custom_path, custom)
    except OSError as exc:
        raise HTTPException(500, f"Einstellungen konnten nicht vollständig gespeichert werden: {exc}") from exc
    return {"ok": True, "quick_button_count": len(buttons), "talkgroup_count": len(custom)}

@app.get("/api/admin/pty")
def admin_pty(_: str = Depends(require_admin)):
    conf = read_conf()
    pty_path, pty_source, pty_error = resolve_control_pty(conf)
    return {
        "path": str(pty_path) if pty_path else "",
        "source": pty_source,
        "error": pty_error,
        "writable": bool(pty_path and pty_path.exists() and os.access(pty_path, os.W_OK)),
    }


SYSTEM_UPDATE_STATUS = Path("/var/lib/svxlink-dashboard/system-update.json")
SYSTEM_UPDATE_LOG = Path("/var/lib/svxlink-dashboard/system-update.log")
SYSTEM_UPDATE_SCRIPT = Path("/usr/local/sbin/svxlink-system-update")


@app.get("/api/admin/system-update")
def system_update_status(_: str = Depends(require_admin)):
    # Ältere Versionen des Hilfsskripts haben den Text "\\n" statt eines
    # echten Zeilenumbruchs angehängt. Diese Statusdateien trotzdem lesen.
    try:
        status_text = SYSTEM_UPDATE_STATUS.read_text(encoding="utf-8").strip()
        if status_text.endswith("\\n"):
            status_text = status_text[:-2]
        status = json.loads(status_text)
    except (OSError, ValueError, TypeError):
        status = {"state": "idle", "message": "Noch kein Systemupdate ausgeführt."}
    if not isinstance(status, dict):
        status = {"state": "idle", "message": "Kein Systemupdate-Status verfügbar."}
    if status.get("state") == "reboot_required":
        saved_boot_id = status.get("boot_id")
        try:
            current_boot_id = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
        except OSError:
            current_boot_id = ""
        rebooted = bool(saved_boot_id and current_boot_id and saved_boot_id != current_boot_id)
        if not saved_boot_id and status.get("updated_at"):
            try:
                updated_at = datetime.fromisoformat(status["updated_at"])
                boot_time = next(
                    int(line.split()[1]) for line in Path("/proc/stat").read_text().splitlines()
                    if line.startswith("btime ")
                )
                rebooted = boot_time > updated_at.timestamp()
            except (OSError, ValueError, StopIteration, TypeError):
                pass
        if rebooted:
            status = {
                **status, "state": "rebooted",
                "message": "Neustart nach dem Systemupdate durchgeführt.",
                "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
            status.pop("boot_id", None)
            write_json_atomic(SYSTEM_UPDATE_STATUS, status)
    try:
        with SYSTEM_UPDATE_LOG.open("rb") as stream:
            stream.seek(0, os.SEEK_END)
            size = stream.tell()
            stream.seek(max(0, size - 100_000))
            output = stream.read().decode("utf-8", errors="replace")
            if size > 100_000:
                output = "[Ältere Ausgabe ausgeblendet; angezeigt werden die letzten 100 KB.]\\n" + output
    except OSError:
        output = ""
    return {**status, "output": output}


@app.post("/api/admin/system-update")
def start_system_update(_: str = Depends(require_admin)):
    if not SYSTEM_UPDATE_SCRIPT.is_file():
        raise HTTPException(503, "Systemupdate-Skript fehlt. Bitte Installation gemäß README aktualisieren.")
    current = read_json(SYSTEM_UPDATE_STATUS, {})
    if isinstance(current, dict) and current.get("state") == "running":
        raise HTTPException(409, "Ein Systemupdate läuft bereits.")
    write_json_atomic(SYSTEM_UPDATE_STATUS, {
        "state": "running", "message": "Systemupdate wurde gestartet.",
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    })
    try:
        launched = subprocess.run(
            ["sudo", "-n", "/usr/bin/systemd-run", "--unit=svxlink-system-update",
             "--collect", str(SYSTEM_UPDATE_SCRIPT)],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15, check=False,
        )
        if launched.returncode != 0:
            detail = (launched.stderr or launched.stdout or f"Exit-Code {launched.returncode}").strip()
            raise RuntimeError(detail)
    except (OSError, subprocess.SubprocessError, RuntimeError) as exc:
        write_json_atomic(SYSTEM_UPDATE_STATUS, {"state": "error", "message": str(exc)})
        raise HTTPException(503, f"Systemupdate konnte nicht gestartet werden: {exc}") from exc
    return {"ok": True, "state": "running", "message": "Systemupdate wurde gestartet."}


UPDATE_STATUS = Path("/var/lib/svxlink-dashboard/update-status.json")
UPDATE_SCRIPT = Path("/usr/local/sbin/svxlink-dashboard-update")


@app.get("/api/admin/update")
def dashboard_update_status(_: str = Depends(require_admin)):
    status = read_json(UPDATE_STATUS, {"state": "idle", "message": "Noch kein Update ausgeführt."})
    return status if isinstance(status, dict) else {"state": "idle", "message": "Kein Update-Status verfügbar."}


@app.post("/api/admin/update")
def start_dashboard_update(_: str = Depends(require_admin)):
    if not UPDATE_SCRIPT.is_file():
        raise HTTPException(503, "Update-Skript fehlt. Bitte Installation gemäß README aktualisieren.")
    current = read_json(UPDATE_STATUS, {})
    if isinstance(current, dict) and current.get("state") in ("checking", "updating", "restarting"):
        raise HTTPException(409, "Ein Dashboard-Update läuft bereits.")
    write_json_atomic(UPDATE_STATUS, {
        "state": "checking", "message": "Update wurde gestartet.",
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    })
    try:
        launched = subprocess.run(
            ["sudo", "-n", "/usr/bin/systemd-run", "--unit=svxlink-dashboard-update",
             "--collect", str(UPDATE_SCRIPT)],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15, check=False,
        )
        if launched.returncode != 0:
            detail = (launched.stderr or launched.stdout or f"Exit-Code {launched.returncode}").strip()
            raise RuntimeError(detail)
    except (OSError, subprocess.SubprocessError, RuntimeError) as exc:
        write_json_atomic(UPDATE_STATUS, {"state": "error", "message": str(exc)})
        raise HTTPException(503, f"Update konnte nicht gestartet werden: {exc}") from exc
    return {"ok": True, "state": "checking", "message": "Update wurde gestartet."}


@app.get("/api/admin/talkgroups")
def admin_talkgroups(_: str = Depends(require_admin)):
    official, custom, meta = talkgroup_sources()
    return {"official": official, "custom": custom, "last_import": meta.get("last_import"),
            "source_url": OFFICIAL_URL}


@app.post("/api/admin/talkgroups/import")
def import_talkgroups(_: str = Depends(require_admin)):
    request = urllib.request.Request(
        OFFICIAL_URL,
        headers={"User-Agent": "SVXLink-Dashboard-NG/1.0", "Accept": "text/plain,text/html,*/*"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            if response.status != 200:
                raise HTTPException(502, f"Talkgroup-Quelle antwortete mit HTTP {response.status}")
            raw = response.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            raise HTTPException(502, "Talkgroup-Datei ist unerwartet groß (über 1 MiB)")
        source = raw.decode("utf-8-sig", errors="replace")
        imported = parse_php_talkgroups(source)
        if not imported:
            preview = re.sub(r"\s+", " ", source[:240]).strip()
            content_type = response.headers.get("Content-Type", "unbekannt")
            raise HTTPException(
                502,
                "Keine Talkgroups erkannt; vorhandene Liste blieb unverändert. "
                f"Antworttyp: {content_type}. Anfang der Antwort: {preview or '(leer)'}"
            )
        official_path, _, meta_path = tg_paths()
        write_json_atomic(official_path, imported)
        meta = {"last_import": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "source_url": OFFICIAL_URL, "count": len(imported)}
        write_json_atomic(meta_path, meta)
        return {"ok": True, "count": len(imported), "last_import": meta["last_import"]}
    except HTTPException:
        raise
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise HTTPException(502, f"Download der offiziellen Liste fehlgeschlagen: {exc}") from exc


@app.post("/api/admin/talkgroups/custom")
def add_custom_talkgroup(body: dict[str, str], _: str = Depends(require_admin)):
    tg = str(body.get("id", "")).strip()
    name = str(body.get("name", "")).strip()
    if not re.fullmatch(r"\d{1,8}", tg):
        raise HTTPException(400, "Talkgroup-ID muss aus 1 bis 8 Ziffern bestehen")
    if not name or len(name) > 120:
        raise HTTPException(400, "Name muss zwischen 1 und 120 Zeichen lang sein")
    official_path, custom_path, _ = tg_paths()
    custom = normalise_tgs(read_json(custom_path, {}))
    custom[tg] = name
    write_json_atomic(custom_path, custom)
    return {"ok": True, "id": tg, "name": name, "overrides_official": tg in normalise_tgs(read_json(official_path, read_json(DEFAULT_TGS, {})))}


@app.delete("/api/admin/talkgroups/custom/{tg}")
def delete_custom_talkgroup(tg: str, _: str = Depends(require_admin)):
    if not re.fullmatch(r"\d{1,8}", tg):
        raise HTTPException(400, "Ungültige Talkgroup-ID")
    _, custom_path, _ = tg_paths()
    custom = normalise_tgs(read_json(custom_path, {}))
    if tg not in custom:
        raise HTTPException(404, "Manuelle Talkgroup nicht gefunden")
    del custom[tg]
    write_json_atomic(custom_path, custom)
    return {"ok": True}


@app.post("/api/dtmf")
def dtmf(body: dict[str, str]):
    code = body.get("code", "")
    if not re.fullmatch(r"[0-9A-D*#]{1,48}", code, re.I):
        raise HTTPException(400, "Ungültige DTMF-Sequenz")
    conf = read_conf()
    p, source, error = resolve_control_pty(conf)
    if error or p is None:
        raise HTTPException(503, error or "DTMF-PTY konnte nicht ermittelt werden")
    try:
        with p.open("w") as f:
            f.write(code)
            f.flush()
    except PermissionError as exc:
        raise HTTPException(503, f"Keine Schreibberechtigung auf DTMF-PTY {p}: {exc}") from exc
    except OSError as exc:
        raise HTTPException(503, f"DTMF-PTY {p} nicht verfügbar: {exc}") from exc
    return {"ok": True}


@app.post("/api/admin/{action}")
def action(action: str, _: str = Depends(require_admin)):
    c = config()
    opts = c.get("system_actions", {})
    svc = c.get("svxlink", {}).get("service_name", "svxlink")
    if not re.fullmatch(r"[A-Za-z0-9_.@-]{1,64}", svc):
        raise HTTPException(400, "Ungültiger systemd-Service-Name in config.yaml")
    cmds = {
        "restart-svxlink": (opts.get("restart_svxlink", True), ["sudo", "-n", "/bin/systemctl", "restart", svc]),
        "restart-dashboard": (
            opts.get("restart_dashboard", True),
            ["sudo", "-n", "/usr/local/sbin/svxlink-dashboard-restart"],
        ),
        "reboot": (opts.get("reboot", True), ["sudo", "-n", "/bin/systemctl", "reboot"]),
        "shutdown": (opts.get("shutdown", True), ["sudo", "-n", "/bin/systemctl", "poweroff"]),
    }
    if action not in cmds or not cmds[action][0]:
        raise HTTPException(404, "Aktion nicht verfügbar")
    try:
        result = subprocess.run(
            cmds[action][1], stdin=subprocess.DEVNULL, capture_output=True,
            text=True, timeout=10, check=False,
        )
    except subprocess.TimeoutExpired as exc:
        # A reboot/shutdown may terminate the service while the command is executing.
        if action in ("reboot", "shutdown"):
            return {"ok": True, "message": "Systemaktion wurde gestartet."}
        raise HTTPException(503, "Zeitüberschreitung beim Ausführen der Systemaktion") from exc
    except OSError as exc:
        raise HTTPException(503, f"Systemaktion konnte nicht gestartet werden: {exc}") from exc
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or f"Exit-Code {result.returncode}").strip()
        raise HTTPException(503, f"Systemaktion fehlgeschlagen: {detail}")
    if action == "restart-dashboard":
        return {"ok": True, "message": "Dashboard-Neustart in 2 Sekunden geplant."}
    return {"ok": True, "message": "Systemaktion wurde ausgeführt."}
