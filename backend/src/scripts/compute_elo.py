"""
Пересчёт Elo-рейтингов по всей истории FINISHED-матчей.

ПРАВИЛО 3 (нет утечки): для каждого матча ПЕРЕД обновлением рейтингов
записываем текущие (before) значения в match_elo → это point-in-time фичи.
Финальные рейтинги пишем в elo_ratings (для inference upcoming-матчей).

Параметры K/HOME_ADV — через argparse, чтобы тюнить циклом (шаг 1.8)
без правки кода.

Запуск:
  docker compose exec -T api python -m src.scripts.compute_elo
  docker compose exec -T api python -m src.scripts.compute_elo --k 24 --k-cup 35 --home-adv 90
"""
import argparse
from datetime import datetime, timezone

from sqlalchemy import text

from src.db.database import SessionLocal
from src.utils.logger import logger

# Лиги, где команды играют редко / кубковый формат → рейтинг двигаем быстрее
CUP_CODES = {"WC", "CL", "EC"}

START_RATING = 1500.0


def expected_score(r_for, r_against, home_adv):
    """Ожидание для домашней стороны (home_adv уже добавлен к дому)."""
    return 1.0 / (1.0 + 10 ** ((r_against - (r_for + home_adv)) / 400.0))


def compute(k_base=16.0, k_cup=40.0, home_adv=90.0, verbose=True):
    with SessionLocal() as db:
        # Все сыгранные матчи по возрастанию даты. Elo — СКВОЗНОЙ (все лиги),
        # не ограничиваем ALLOWED_LEAGUES: кубки/сборные тоже влияют на рейтинг.
        rows = db.execute(text("""
            SELECT m.id, m.date, m.home_team_id, m.away_team_id,
                   m.home_score, m.away_score, l.code
            FROM matches m
            JOIN leagues l ON l.id = m.league_id
            WHERE m.status = 'FINISHED'
              AND m.home_score IS NOT NULL
              AND m.away_score IS NOT NULL
            ORDER BY m.date ASC, m.id ASC
        """)).fetchall()

        if not rows:
            logger.warning("compute_elo: нет FINISHED-матчей.")
            return

        ratings = {}          # team_id -> rating
        played = {}           # team_id -> matches_played
        match_elo_rows = []   # (match_id, home_before, away_before)

        for r in rows:
            mid, _date, home_id, away_id, hs, as_, code = r

            r_home = ratings.get(home_id, START_RATING)
            r_away = ratings.get(away_id, START_RATING)

            # 1) СНАЧАЛА фиксируем before (point-in-time, без утечки)
            match_elo_rows.append((mid, r_home, r_away))

            # 2) Затем обновляем
            k = k_cup if code in CUP_CODES else k_base

            exp_home = expected_score(r_home, r_away, home_adv)
            if hs > as_:
                actual_home = 1.0
            elif hs < as_:
                actual_home = 0.0
            else:
                actual_home = 0.5

            delta = k * (actual_home - exp_home)
            ratings[home_id] = r_home + delta
            ratings[away_id] = r_away - delta

            played[home_id] = played.get(home_id, 0) + 1
            played[away_id] = played.get(away_id, 0) + 1

        # --- Запись match_elo (полная перезапись: чистим и льём заново) ---
        db.execute(text("TRUNCATE TABLE match_elo"))
        db.execute(
            text("INSERT INTO match_elo (match_id, home_elo_before, away_elo_before) "
                 "VALUES (:mid, :h, :a)"),
            [{"mid": mid, "h": h, "a": a} for (mid, h, a) in match_elo_rows]
        )

        # --- Запись elo_ratings (финальные рейтинги, для inference) ---
        db.execute(text("TRUNCATE TABLE elo_ratings"))
        now = datetime.now(timezone.utc)
        db.execute(
            text("INSERT INTO elo_ratings (team_id, rating, matches_played, updated_at) "
                 "VALUES (:tid, :r, :mp, :ts)"),
            [{"tid": tid, "r": ratings[tid], "mp": played.get(tid, 0), "ts": now}
             for tid in ratings]
        )

        db.commit()

        if verbose:
            logger.info(
                f"compute_elo: обработано {len(rows)} матчей, "
                f"{len(ratings)} команд | K={k_base} K_cup={k_cup} HOME_ADV={home_adv}"
            )
            top = sorted(ratings.items(), key=lambda kv: kv[1], reverse=True)[:10]
            tnames = {t[0]: t[1] for t in db.execute(
                text("SELECT id, name FROM teams")).fetchall()}
            logger.info("TOP-10 Elo:")
            for tid, rat in top:
                logger.info(f"  {tnames.get(tid, tid)}: {rat:.1f} ({played.get(tid,0)} матчей)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=float, default=16.0, help="K базовый (лиги)")
    ap.add_argument("--k-cup", type=float, default=40.0, help="K для WC/CL/EC")
    ap.add_argument("--home-adv", type=float, default=90.0, help="Домашнее преимущество (пункты Elo)")
    args = ap.parse_args()
    compute(k_base=args.k, k_cup=args.k_cup, home_adv=args.home_adv)


if __name__ == "__main__":
    main()
