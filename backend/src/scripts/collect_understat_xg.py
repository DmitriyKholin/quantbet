"""
Разовый/повторяемый сбор xG из Understat в таблицу match_xg.
Логика матчинга (проверена, покрытие ~95.3%, дубль=0):
  дата ±1 день  +  имя-токены (norm + алиасы)  +  счёт как валидация.
Идемпотентно: ON CONFLICT(match_id) DO UPDATE.
"""
from __future__ import annotations
import asyncio, re, unicodedata
from datetime import date

import aiohttp
from understat import Understat
from sqlalchemy import text

from src.db.database import SessionLocal
from src.db.models import Match, League, Team
from src.utils.logger import logger

LEAGUES = {'epl': 'PL', 'la_liga': 'PD', 'serie_a': 'SA', 'bundesliga': 'BL1', 'ligue_1': 'FL1'}
SEASON = 2025  # сезон 2025/26 = наши finished-матчи

def norm(s: str) -> str:
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    s = s.replace('cologne', 'koln').replace('rennes', 'rennais')  # понятые алиасы
    for w in [' fc', ' afc', ' cf', ' ac', ' sc', ' ssc', ' as', ' rc', ' ss',
              '1. ', 'fc ', 'ac ', 'ss ', 'as ', 'rcd ', 'ssc ']:
        s = s.replace(w, ' ')
    return re.sub(r'[^a-z0-9]', ' ', s).strip()

def tokmatch(a_name: str, b_name: str) -> bool:
    a, b = norm(a_name), norm(b_name)
    if a == b or a in b or b in a:
        return True
    common = {t for t in set(a.split()) & set(b.split()) if len(t) >= 4}
    return len(common) >= 1

def upsert_xg(db, match_id, hxg, axg, hg, ag, us_id):
    db.execute(text("""
        INSERT INTO match_xg (match_id, home_xg, away_xg, home_goals, away_goals, source, understat_match_id)
        VALUES (:mid, :hxg, :axg, :hg, :ag, 'understat', :usid)
        ON CONFLICT (match_id) DO UPDATE
        SET home_xg=EXCLUDED.home_xg, away_xg=EXCLUDED.away_xg,
            home_goals=EXCLUDED.home_goals, away_goals=EXCLUDED.away_goals,
            understat_match_id=EXCLUDED.understat_match_id, collected_at=NOW()
    """), {'mid': match_id, 'hxg': hxg, 'axg': axg, 'hg': hg, 'ag': ag, 'usid': us_id})

async def collect():
    db = SessionLocal()
    teams = {t.id: t.name for t in db.query(Team).all()}
    grand_written = grand_us = grand_skip = 0
    async with aiohttp.ClientSession() as s:
        u = Understat(s)
        for us_code, our_code in LEAGUES.items():
            ms = db.query(Match).join(League, Match.league_id == League.id).filter(
                League.code == our_code, Match.status == 'FINISHED').all()
            our = [(m, teams.get(m.home_team_id, ''), teams.get(m.away_team_id, ''), m.date.date()) for m in ms]
            res = await u.get_league_results(us_code, SEASON)
            written = skip = 0
            for m in res:
                d = date.fromisoformat(m['datetime'][:10])
                ht, at_ = m['h']['title'], m['a']['title']
                hs, as_ = int(m['goals']['h']), int(m['goals']['a'])
                cands = [om for om, oh, oa, od in our
                         if abs((od - d).days) <= 1 and tokmatch(oh, ht) and tokmatch(oa, at_)]
                exact = [om for om in cands if om.home_score == hs and om.away_score == as_]
                if len(exact) == 1:
                    upsert_xg(db, exact[0].id, float(m['xG']['h']), float(m['xG']['a']),
                              hs, as_, str(m.get('id', '')))
                    written += 1
                else:
                    skip += 1
            db.commit()
            grand_written += written; grand_us += len(res); grand_skip += skip
            logger.info(f'📊 {us_code}({our_code}): understat={len(res)} → записано={written}, пропущено={skip}')
    db.close()
    logger.info(f'✅ ИТОГО xG: записано={grand_written}/{grand_us} ({grand_written/grand_us*100:.1f}%), пропущено={grand_skip}')
    return grand_written

def main():
    return asyncio.run(collect())

if __name__ == '__main__':
    main()
