"""
services/video/bank_football.py — БАНК ФУТБОЛЬНЫХ ТЕМ (образование).

ЗАЧЕМ ОТДЕЛЬНО ОТ topic_bank.py:
  Старый банк — 40 тем, из которых 35 про беттинг (маржа, Келли, мартингейл,
  тильт, CLV, дисперсия). На нём сидели ОБА формата — facts и quote. Отсюда
  и диагноз 28.08.2026: «какую тематику ни выбери, всё сводится к ставкам».
  topic_bank.py НЕ ТРОГАЕМ (он в проде): этот модуль его заменит по ссылке
  из topic_router, а старый останется как fallback и история.

ЧТО ЗДЕСЬ ЛЕЖИТ: футбол — термины, тактика, история, рекорды, курьёзы,
  правила. Плюс шесть беттинг-ТЕРМИНОВ как СЛОВАРЬ (политика формата facts
  разрешает market-лексику: объяснить «подразумеваемую вероятность» без
  слова «коэффициент» физически нельзя). Разница между образованием и
  инфоцыганщиной не в слове «коэффициент», а в отсутствии «наша модель»,
  «подпишись» и «перевес на нашей стороне» — за это отвечает
  content_policy.find_violations.

ТЕМА = БРИФ, А НЕ ТЕКСТ. Готовых сценариев не держим: их пишет LLM по
  angle. Одна тема даёт разные ролики при разных стилях/хуках/персоне.

ТРИ ПОЛЯ, КОТОРЫХ НЕ БЫЛО В СТАРОМ БАНКЕ:

  safe_facts — ПРОВЕРЯЕМЫЕ факты темы. Промпт получает их как единственный
    источник конкретики. Пустой список = теме числа НЕ НУЖНЫ, и LLM прямо
    запрещается их называть. Это тот же анти-галлюцинационный контур, что
    стоит на коэффициентах в top3: сервис аналитики, выдумавший счёт
    финала 1954 года, теряет доверие целиком, а не по чуть-чуть.
    Где я не уверен в точной цифре — safe_facts пуст, и это осознанно.

  bg_hint — точный EN-запрос для стокового фона. Раньше запрос генерировала
    LLM (bg_keywords), и на образовательных темах выходили «analytical
    thinking» / «chess board» — backgrounds.py их отбрасывает как
    не-футбол, и сцена падала в generic. Теперь запрос зашит в саму тему:
    картинка соответствует теме по построению.

  entity_hint — персона темы. Уходит в entity_images.get_person_image ->
    настоящее фото человека из Wikimedia Commons вместо абстрактного
    стокового футболиста. Это и есть «картинка = тема».

Контракт возврата ИДЕНТИЧЕН режимам A/B/C — script_gen не различает источники.
Анти-повтор: Redis-список последних выданных id (паттерн 1:1 как в topic_bank).
Чистые данные + Redis. Ни БД, ни сети, ни LLM.
"""
from __future__ import annotations

import random
from typing import Optional

import redis

from src.config import settings
from src.utils.logger import logger
from src.utils.time_utils import utc_now

redis_client = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)

_RECENT_KEY = "qb:video:bank_football:recent"
_RECENT_KEEP = 30          # банк 78 тем -> запас против повторов большой

# Категории. betting_term намеренно последний: он словарный, не продающий.
CAT_TERM = "term"              # футбольные термины
CAT_TACTICS = "tactics"        # тактика и роли
CAT_HISTORY = "history"        # исторические справки
CAT_RECORDS = "records"        # рекорды
CAT_CURIOSITY = "curiosity"    # курьёзы
CAT_RULES = "rules"            # правила игры
CAT_BETTING_TERM = "betting_term"  # словарь беттинга (без призывов)

CATEGORIES = (CAT_TERM, CAT_TACTICS, CAT_HISTORY, CAT_RECORDS,
              CAT_CURIOSITY, CAT_RULES, CAT_BETTING_TERM)


