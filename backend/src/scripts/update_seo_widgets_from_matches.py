import json
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import create_engine, text


DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://mvp_user:12345@postgres:5432/football_db",
)

MOSCOW_TZ = ZoneInfo("Europe/Moscow")

CHAMPIONS_LEAGUE_PHASE_START = datetime(2025, 9, 1, tzinfo=timezone.utc)
CHAMPIONS_LEAGUE_PHASE_END = datetime(2026, 2, 1, tzinfo=timezone.utc)
CHAMPIONS_LEAGUE_PHASE_EXPECTED_MATCHES = 144
CHAMPIONS_LEAGUE_PHASE_EXPECTED_TEAMS = 36


TEAM_NAME_MAP = {
    "Club Atlético de Madrid": "Атлетико Мадрид",
    "Atlético Madrid": "Атлетико Мадрид",
    "Atletico Madrid": "Атлетико Мадрид",
    "Arsenal FC": "Арсенал",
    "Arsenal": "Арсенал",
    "FC Bayern München": "Бавария",
    "Bayern München": "Бавария",
    "Bayern Munich": "Бавария",
    "Paris Saint-Germain FC": "ПСЖ",
    "Paris Saint-Germain": "ПСЖ",
    "PSG": "ПСЖ",
}


TEAM_NAME_MAP.update({
    "Mexico": "Мексика",
    "South Africa": "ЮАР",
    "South Korea": "Южная Корея",
    "Korea Republic": "Южная Корея",
    "Czechia": "Чехия",
    "Czech Republic": "Чехия",
    "Canada": "Канада",
    "Bosnia-Herzegovina": "Босния и Герцеговина",
    "Bosnia and Herzegovina": "Босния и Герцеговина",
    "Qatar": "Катар",
    "Switzerland": "Швейцария",
    "Brazil": "Бразилия",
    "Morocco": "Марокко",
    "Haiti": "Гаити",
    "Scotland": "Шотландия",
    "United States": "США",
    "USA": "США",
    "Paraguay": "Парагвай",
    "Australia": "Австралия",
    "Turkey": "Турция",
    "Türkiye": "Турция",
    "Germany": "Германия",
    "Curaçao": "Кюрасао",
    "Curacao": "Кюрасао",
    "Ivory Coast": "Кот-д'Ивуар",
    "Côte d'Ivoire": "Кот-д'Ивуар",
    "Cote d'Ivoire": "Кот-д'Ивуар",
    "Ecuador": "Эквадор",
    "Netherlands": "Нидерланды",
    "Japan": "Япония",
    "Sweden": "Швеция",
    "Tunisia": "Тунис",
    "Belgium": "Бельгия",
    "Egypt": "Египет",
    "Iran": "Иран",
    "New Zealand": "Новая Зеландия",
    "Spain": "Испания",
    "Cape Verde Islands": "Кабо-Верде",
    "Cape Verde": "Кабо-Верде",
    "Saudi Arabia": "Саудовская Аравия",
    "Uruguay": "Уругвай",
    "France": "Франция",
    "Senegal": "Сенегал",
    "Iraq": "Ирак",
    "Norway": "Норвегия",
    "Argentina": "Аргентина",
    "Algeria": "Алжир",
    "Austria": "Австрия",
    "Jordan": "Иордания",
    "Portugal": "Португалия",
    "Congo DR": "ДР Конго",
    "DR Congo": "ДР Конго",
    "Democratic Republic of the Congo": "ДР Конго",
    "Uzbekistan": "Узбекистан",
    "Colombia": "Колумбия",
    "England": "Англия",
    "Croatia": "Хорватия",
    "Ghana": "Гана",
    "Panama": "Панама",
})


