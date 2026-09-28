import time
from src.analysis.ml_model import get_ml_predictions
from src.services.decision_service import get_value_bets
from src.services.bet_decision_service import process_and_save_bet
from src.utils.time_utils import utc_now
from src.utils.logger import logger

def run_prediction_pipeline():
    logger.info("🚀 ЗАПУСК СИСТЕМЫ ПРОГНОЗИРОВАНИЯ (ФОНОВЫЙ ПОИСК ВАЛУЕВ)...")

    predictions = get_ml_predictions()
    if not predictions:
        logger.warning("🤷‍♂️ Предстоящих матчей не найдено или нет кэфов.")
        return

    now = utc_now()
    all_value_bets = []

    # 1. Поиск валуев через единый сервис
    for row in predictions:
        values = get_value_bets(match_data=row, now_utc=now, min_edge_pct=2.0)
        all_value_bets.extend(values)

    if not all_value_bets:
        logger.info("🛡️ На данный момент перевесов над линией не найдено.")
        return

    # 2. Прогон через Фасад (Абсолютная изоляция от БД на уровне main)
    for bet in all_value_bets:
        logger.info(f"\n🎯 {bet['match_name']} | Ставка: {bet['bet_type']} @ {bet['available_odd']} (Edge: +{bet['edge']*100:.1f}%)")

        # Оркестратор сам сходит в LLM, Risk Manager и аккуратно сохранит в БД
        res = process_and_save_bet(bet, bankroll=100000, use_ai=False)
        decision = res["decision"]

        logger.info(f"🤖 ВЕРДИКТ: {decision['action']} (Stake: {decision['final_stake_pct']*100:.1f}%)")
        logger.info(f"📝 {decision['msg']}")
        logger.info(f"💼 Статус в БД: {res['status'].upper()}")

        # Защита от спама API и перегрузки БД
        time.sleep(1)

if __name__ == "__main__":
    run_prediction_pipeline()