TOPICS: list[dict] = [
    # ================= ТЕРМИНЫ (14) =================
    {"id": "term_offside", "category": CAT_TERM,
     "title": "Офсайд: почему его так трудно судить",
     "angle": "Объяснить положение вне игры через момент КАСАНИЯ мяча партнёром, а не через момент бега. Почему решение принимается по одному кадру.",
     "safe_facts": [], "hook_hint": "question",
     "bg_hint": ["football offside flag linesman", "assistant referee football"],
     "entity_hint": None, "recommended_style": "sport"},
    {"id": "term_xg", "category": CAT_TERM,
     "title": "xG: как измеряют качество момента",
     "angle": "xG — вероятность гола из данной точки при данных условиях. Почему команда может 'наиграть' на победу и проиграть 0:1.",
     "safe_facts": [], "hook_hint": "number",
     "bg_hint": ["football shot on goal", "football data analysis screen"],
     "entity_hint": None, "recommended_style": "neon"},
    {"id": "term_false_nine", "category": CAT_TERM,
     "title": "Ложная девятка: форвард, который убегает назад",
     "angle": "Центрфорвард уходит из штрафной, вытягивая центрального защитника, и в освободившуюся зону врываются другие. Зачем отказываться от наконечника.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football striker dribbling", "football tactics pitch"],
     "entity_hint": None, "recommended_style": "minimal"},
    {"id": "term_gegenpressing", "category": CAT_TERM,
     "title": "Гегенпрессинг: отбор сразу после потери",
     "angle": "Первые секунды после потери мяча — соперник ещё не перестроился. Почему это выгоднее, чем откатиться в защиту.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football players pressing", "football team defending high"],
     "entity_hint": None, "recommended_style": "sport"},
    {"id": "term_tiki_taka", "category": CAT_TERM,
     "title": "Тики-така: контроль как оружие",
     "angle": "Короткий пас и владение как способ обороны: пока мяч у нас, соперник не атакует. И почему стиль перестал работать против низкого блока.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football passing training", "football midfield action"],
     "entity_hint": None, "recommended_style": "cinema"},
    {"id": "term_catenaccio", "category": CAT_TERM,
     "title": "Катеначчо: 'дверной замок' по-итальянски",
     "angle": "Итальянская школа обороны с чистильщиком позади линии защиты. Идея: сначала не пропустить, гол придёт с контратаки.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["italian football stadium", "football defenders wall"],
     "entity_hint": None, "recommended_style": "cinema"},
    {"id": "term_libero", "category": CAT_TERM,
     "title": "Либеро: защитник, которому разрешили атаковать",
     "angle": "Свободный защитник без персональной опеки — он и подчищает, и начинает атаку. Почему роль почти исчезла с приходом зонной обороны.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football defender running with ball", "vintage football match"],
     "entity_hint": None, "recommended_style": "cinema"},
    {"id": "term_inverted_winger", "category": CAT_TERM,
     "title": "Инвертированный вингер: правша слева",
     "angle": "Игрок на фланге под 'нерабочую' ногу смещается в центр и бьёт по дальнему углу вместо навеса. Что это даёт и чем платят.",
     "safe_facts": [], "hook_hint": "question",
     "bg_hint": ["football winger shooting", "football player cutting inside"],
     "entity_hint": None, "recommended_style": "sport"},
    {"id": "term_low_block", "category": CAT_TERM,
     "title": "Низкий блок: как обороняться против фаворита",
     "angle": "Компактные линии у своей штрафной, отказ от прессинга, ставка на контратаку. Почему это работает даже против лучших.",
     "safe_facts": [], "hook_hint": "question",
     "bg_hint": ["football defensive line", "football goalkeeper box crowded"],
     "entity_hint": None, "recommended_style": "minimal"},
    {"id": "term_third_man_run", "category": CAT_TERM,
     "title": "Забегание третьего: пас не тому, кто открылся",
     "angle": "Двое разыгрывают мяч, а гол забивает третий, врывающийся из глубины. Почему такой ход почти невозможно опекать.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football players combination play", "football attacking run"],
     "entity_hint": None, "recommended_style": "neon"},
    {"id": "term_overlap", "category": CAT_TERM,
     "title": "Оверлап и андерлап: два способа обойти фланг",
     "angle": "Защитник обегает вингера снаружи (оверлап) или проходит между линиями внутри (андерлап). Что выбирают под какой соперник.",
     "safe_facts": [], "hook_hint": "question",
     "bg_hint": ["football full back overlapping run", "football wing attack"],
     "entity_hint": None, "recommended_style": "sport"},
    {"id": "term_press_resistance", "category": CAT_TERM,
     "title": "Устойчивость к прессингу: главный навык десятки",
     "angle": "Умение принять мяч спиной к воротам под давлением и не потерять. Почему это цена, за которую платят миллионы.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football player shielding ball", "football midfielder under pressure"],
     "entity_hint": None, "recommended_style": "minimal"},
    {"id": "term_set_piece", "category": CAT_TERM,
     "title": "Стандарты: репетиция посреди хаоса",
     "angle": "Угловые и штрафные — единственный момент, когда позиции известны заранее. Почему клубы держат отдельных тренеров по стандартам.",
     "safe_facts": [], "hook_hint": "number",
     "bg_hint": ["football corner kick", "football free kick wall"],
     "entity_hint": None, "recommended_style": "sport"},
    {"id": "term_ppda", "category": CAT_TERM,
     "title": "PPDA: как измерить агрессивность прессинга",
     "angle": "Сколько передач соперник делает, прежде чем его атакуют. Чем меньше число, тем злее прессинг.",
     "safe_facts": [], "hook_hint": "number",
     "bg_hint": ["football pressing duel", "football statistics board"],
     "entity_hint": None, "recommended_style": "neon"},

    # ================= ТАКТИКА (12) =================
    {"id": "tac_442_vs_433", "category": CAT_TACTICS,
     "title": "4-4-2 против 4-3-3: где рвётся центр",
     "angle": "Две полузащиты против трёх — арифметика середины поля. Как 4-4-2 компенсирует нехватку игрока в центре.",
     "safe_facts": [], "hook_hint": "question",
     "bg_hint": ["football tactics board", "football team formation pitch"],
     "entity_hint": None, "recommended_style": "minimal"},
    {"id": "tac_back_three", "category": CAT_TACTICS,
     "title": "Игра в три защитника: зачем возвращаются к схеме",
     "angle": "Трое сзади дают лишнего игрока при выходе из обороны и позволяют флангам идти вперёд. Чем рискуют при потере.",
     "safe_facts": [], "hook_hint": "question",
     "bg_hint": ["football defenders line up", "football tactics chalkboard"],
     "entity_hint": None, "recommended_style": "minimal"},
    {"id": "tac_high_line", "category": CAT_TACTICS,
     "title": "Высокая линия: смелость на грани самоубийства",
     "angle": "Защита у центра поля сжимает пространство сопернику, но каждый пас за спину — выход один на один. Почему риск считают оправданным.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football offside trap", "football defenders sprinting back"],
     "entity_hint": None, "recommended_style": "sport"},
    {"id": "tac_park_the_bus", "category": CAT_TACTICS,
     "title": "Автобус у ворот: тактика, которую все ругают и все применяют",
     "angle": "Массированная оборона всей командой. Почему её презирают зрители и уважают тренеры.",
     "safe_facts": [], "hook_hint": "question",
     "bg_hint": ["football crowded penalty area", "football defending goal line"],
     "entity_hint": None, "recommended_style": "cinema"},
    {"id": "tac_pivot", "category": CAT_TACTICS,
     "title": "Опорник: игрок, которого замечают только когда его нет",
     "angle": "Роль перед защитой: подстраховка, перехваты, первый пас. Почему статистика почти не показывает его вклад.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football defensive midfielder", "football player intercepting pass"],
     "entity_hint": None, "recommended_style": "minimal"},
    {"id": "tac_zonal_vs_man", "category": CAT_TACTICS,
     "title": "Зонная опека против персональной",
     "angle": "Держать участок поля или конкретного игрока. Где каждая система ломается и почему на угловых их часто смешивают.",
     "safe_facts": [], "hook_hint": "question",
     "bg_hint": ["football corner defending", "football players marking"],
     "entity_hint": None, "recommended_style": "sport"},
    {"id": "tac_counter_attack", "category": CAT_TACTICS,
     "title": "Контратака: пять секунд, которые решают матч",
     "angle": "Соперник раскрыт, защитники не на местах — окно на несколько секунд. Почему счёт скорости важнее счёта владения.",
     "safe_facts": [], "hook_hint": "number",
     "bg_hint": ["football fast counter attack", "football player sprinting with ball"],
     "entity_hint": None, "recommended_style": "neon"},
    {"id": "tac_pressing_traps", "category": CAT_TACTICS,
     "title": "Ловушка прессинга: соперника загоняют туда, куда надо",
     "angle": "Команда специально оставляет открытым один маршрут паса и накрывает получателя втроём. Прессинг — это не беготня, а сценарий.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football players pressing sideline", "football team pressing trap"],
     "entity_hint": None, "recommended_style": "sport"},
    {"id": "tac_build_up_gk", "category": CAT_TACTICS,
     "title": "Вратарь как первый пасующий",
     "angle": "Розыгрыш от своей штрафной вытягивает прессинг соперника и создаёт свободного игрока выше. И почему одна ошибка тут стоит гола.",
     "safe_facts": [], "hook_hint": "question",
     "bg_hint": ["goalkeeper passing football", "football goalkeeper with ball feet"],
     "entity_hint": None, "recommended_style": "minimal"},
    {"id": "tac_channel_runs", "category": CAT_TACTICS,
     "title": "Забегания в канал: самая уязвимая зона обороны",
     "angle": "Пространство между центральным и крайним защитником. Почему форварды бегут туда, а не прямо в центр.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football striker running behind defence", "football attack space"],
     "entity_hint": None, "recommended_style": "sport"},
    {"id": "tac_rest_defence", "category": CAT_TACTICS,
     "title": "Страховка на случай потери: оборона во время атаки",
     "angle": "Пока команда атакует, часть игроков уже стоит на подстраховке. Почему тренеры считают это частью атаки, а не обороны.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football team shape attacking", "football tactical positioning"],
     "entity_hint": None, "recommended_style": "minimal"},
    {"id": "tac_overload_switch", "category": CAT_TACTICS,
     "title": "Перегрузка фланга и перевод на другой",
     "angle": "Собрать соперника на одной стороне, затем длинным переводом вскрыть пустую противоположную. Классика, которая не устаёт.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football long switch pass", "football wide open player"],
     "entity_hint": None, "recommended_style": "neon"},

    # ================= ИСТОРИЯ (15) =================
    {"id": "hist_first_wc_1930", "category": CAT_HISTORY,
     "title": "Первый чемпионат мира: турнир, куда почти никто не поехал",
     "angle": "Дорога в Уругвай занимала недели, и большинство европейских сборных отказались. Как выглядел старт главного турнира планеты.",
     "safe_facts": ["Первый чемпионат мира прошёл в 1930 году в Уругвае.",
                    "Уругвай стал первым чемпионом мира."],
     "hook_hint": "curiosity",
     "bg_hint": ["vintage football black and white", "old football stadium"],
     "entity_hint": None, "recommended_style": "cinema"},
    {"id": "hist_maracanazo", "category": CAT_HISTORY,
     "title": "Мараканасо: день, когда замолчал стадион",
     "angle": "Бразилии хватало ничьей у себя дома. Уругвай победил, и национальная трагедия вошла в язык отдельным словом.",
     "safe_facts": ["Финальный матч чемпионата мира 1950 года: Уругвай победил Бразилию 2:1 на «Маракане».",
                    "Событие получило название «Мараканасо»."],
     "hook_hint": "curiosity",
     "bg_hint": ["Maracana stadium", "huge football crowd vintage"],
     "entity_hint": None, "recommended_style": "cinema"},
    {"id": "hist_bern_1954", "category": CAT_HISTORY,
     "title": "Бернское чудо: как обыграли непобедимых",
     "angle": "Венгрия шла без поражений годами и в группе разгромила соперника. В финале всё пошло иначе.",
     "safe_facts": ["Финал чемпионата мира 1954 года: ФРГ победила Венгрию 3:2 в Берне.",
                    "Матч известен как «Бернское чудо»."],
     "hook_hint": "curiosity",
     "bg_hint": ["vintage football final", "old football trophy"],
     "entity_hint": None, "recommended_style": "cinema"},
    {"id": "hist_cruyff_turn", "category": CAT_HISTORY,
     "title": "Разворот Кройфа: финт, который придумали на глазах у всех",
     "angle": "Один момент на чемпионате мира превратился в приём, который сегодня показывают в детских школах. Защитник просто побежал не туда.",
     "safe_facts": ["Приём показан Йоханом Кройфом на чемпионате мира 1974 года в матче со Швецией.",
                    "Защитника, оставшегося не у мяча, звали Ян Ольссон."],
     "hook_hint": "curiosity",
     "bg_hint": ["football dribbling skill", "vintage football netherlands"],
     "entity_hint": "Johan Cruyff", "recommended_style": "cinema"},
    {"id": "hist_total_football", "category": CAT_HISTORY,
     "title": "Тотальный футбол: когда позиций не стало",
     "angle": "Идея, где любой игрок закрывает любую зону, а команда сжимает и растягивает поле как единое целое. Откуда пошёл современный прессинг.",
     "safe_facts": ["Концепция связана со сборной Нидерландов и «Аяксом» начала 1970-х."],
     "hook_hint": "curiosity",
     "bg_hint": ["vintage football netherlands", "football team pressing vintage"],
     "entity_hint": None, "recommended_style": "cinema"},
    {"id": "hist_panenka", "category": CAT_HISTORY,
     "title": "Паненка: пенальти, названный именем автора",
     "angle": "В решающем ударе финала он не пробил, а подрезал мяч по центру, пока вратарь уже летел в угол. Наглость, ставшая термином.",
     "safe_facts": ["Удар исполнил Антонин Паненка в финале чемпионата Европы 1976 года.",
                    "Чехословакия выиграла тот финал по пенальти у ФРГ."],
     "hook_hint": "curiosity",
     "bg_hint": ["football penalty kick", "football goalkeeper diving"],
     "entity_hint": "Antonín Panenka", "recommended_style": "cinema"},
    {"id": "hist_hand_of_god", "category": CAT_HISTORY,
     "title": "«Рука Бога» и гол века в одном матче",
     "angle": "В одной игре — самый спорный гол и один из самых великих. Как оба эпизода уместились в двадцать минут.",
     "safe_facts": ["Оба гола Диего Марадона забил в четвертьфинале чемпионата мира 1986 года против Англии.",
                    "Аргентина победила 2:1."],
     "hook_hint": "curiosity",
     "bg_hint": ["vintage football argentina", "football player celebrating vintage"],
     "entity_hint": "Diego Maradona", "recommended_style": "cinema"},
    {"id": "hist_bosman", "category": CAT_HISTORY,
     "title": "Правило Босмана: как один игрок изменил рынок",
     "angle": "Судебный процесс дал футболистам право уходить свободно по истечении контракта. Трансферный рынок после этого стал другим.",
     "safe_facts": ["Решение Европейского суда по делу Босмана принято в 1995 году.",
                    "Оно разрешило свободный переход по окончании контракта."],
     "hook_hint": "curiosity",
     "bg_hint": ["football contract signing", "football stadium empty"],
     "entity_hint": None, "recommended_style": "minimal"},
    {"id": "hist_backpass_rule", "category": CAT_HISTORY,
     "title": "Запрет брать мяч в руки от партнёра",
     "angle": "До 1992-го вратарь спокойно ловил передачу своего защитника, и команды тянули время. Одно правило заставило вратарей играть ногами.",
     "safe_facts": ["Правило, запрещающее вратарю брать в руки мяч после умышленной передачи ногой партнёра, введено в 1992 году."],
     "hook_hint": "curiosity",
     "bg_hint": ["goalkeeper catching ball", "goalkeeper playing with feet"],
     "entity_hint": None, "recommended_style": "sport"},
    {"id": "hist_first_european_cup", "category": CAT_HISTORY,
     "title": "Первый Кубок европейских чемпионов",
     "angle": "Турнир, из которого выросла Лига чемпионов, начинался как эксперимент. И сразу нашёл хозяина на несколько лет.",
     "safe_facts": ["Первый Кубок европейских чемпионов состоялся в сезоне 1955/56.",
                    "Победил «Реал Мадрид»."],
     "hook_hint": "curiosity",
     "bg_hint": ["champions league trophy", "vintage european football"],
     "entity_hint": None, "recommended_style": "cinema"},
    {"id": "hist_shirt_numbers", "category": CAT_HISTORY,
     "title": "Откуда взялись номера на футболках",
     "angle": "Сначала номер означал позицию: девятка — центрфорвард, десятка — плеймейкер. Почему смысл сохранился, а привязка исчезла.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football shirt number back", "football jersey closeup"],
     "entity_hint": None, "recommended_style": "minimal"},
    {"id": "hist_first_penalty", "category": CAT_HISTORY,
     "title": "Пенальти: правило, которое сначала возмутило всех",
     "angle": "Одиннадцатиметровый считали оскорбительным для джентльменской игры. Как самое драматичное правило футбола пробивало себе дорогу.",
     "safe_facts": ["Пенальти введён в правила футбола в 1891 году."],
     "hook_hint": "curiosity",
     "bg_hint": ["football penalty spot", "vintage football match"],
     "entity_hint": None, "recommended_style": "cinema"},
    {"id": "hist_offside_evolution", "category": CAT_HISTORY,
     "title": "Как менялся офсайд и зачем",
     "angle": "Правило переписывали, чтобы вернуть в игру голы: от трёх защитников к двум, потом трактовка «на одной линии». Футбол подстраивали под зрителя.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football offside line", "football tactics vintage"],
     "entity_hint": None, "recommended_style": "minimal"},
    {"id": "hist_floodlights", "category": CAT_HISTORY,
     "title": "Вечерние матчи: футбол под искусственным светом",
     "angle": "Прожекторы превратили футбол в вечернее шоу и открыли еврокубки посреди недели. Мелочь, изменившая календарь.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football stadium floodlights night", "stadium lights"],
     "entity_hint": None, "recommended_style": "cinema"},
    {"id": "hist_ball_evolution", "category": CAT_HISTORY,
     "title": "Мяч, который менял игру",
     "angle": "Кожаный мяч намокал и к концу матча становился тяжелее. Как материалы изменили удары, навесы и работу вратарей.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["vintage leather football ball", "football ball closeup rain"],
     "entity_hint": None, "recommended_style": "cinema"},

    # ================= РЕКОРДЫ (12) =================
    {"id": "rec_biggest_win", "category": CAT_RECORDS,
     "title": "Самый крупный счёт в истории: 149:0",
     "angle": "Команда в знак протеста против судейства весь матч забивала себе. Соперник просто наблюдал.",
     "safe_facts": ["В 2002 году в Мадагаскаре матч между «Стад Олимпик Эмирн» и «АС Адема» завершился 149:0.",
                    "Все голы были автоголами в знак протеста против решений судей."],
     "hook_hint": "number",
     "bg_hint": ["football scoreboard", "empty football stadium"],
     "entity_hint": None, "recommended_style": "neon"},
    {"id": "rec_own_goal_race", "category": CAT_RECORDS,
     "title": "Матч, где обе команды хотели забить себе",
     "angle": "Регламент турнира сделал автогол выгодным, и на последних минутах команды защищали чужие ворота. Как правила ломают саму игру.",
     "safe_facts": ["Матч Барбадос — Гренада (1994) вошёл в историю из-за регламента, при котором обеим командам стал выгоден автогол."],
     "hook_hint": "curiosity",
     "bg_hint": ["football own goal", "confused football players"],
     "entity_hint": None, "recommended_style": "neon"},
    {"id": "rec_unbeaten_arsenal", "category": CAT_RECORDS,
     "title": "Сезон без поражений",
     "angle": "Пройти чемпионат Англии и не проиграть ни разу. Почему этот рекорд не побит до сих пор.",
     "safe_facts": ["«Арсенал» прошёл сезон Премьер-лиги 2003/04 без поражений.",
                    "Команду называют «Непобедимыми» (The Invincibles)."],
     "hook_hint": "number",
     "bg_hint": ["premier league trophy", "arsenal emirates stadium"],
     "entity_hint": None, "recommended_style": "sport"},
    {"id": "rec_highest_attendance", "category": CAT_RECORDS,
     "title": "Самая большая аудитория на стадионе",
     "angle": "Финал 1950 года на «Маракане» собрал столько людей, что точную цифру спорят до сих пор. Как выглядел футбол при такой трибуне.",
     "safe_facts": ["Финальный матч чемпионата мира 1950 года на «Маракане» считается матчем с крупнейшей посещаемостью в истории футбола."],
     "hook_hint": "number",
     "bg_hint": ["Maracana huge crowd", "packed football stadium"],
     "entity_hint": None, "recommended_style": "cinema"},
    {"id": "rec_fastest_goal", "category": CAT_RECORDS,
     "title": "Гол на первых секундах",
     "angle": "Иногда мяч в сетке раньше, чем половина стадиона села на место. Что происходит с планом на матч после такого начала.",
     "safe_facts": [], "hook_hint": "number",
     "bg_hint": ["football kickoff", "football player scoring"],
     "entity_hint": None, "recommended_style": "neon"},
    {"id": "rec_goalkeeper_scorers", "category": CAT_RECORDS,
     "title": "Вратари, которые забивали десятками",
     "angle": "Отдельные голкиперы били пенальти и штрафные за свою команду и набрали внушительный счёт голов за карьеру.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["goalkeeper taking free kick", "goalkeeper celebrating"],
     "entity_hint": None, "recommended_style": "sport"},
    {"id": "rec_longest_shootout", "category": CAT_RECORDS,
     "title": "Серия пенальти, которая не хотела кончаться",
     "angle": "Когда пробили все, включая вратарей, и начали второй круг. Психология удара, когда серия уходит за третий десяток.",
     "safe_facts": [], "hook_hint": "number",
     "bg_hint": ["penalty shootout", "goalkeeper penalty save"],
     "entity_hint": None, "recommended_style": "cinema"},
    {"id": "rec_oldest_player", "category": CAT_RECORDS,
     "title": "Играть в футбол после пятидесяти",
     "angle": "Профессионалы, выходившие на поле в возрасте, когда сверстники давно тренеры. Что позволяет держаться так долго.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["veteran football player", "football player portrait"],
     "entity_hint": None, "recommended_style": "cinema"},
    {"id": "rec_youngest_scorer", "category": CAT_RECORDS,
     "title": "Голы в шестнадцать лет",
     "angle": "Дебютанты, забивавшие во взрослом футболе едва получив паспорт. Почему ранний талант не гарантирует карьеру.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["young football player", "football academy training"],
     "entity_hint": None, "recommended_style": "sport"},
    {"id": "rec_clean_sheet_streak", "category": CAT_RECORDS,
     "title": "Сухая серия: месяцы без пропущенного",
     "angle": "Вратари, не пропускавшие тысячи минут подряд. Почему это заслуга не только вратаря.",
     "safe_facts": [], "hook_hint": "number",
     "bg_hint": ["goalkeeper save", "goalkeeper gloves closeup"],
     "entity_hint": None, "recommended_style": "minimal"},
    {"id": "rec_most_appearances", "category": CAT_RECORDS,
     "title": "Тысяча матчей за карьеру",
     "angle": "Что означает выходить на поле каждые несколько дней двадцать лет подряд. Цена такой цифры.",
     "safe_facts": [], "hook_hint": "number",
     "bg_hint": ["football player tunnel", "football boots closeup"],
     "entity_hint": None, "recommended_style": "cinema"},
    {"id": "rec_most_titles", "category": CAT_RECORDS,
     "title": "Клубы-коллекционеры трофеев",
     "angle": "Почему титулы концентрируются у нескольких команд и что это говорит об устройстве футбольной экономики.",
     "safe_facts": [], "hook_hint": "question",
     "bg_hint": ["football trophies", "trophy room football"],
     "entity_hint": None, "recommended_style": "cinema"},

    # ================= КУРЬЁЗЫ (12) =================
    {"id": "cur_animal_on_pitch", "category": CAT_CURIOSITY,
     "title": "Когда матч останавливает не судья, а собака",
     "angle": "Животные на поле — отдельный жанр футбольной истории. Двадцать взрослых мужчин не могут поймать одну птицу.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["dog on football pitch", "football pitch interruption"],
     "entity_hint": None, "recommended_style": "sport"},
    {"id": "cur_orange_ball_snow", "category": CAT_CURIOSITY,
     "title": "Почему в снег играют оранжевым мячом",
     "angle": "Белый мяч на белом поле не видит никто, включая вратаря. Простое решение, к которому пришли не сразу.",
     "safe_facts": [], "hook_hint": "question",
     "bg_hint": ["football match snow", "orange football ball snow"],
     "entity_hint": None, "recommended_style": "cinema"},
    {"id": "cur_kit_clash", "category": CAT_CURIOSITY,
     "title": "Когда форма двух команд совпала",
     "angle": "Истории, где командам приходилось переодеваться в чужие футболки или играть в манишках. Почему запасной комплект обязателен.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football kits comparison", "football team jerseys"],
     "entity_hint": None, "recommended_style": "minimal"},
    {"id": "cur_altitude_stadium", "category": CAT_CURIOSITY,
     "title": "Матч на высоте, где не хватает воздуха",
     "angle": "На больших высотах мяч летит дальше, а игроки задыхаются. Как гости готовятся к такому полю.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["high altitude stadium mountains", "football stadium mountains"],
     "entity_hint": None, "recommended_style": "cinema"},
    {"id": "cur_two_balls", "category": CAT_CURIOSITY,
     "title": "Гол, забитый когда на поле было два мяча",
     "angle": "Лишний мяч с трибуны, растерянные защитники и эпизод, который потом разбирают отдельно. Что говорят правила.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football pitch confusion", "football referee whistle"],
     "entity_hint": None, "recommended_style": "sport"},
    {"id": "cur_ref_card_himself", "category": CAT_CURIOSITY,
     "title": "Судья, показавший карточку себе",
     "angle": "Курьёзные эпизоды судейства, попавшие в протокол. Почему арбитр — тоже участник игры.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football referee yellow card", "referee whistle closeup"],
     "entity_hint": None, "recommended_style": "sport"},
    {"id": "cur_shortest_career", "category": CAT_CURIOSITY,
     "title": "Карьера длиной в одну минуту",
     "angle": "Игроки, чей профессиональный путь уместился в один выход на замену. Как это возможно.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football substitute bench", "football player waiting"],
     "entity_hint": None, "recommended_style": "cinema"},
    {"id": "cur_two_clubs_one_day", "category": CAT_CURIOSITY,
     "title": "Сыграть за две команды в один день",
     "angle": "Редкие случаи, когда регламент и календарь позволили выйти дважды. Формальность, ставшая курьёзом.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football player changing shirt", "football locker room"],
     "entity_hint": None, "recommended_style": "minimal"},
    {"id": "cur_wind_goal", "angle": "Мяч, занесённый в ворота ветром, и голы, забитые с центра поля из-за погоды. Почему футбол не отменяют из-за ветра.",
     "category": CAT_CURIOSITY, "title": "Голы, которые забил ветер",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football match strong wind", "football stormy weather stadium"],
     "entity_hint": None, "recommended_style": "cinema"},
    {"id": "cur_fog_match", "category": CAT_CURIOSITY,
     "title": "Матч в тумане, где не видно ворот",
     "angle": "Игры, продолжавшиеся при видимости в несколько метров. Как судья решает, что играть нельзя.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football pitch fog", "foggy stadium"],
     "entity_hint": None, "recommended_style": "cinema"},
    {"id": "cur_mascot_incidents", "category": CAT_CURIOSITY,
     "title": "Талисманы, попавшие в протокол матча",
     "angle": "Костюмированные символы клубов, устраивавшие потасовки и получавшие удаления. Футбольный абсурд в чистом виде.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football mascot", "football stadium crowd fun"],
     "entity_hint": None, "recommended_style": "sport"},
    {"id": "cur_stadium_shapes", "category": CAT_CURIOSITY,
     "title": "Стадионы со странной геометрией",
     "angle": "Арены, вписанные в скалу, между домами или с трибуной на одну сторону. Как место определяет атмосферу.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["unusual football stadium", "small football ground"],
     "entity_hint": None, "recommended_style": "cinema"},

    # ================= ПРАВИЛА (7) =================
    {"id": "rule_var_process", "category": CAT_RULES,
     "title": "Как на самом деле работает VAR",
     "angle": "Видеоарбитр вмешивается только в четыре типа эпизодов и только при явной ошибке. Почему спорные решения всё равно остаются.",
     "safe_facts": [], "hook_hint": "question",
     "bg_hint": ["VAR screen football", "football referee monitor"],
     "entity_hint": None, "recommended_style": "neon"},
    {"id": "rule_added_time", "category": CAT_RULES,
     "title": "Откуда берётся добавленное время",
     "angle": "Компенсированное время считают по остановкам: замены, травмы, празднования. Почему табло и секундомер расходятся.",
     "safe_facts": [], "hook_hint": "question",
     "bg_hint": ["football fourth official board", "stadium clock"],
     "entity_hint": None, "recommended_style": "minimal"},
    {"id": "rule_handball", "category": CAT_RULES,
     "title": "Игра рукой: правило, которое переписывают каждый год",
     "angle": "Что считать неестественным положением руки — вопрос трактовки, и её меняют почти каждый сезон. Отсюда и споры.",
     "safe_facts": [], "hook_hint": "question",
     "bg_hint": ["football handball incident", "football referee decision"],
     "entity_hint": None, "recommended_style": "sport"},
    {"id": "rule_double_touch", "category": CAT_RULES,
     "title": "Двойное касание при пенальти",
     "angle": "Что происходит, если исполнитель задел мяч дважды, и почему такой гол не считается.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football penalty kick closeup", "football boot ball contact"],
     "entity_hint": None, "recommended_style": "minimal"},
    {"id": "rule_five_subs", "category": CAT_RULES,
     "title": "Пять замен: как временная мера стала нормой",
     "angle": "Правило ввели из-за плотного календаря, а осталось оно потому, что изменило тактику концовок.",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football substitution", "football bench players"],
     "entity_hint": None, "recommended_style": "sport"},
    {"id": "rule_goal_line_tech", "category": CAT_RULES,
     "title": "Технология на линии ворот",
     "angle": "Мяч должен пересечь линию полностью — всей окружностью. Как это фиксируют и почему спорить больше не о чем.",
     "safe_facts": [], "hook_hint": "number",
     "bg_hint": ["goal line technology", "football goal net closeup"],
     "entity_hint": None, "recommended_style": "neon"},
    {"id": "rule_advantage", "category": CAT_RULES,
     "title": "Правило преимущества: когда судья не свистит",
     "angle": "Арбитр может не останавливать нарушение, если это выгодно пострадавшей команде. Решение принимается за секунду.",
     "safe_facts": [], "hook_hint": "question",
     "bg_hint": ["football referee running", "football foul tackle"],
     "entity_hint": None, "recommended_style": "sport"},

    # ================= БЕТТИНГ-СЛОВАРЬ (6) =================
    # Политика формата facts разрешает market-лексику: это СЛОВАРЬ. Запреты
    # brand+promo остаются — «наша модель» и «подпишись» здесь невозможны.
    {"id": "bt_implied_probability", "category": CAT_BETTING_TERM,
     "title": "Подразумеваемая вероятность: что скрыто в коэффициенте",
     "angle": "Единица делённая на коэффициент даёт вероятность, которую заложил рынок. Почему сумма по всем исходам получается больше ста процентов.",
     "safe_facts": ["Подразумеваемая вероятность равна единице, делённой на десятичный коэффициент."],
     "hook_hint": "number",
     "bg_hint": ["football data numbers screen", "football statistics analysis"],
     "entity_hint": None, "recommended_style": "neon"},
    {"id": "bt_margin", "category": CAT_BETTING_TERM,
     "title": "Маржа: почему на монетке не дают ровно два",
     "angle": "Разница между честной вероятностью и той, что в коэффициенте, — это заложенная маржа. Простая арифметика на примере подбрасывания монеты.",
     "safe_facts": ["При равновероятном исходе честный коэффициент равен 2.0."],
     "hook_hint": "question",
     "bg_hint": ["coin flip closeup", "football data screen"],
     "entity_hint": None, "recommended_style": "minimal"},
    {"id": "bt_closing_line", "angle": "Коэффициент на момент начала матча учитывает всю информацию рынка и считается лучшей доступной оценкой вероятности. Зачем сравнивать себя с ним.",
     "category": CAT_BETTING_TERM, "title": "Закрывающая линия как эталон точности",
     "safe_facts": [], "hook_hint": "curiosity",
     "bg_hint": ["football odds screen", "financial chart screen"],
     "entity_hint": None, "recommended_style": "neon"},
    {"id": "bt_variance", "category": CAT_BETTING_TERM,
     "title": "Дисперсия: почему короткая серия ничего не доказывает",
     "angle": "Даже верная оценка вероятности на десяти событиях выглядит как угодно. Что такое размер выборки и зачем он нужен.",
     "safe_facts": [], "hook_hint": "number",
     "bg_hint": ["dice rolling", "football statistics graph"],
     "entity_hint": None, "recommended_style": "cinema"},
    {"id": "bt_calibration", "category": CAT_BETTING_TERM,
     "title": "Калибровка: что значит «честная» вероятность",
     "angle": "Если прогноз говорит тридцать процентов, событие должно происходить примерно в трети случаев. Почему это важнее, чем «угадал или нет».",
     "safe_facts": [], "hook_hint": "number",
     "bg_hint": ["probability chart", "football data visualization"],
     "entity_hint": None, "recommended_style": "neon"},
    {"id": "bt_expected_value", "category": CAT_BETTING_TERM,
     "title": "Математическое ожидание простыми словами",
     "angle": "Средний результат события, если повторить его много раз. Как одна формула объясняет, почему казино всегда в плюсе.",
     "safe_facts": [], "hook_hint": "question",
     "bg_hint": ["mathematics formula board", "data analysis screen"],
     "entity_hint": None, "recommended_style": "minimal"},
]