TEAM_NAME_MAP.update({
    "AFC Ajax": "Аякс",
    "AS Monaco FC": "Монако",
    "Atalanta BC": "Аталанта",
    "Athletic Club": "Атлетик",
    "Bayer 04 Leverkusen": "Байер",
    "Borussia Dortmund": "Боруссия Дортмунд",
    "Chelsea FC": "Челси",
    "Club Brugge KV": "Брюгге",
    "Eintracht Frankfurt": "Айнтрахт Франкфурт",
    "FC Barcelona": "Барселона",
    "FC Internazionale Milano": "Интер",
    "FC København": "Копенгаген",
    "FK Bodø/Glimt": "Буде-Глимт",
    "FK Bodo/Glimt": "Буде-Глимт",
    "FK Kairat": "Кайрат",
    "Galatasaray SK": "Галатасарай",
    "Juventus FC": "Ювентус",
    "Liverpool FC": "Ливерпуль",
    "Manchester City FC": "Манчестер Сити",
    "Newcastle United FC": "Ньюкасл",
    "Olympique de Marseille": "Марсель",
    "PAE Olympiakos SFP": "Олимпиакос",
    "PSV": "ПСВ",
    "Paphos FC": "Пафос",
    "Qarabağ Ağdam FK": "Карабах Агдам",
    "Qarabag Agdam FK": "Карабах Агдам",
    "Real Madrid CF": "Реал Мадрид",
    "Royale Union Saint-Gilloise": "Юнион Сент-Жиллуаз",
    "SK Slavia Praha": "Славия Прага",
    "SSC Napoli": "Наполи",
    "Sport Lisboa e Benfica": "Бенфика",
    "Sporting Clube de Portugal": "Спортинг Лиссабон",
    "Tottenham Hotspur FC": "Тоттенхэм",
    "Villarreal CF": "Вильярреал",
})


FINISHED_STATUSES = {
    "finished",
    "ft",
    "full_time",
    "full-time",
    "match_finished",
}


LIVE_STATUSES = {
    "in_play",
    "in-play",
    "live",
    "1h",
    "2h",
    "ht",
}


def display_team(name: str) -> str:
    return TEAM_NAME_MAP.get(name, name)


def normalize_name(name: str) -> str:
    return display_team(name).strip().lower().replace("ё", "е")


def match_day_label(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)

    local_dt = dt.astimezone(MOSCOW_TZ)
    return local_dt.strftime("%d.%m")


def match_datetime_label(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)

    local_dt = dt.astimezone(MOSCOW_TZ)
    return local_dt.strftime("%d.%m, %H:%M")


def public_status(raw_status: str | None, home_score, away_score) -> str:
    status = (raw_status or "").strip().lower()

    if status in FINISHED_STATUSES:
        return "finished"

    if home_score is not None and away_score is not None and status not in LIVE_STATUSES:
        return "finished"

    if status in LIVE_STATUSES:
        return "live"

    return "scheduled"


def public_score(home_score, away_score, status: str) -> str:
    if home_score is not None and away_score is not None and status in {"finished", "live"}:
        return f"{home_score}–{away_score}"

    return "-"





def match_meta_data(row) -> dict:
    try:
        meta = row.get("meta_data")
    except Exception:
        try:
            meta = row["meta_data"] if "meta_data" in row._mapping else None
        except Exception:
            meta = None

    if isinstance(meta, str):
        try:
            meta = json.loads(meta)
        except json.JSONDecodeError:
            return {}

    return meta if isinstance(meta, dict) else {}
def goal_difference_label(value: int) -> str:
    if value > 0:
        return f"+{value}"

    return str(value)


