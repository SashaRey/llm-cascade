import json, re, sys
from pathlib import Path

REQUIRED = {"id","category","query","expected_points","router_expected"}
CATS = {"simple","code","reasoning"}
MATCH = {"regex","any_of","all_of","python_tests"}

def validate(rec, seen):
    errs = []
    if REQUIRED - set(rec): errs.append(f"нет полей {REQUIRED - set(rec)}")
    if rec.get("id") in seen: errs.append("дубликат id")
    if rec.get("category") not in CATS: errs.append("плохая category")
    pts = rec.get("expected_points", [])
    if not pts: errs.append("пустые expected_points")
    s = sum(p.get("weight",0) for p in pts)
    if abs(s-1.0) > 1e-9: errs.append(f"сумма весов {s} != 1.0")
    ids = [p["id"] for p in pts]
    if len(ids) != len(set(ids)): errs.append("дубликат point id")
    for p in pts:
        m = p.get("match",{})
        if m.get("type") not in MATCH: errs.append(f"неизвестный match {m.get('type')}")
        if m.get("type") == "regex":
            try: re.compile(m["pattern"])
            except re.error as e: errs.append(f"битый regex: {e}")
        if m.get("type") in {"any_of","all_of"} and not m.get("variants"):
            errs.append("пустые variants")
    if rec.get("router_expected") not in {"worker","arbitrator"}:
        errs.append("плохой router_expected")
    return errs

if __name__ == "__main__":
    path = Path(sys.argv[1] if len(sys.argv)>1 else "eval/dataset.jsonl")
    seen, bad = set(), 0
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip(): continue
        rec = json.loads(line)
        errs = validate(rec, seen)
        seen.add(rec.get("id"))
        if errs:
            bad += 1
            print(f"строка {n} [{rec.get('id')}]: {errs}")
    print(f"\nПроверено {len(seen)}, ошибок {bad}")
    sys.exit(1 if bad else 0)