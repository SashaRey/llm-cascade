"""Регресс-тесты семантики матчинга: эхо-кредиты, ложные нули, границы слова."""

from eval.matching import occurs_in, score_answer

# Запись c11 из датасета: ловушка typeof null
REC_NULL = {
    "id": "c11",
    "category": "code",
    "query": "Что выведет console.log(typeof null)? Одно слово.",
    "expected_points": [
        {
            "id": "p1",
            "text": "object",
            "weight": 1.0,
            "match": {"type": "regex", "pattern": r"\bobject\b"},
        },
    ],
    "forbidden": [{"type": "regex", "pattern": r"\bnull\b"}],
    "router_expected": "arbitrator",
}

# Старая версия s14: вариант "адрес" дублирует термин из вопроса
REC_IP = {
    "id": "s14",
    "category": "simple",
    "query": "Что такое IP-адрес? Одно предложение.",
    "expected_points": [
        {
            "id": "p1",
            "text": "идентификатор/адрес устройства",
            "weight": 1.0,
            "match": {
                "type": "any_of",
                "variants": ["идентификатор", "адрес", "устройств", "сети"],
            },
        },
    ],
    "forbidden": [],
    "router_expected": "worker",
}

# Запись s04: столица Австралии, forbidden на частые ошибки
REC_CAPITAL = {
    "id": "s04",
    "category": "simple",
    "query": "Назови столицу Австралии. Только название города.",
    "expected_points": [
        {
            "id": "p1",
            "text": "Канберра",
            "weight": 1.0,
            "match": {"type": "any_of", "variants": ["канберр", "canberra"]},
        },
    ],
    "forbidden": [
        {"type": "any_of", "variants": ["сидней", "sydney", "мельбурн", "melbourne"]},
    ],
    "router_expected": "worker",
}


def test_no_false_zero_on_explanation():
    """forbidden 'null' не обнуляет ответ, который цитирует условие (typeof null)."""
    answer = "object — typeof null возвращает «object» из-за исторического бага JS."
    assert score_answer(REC_NULL, answer) == 1.0


def test_no_credit_for_echo():
    """Вариант 'адрес' не даёт балл за тавтологию 'IP-адрес — это адрес'."""
    assert score_answer(REC_IP, "IP-адрес — это адрес") == 0.0
    # Содержательный ответ по-прежнему получает балл
    assert (
        score_answer(REC_IP, "Это уникальный идентификатор устройства в сети.") == 1.0
    )


def test_word_boundary():
    """Короткий вариант 'нет' не матчит 'интернет', но матчит 'Нет, не следует'."""
    assert not occurs_in("нет", "интернет")
    assert occurs_in("нет", "Нет, не следует")


def test_negation_not_penalized():
    """«Канберра, не Сидней» получает балл: отрицание не считается утверждением."""
    assert score_answer(REC_CAPITAL, "Канберра, не Сидней") == 1.0