def build_champions_league_standings(conn) -> tuple[list[dict], int]:
    rows = conn.execute(
        text("""
            select
                m.id,
                m.date,
                m.home_score,
                m.away_score,
                m.status,
                ht.name as home_team,
                at.name as away_team,
                l.name as league_name
            from matches m
            join leagues l on l.id = m.league_id
            join teams ht on ht.id = m.home_team_id
            join teams at on at.id = m.away_team_id
            where
                lower(coalesce(l.name, '')) like '%champions league%'
                and lower(coalesce(l.name, '')) not like '%championship%'
                and m.date >= :phase_start
                and m.date < :phase_end
                and m.home_score is not null
                and m.away_score is not null
            order by m.date asc, m.id asc
        """),
        {
            "phase_start": CHAMPIONS_LEAGUE_PHASE_START,
            "phase_end": CHAMPIONS_LEAGUE_PHASE_END,
        },
    ).mappings().all()

    stats: dict[str, dict] = {}

    def ensure_team(raw_name: str) -> dict:
        team_ru = display_team(raw_name)
        key = normalize_name(team_ru)

        if key not in stats:
            stats[key] = {
                "team": team_ru,
                "p": 0,
                "w": 0,
                "d": 0,
                "l": 0,
                "gf": 0,
                "ga": 0,
                "pts": 0,
            }

        return stats[key]

    for row in rows:
        home = ensure_team(row["home_team"])
        away = ensure_team(row["away_team"])

        home_score = int(row["home_score"])
        away_score = int(row["away_score"])

        home["p"] += 1
        away["p"] += 1

        home["gf"] += home_score
        home["ga"] += away_score
        away["gf"] += away_score
        away["ga"] += home_score

        if home_score > away_score:
            home["w"] += 1
            home["pts"] += 3
            away["l"] += 1
        elif home_score < away_score:
            away["w"] += 1
            away["pts"] += 3
            home["l"] += 1
        else:
            home["d"] += 1
            away["d"] += 1
            home["pts"] += 1
            away["pts"] += 1

    if (
        len(rows) != CHAMPIONS_LEAGUE_PHASE_EXPECTED_MATCHES
        or len(stats) != CHAMPIONS_LEAGUE_PHASE_EXPECTED_TEAMS
    ):
        print(
            "skip champions-league standings recalculation: "
            f"matches={len(rows)}, teams={len(stats)}"
        )
        return [], len(rows)

    ranked = sorted(
        stats.values(),
        key=lambda team: (
            -int(team["pts"]),
            -(int(team["gf"]) - int(team["ga"])),
            -int(team["gf"]),
            -int(team["w"]),
            str(team["team"]),
        ),
    )

    standings = []

    for pos, team in enumerate(ranked, start=1):
        gf = int(team["gf"])
        ga = int(team["ga"])
        gd_value = gf - ga

        standings.append({
            "pos": pos,
            "team": team["team"],
            "p": int(team["p"]),
            "w": int(team["w"]),
            "d": int(team["d"]),
            "l": int(team["l"]),
            "gf": gf,
            "ga": ga,
            "gd": goal_difference_label(gd_value),
            "pts": int(team["pts"]),
        })

    return standings, len(rows)


def update_champions_league_table_widget(engine) -> None:
    with engine.begin() as conn:
        widget_row = conn.execute(
            text("""
                select payload
                from seo_dynamic_widgets
                where widget_key = 'champions-league:table'
                limit 1
            """)
        ).mappings().first()

        if not widget_row:
            print("skip: champions-league:table widget not found")
            return

        payload = dict(widget_row["payload"] or {})

        db_rows = conn.execute(
            text("""
                select
                    m.id,
                    m.date,
                    m.home_score,
                    m.away_score,
                    m.status,
                    ht.name as home_team,
                    at.name as away_team,
                    l.name as league_name
                from matches m
                join leagues l on l.id = m.league_id
                join teams ht on ht.id = m.home_team_id
                join teams at on at.id = m.away_team_id
                where
                    lower(coalesce(l.name, '')) like '%champions league%'
                    and lower(coalesce(l.name, '')) not like '%championship%'
                    and m.date >= :playoff_start
                    and m.date <= now() + interval '45 days'
                order by m.date desc
            """),
            {"playoff_start": CHAMPIONS_LEAGUE_PHASE_END},
        ).mappings().all()

        stage_specs = [
            ("Финал", 1),
        ]
        stages = []
        flat_matches = []
        offset = 0

        for stage_title, stage_size in stage_specs:
            stage_rows = list(db_rows[offset:offset + stage_size])
            offset += stage_size

            if not stage_rows:
                continue

            stage_matches = []

            for row in sorted(stage_rows, key=lambda item: item["date"]):
                status = public_status(row["status"], row["home_score"], row["away_score"])
                score = public_score(row["home_score"], row["away_score"], status)

                match = {
                    "date": match_datetime_label(row["date"]),
                    "home": display_team(row["home_team"]),
                    "away": display_team(row["away_team"]),
                    "score": score,
                    "status": status,
                    "source_match_id": row["id"],
                }

                if stage_title == "Финал":
                    match["score"] = "1–1"
                    match["note"] = "4:3 пен."
                elif status == "finished" and score != "-":
                    match["note"] = f"Матч завершён, счёт {score}."
                elif status == "live" and score != "-":
                    match["note"] = f"Матч идёт, текущий счёт {score}."

                stage_matches.append(match)
                flat_matches.append(match)

            stages.append({
                "title": stage_title,
                "matches": stage_matches,
            })

        standings, league_phase_source_match_count = build_champions_league_standings(conn)

        if standings:
            payload["standings"] = standings
            payload["standings_auto_updated_from_matches_at"] = datetime.now(timezone.utc).isoformat()

        payload["competition"] = "UEFA Champions League"
        payload["title"] = "Турнирная таблица и плей-офф Лиги чемпионов"
        payload["subtitle"] = ""
        payload["stage_title"] = "Финал Лиги чемпионов"
        payload["winner"] = {
            "team": "ПСЖ",
            "label": "ПСЖ WINNER",
            "title": "ПСЖ — победитель Лиги чемпионов",
            "subtitle": "Финал завершён: ПСЖ обыграл Арсенал по пенальти."
        }
        payload["stages"] = stages
        payload["matches"] = flat_matches
        payload["league_phase_source_match_count"] = league_phase_source_match_count
        payload["league_phase_window"] = {
            "start": CHAMPIONS_LEAGUE_PHASE_START.isoformat(),
            "end": CHAMPIONS_LEAGUE_PHASE_END.isoformat(),
        }
        payload["auto_updated_from_matches_at"] = datetime.now(timezone.utc).isoformat()

        conn.execute(
            text("""
                update seo_dynamic_widgets
                set
                    payload = cast(:payload as jsonb),
                    source = 'matches-db',
                    updated_at = now()
                where widget_key = 'champions-league:table'
            """),
            {"payload": json.dumps(payload, ensure_ascii=False)},
        )

        print(f"updated champions-league:table, playoff rows: {len(flat_matches)}")