# =====================================================================
# Геттеры
# =====================================================================
def bank_size() -> int:
    return len(TOPICS)


def list_categories() -> list[str]:
    return sorted({t["category"] for t in TOPICS})


def category_counts() -> dict:
    out: dict = {}
    for t in TOPICS:
        out[t["category"]] = out.get(t["category"], 0) + 1
    return out


def _recent() -> set:
    try:
        return set(redis_client.lrange(_RECENT_KEY, 0, _RECENT_KEEP - 1) or [])
    except Exception as e:  # noqa: BLE001 — Redis не роняет банк
        logger.error(f"❌ bank_football: чтение recent: {e}")
        return set()


def _push_recent(topic_id: str) -> None:
    try:
        redis_client.lpush(_RECENT_KEY, topic_id)
        redis_client.ltrim(_RECENT_KEY, 0, _RECENT_KEEP - 1)
    except Exception as e:  # noqa: BLE001
        logger.error(f"❌ bank_football: запись recent: {e}")


def _to_item(t: dict) -> dict:
    """
    Публичный вид темы. numbers_ok выводим из safe_facts, а не храним:
    два источника правды рассинхронизировались бы при правке банка.
    """
    return {
        "topic_id": t["id"],
        "category": t["category"],
        "title": t["title"],
        "angle": t["angle"],
        "safe_facts": list(t["safe_facts"]),
        # False -> промпт ЗАПРЕЩАЕТ называть любые числа по этой теме
        "numbers_ok": bool(t["safe_facts"]),
        "hook_hint": t["hook_hint"],
        "bg_hint": list(t["bg_hint"]),
        "entity_hint": t.get("entity_hint"),
        "recommended_style": t["recommended_style"],
    }


