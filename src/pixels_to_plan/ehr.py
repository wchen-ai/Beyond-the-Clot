"""Read one case's EHR export (ehr.csv) and keep what was known before the CT.

ehr.csv has one row per event:  time, code, description, value, unit
  time         ISO date or date-time (no time zone)
  code         "<VOCABULARY>/<code>", for example ICD10CM/I10, LOINC/8480-6, CPT4/93306, VISIT/cardiology
  description  free text, shown to the reader
  value, unit  for measurements; DEMOGRAPHICS/birth_date carries the date and DEMOGRAPHICS/sex the sex in `value`
"""
import csv
from datetime import datetime

FIELDS = ("time", "code", "description", "value", "unit")


def parse_time(s):
    """'2018-04-09' or '2018-04-09T09:00[:00]' -> naive datetime."""
    s = str(s).strip().replace(" ", "T")
    return datetime.fromisoformat(s if "T" in s else s + "T00:00")


def _number(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def load_events(path):
    """ehr.csv -> events in time order. Each event keeps the five columns plus `t` (datetime) and `number`."""
    with open(path, newline="", encoding="utf-8") as f:
        rows = [{k: (r.get(k) or "").strip() for k in FIELDS} for r in csv.DictReader(f)]
    for r in rows:
        r["t"], r["number"] = parse_time(r["time"]), _number(r["value"])
    return sorted(rows, key=lambda r: r["t"])


def demographics(events, ct_time):
    """Birth date, sex and age at the CT (years, one decimal) from the DEMOGRAPHICS/* rows."""
    out = {"birth_date": None, "sex": None, "age": None}
    for e in events:
        code = e["code"].upper()
        if code == "DEMOGRAPHICS/BIRTH_DATE":
            out["birth_date"] = e["value"] or e["time"][:10]
        elif code == "DEMOGRAPHICS/SEX":
            out["sex"] = e["value"] or None
    if out["birth_date"]:
        days = (parse_time(ct_time) - parse_time(out["birth_date"])).total_seconds() / 86400
        out["age"] = round(days / 365.25, 1)
    return out


def public(e):
    """An event without the helper fields, for JSON output."""
    return {k: e[k] for k in FIELDS} if e else None