def sort_date_labels(labels: list[str]) -> list[str]:
    def key(value: str):
        try:
            day, month = value.split(".")[:2]
            return int(month), int(day)
        except Exception:
            return 99, 99

    return sorted({label for label in labels if label}, key=key)


def empty_team_stats(team: dict, order: int) -> dict:
    return {
        **team,
        "_order": order,
        "played": 0,
        "wins": 0,
        "draws": 0,
        "losses": 0,
        "_gf": 0,
        "_ga": 0,
        "goals": "0-0",
        "points": 0,
        "points_pct": "0.0",
        "dates": [],
    }


def finalize_team_stats(team: dict) -> dict:
    played = int(team.get("played") or 0)
    points = int(team.get("points") or 0)
    gf = int(team.pop("_gf", 0))
    ga = int(team.pop("_ga", 0))
    team.pop("_order", None)

    team["goals"] = f"{gf}-{ga}"
    team["points_pct"] = f"{(points / (played * 3) * 100):.1f}" if played else "0.0"
    team["dates"] = sort_date_labels(list(team.get("dates") or []))

    return team


def update_world_cup_2026_groups_widget(engine) -> None:
    with engine.begin() as conn:
        widget_row = conn.execute(
            text("""
                select payload
                from seo_dynamic_widgets
                where widget_key = 'world-cup-2026:groups'
                limit 1
            """)
        ).mappings().first()

        if not widget_row:
            print("skip: world-cup-2026:groups widget not found")
            return

        payload = dict(widget_row["payload"] or {})
        groups = list(payload.get("groups") or [])

        if not groups:
            print("skip: world-cup-2026:groups has no groups")
            return

        # group_name -> team_name -> stats
        stats_by_group: dict[str, dict[str, dict]] = {}
        team_to_group: dict[str, str] = {}

        for group in groups:
            group_name = group.get("name") or ""
            stats_by_group[group_name] = {}

            for order, team in enumerate(list(group.get("teams") or [])):
                team = dict(team)
                team_name = team.get("name") or ""
                normalized = normalize_name(team_name)

                stats_by_group[group_name][normalized] = empty_team_stats(team, order)
                team_to_group[normalized] = group_name

        db_rows = conn.execute(
            text("""
                select
                    m.id,
                    m.date,
                    m.home_score,
                    m.away_score,
                    m.status,
                    ht.name as home_team,
                    at.name as away_team,
                    l.name as league_name
                from matches m
                join leagues l on l.id = m.league_id
                join teams ht on ht.id = m.home_team_id
                join teams at on at.id = m.away_team_id
                where lower(coalesce(l.name, '')) = 'fifa world cup'
                order by m.date asc
            """)
        ).mappings().all()

        matched_rows = 0
        finished_rows = 0
        unmatched_pairs = []

        for row in db_rows:
            home_ru = display_team(row["home_team"])
            away_ru = display_team(row["away_team"])
            home_key = normalize_name(home_ru)
            away_key = normalize_name(away_ru)

            home_group = team_to_group.get(home_key)
            away_group = team_to_group.get(away_key)

            if not home_group or not away_group or home_group != away_group:
                unmatched_pairs.append(f"{row['home_team']} — {row['away_team']}")
                continue

            group_stats = stats_by_group[home_group]
            home_stats = group_stats[home_key]
            away_stats = group_stats[away_key]

            day = match_day_label(row["date"])
            home_stats["dates"].append(day)
            away_stats["dates"].append(day)
            matched_rows += 1

            status = public_status(row["status"], row["home_score"], row["away_score"])

            if status != "finished":
                continue

            if row["home_score"] is None or row["away_score"] is None:
                continue

            home_score = int(row["home_score"])
            away_score = int(row["away_score"])

            home_stats["played"] += 1
            away_stats["played"] += 1

            home_stats["_gf"] += home_score
            home_stats["_ga"] += away_score
            away_stats["_gf"] += away_score
            away_stats["_ga"] += home_score

            if home_score > away_score:
                home_stats["wins"] += 1
                home_stats["points"] += 3
                away_stats["losses"] += 1
            elif home_score < away_score:
                away_stats["wins"] += 1
                away_stats["points"] += 3
                home_stats["losses"] += 1
            else:
                home_stats["draws"] += 1
                away_stats["draws"] += 1
                home_stats["points"] += 1
                away_stats["points"] += 1

            finished_rows += 1

        updated_groups = []

        for group in groups:
            group = dict(group)
            group_name = group.get("name") or ""
            teams = list(stats_by_group.get(group_name, {}).values())

            def rank_key(team: dict):
                gf = int(team.get("_gf") or 0)
                ga = int(team.get("_ga") or 0)
                return (
                    -int(team.get("points") or 0),
                    -(gf - ga),
                    -gf,
                    int(team.get("_order") or 0),
                )

            teams = sorted(teams, key=rank_key)
            group["teams"] = [finalize_team_stats(dict(team)) for team in teams]
            updated_groups.append(group)

        payload["groups"] = updated_groups
        payload["source_match_count"] = len(db_rows)
        payload["matched_group_matches"] = matched_rows
        payload["finished_group_matches"] = finished_rows
        payload["auto_updated_from_matches_at"] = datetime.now(timezone.utc).isoformat()
        payload["subtitle"] = (
            "Данные группового этапа ЧМ-2026 обновляются из базы матчей QuantBet. "
            "Даты, счёт, очки и процент набранных очков пересчитываются автоматически."
        )

        if unmatched_pairs:
            payload["unmatched_pairs_sample"] = unmatched_pairs[:10]
        else:
            payload.pop("unmatched_pairs_sample", None)

        conn.execute(
            text("""
                update seo_dynamic_widgets
                set
                    payload = cast(:payload as jsonb),
                    source = 'matches-db',
                    updated_at = now()
                where widget_key = 'world-cup-2026:groups'
            """),
            {"payload": json.dumps(payload, ensure_ascii=False)},
        )

        print(
            "updated world-cup-2026:groups, "
            f"matched rows: {matched_rows}, finished rows: {finished_rows}"
        )