def fetch_football_topic(
    limit: int = 1,
    category: Optional[str] = None,
    seed: Optional[int] = None,
) -> dict:
    """
    Образовательная футбольная тема. Контракт возврата идентичен режимам A/B/C.

    Анти-повтор: не выдаём темы из последних _RECENT_KEEP (при сбое Redis —
    игнорируем ограничение, поток важнее идеальной ротации).
    """
    rng = random.Random(seed)

    pool = TOPICS
    if category:
        pool = [t for t in TOPICS if t["category"] == category]
        if not pool:
            logger.warning(f"⚠️ bank_football: нет тем в категории '{category}', беру весь банк.")
            pool = TOPICS

    recent = _recent()
    fresh = [t for t in pool if t["id"] not in recent]
    candidates = fresh if fresh else pool

    limit = max(1, min(int(limit), len(candidates)))
    picked = rng.sample(candidates, limit)
    for t in picked:
        _push_recent(t["id"])

    items = [_to_item(t) for t in picked]
    return {
        "topic_type": "football_edu",
        "mode": "C",
        "generated_at": utc_now().isoformat(),
        "count": len(items),
        # title верхнего уровня нужен рендереру хуков (плейсхолдер {topic})
        "title": items[0]["title"],
        "items": items,
    }


def _validate() -> None:
    """Самопроверка банка: уникальность, полнота полей, объём категорий."""
    ids = [t["id"] for t in TOPICS]
    assert len(ids) == len(set(ids)), (
        f"дубликаты id: {[i for i in ids if ids.count(i) > 1]}"
    )
    assert len(TOPICS) >= 70, f"банк мал: {len(TOPICS)} (нужно >=70)"
    required = ("id", "category", "title", "angle", "safe_facts",
                "hook_hint", "bg_hint", "recommended_style")
    for t in TOPICS:
        for k in required:
            assert k in t, f"{t.get('id')}: нет поля '{k}'"
        assert t["category"] in CATEGORIES, f"{t['id']}: bad category {t['category']}"
        assert isinstance(t["safe_facts"], list), f"{t['id']}: safe_facts не список"
        assert isinstance(t["bg_hint"], list) and t["bg_hint"], f"{t['id']}: пустой bg_hint"
        # bg_hint идёт в стоковый поиск -> обязан быть латиницей
        for kw in t["bg_hint"]:
            assert not any("а" <= c.lower() <= "я" for c in kw), \
                f"{t['id']}: bg_hint '{kw}' должен быть на английском"
        assert 40 <= len(t["angle"]) <= 400, f"{t['id']}: angle длиной {len(t['angle'])}"
        assert t["recommended_style"] in ("minimal", "neon", "sport", "cinema"), \
            f"{t['id']}: bad style"
    # Беттинг-словарь не должен доминировать: это футбольный банк.
    counts = category_counts()
    assert counts.get(CAT_BETTING_TERM, 0) <= len(TOPICS) * 0.12, \
        f"беттинг-тем слишком много: {counts.get(CAT_BETTING_TERM)} из {len(TOPICS)}"
