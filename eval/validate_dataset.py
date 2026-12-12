import json, re, sys
from pathlib import Path

REQUIRED = {"id", "category", "query", "expected_points", "router_expected"}
CATS = {"simple", "code", "reasoning"}
MATCH = {"regex", "any_of", "all_of", "python_tests"}


def validate(rec, seen):
    errs = []
    if REQUIRED - set(rec):
        errs.append(f"нет полей {REQUIRED - set(rec)}")
    if rec.get("id") in seen:
        errs.append("дубликат id")
    if rec.get("category") not in CATS:
        errs.append("плохая category")
    pts = rec.get("expected_points", [])
    if not pts:
        errs.append("пустые expected_points")
    s = sum(p.get("weight", 0) for p in pts)
    if abs(s - 1.0) > 1e-9:
        errs.append(f"сумма весов {s} != 1.0")
    ids = [p["id"] for p in pts]
    if len(ids) != len(set(ids)):
        errs.append("дубликат point id")
    for p in pts:
        m = p.get("match", {})
        if m.get("type") not in MATCH:
            errs.append(f"неизвестный match {m.get('type')}")
        if m.get("type") == "regex":
            try:
                re.compile(m["pattern"])
            except re.error as e:
                errs.append(f"битый regex: {e}")
        if m.get("type") in {"any_of", "all_of"} and not m.get("variants"):
            errs.append("пустые variants")
    if rec.get("router_expected") not in {"worker", "arbitrator"}:
        errs.append("плохой router_expected")
    return errs


# Маркеры формата: их присутствие в паттерне не считается значимым токеном
_MARKERS = {"ответ", "выведет", "итог", "по", "условию"}


def _tokens(pattern):
    """Значимые токены паттерна: числа и слова >=3 символов, без маркеров формата."""
    raw = re.sub(r"\\[a-zA-Z]", " ", str(pattern))  # \b, \s, \d и прочие escape
    raw = re.sub(r"[^\w\s]", " ", raw)
    return [
        t
        for t in raw.split()
        if t.lower() not in _MARKERS and (t.isdigit() or (len(t) >= 3 and t.isalpha()))
    ]


def _anchored(pattern):
    """Паттерн заякорен на маркере формата — эхо условия по нему не пройдёт."""
    return bool(re.search(r"(ответ|выведет|итог|по условию)", str(pattern), re.I))


def _occurs(token, text):
    """Короткие токены (<=4 символов) — только по границам слова, длинные — подстрокой."""
    t = str(token).lower()
    if len(t) <= 4:
        return bool(re.search(r"(?<!\w)" + re.escape(t) + r"(?!\w)", text))
    return t in text


def lint_semantics(rec):
    """Семантические предупреждения (не ошибки): эхо-кредиты и риск ложных нулей."""
    q = rec["query"].lower()
    warns = []
    for p in rec["expected_points"]:
        m = p["match"]
        if m["type"] == "regex":
            if _anchored(m["pattern"]):
                continue
            probes = _tokens(m["pattern"])
        elif m["type"] in ("any_of", "all_of"):
            probes = m.get("variants", [])
        else:
            continue
        for tok in probes:
            if _occurs(tok, q):
                warns.append(f"expected '{tok}' в query → credit за эхо")
    for f in rec.get("forbidden", []):
        if f["type"] == "regex":
            if _anchored(f["pattern"]):
                continue
            probes = _tokens(f["pattern"])
        else:
            probes = f.get("variants", [])
        for tok in probes:
            if _occurs(tok, q):
                warns.append(f"forbidden '{tok}' в query → риск ложного нуля")
    return warns


if __name__ == "__main__":
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "eval/dataset.jsonl")
    seen, bad, warn_count = set(), 0, 0
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        rec = json.loads(line)
        errs = validate(rec, seen)
        warns = lint_semantics(rec)
        seen.add(rec.get("id"))
        if errs:
            bad += 1
            print(f"❌ Ошибка строка {n} [{rec.get('id')}]: {errs}")
        if warns:
            warn_count += len(warns)
            print(f"⚠️ Предупреждение строка {n} [{rec.get('id')}]: {warns}")
    print(f"\nПроверено {len(seen)}, ошибок {bad}, предупреждений {warn_count}")
    sys.exit(1 if bad else 0)
