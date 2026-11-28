"""Turn a free-text work note into a structured record.

Uses an LLM (OpenAI-compatible chat API) when LLM_API_KEY is set, otherwise a
simple rule-based parser so the bot still works offline and in tests.
"""
from __future__ import annotations
import json, os, re, urllib.request
from dataclasses import dataclass, asdict, field

FIELDS = ("client", "equipment", "issue", "action", "parts", "status")

@dataclass
class Record:
    client: str = ""
    equipment: str = ""
    issue: str = ""
    action: str = ""
    parts: list[str] = field(default_factory=list)
    status: str = "open"          # open | closed
    raw: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

PROMPT = """You turn a technician's short field note into JSON with exactly these keys:
client (site or customer name), equipment, issue, action (what was done),
parts (list of parts used, [] if none), status ("open" or "closed").
Keep the note's language. Use "" when something is not mentioned.
Status is "closed" if the note says it is fixed/OK/done/resolved, otherwise "open".
Reply with JSON only."""

CLOSED_WORDS = r"\b(ok|fixed|done|resolved|working|solucionado|listo|funciona|cerrado)\b"
PART_HINT = r"(?:replaced|changed|installed|new|reemplac[eé]|cambi[eé])\s+(?:the\s+|el\s+|la\s+)?([\w\- ]{3,30})"

def rule_based(note: str) -> Record:
    """Offline fallback: split on commas -> client, equipment, issue, action..."""
    parts = [p.strip() for p in re.split(r"[,;\n]", note) if p.strip()]
    rec = Record(raw=note)
    if parts: rec.client = parts[0]
    if len(parts) > 1: rec.equipment = parts[1]
    if len(parts) > 2: rec.issue = parts[2]
    if len(parts) > 3:
        tail = [p for p in parts[3:] if not re.fullmatch(CLOSED_WORDS, p, re.I)]
        rec.action = ", ".join(tail)
    rec.parts = [m.strip() for m in re.findall(PART_HINT, note, re.I)]
    rec.status = "closed" if re.search(CLOSED_WORDS, note, re.I) else "open"
    return rec

def _llm(note: str) -> Record:
    url = os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1") + "/chat/completions"
    body = {
        "model": os.environ.get("LLM_MODEL", "gpt-4o-mini"),
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "system", "content": PROMPT}, {"role": "user", "content": note}],
    }
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={
        "Authorization": f"Bearer {os.environ['LLM_API_KEY']}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(json.loads(r.read())["choices"][0]["message"]["content"])
    return from_json(data, note)

def from_json(data: dict, note: str) -> Record:
    parts = data.get("parts") or []
    if isinstance(parts, str):
        parts = [p.strip() for p in parts.split(",") if p.strip()]
    status = str(data.get("status", "open")).lower()
    return Record(
        client=str(data.get("client", "")).strip(), equipment=str(data.get("equipment", "")).strip(),
        issue=str(data.get("issue", "")).strip(), action=str(data.get("action", "")).strip(),
        parts=[str(p) for p in parts], status="closed" if status == "closed" else "open", raw=note)

def extract(note: str) -> Record:
    if os.environ.get("LLM_API_KEY"):
        try:
            return _llm(note)
        except Exception:
            pass  # never lose a note because the AI call failed
    return rule_based(note)
