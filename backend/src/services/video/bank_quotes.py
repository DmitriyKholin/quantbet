"""
services/video/bank_quotes.py — БАНК ЦИТАТ о футболе (формат quote).

ГЛАВНОЕ ПРАВИЛО: цитата ОБЯЗАНА быть реальной.
  Разрешить LLM «придумать мотивирующую фразу в духе Фергюсона» — значит
  приписать живому человеку слова, которых он не говорил. Это ложь того же
  класса, что выдуманный коэффициент, и бьёт она сильнее: неверное число
  заметят единицы, фальшивую цитату — любой болельщик. Поэтому цитата
  приходит сюда как ФАКТ, а LLM только обрамляет её и разворачивает мысль.

ЧЕСТНО О СТЕПЕНИ УВЕРЕННОСТИ. Она разная, и это отражено в данных:
  documented — известен источник и контекст (интервью, пресс-конференция,
               книга). Автора называем прямо.
  attributed — фраза широко приписывается автору, но точная формулировка
               или первоисточник спорны. Промпт ОБЯЗАН сказать
               «приписывают» — это не занудство, а разница между
               цитированием и выдумыванием.
  proverb    — футбольная поговорка без автора. Выдавать за чью-то цитату
               ЗАПРЕЩЕНО.
  Поле attribution — не украшение: fetch_quote_topic отдаёт готовую
  формулу подводки (attribution_ru), а промпт использует её дословно.

ПЕРЕВОД. Цитаты приведены по-русски: ролик русскоязычный. Формулировки —
  устоявшиеся русские версии. quote_original хранится там, где оригинал
  сам по себе часть культурного кода («Der Ball ist rund»).

ЧЕГО ЗДЕСЬ НЕТ: цитат про ставки, деньги и «секреты успеха». Политика
  формата quote банит brand+promo+market, и банк ей соответствует по
  построению, а не по недосмотру. Тема — характер, поражения, труд,
  команда, простота, слава.

ВИЗУАЛ: entity_hint = имя автора -> entity_images достаёт его настоящее
  фото с Wikimedia Commons. Для формата «цитата» это идеальная связка:
  в кадре человек, который эту фразу сказал.

Контракт возврата ИДЕНТИЧЕН режимам A/B/C. Анти-повтор через Redis.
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

_RECENT_KEY = "qb:video:bank_quotes:recent"
_RECENT_KEEP = 20

# --- Степень достоверности ---
ATTR_DOCUMENTED = "documented"
ATTR_ATTRIBUTED = "attributed"
ATTR_PROVERB = "proverb"
ATTRIBUTIONS = (ATTR_DOCUMENTED, ATTR_ATTRIBUTED, ATTR_PROVERB)

# Готовая подводка под каждый уровень. Промпт вставляет её ДОСЛОВНО —
# так формат не может случайно превратить «приписывают» в «сказал».
_ATTR_TEMPLATE = {
    ATTR_DOCUMENTED: "{author} — {role}",
    ATTR_ATTRIBUTED: "фразу приписывают {author_dat} ({role})",
    ATTR_PROVERB: "футбольная поговорка, автор неизвестен",
}

# --- Темы ---
T_CHARACTER = "character"
T_DEFEAT = "defeat"
T_WORK = "work"
T_TEAM = "team"
T_SIMPLICITY = "simplicity"
T_GLORY = "glory"
T_PRESSURE = "pressure"
T_HUMOR = "humor"
THEMES = (T_CHARACTER, T_DEFEAT, T_WORK, T_TEAM, T_SIMPLICITY,
          T_GLORY, T_PRESSURE, T_HUMOR)


QUOTES: list[dict] = [
    # ================== ЙОХАН КРОЙФ ==================
    {"id": "q_cruyff_simple", "theme": T_SIMPLICITY, "attribution": ATTR_DOCUMENTED,
     "author": "Johan Cruyff", "author_ru": "Йохан Кройф", "author_dat": "Йохану Кройфу",
     "role": "нидерландский футболист и тренер",
     "quote_ru": "Играть в футбол просто. Но играть в простой футбол — самое сложное, что есть.",
     "context": "",
     "angle": "Простота — не отсутствие мысли, а её результат. Почему пас в одно касание сложнее финта.",
     "bg_hint": ["football passing training", "football pitch minimal"],
     "entity_hint": "Johan Cruyff", "recommended_style": "minimal"},
    {"id": "q_cruyff_disadvantage", "theme": T_DEFEAT, "attribution": ATTR_DOCUMENTED,
     "author": "Johan Cruyff", "author_ru": "Йохан Кройф", "author_dat": "Йохану Кройфу",
     "role": "нидерландский футболист и тренер",
     "quote_ru": "У каждого недостатка есть своё преимущество.",
     "context": "Одна из самых известных фраз Кройфа, вошедшая в нидерландский язык.",
     "angle": "Слабость команды диктует стиль. Как ограничение превращают в оружие.",
     "bg_hint": ["football player thinking", "football stadium empty seats"],
     "entity_hint": "Johan Cruyff", "recommended_style": "cinema"},
    {"id": "q_cruyff_speed", "theme": T_CHARACTER, "attribution": ATTR_DOCUMENTED,
     "author": "Johan Cruyff", "author_ru": "Йохан Кройф", "author_dat": "Йохану Кройфу",
     "role": "нидерландский футболист и тренер",
     "quote_ru": "Скорость часто путают с пониманием игры. Я начинаю бежать раньше остальных — и кажется, что я быстрее.",
     "context": "",
     "angle": "Преимущество не в ногах, а в том, что человек увидел момент на секунду раньше.",
     "bg_hint": ["football player sprinting", "football fast break"],
     "entity_hint": "Johan Cruyff", "recommended_style": "neon"},
    {"id": "q_cruyff_quality", "theme": T_GLORY, "attribution": ATTR_DOCUMENTED,
     "author": "Johan Cruyff", "author_ru": "Йохан Кройф", "author_dat": "Йохану Кройфу",
     "role": "нидерландский футболист и тренер",
     "quote_ru": "Качество без результата бессмысленно. Результат без качества скучен.",
     "context": "",
     "angle": "Спор красоты и прагматики, которому столько же лет, сколько футболу.",
     "bg_hint": ["football trophy stadium", "football match atmosphere"],
     "entity_hint": "Johan Cruyff", "recommended_style": "cinema"},
    {"id": "q_cruyff_ball", "theme": T_SIMPLICITY, "attribution": ATTR_ATTRIBUTED,
     "author": "Johan Cruyff", "author_ru": "Йохан Кройф", "author_dat": "Йохану Кройфу",
     "role": "нидерландский футболист и тренер",
     "quote_ru": "Пока мяч у тебя, соперник не может забить.",
     "context": "",
     "angle": "Владение как форма обороны. Идея, из которой выросла целая школа.",
     "bg_hint": ["football possession midfield", "football player with ball"],
     "entity_hint": "Johan Cruyff", "recommended_style": "minimal"},
    {"id": "q_cruyff_keeper", "theme": T_TEAM, "attribution": ATTR_DOCUMENTED,
     "author": "Johan Cruyff", "author_ru": "Йохан Кройф", "author_dat": "Йохану Кройфу",
     "role": "нидерландский футболист и тренер",
     "quote_ru": "В моей команде вратарь — первый атакующий, а нападающий — первый защитник.",
     "context": "",
     "angle": "Обязанности не заканчиваются на позиции. Откуда пошёл современный прессинг.",
     "bg_hint": ["goalkeeper with ball feet", "football team pressing"],
     "entity_hint": "Johan Cruyff", "recommended_style": "sport"},
    {"id": "q_cruyff_technique", "theme": T_WORK, "attribution": ATTR_DOCUMENTED,
     "author": "Johan Cruyff", "author_ru": "Йохан Кройф", "author_dat": "Йохану Кройфу",
     "role": "нидерландский футболист и тренер",
     "quote_ru": "Техника — это не набить мяч тысячу раз. Это отдать пас в одно касание, с нужной силой, на нужную ногу партнёра.",
     "context": "",
     "angle": "Разница между эффектным и полезным. Что на самом деле ценят тренеры.",
     "bg_hint": ["football passing closeup", "football boots ball"],
     "entity_hint": "Johan Cruyff", "recommended_style": "minimal"},

    # ================== БИЛЛ ШАНКЛИ ==================
    {"id": "q_shankly_life", "theme": T_GLORY, "attribution": ATTR_DOCUMENTED,
     "author": "Bill Shankly", "author_ru": "Билл Шенкли", "author_dat": "Биллу Шенкли",
     "role": "тренер «Ливерпуля»",
     "quote_ru": "Некоторые считают футбол вопросом жизни и смерти. Меня это огорчает. Уверяю вас, всё гораздо серьёзнее.",
     "context": "Сказано в телеинтервью; самая известная фраза Шенкли.",
     "angle": "Почему болельщик переживает сильнее, чем игрок. Футбол как часть личности, а не развлечение.",
     "bg_hint": ["football fans passionate crowd", "anfield stadium"],
     "entity_hint": "Bill Shankly", "recommended_style": "cinema"},
    {"id": "q_shankly_first", "theme": T_CHARACTER, "attribution": ATTR_DOCUMENTED,
     "author": "Bill Shankly", "author_ru": "Билл Шенкли", "author_dat": "Биллу Шенкли",
     "role": "тренер «Ливерпуля»",
     "quote_ru": "Если ты первый — ты первый. Если второй — ты никто.",
     "context": "",
     "angle": "Жёсткая максима, с которой спорят до сих пор. Что она даёт команде и чего стоит.",
     "bg_hint": ["football trophy closeup", "football winner celebration"],
     "entity_hint": "Bill Shankly", "recommended_style": "cinema"},
    {"id": "q_shankly_socialism", "theme": T_TEAM, "attribution": ATTR_DOCUMENTED,
     "author": "Bill Shankly", "author_ru": "Билл Шенкли", "author_dat": "Биллу Шенкли",
     "role": "тренер «Ливерпуля»",
     "quote_ru": "Все работают друг на друга и делят вознаграждение на всех. Вот как я вижу футбол и вот как я вижу жизнь.",
     "context": "О своём понимании командной игры.",
     "angle": "Команда как общий труд, а не сумма звёзд. Почему в футболе редко выигрывают в одиночку.",
     "bg_hint": ["football team huddle", "football players together"],
     "entity_hint": "Bill Shankly", "recommended_style": "cinema"},

    # ================== СЕПП ХЕРБЕРГЕР ==================
    {"id": "q_herberger_round", "theme": T_SIMPLICITY, "attribution": ATTR_DOCUMENTED,
     "author": "Sepp Herberger", "author_ru": "Зепп Хербергер", "author_dat": "Зеппу Хербергеру",
     "role": "тренер сборной ФРГ, чемпион мира 1954 года",
     "quote_ru": "Мяч круглый.",
     "quote_original": "Der Ball ist rund.",
     "context": "Классический афоризм Хербергера, ставший немецкой поговоркой.",
     "angle": "Два слова, за которыми стоит вся непредсказуемость игры. Почему фаворит не гарантия.",
     "bg_hint": ["football ball closeup", "football ball grass"],
     "entity_hint": "Sepp Herberger", "recommended_style": "minimal"},
    {"id": "q_herberger_90", "theme": T_PRESSURE, "attribution": ATTR_DOCUMENTED,
     "author": "Sepp Herberger", "author_ru": "Зепп Хербергер", "author_dat": "Зеппу Хербергеру",
     "role": "тренер сборной ФРГ, чемпион мира 1954 года",
     "quote_ru": "Игра длится девяносто минут.",
     "quote_original": "Das Spiel dauert 90 Minuten.",
     "context": "Афоризм Хербергера.",
     "angle": "Матч не заканчивается на первом голе. Сколько всего решается в последние минуты.",
     "bg_hint": ["stadium clock", "football last minute goal"],
     "entity_hint": "Sepp Herberger", "recommended_style": "sport"},
    {"id": "q_herberger_after", "theme": T_WORK, "attribution": ATTR_DOCUMENTED,
     "author": "Sepp Herberger", "author_ru": "Зепп Хербергер", "author_dat": "Зеппу Хербергеру",
     "role": "тренер сборной ФРГ, чемпион мира 1954 года",
     "quote_ru": "После игры — это перед игрой.",
     "quote_original": "Nach dem Spiel ist vor dem Spiel.",
     "context": "Афоризм Хербергера.",
     "angle": "Победа живёт до вечера. Почему в футболе нет паузы на радость.",
     "bg_hint": ["football training session", "empty dressing room"],
     "entity_hint": "Sepp Herberger", "recommended_style": "minimal"},
    {"id": "q_herberger_friends", "theme": T_TEAM, "attribution": ATTR_DOCUMENTED,
     "author": "Sepp Herberger", "author_ru": "Зепп Хербергер", "author_dat": "Зеппу Хербергеру",
     "role": "тренер сборной ФРГ, чемпион мира 1954 года",
     "quote_ru": "Вы должны быть одиннадцатью друзьями.",
     "quote_original": "Elf Freunde müsst ihr sein.",
     "context": "Афоризм Хербергера.",
     "angle": "Раздевалка важнее схемы. Что происходит с талантливой командой без доверия.",
     "bg_hint": ["football team line up", "football players celebrating together"],
     "entity_hint": "Sepp Herberger", "recommended_style": "cinema"},

    # ================== БРАЙАН КЛАФ ==================
    {"id": "q_clough_top_one", "theme": T_HUMOR, "attribution": ATTR_DOCUMENTED,
     "author": "Brian Clough", "author_ru": "Брайан Клаф", "author_dat": "Брайану Клафу",
     "role": "английский тренер",
     "quote_ru": "Я не сказал бы, что я лучший тренер в этом деле. Но я в первой единице.",
     "context": "",
     "angle": "Самоирония как форма уверенности. Почему такие тренеры выигрывали больше скромных.",
     "bg_hint": ["football manager touchline", "football dugout"],
     "entity_hint": "Brian Clough", "recommended_style": "cinema"},
    {"id": "q_clough_clouds", "theme": T_HUMOR, "attribution": ATTR_DOCUMENTED,
     "author": "Brian Clough", "author_ru": "Брайан Клаф", "author_dat": "Брайану Клафу",
     "role": "английский тренер",
     "quote_ru": "Если бы Бог хотел, чтобы мы играли в футбол в облаках, он бы вырастил там траву.",
     "context": "О пристрастии английских команд к навесам.",
     "angle": "Ирония по поводу игры верхом. Спор низового паса и длинного мяча длиной в век.",
     "bg_hint": ["football long ball sky", "football pitch grass closeup"],
     "entity_hint": "Brian Clough", "recommended_style": "sport"},

    # ================== АЛЕКС ФЕРГЮСОН ==================
    {"id": "q_ferguson_bloody_hell", "theme": T_GLORY, "attribution": ATTR_DOCUMENTED,
     "author": "Alex Ferguson", "author_ru": "Алекс Фергюсон", "author_dat": "Алексу Фергюсону",
     "role": "тренер «Манчестер Юнайтед»",
     "quote_ru": "Футбол, чёрт возьми!",
     "quote_original": "Football, bloody hell!",
     "context": "Реакция сразу после финала Лиги чемпионов 1999 года, выигранного на добавленных минутах.",
     "angle": "Три слова вместо анализа. Почему главные эмоции в футболе не поддаются разбору.",
     "bg_hint": ["champions league final celebration", "football dramatic celebration"],
     "entity_hint": "Alex Ferguson", "recommended_style": "cinema"},
    {"id": "q_ferguson_hardest", "theme": T_WORK, "attribution": ATTR_ATTRIBUTED,
     "author": "Alex Ferguson", "author_ru": "Алекс Фергюсон", "author_dat": "Алексу Фергюсону",
     "role": "тренер «Манчестер Юнайтед»",
     "quote_ru": "Тяжёлая работа побеждает талант, если талант не работает.",
     "context": "",
     "angle": "Почему из ярких юниоров вырастают единицы. Что происходит между шестнадцатью и двадцатью.",
     "bg_hint": ["football training hard work", "football academy young players"],
     "entity_hint": "Alex Ferguson", "recommended_style": "sport"},

    # ================== ГАРИ ЛИНЕКЕР ==================
    {"id": "q_lineker_germans", "theme": T_HUMOR, "attribution": ATTR_DOCUMENTED,
     "author": "Gary Lineker", "author_ru": "Гари Линекер", "author_dat": "Гари Линекеру",
     "role": "английский нападающий",
     "quote_ru": "Футбол — простая игра. Двадцать два человека девяносто минут бегают за мячом, а в конце побеждают немцы.",
     "context": "Сказано после полуфинала чемпионата мира 1990 года, проигранного ФРГ по пенальти.",
     "angle": "Самая цитируемая шутка в истории футбола. Что за ней стоит на самом деле.",
     "bg_hint": ["football penalty shootout", "football players tired"],
     "entity_hint": "Gary Lineker", "recommended_style": "cinema"},

    # ================== ЖОЗЕ МОУРИНЬЮ / КЛОПП ==================
    {"id": "q_mourinho_special", "theme": T_CHARACTER, "attribution": ATTR_DOCUMENTED,
     "author": "José Mourinho", "author_ru": "Жозе Моуринью", "author_dat": "Жозе Моуринью",
     "role": "португальский тренер",
     "quote_ru": "Я не один из многих. Я особенный.",
     "context": "Первая пресс-конференция в «Челси» в 2004 году.",
     "angle": "Самопрезентация как инструмент давления. Зачем тренер берёт внимание прессы на себя.",
     "bg_hint": ["football press conference", "football manager suit"],
     "entity_hint": "José Mourinho", "recommended_style": "neon"},
    {"id": "q_klopp_normal", "theme": T_HUMOR, "attribution": ATTR_DOCUMENTED,
     "author": "Jürgen Klopp", "author_ru": "Юрген Клопп", "author_dat": "Юргену Клоппу",
     "role": "немецкий тренер",
     "quote_ru": "Я обычный.",
     "quote_original": "I'm the normal one.",
     "context": "Первая пресс-конференция в «Ливерпуле» в 2015 году — ответ на знаменитую фразу Моуринью.",
     "angle": "Ответ, ставший программой. Два способа входить в новый клуб.",
     "bg_hint": ["football press conference", "football manager smiling"],
     "entity_hint": "Jürgen Klopp", "recommended_style": "sport"},

    # ================== ДЭННИ БЛАНЧФЛАУЭР ==================
    {"id": "q_blanchflower_glory", "theme": T_GLORY, "attribution": ATTR_DOCUMENTED,
     "author": "Danny Blanchflower", "author_ru": "Дэнни Бланчфлауэр", "author_dat": "Дэнни Бланчфлауэру",
     "role": "капитан «Тоттенхэма»",
     "quote_ru": "Игра — про славу. Про то, чтобы делать всё со стилем и размахом, выходить и обыгрывать соперника, а не ждать, пока он умрёт от скуки.",
     "context": "",
     "angle": "Манифест атакующего футбола. Почему за красивую игру прощают поражения.",
     "bg_hint": ["football attacking play", "football stadium atmosphere night"],
     "entity_hint": "Danny Blanchflower", "recommended_style": "cinema"},

    # ================== ДЖОК СТАЙН / БОББИ РОБСОН ==================
    {"id": "q_stein_fans", "theme": T_TEAM, "attribution": ATTR_DOCUMENTED,
     "author": "Jock Stein", "author_ru": "Джок Стин", "author_dat": "Джоку Стину",
     "role": "тренер «Селтика»",
     "quote_ru": "Футбол без болельщиков — ничто.",
     "context": "",
     "angle": "Что осталось от игры в пустых залах и почему это ощутили все.",
     "bg_hint": ["empty football stadium", "football fans crowd singing"],
     "entity_hint": "Jock Stein", "recommended_style": "cinema"},
    {"id": "q_robson_club", "theme": T_TEAM, "attribution": ATTR_DOCUMENTED,
     "author": "Bobby Robson", "author_ru": "Бобби Робсон", "author_dat": "Бобби Робсону",
     "role": "английский тренер",
     "quote_ru": "Что такое клуб? Не здания и не директора. Это болельщики, их мечты и надежды.",
     "context": "О сущности футбольного клуба.",
     "angle": "Клуб переживает всех, кто в нём работает. Откуда берётся преданность на всю жизнь.",
     "bg_hint": ["football stadium exterior", "football fans scarf"],
     "entity_hint": "Bobby Robson", "recommended_style": "cinema"},

    # ================== КАНТОНА / БЕСТ / КИГАН ==================
    {"id": "q_cantona_seagulls", "theme": T_CHARACTER, "attribution": ATTR_DOCUMENTED,
     "author": "Eric Cantona", "author_ru": "Эрик Кантона", "author_dat": "Эрику Кантона",
     "role": "французский нападающий",
     "quote_ru": "Когда чайки летят за траулером, они думают, что в море бросят сардины.",
     "context": "Сказано журналистам на пресс-конференции в 1995 году; смысл фразы обсуждают до сих пор.",
     "angle": "Самая загадочная фраза в истории футбольных пресс-конференций. Что он имел в виду.",
     "bg_hint": ["seagulls flying sea", "football press microphones"],
     "entity_hint": "Eric Cantona", "recommended_style": "cinema"},
    {"id": "q_best_money", "theme": T_HUMOR, "attribution": ATTR_DOCUMENTED,
     "author": "George Best", "author_ru": "Джордж Бест", "author_dat": "Джорджу Бесту",
     "role": "североирландский футболист",
     "quote_ru": "Я потратил кучу денег на выпивку, женщин и быстрые машины. Остальное просто спустил.",
     "context": "",
     "angle": "Шутка человека, чей талант обогнал его дисциплину. Цена нереализованного.",
     "bg_hint": ["vintage football player portrait", "retro football style"],
     "entity_hint": "George Best", "recommended_style": "cinema"},
    {"id": "q_keegan_loveit", "theme": T_PRESSURE, "attribution": ATTR_DOCUMENTED,
     "author": "Kevin Keegan", "author_ru": "Кевин Киган", "author_dat": "Кевину Кигану",
     "role": "тренер «Ньюкасла»",
     "quote_ru": "Я бы обожал, если бы мы их обыграли. Просто обожал бы.",
     "context": "Эмоциональное включение в прямом эфире в 1996 году во время борьбы за чемпионство.",
     "angle": "Момент, когда давление вырвалось наружу в прямом эфире. Чего стоит гонка за титулом.",
     "bg_hint": ["football manager emotional", "football touchline tension"],
     "entity_hint": "Kevin Keegan", "recommended_style": "neon"},

    # ================== МИХЕЛС / САККИ / ВАЛЬДАНО ==================
    {"id": "q_michels_war", "theme": T_CHARACTER, "attribution": ATTR_DOCUMENTED,
     "author": "Rinus Michels", "author_ru": "Ринус Михелс", "author_dat": "Ринусу Михелсу",
     "role": "нидерландский тренер, автор тотального футбола",
     "quote_ru": "Профессиональный футбол — это что-то вроде войны.",
     "context": "",
     "angle": "Максима человека, придумавшего тотальный футбол. Что он вкладывал в эти слова.",
     "bg_hint": ["football players duel", "football intense match"],
     "entity_hint": "Rinus Michels", "recommended_style": "cinema"},
    {"id": "q_sacchi_important", "theme": T_GLORY, "attribution": ATTR_ATTRIBUTED,
     "author": "Arrigo Sacchi", "author_ru": "Арриго Сакки", "author_dat": "Арриго Сакки",
     "role": "итальянский тренер",
     "quote_ru": "Футбол — самая важная из наименее важных вещей в жизни.",
     "context": "Фразу в разных версиях приписывают нескольким людям.",
     "angle": "Точная формула отношений болельщика с игрой. Почему это не противоречие.",
     "bg_hint": ["football stadium wide view", "football fans watching"],
     "entity_hint": "Arrigo Sacchi", "recommended_style": "cinema"},

    # ================== ИТАЛЬЯНСКАЯ ШКОЛА ==================
    {"id": "q_maldini_tackle", "theme": T_WORK, "attribution": ATTR_DOCUMENTED,
     "author": "Paolo Maldini", "author_ru": "Паоло Мальдини", "author_dat": "Паоло Мальдини",
     "role": "защитник «Милана»",
     "quote_ru": "Если мне пришлось идти в подкат, значит, я уже ошибся раньше.",
     "context": "О своём понимании защитного искусства.",
     "angle": "Высший класс обороны — не отбор, а позиция. Почему лучших защитников почти не видно.",
     "bg_hint": ["football defender positioning", "football defensive duel"],
     "entity_hint": "Paolo Maldini", "recommended_style": "minimal"},
    {"id": "q_pirlo_think", "theme": T_SIMPLICITY, "attribution": ATTR_DOCUMENTED,
     "author": "Andrea Pirlo", "author_ru": "Андреа Пирло", "author_dat": "Андреа Пирло",
     "role": "итальянский полузащитник",
     "quote_ru": "Я думаю — следовательно, я играю.",
     "quote_original": "Penso quindi gioco.",
     "context": "Название автобиографии Пирло.",
     "angle": "Игра головой, а не скоростью. Как медленный игрок оказывается быстрее всех.",
     "bg_hint": ["football midfielder passing", "football player calm"],
     "entity_hint": "Andrea Pirlo", "recommended_style": "minimal"},
    {"id": "q_baggio_penalty", "theme": T_DEFEAT, "attribution": ATTR_DOCUMENTED,
     "author": "Roberto Baggio", "author_ru": "Роберто Баджо", "author_dat": "Роберто Баджо",
     "role": "итальянский нападающий",
     "quote_ru": "Пенальти не забивают только те, у кого хватило смелости его пробить.",
     "context": "Сказано после незабитого пенальти в финале чемпионата мира 1994 года.",
     "angle": "Как жить дальше после самого известного промаха в истории. Про смелость брать ответственность.",
     "bg_hint": ["football penalty spot", "football player alone pitch"],
     "entity_hint": "Roberto Baggio", "recommended_style": "cinema"},

    # ================== ИСПАНСКАЯ ШКОЛА ==================
    {"id": "q_xavi_space", "theme": T_SIMPLICITY, "attribution": ATTR_DOCUMENTED,
     "author": "Xavi", "author_ru": "Хави", "author_dat": "Хави",
     "role": "полузащитник «Барселоны»",
     "quote_ru": "Думай быстро, ищи пространство. Это то, чем я занят весь матч: ищу пространство.",
     "context": "Из интервью о своём понимании игры в полузащите.",
     "angle": "Полузащитник видит поле как карту пустот. Как этому учатся.",
     "bg_hint": ["football midfield space", "football tactical view pitch"],
     # Полное имя: по псевдониму «Xavi» Wikidata отдаёт тёзок без фото.
     "entity_hint": "Xavi Hernandez", "recommended_style": "minimal"},
    {"id": "q_simeone_game", "theme": T_PRESSURE, "attribution": ATTR_DOCUMENTED,
     "author": "Diego Simeone", "author_ru": "Диего Симеоне", "author_dat": "Диего Симеоне",
     "role": "тренер «Атлетико»",
     "quote_ru": "Матч за матчем.",
     "quote_original": "Partido a partido.",
     "context": "Постоянная формула Симеоне на пресс-конференциях.",
     "angle": "Отказ смотреть в таблицу как метод. Почему длинная дистанция ломается о планирование.",
     "bg_hint": ["football manager intense", "football touchline coach"],
     "entity_hint": "Diego Simeone", "recommended_style": "sport"},

    # ================== ВЕНГЕР ==================
    {"id": "q_wenger_art", "theme": T_GLORY, "attribution": ATTR_DOCUMENTED,
     "author": "Arsène Wenger", "author_ru": "Арсен Венгер", "author_dat": "Арсену Венгеру",
     "role": "тренер «Арсенала»",
     "quote_ru": "Футбол — искусство, как танец. Но искусством он становится, только когда сделан хорошо.",
     "context": "",
     "angle": "Планка, ниже которой игра остаётся просто игрой. Что отличает мастерство от старания.",
     "bg_hint": ["football elegant play", "football stadium beautiful light"],
     "entity_hint": "Arsène Wenger", "recommended_style": "cinema"},
    {"id": "q_wenger_fear", "theme": T_PRESSURE, "attribution": ATTR_ATTRIBUTED,
     "author": "Arsène Wenger", "author_ru": "Арсен Венгер", "author_dat": "Арсену Венгеру",
     "role": "тренер «Арсенала»",
     "quote_ru": "Главная опасность для футболиста — страх неудачи.",
     "context": "",
     "angle": "Что происходит с игроком, который боится ошибиться. Почему он перестаёт просить мяч.",
     "bg_hint": ["football player alone thinking", "football empty pitch dusk"],
     "entity_hint": "Arsène Wenger", "recommended_style": "minimal"},

    # ================== ПЕЛЕ / БЕККЕНБАУЭР ==================
    {"id": "q_pele_success", "theme": T_WORK, "attribution": ATTR_ATTRIBUTED,
     "author": "Pelé", "author_ru": "Пеле", "author_dat": "Пеле",
     "role": "бразильский нападающий, трёхкратный чемпион мира",
     "quote_ru": "Успех — не случайность. Это тяжёлая работа, упорство, учёба и жертвы.",
     "context": "",
     "angle": "Самая скучная правда о таланте. Что остаётся за кадром великих карьер.",
     "bg_hint": ["football training sunrise", "brazil football vintage"],
     "entity_hint": "Pelé", "recommended_style": "cinema"},
    {"id": "q_pele_beautiful", "theme": T_GLORY, "attribution": ATTR_ATTRIBUTED,
     "author": "Pelé", "author_ru": "Пеле", "author_dat": "Пеле",
     "role": "бразильский нападающий, трёхкратный чемпион мира",
     "quote_ru": "Красивая игра.",
     "quote_original": "O jogo bonito.",
     "context": "Выражение прочно связано с Пеле и бразильским футболом.",
     "angle": "Два слова, ставшие описанием целой философии. Что бразильцы вкладывают в красоту.",
     "bg_hint": ["brazil football street", "football skills sunset"],
     "entity_hint": "Pelé", "recommended_style": "cinema"},

    # ================== ПОГОВОРКИ (автор неизвестен) ==================
    {"id": "q_prov_form_class", "theme": T_DEFEAT, "attribution": ATTR_PROVERB,
     "author": None, "author_ru": None, "author_dat": None, "role": None,
     "quote_ru": "Форма временна, класс постоянен.",
     "context": "",
     "angle": "Почему серия поражений сильной команды почти всегда заканчивается. И когда это правило врёт.",
     "bg_hint": ["football player determined", "football training alone"],
     "entity_hint": None, "recommended_style": "minimal"},
    {"id": "q_prov_ball_knows", "theme": T_SIMPLICITY, "attribution": ATTR_PROVERB,
     "author": None, "author_ru": None, "author_dat": None, "role": None,
     "quote_ru": "Мячу всё равно, кто его бьёт.",
     "context": "",
     "angle": "На поле не действуют репутации. Почему аутсайдеры регулярно обыгрывают грандов.",
     "bg_hint": ["football ball goal net", "football underdog celebration"],
     "entity_hint": None, "recommended_style": "sport"},
    {"id": "q_prov_details", "theme": T_WORK, "attribution": ATTR_PROVERB,
     "author": None, "author_ru": None, "author_dat": None, "role": None,
     "quote_ru": "Матчи решают детали.",
     "context": "",
     "angle": "Один неудачный вынос, один шаг не туда. Как складывается разница в один гол.",
     "bg_hint": ["football closeup detail", "football boot ball moment"],
     "entity_hint": None, "recommended_style": "minimal"},
    {"id": "q_prov_second_ball", "theme": T_TEAM, "attribution": ATTR_PROVERB,
     "author": None, "author_ru": None, "author_dat": None, "role": None,
     "quote_ru": "Матчи выигрывают на подборах.",
     "context": "",
     "angle": "Никто не считает подборы, но тренеры разбирают их отдельно. Почему второй мяч важнее первого.",
     "bg_hint": ["football players fighting for ball", "football midfield battle"],
     "entity_hint": None, "recommended_style": "sport"},
    {"id": "q_prov_bench", "theme": T_TEAM, "attribution": ATTR_PROVERB,
     "author": None, "author_ru": None, "author_dat": None, "role": None,
     "quote_ru": "Сезон выигрывает не состав, а скамейка.",
     "context": "",
     "angle": "Длинный турнир проверяет не одиннадцать, а двадцать пять человек. Цена глубины состава.",
     "bg_hint": ["football substitutes bench", "football squad training"],
     "entity_hint": None, "recommended_style": "minimal"},
    {"id": "q_prov_defence_titles", "theme": T_CHARACTER, "attribution": ATTR_PROVERB,
     "author": None, "author_ru": None, "author_dat": None, "role": None,
     "quote_ru": "Атака выигрывает матчи, оборона выигрывает титулы.",
     "context": "Фразу приписывают разным тренерам, первоисточник неизвестен.",
     "angle": "Почему чемпионами становятся не самые результативные, а самые надёжные.",
     "bg_hint": ["football defenders wall", "football trophy defensive team"],
     "entity_hint": None, "recommended_style": "cinema"},
    {"id": "q_prov_derby", "theme": T_PRESSURE, "attribution": ATTR_PROVERB,
     "author": None, "author_ru": None, "author_dat": None, "role": None,
     "quote_ru": "В дерби таблицу оставляют дома.",
     "context": "",
     "angle": "Почему прошлые результаты в принципиальном матче значат меньше обычного.",
     "bg_hint": ["football derby atmosphere", "football rival fans"],
     "entity_hint": None, "recommended_style": "neon"},
    {"id": "q_prov_first_touch", "theme": T_SIMPLICITY, "attribution": ATTR_PROVERB,
     "author": None, "author_ru": None, "author_dat": None, "role": None,
     "quote_ru": "Первое касание — это уже пас.",
     "context": "",
     "angle": "Приём мяча решает, что будет дальше. Почему тренеры ставят его раньше удара.",
     "bg_hint": ["football first touch control", "football ball control closeup"],
     "entity_hint": None, "recommended_style": "minimal"},
]


# =====================================================================
# Геттеры
# =====================================================================
def bank_size() -> int:
    return len(QUOTES)


def theme_counts() -> dict:
    out: dict = {}
    for q in QUOTES:
        out[q["theme"]] = out.get(q["theme"], 0) + 1
    return out


def attribution_counts() -> dict:
    out: dict = {}
    for q in QUOTES:
        out[q["attribution"]] = out.get(q["attribution"], 0) + 1
    return out


def _recent() -> set:
    try:
        return set(redis_client.lrange(_RECENT_KEY, 0, _RECENT_KEEP - 1) or [])
    except Exception as e:  # noqa: BLE001
        logger.error(f"❌ bank_quotes: чтение recent: {e}")
        return set()


def _push_recent(qid: str) -> None:
    try:
        redis_client.lpush(_RECENT_KEY, qid)
        redis_client.ltrim(_RECENT_KEY, 0, _RECENT_KEEP - 1)
    except Exception as e:  # noqa: BLE001
        logger.error(f"❌ bank_quotes: запись recent: {e}")


def build_attribution_ru(q: dict) -> str:
    """
    Готовая подводка под уровень достоверности. Промпт вставляет её ДОСЛОВНО:
    так «приписывают» не может незаметно превратиться в «сказал».
    """
    tpl = _ATTR_TEMPLATE[q["attribution"]]
    return tpl.format(
        author=q.get("author_ru") or "",
        author_dat=q.get("author_dat") or "",
        role=q.get("role") or "",
    ).strip()


def _to_item(q: dict) -> dict:
    return {
        "quote_id": q["id"],
        "theme": q["theme"],
        "quote_ru": q["quote_ru"],
        "quote_original": q.get("quote_original"),
        "author_ru": q.get("author_ru"),
        "role": q.get("role"),
        "attribution": q["attribution"],
        # готовая формула подводки — промпт использует её как есть
        "attribution_ru": build_attribution_ru(q),
        "context": q.get("context") or "",
        "angle": q["angle"],
        "bg_hint": list(q["bg_hint"]),
        "entity_hint": q.get("entity_hint"),
        "recommended_style": q["recommended_style"],
        # Цитата и контекст — ЕДИНСТВЕННЫЕ факты. Ничего сверх них называть нельзя.
        "numbers_ok": False,
    }


def fetch_quote_topic(
    limit: int = 1,
    theme: Optional[str] = None,
    seed: Optional[int] = None,
) -> dict:
    """Цитата для ролика. Контракт возврата идентичен режимам A/B/C."""
    rng = random.Random(seed)

    pool = QUOTES
    if theme:
        pool = [q for q in QUOTES if q["theme"] == theme]
        if not pool:
            logger.warning(f"⚠️ bank_quotes: нет цитат в теме '{theme}', беру весь банк.")
            pool = QUOTES

    recent = _recent()
    fresh = [q for q in pool if q["id"] not in recent]
    candidates = fresh if fresh else pool

    limit = max(1, min(int(limit), len(candidates)))
    picked = rng.sample(candidates, limit)
    for q in picked:
        _push_recent(q["id"])

    items = [_to_item(q) for q in picked]
    return {
        "topic_type": "football_quote",
        "mode": "C",
        "generated_at": utc_now().isoformat(),
        "count": len(items),
        "title": items[0]["quote_ru"][:70],
        "items": items,
    }


def _validate() -> None:
    """Самопроверка банка."""
    ids = [q["id"] for q in QUOTES]
    assert len(ids) == len(set(ids)), (
        f"дубликаты id: {[i for i in ids if ids.count(i) > 1]}"
    )
    assert len(QUOTES) >= 40, f"банк мал: {len(QUOTES)}"
    texts = [q["quote_ru"] for q in QUOTES]
    assert len(texts) == len(set(texts)), "дублирующиеся тексты цитат"

    for q in QUOTES:
        for k in ("id", "theme", "attribution", "quote_ru", "angle",
                  "bg_hint", "recommended_style"):
            assert k in q, f"{q.get('id')}: нет поля '{k}'"
        assert q["theme"] in THEMES, f"{q['id']}: bad theme {q['theme']}"
        assert q["attribution"] in ATTRIBUTIONS, f"{q['id']}: bad attribution"
        # Нижний порог 10, а не 15: самые сильные футбольные афоризмы
        # КОРОТКИЕ, и краткость — причина, по которой они вошли в язык.
        # «Мяч круглый» (12), «Красивая игра» (14), «Я обычный» (10).
        # Прежний порог 15 отбраковывал именно их — ошибка валидатора.
        assert 10 <= len(q["quote_ru"]) <= 220, \
            f"{q['id']}: цитата длиной {len(q['quote_ru'])} (нужно 10-220)"
        assert isinstance(q["bg_hint"], list) and q["bg_hint"], f"{q['id']}: пустой bg_hint"
        for kw in q["bg_hint"]:
            assert not any("а" <= c.lower() <= "я" for c in kw), \
                f"{q['id']}: bg_hint '{kw}' должен быть на английском"
        # У цитаты с автором обязаны быть ВСЕ формы имени: без них подводка
        # соберётся с дырами вида «фразу приписывают  ()».
        if q["attribution"] in (ATTR_DOCUMENTED, ATTR_ATTRIBUTED):
            for k in ("author", "author_ru", "author_dat", "role"):
                assert q.get(k), f"{q['id']}: attribution={q['attribution']}, но нет '{k}'"
            assert q.get("entity_hint"), f"{q['id']}: нет entity_hint (фото автора)"
        else:
            assert q.get("author") is None, f"{q['id']}: proverb не может иметь автора"
        assert build_attribution_ru(q), f"{q['id']}: пустая подводка"

    # Поговорок не должно быть больше четверти: банк цитат, а не пословиц.
    prov = attribution_counts().get(ATTR_PROVERB, 0)
    assert prov <= len(QUOTES) * 0.30, f"слишком много поговорок: {prov}/{len(QUOTES)}"
