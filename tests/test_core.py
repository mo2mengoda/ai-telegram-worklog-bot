import datetime as dt, json
from app.extractor import rule_based, from_json
from app.storage import Store, weekly_summary

def test_rule_based_closed_with_part():
    r = rule_based("Plant North, conveyor 3, drive tripping on overcurrent, replaced the cooling fan, OK")
    assert (r.client, r.equipment, r.issue) == ("Plant North", "conveyor 3", "drive tripping on overcurrent")
    assert r.status == "closed" and r.parts == ["cooling fan"]
    assert "replaced the cooling fan" in r.action

def test_rule_based_open():
    assert rule_based("Acme, compressor 2, oil leak, waiting for seal kit").status == "open"

def test_from_json_normalizes():
    r = from_json({"client": " Acme ", "parts": "seal, filter", "status": "CLOSED"}, "x")
    assert r.client == "Acme" and r.parts == ["seal", "filter"] and r.status == "closed"

def test_store_roundtrip(tmp_path):
    s = Store(str(tmp_path / "t.db"))
    now = dt.datetime.now(dt.timezone.utc)
    a = s.add(rule_based("Plant North, compressor, high temp, cleaned cooler, OK"), "Ana", now)
    s.add(rule_based("Acme, pump 1, noise, checked bearings"), "Luis", now)
    assert [r["id"] for r in s.search("compressor")] == [a]
    rows = s.between(now - dt.timedelta(days=1), now + dt.timedelta(days=1))
    text = weekly_summary(rows)
    assert "2 jobs, 1 closed, 1 open" in text and "Acme / pump 1" in text
    assert s.close(2) and s.search("pump")[0]["status"] == "closed"
    csv = s.export_csv().decode("utf-8-sig")
    assert csv.splitlines()[0].startswith("id,created_at") and "Plant North" in csv
