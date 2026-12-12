"""Эталонная семантика матчинга для регресс-тестов (будущий scorer.py).

Правила:
- короткие варианты (<=4 символов) матчятся только по границам слова,
  чтобы "нет" не срабатывал внутри "интернет";
- вариант, который есть в самом вопросе, не даёт балл (credit за эхо);
- forbidden не срабатывает на цитатах условия, закавыченных фрагментах
  и отрицаниях («не Сидней»), чтобы не обнулять правильный ответ.
"""

import re

# Порог длины "короткого" варианта: для них обязателен матч по границам слова
SHORT_LIMIT = 4

# Закавыченные фрагменты и код-спаны: цитаты, а не утверждения модели
_QUOTED = re.compile(r"«[^»]*»|\"[^\"]*\"|'[^']*'|`[^`]*`")
# Отрицание перед словом: «не Сидней», «not Sydney»
_NEGATION = re.compile(r"(?<!\w)(?:не|not)\s+(\w+)", re.I)


def occurs_in(token, text):
    """Есть ли токен в тексте: границы слова для коротких, подстрока для длинных."""
    t = str(token).lower()
    text = text.lower()
    if len(t) <= SHORT_LIMIT:
        return bool(re.search(r"(?<!\w)" + re.escape(t) + r"(?!\w)", text))
    return t in text


def _mask(text, spans):
    chars = list(text)
    for start, end in spans:
        for i in range(start, end):
            chars[i] = " "
    return "".join(chars)


def _echo_spans(answer, query):
    """Максимальные фрагменты ответа, дословно встречающиеся в вопросе."""
    q = query.lower()
    words = list(re.finditer(r"\S+", answer))
    spans = []
    for i, w in enumerate(words):
        best = None
        for j in range(i, len(words)):
            end = words[j].end()
            if answer[w.start() : end].lower() in q:
                best = (w.start(), end)
        if best:
            spans.append(best)
    return spans


def _clean_forbidden(answer, query):
    """Текст для проверки forbidden: без цитат условия, кавычек и отрицаний."""
    text = _mask(answer, _echo_spans(answer, query))
    text = _QUOTED.sub(lambda m: " " * len(m.group()), text)
    text = _mask(text, [(m.start(1), m.end(1)) for m in _NEGATION.finditer(text)])
    return text


def forbidden_hit(rec, answer):
    """Срабатывает ли хоть один forbidden на ответе (с защитой от ложных нулей)."""
    text = _clean_forbidden(answer, rec["query"])
    for f in rec.get("forbidden", []):
        if f["type"] == "regex":
            if re.search(f["pattern"], text, re.I):
                return True
        elif any(occurs_in(v, text) for v in f.get("variants", [])):
            return True
    return False


def _variant_credit(variant, answer, query):
    # Вариант из условия — эхо, а не знание: балл за него не начисляем
    if occurs_in(variant, query):
        return False
    return occurs_in(variant, answer)


def point_matched(point, answer, query):
    m = point["match"]
    if m["type"] == "regex":
        return bool(re.search(m["pattern"], answer, re.I))
    if m["type"] == "any_of":
        return any(_variant_credit(v, answer, query) for v in m["variants"])
    if m["type"] == "all_of":
        return all(_variant_credit(v, answer, query) for v in m["variants"])
    # python_tests исполняет будущий scorer.py, здесь не проверяется
    return False


def score_answer(rec, answer):
    """Балл 0..1: forbidden обнуляет, иначе сумма весов сработавших points."""
    if forbidden_hit(rec, answer):
        return 0.0
    return sum(
        p["weight"]
        for p in rec["expected_points"]
        if point_matched(p, answer, rec["query"])
    )