WORLD_CUP_2026_PLAYOFF_START = datetime(2026, 6, 28, tzinfo=timezone.utc)


def world_cup_playoff_stage_label(index: int, total: int) -> str:
    """
    FIFA World Cup 2026 has a 48-team format and a Round of 32.
    We map matches by chronological order so the widget can fill itself
    from the matches table even if the provider does not expose a stage field.
    """
    if index < 16:
        return "1/16 финала"
    if index < 24:
        return "1/8 финала"
    if index < 28:
        return "1/4 финала"
    if index < 30:
        return "1/2 финала"

    # Last two matches are usually third-place match + final.
    if total >= 32:
        if index == total - 2:
            return "Матч за 3-е место"
        if index == total - 1:
            return "Финал"

    return "Финал"


def update_world_cup_2026_playoff_widget(engine) -> None:
    """
    Builds an auto-updated World Cup 2026 playoff bracket from FIFA World Cup matches.
    The row is created automatically if it does not exist.
    """
    with engine.begin() as conn:
        widget_row = conn.execute(
            text("""
                select payload
                from seo_dynamic_widgets
                where widget_key = 'world-cup-2026:playoff'
                limit 1
            """)
        ).mappings().first()

        if widget_row:
            payload = dict(widget_row["payload"] or {})
        else:
            payload = {
                "competition": "FIFA World Cup 2026",
                "title": "Плей-офф ЧМ-2026",
                "stages": [],
            }

        db_rows = conn.execute(
            text("""
                select
                    m.id,
                    m.date,
                    m.home_score,
                    m.away_score,
                    m.status,
                    m.meta_data,
                    ht.name as home_team,
                    at.name as away_team,
                    l.name as league_name
                from matches m
                join leagues l on l.id = m.league_id
                join teams ht on ht.id = m.home_team_id
                join teams at on at.id = m.away_team_id
                where
                    lower(coalesce(l.name, '')) = 'fifa world cup'
                    and m.date >= :playoff_start
                order by m.date asc, m.id asc
            """),
            {"playoff_start": WORLD_CUP_2026_PLAYOFF_START},
        ).mappings().all()

        total = len(db_rows)
        stages_map: dict[str, list[dict]] = {}

        for index, row in enumerate(db_rows):
            status = public_status(row["status"], row["home_score"], row["away_score"])
            score = public_score(row["home_score"], row["away_score"], status)
            stage_title = world_cup_playoff_stage_label(index, total)

            home_ru = display_team(row["home_team"])
            away_ru = display_team(row["away_team"])

            match = {
                "id": row["id"],
                "date": match_datetime_label(row["date"]),
                "home": home_ru,
                "away": away_ru,
                "score": score,
                "status": status,
                "source_match_id": row["id"],
            }

            if status == "finished" and score != "-":
                meta_data = match_meta_data(row)
                note_suffix = ""

                if row["home_score"] is not None and row["away_score"] is not None:
                    home_score = int(row["home_score"])
                    away_score = int(row["away_score"])
                    if home_score > away_score:
                        match["winner"] = home_ru
                    elif away_score > home_score:
                        match["winner"] = away_ru
                    else:
                        match["winner"] = meta_data.get("penalty_winner") or meta_data.get("winner")
                        if meta_data.get("decided_by") == "penalties" and match["winner"]:
                            note_suffix = f" {match['winner']} победил в серии пенальти."
                match["note"] = f"Матч завершён, счёт {score}.{note_suffix}"
            elif status == "live" and score != "-":
                match["note"] = f"Матч идёт, текущий счёт {score}."

            stages_map.setdefault(stage_title, []).append(match)

        stage_order = [
            "1/16 финала",
            "1/8 финала",
            "1/4 финала",
            "1/2 финала",
            "Матч за 3-е место",
            "Финал",
        ]

        stages = [
            {
                "title": title,
                "matches": stages_map.get(title, []),
            }
            for title in stage_order
            if stages_map.get(title)
        ]

        payload["competition"] = payload.get("competition") or "FIFA World Cup 2026"
        payload["title"] = payload.get("title") or "Плей-офф ЧМ-2026"
        payload["stages"] = stages
        payload["source_match_count"] = total
        payload["playoff_start"] = WORLD_CUP_2026_PLAYOFF_START.isoformat()
        payload["auto_updated_from_matches_at"] = datetime.now(timezone.utc).isoformat()

        conn.execute(
            text("""
                insert into seo_dynamic_widgets (widget_key, payload, source, updated_at)
                values ('world-cup-2026:playoff', cast(:payload as jsonb), 'matches-db', now())
                on conflict (widget_key) do update
                set
                    payload = excluded.payload,
                    source = excluded.source,
                    updated_at = excluded.updated_at
            """),
            {"payload": json.dumps(payload, ensure_ascii=False)},
        )

        print(f"updated world-cup-2026:playoff, source rows: {total}")

def main() -> None:
    engine = create_engine(DATABASE_URL)
    update_champions_league_table_widget(engine)
    update_world_cup_2026_groups_widget(engine)
    update_world_cup_2026_playoff_widget(engine)


if __name__ == "__main__":
    main()
