"""
services/video/script_guard.py — ПРОВЕРКА СЦЕНАРИЯ, вернувшегося от LLM.

ЗАЧЕМ ОТДЕЛЬНЫЙ СЛОЙ:
  Промпт — это ПРОСЬБА. LLM её систематически нарушает: сползает к
  предыдущему контексту, дописывает «подпишись» по привычке жанра, тянет
  латиницу из англоязычного источника, рубит фразы точками. Если
  проверять только промптом, брак вернётся тихо и через неделю.
  Здесь — машинная проверка результата и решение, что с ним делать.

ПОЧЕМУ ЭТО КРИТИЧНО ИМЕННО ДЛЯ АВТОПИЛОТА:
  Ролик уходит в Instagram и YouTube без человека. Пропустить слот
  дешевле, чем опубликовать рекламу под видом факта, соврать про счёт
  матча или выдать ролик, где диктор запинается посреди предложения.

ЧТО ПРОВЕРЯЕТСЯ (по убыванию тяжести):

  1. НАРУШЕНИЕ ПОЛИТИКИ (content_policy.find_violations)
     «наша модель» в образовательном ролике, «подпишись» в цитате.
     -> ретрай, при повторе status='error'. Ровно та проблема, ради
     которой всё делалось.

  2. ЛАТИНИЦА В ОЗВУЧКЕ
     С англоязычных RSS протекает регулярно. Русский синтезатор читает
     её по буквам — ролик выходит браком. В on_screen латиница законна.

  3. РАЗОРВАННЫЕ ПРЕДЛОЖЕНИЯ  [добавлено 28.08.2026]
     «Ливерпуль решил. Что юноша заменит Салаха». Найдено в живом
     прогоне: моё же правило «ставь точку вместо запятой» LLM исполнила
     буквально. Ущерб двойной — синтезатор делает полную паузу внутри
     мысли, а subtitles.py режет под-фразы по точке (_BREAK_AFTER) и
     выводит на экран обрывок «Чем выиграл.». Это дефект готового
     ролика, а не стилистика, поэтому блокирующий.

  4. ЧИСЛА СВЕРХ ИСТОЧНИКА
     ЦИФРЫ — блокирующе. Проверяются и для банков, и для RSS: у RSS
     источник фактов это title+summary. Раньше для RSS проверка была
     отключена целиком, а это как раз худшая половина — там LLM
     пересказывает чужой текст и может переврать счёт.

     ЧИСЛА СЛОВАМИ («за пятьдесят миллионов», «на девяносто девятой
     минуте») — ПРЕДУПРЕЖДЕНИЕ, не блок. Осознанный компромисс: в
     источнике стояло £47.5m, и «около пятидесяти миллионов» —
     нормальная журналистская формулировка, а не ложь. Блокировать
     такое значит ронять форматы на ровном месте и глушить автопилот.
     Сигнал виден в логе, решение остаётся за человеком.

ПОЧЕМУ НЕ ПРАВИМ ТЕКСТ АВТОМАТИЧЕСКИ:
  Вырезать «подпишись» регуляркой — оставить оборванную фразу. Подмена
  смысла хуже явной ошибки. Гвард ставит диагноз, решение принимает
  script_gen: ретрай или status='error'.

Чистые функции. Ни БД, ни сети, ни LLM.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from src.services.video.content_policy import (
    find_violations, find_latin_in_narration, get_policy,
)


@dataclass
class GuardReport:
    """Итог проверки одного сценария."""
    ok: bool
    policy_violations: list = field(default_factory=list)
    latin_words: list = field(default_factory=list)
    unsourced_numbers: list = field(default_factory=list)
    broken_sentences: list = field(default_factory=list)
    structure_issues: list = field(default_factory=list)
    # Предупреждения: видны в логе, но НЕ вызывают ретрай (см. шапку модуля).
    word_number_warnings: list = field(default_factory=list)

    @property
    def needs_retry(self) -> bool:
        """Дефекты, которые лечатся перегенерацией и обязаны её вызвать."""
        return bool(self.policy_violations or self.latin_words
                    or self.unsourced_numbers or self.broken_sentences)

    def summary(self) -> str:
        """Человекочитаемая сводка (в лог и в error_message джоба)."""
        parts = []
        if self.policy_violations:
            parts.append("политика: " + "; ".join(self.policy_violations[:3]))
        if self.latin_words:
            parts.append("латиница в озвучке: " + ", ".join(self.latin_words[:5]))
        if self.broken_sentences:
            parts.append("разорванные фразы: " + "; ".join(
                f"«{s}»" for s in self.broken_sentences[:3]))
        if self.unsourced_numbers:
            parts.append("числа вне источника: " + ", ".join(self.unsourced_numbers[:5]))
        if self.structure_issues:
            parts.append("структура: " + "; ".join(self.structure_issues[:3]))
        if self.word_number_warnings:
            parts.append("проверить числа словами: " + ", ".join(
                self.word_number_warnings[:4]))
        return " | ".join(parts) or "чисто"

    def retry_instruction(self, format_key: str) -> str:
        """
        Добавка к user-промпту для перегенерации. Формулируем КОНКРЕТНО:
        «убери рекламу» LLM игнорирует, «убери фразу „подпишись"» — нет.
        """
        lines = ["\n\nПРЕДЫДУЩАЯ ВЕРСИЯ ОТКЛОНЕНА. Исправь и перепиши целиком."]

        if self.policy_violations:
            lines.append(
                "\nЗАПРЕЩЁННЫЕ ФОРМУЛИРОВКИ (найдены в твоём тексте):\n  - "
                + "\n  - ".join(self.policy_violations[:6])
            )
            if get_policy(format_key)["brand"] == "off":
                lines.append(
                    "Это НЕ рекламный ролик. Не упоминай сервис, канал и сайт, "
                    "не зови подписываться, не ссылайся на «нашу модель». "
                    "Финальная сцена — содержательная мысль, а не призыв."
                )

        if self.broken_sentences:
            lines.append(
                "\nРАЗОРВАННЫЕ ПРЕДЛОЖЕНИЯ (точка стоит посреди мысли):\n  - "
                + "\n  - ".join(f"«{s}»" for s in self.broken_sentences[:6])
                + "\nТочка = полная пауза диктора и отдельная плашка субтитров. "
                "Такой обрывок зритель услышит и увидит как ошибку. "
                "Перепиши эти места ЦЕЛЫМИ короткими предложениями: не "
                "«Ливерпуль решил. Что юноша заменит Салаха», а «Ливерпуль "
                "поверил в юношу. Салах остался в запасе»."
            )

        if self.latin_words:
            lines.append(
                "\nЛАТИНИЦА В ОЗВУЧКЕ: " + ", ".join(self.latin_words[:8]) + ".\n"
                "Поле narration озвучивает русский синтезатор речи — латиницу "
                "он прочитает по буквам. Имена и названия в narration пиши "
                "ТОЛЬКО кириллицей (Chelsea -> «Челси», Cole Palmer -> «Коул "
                "Палмер»). В поле on_screen латиница допустима."
            )

        if self.unsourced_numbers:
            lines.append(
                "\nЧИСЛА, КОТОРЫХ НЕТ В ИСХОДНЫХ ДАННЫХ: "
                + ", ".join(self.unsourced_numbers[:8]) + ".\n"
                "Убери их полностью. Используй ТОЛЬКО числа из переданных "
                "фактов. Если точной цифры нет — говори словами "
                "(«несколько», «десятки лет назад»), но не придумывай."
            )
        return "\n".join(lines)


# --- Числа цифрами ---
_NUM_RE = re.compile(r"\d+(?:[.,]\d+)?")

# --- Числа словами. Нужны, потому что LLM охотно пишет их прописью
# («за пятьдесят миллионов»), и регулярка по цифрам их не видит вовсе.
# Включены количественные и порядковые основы: «девяносто девятой минуте».
_NUMERALS = {
    "ноль": 0, "один": 1, "одна": 1, "одно": 1, "первый": 1, "первой": 1,
    "два": 2, "две": 2, "второй": 2, "второй.": 2, "втором": 2,
    "три": 3, "третий": 3, "третьем": 3, "третьего": 3,
    "четыре": 4, "четвёртый": 4, "четвертый": 4,
    "пять": 5, "пятый": 5, "пятой": 5,
    "шесть": 6, "шестой": 6, "семь": 7, "седьмой": 7,
    "восемь": 8, "восьмой": 8, "девять": 9, "девятый": 9, "девятой": 9,
    "десять": 10, "десятый": 10, "одиннадцать": 11, "двенадцать": 12,
    "тринадцать": 13, "четырнадцать": 14, "пятнадцать": 15,
    "шестнадцать": 16, "семнадцать": 17, "семнадцатилетний": 17,
    "восемнадцать": 18, "девятнадцать": 19, "двадцать": 20,
    "тридцать": 30, "сорок": 40, "пятьдесят": 50, "шестьдесят": 60,
    "семьдесят": 70, "восемьдесят": 80, "девяносто": 90, "девяностой": 90,
    "сто": 100, "двести": 200, "триста": 300,
}
_MULTIPLIERS = {"тысяч": 1000, "тысячи": 1000, "тысяча": 1000,
                "миллион": 1000000, "миллионов": 1000000, "миллиона": 1000000}


def _numbers_from_words(text: str) -> set:
    """
    Числа, записанные прописью. «девяносто девятой минуте» -> {90, 9, 99}.
    Отдаём и слагаемые, и сумму: сверка идёт по вхождению, и любое
    совпадение с источником считаем достаточным.
    """
    toks = re.findall(r"[а-яё]+", (text or "").lower())
    found: set = set()
    run = 0
    for i, t in enumerate(toks):
        if t in _NUMERALS:
            v = _NUMERALS[t]
            found.add(v)
            run = run + v if run and v < 100 else v
            if run != v:
                found.add(run)
        elif t in _MULTIPLIERS and run:
            found.add(run * _MULTIPLIERS[t])
            run = 0
        else:
            run = 0
    return found


# --- Разорванные предложения ---
# Слова, с которых грамотное русское предложение НЕ начинается. Список
# намеренно узкий: «Но», «И», «А», «Если», «Когда», «Хотя» начинать
# предложение могут, и ловить их значило бы ломать нормальный текст.
_BROKEN_START = re.compile(
    r"^\s*(котор\w+|чем|чтобы|поскольку|потому|ибо|тогда\s+как)\b",
    re.IGNORECASE,
)
# «Что» законно начинает вопрос («Что дальше?»), «То» — оборот «то есть» /
# «то же самое». Поэтому у них отдельные условия.
_BROKEN_CHTO = re.compile(r"^\s*что\b", re.IGNORECASE)
_BROKEN_TO = re.compile(r"^\s*то\s+(?!же|есть)", re.IGNORECASE)

_SENT_SPLIT = re.compile(r"(?<=[.!?…])\s+")


def find_broken_sentences(*texts: Optional[str]) -> list:
    """
    Фрагменты, начинающиеся с подчинительного слова — признак того, что
    предложение разрезали точкой посередине. Пустой список = чисто.
    """
    found: list = []
    for t in texts:
        if not t:
            continue
        for frag in _SENT_SPLIT.split(str(t).strip()):
            f = frag.strip()
            if len(f) < 3:
                continue
            bad = bool(_BROKEN_START.search(f)) or bool(_BROKEN_TO.search(f))
            if not bad and _BROKEN_CHTO.search(f) and not f.rstrip().endswith("?"):
                bad = True
            if bad and f not in found:
                found.append(f[:70])
    return found


def _narration_texts(scenes) -> list:
    """Только озвучиваемый текст: on_screen и bg_keywords не проверяем."""
    if not isinstance(scenes, list):
        return []
    return [str(sc.get("narration") or "")
            for sc in scenes if isinstance(sc, dict) and sc.get("narration")]


# Служебные поля темы. В них есть цифры (ISO-время, id, счётчики), и без
# исключения они попадали в «разрешённые»: из generated_at «2026-08-28T16:52:30»
# извлекались 2026/08/28/16/52/30, после чего выдуманная «тридцатая минута»
# проходила проверку как законная. Обнаружено на прогоне 28.08.2026 —
# проверка чисел была частично фиктивной.
_META_KEYS = {
    "generated_at", "_source", "mode", "topic_type", "count", "window_days",
    "id", "topic_id", "quote_id", "link", "url", "guid", "published",
    "lang", "source", "feed", "category", "recommended_style", "is_digest",
}


def _collect_source_numbers(topic: dict) -> set:
    """
    Все числа исходных данных темы. Рекурсивно: у форматов разная форма
    (items[].safe_facts, summary{}, quote_ru). «2,5» -> «2.5», чтобы
    запятая и точка не считались разными числами.
    """
    found: set = set()

    def walk(node) -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                if k in _META_KEYS:
                    continue          # служебное поле, не источник фактов
                walk(v)
        elif isinstance(node, (list, tuple)):
            for v in node:
                walk(v)
        elif isinstance(node, str):
            for m in _NUM_RE.finditer(node):
                found.add(m.group(0).replace(",", "."))
            for v in _numbers_from_words(node):
                found.add(str(v))
        elif isinstance(node, (int, float)):
            found.add(str(node))
            if isinstance(node, float):
                found.add(f"{node}".rstrip("0").rstrip("."))

    walk(topic)
    return found


def _numbers_checkable(topic: dict) -> bool:
    """
    Можно ли сверять числа озвучки с текстом темы.

    ДА для банков (items[].numbers_ok) и для RSS (mode='B'): в обоих
    случаях весь допустимый факт-материал лежит в самой теме.
      numbers_ok=False -> чисел нет вовсе, любое число выдумано;
      numbers_ok=True  -> числа есть в safe_facts, разрешены только они;
      RSS              -> источник это title+summary.

    НЕТ для форматов на наших данных (top3/results, mode='A'): их числа
    приходят из БД отдельным путём, и сверка с текстом темы дала бы
    ложное срабатывание на каждом коэффициенте.
    """
    items = (topic or {}).get("items") or []
    if items and isinstance(items[0], dict) and "numbers_ok" in items[0]:
        return True
    return (topic or {}).get("mode") == "B"


def check_script(
    format_key: str,
    script_json: dict,
    topic: Optional[dict] = None,
    *,
    check_numbers: bool = True,
) -> GuardReport:
    """
    Проверяет сценарий от LLM против политики формата и исходных данных.

    format_key   — ключ формата (для content_policy).
    script_json  — ответ LLM: {title, hook_text, scenes[], cta_text}.
    topic        — исходная тема (источник допустимых чисел).
    check_numbers— выключатель для форматов, где сверка бессмысленна.
    """
    rep = GuardReport(ok=True)
    if not isinstance(script_json, dict):
        rep.ok = False
        rep.structure_issues.append("ответ LLM не является объектом")
        return rep

    scenes = script_json.get("scenes") or []
    narrations = _narration_texts(scenes)

    if not scenes:
        rep.ok = False
        rep.structure_issues.append("нет сцен")
        return rep
    if not narrations:
        rep.ok = False
        rep.structure_issues.append("ни одна сцена не содержит narration")
        return rep

    # --- 1. Политика: озвучка + заголовок + хук + cta ---
    rep.policy_violations = find_violations(
        format_key,
        script_json.get("title"),
        script_json.get("hook_text"),
        script_json.get("cta_text"),
        *narrations,
    )

    # --- 2. Латиница ТОЛЬКО в озвучке (в on_screen она законна) ---
    rep.latin_words = find_latin_in_narration(*narrations)

    # --- 3. Разорванные предложения ---
    rep.broken_sentences = find_broken_sentences(*narrations)

    # --- 4. Числа ---
    if check_numbers and topic and _numbers_checkable(topic):
        allowed = _collect_source_numbers(topic)
        seen: set = set()
        for text in narrations:
            # цифры — блокирующе
            for m in _NUM_RE.finditer(text):
                num = m.group(0).replace(",", ".")
                if num not in allowed and num not in seen:
                    seen.add(num)
                    rep.unsourced_numbers.append(m.group(0))
            # прописью — предупреждение (см. шапку модуля)
            for v in _numbers_from_words(text):
                s = str(v)
                if s not in allowed and s not in seen and v > 1:
                    seen.add(s)
                    rep.word_number_warnings.append(s)

    # --- 5. Структура: пустые сцены ---
    for i, sc in enumerate(scenes):
        if not isinstance(sc, dict):
            rep.structure_issues.append(f"сцена {i} не объект")
        elif not (sc.get("narration") or "").strip():
            rep.structure_issues.append(f"сцена {i} ({sc.get('role')}) без текста")

    rep.ok = not (rep.needs_retry or rep.structure_issues)
    return rep


def check_scene_roles(scenes, expected_roles: list) -> list:
    """
    Совпадают ли роли сцен с раскадровкой формата. Отдельно от check_script:
    на роли завязаны backgrounds (подбор фона) и compose (оверлеи), и
    несовпадение ломает ВИЗУАЛ, а не смысл. Реакция мягче — предупреждение.
    """
    if not isinstance(scenes, list) or not expected_roles:
        return []
    got = [sc.get("role") for sc in scenes if isinstance(sc, dict)]
    issues = []
    if len(got) != len(expected_roles):
        issues.append(f"сцен {len(got)}, ожидалось {len(expected_roles)}")

    # pick_1/2/3 — ВЗАИМОЗАМЕНЯЕМЫ. Их порядок задаёт structure из variety
    # (countdown_3_2_1 / best_first / build_up), а scene_plan фиксирован.
    # LLM, поставившая сильнейший пик первым при structure=best_first,
    # поступила ПРАВИЛЬНО — ругаться на это значит требовать поведения,
    # противоречащего заданию. Важно лишь, чтобы набор ролей совпал.
    exp_picks = {r for r in expected_roles if r.startswith("pick_")}
    got_picks = {r for r in got if isinstance(r, str) and r.startswith("pick_")}
    if exp_picks and exp_picks != got_picks:
        issues.append(f"набор пиков {sorted(got_picks)} != {sorted(exp_picks)}")

    for i, exp in enumerate(expected_roles):
        if exp in exp_picks:
            continue                  # позиция пика не важна
        if i < len(got) and got[i] != exp:
            issues.append(f"сцена {i}: роль '{got[i]}' вместо '{exp}'")
    return issues
