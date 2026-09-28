import pandas as pd
import numpy as np
import requests
import io
from catboost import CatBoostClassifier
from datetime import datetime

# Ссылки на данные (Англия, Испания, Италия, Германия, Франция) за сезон 24/25
CSV_URLS = [
    "https://www.football-data.co.uk/mmz4281/2425/E0.csv", # PL
    "https://www.football-data.co.uk/mmz4281/2425/SP1.csv", # La Liga
    "https://www.football-data.co.uk/mmz4281/2425/I1.csv",  # Serie A
    "https://www.football-data.co.uk/mmz4281/2425/D1.csv",  # Bundesliga
    "https://www.football-data.co.uk/mmz4281/2425/F1.csv"   # Ligue 1
]

def download_data():
    print("📥 Скачиваем исторические данные с коэффициентами...")
    dfs = []
    for url in CSV_URLS:
        response = requests.get(url)
        if response.status_code == 200:
            df = pd.read_csv(io.StringIO(response.text))
            # Оставляем только нужные колонки
            cols = ['Date', 'HomeTeam', 'AwayTeam', 'FTHG', 'FTAG', 'FTR', 'B365H', 'B365D', 'B365A']
            dfs.append(df[cols])
    return pd.concat(dfs, ignore_index=True)

def feature_engineering(df):
    print("🛠 Генерируем признаки (Feature Engineering)...")
    df['Date'] = pd.to_datetime(df['Date'], dayfirst=True)
    df = df.sort_values('Date')

    # Функция для расчета формы
    def get_form(team_name, current_date, matches_df):
        past = matches_df[
            ((matches_df['HomeTeam'] == team_name) | (matches_df['AwayTeam'] == team_name)) &
            (matches_df['Date'] < current_date)
            ].tail(5)

        if len(past) < 5: return 0, 0

        points = 0
        goals = 0
        for _, m in past.iterrows():
            if m['HomeTeam'] == team_name:
                goals += m['FTHG']
                if m['FTR'] == 'H': points += 3
                elif m['FTR'] == 'D': points += 1
            else:
                goals += m['FTAG']
                if m['FTR'] == 'A': points += 3
                elif m['FTR'] == 'D': points += 1
        return points, goals

    # Применяем (это займет секунд 10-20)
    h_stats = [get_form(row['HomeTeam'], row['Date'], df) for _, row in df.iterrows()]
    a_stats = [get_form(row['AwayTeam'], row['Date'], df) for _, row in df.iterrows()]

    df['H_Pts'], df['H_Goals'] = zip(*h_stats)
    df['A_Pts'], df['A_Goals'] = zip(*a_stats)

    # Удаляем матчи, где не накопилась статистика (самое начало сезона)
    df = df[df['H_Pts'] > 0].copy()

    # Цель: 0 - Away, 1 - Draw, 2 - Home
    df['Target'] = df['FTR'].map({'H': 2, 'D': 1, 'A': 0})
    return df

def run_backtest():
    raw_df = download_data()
    df = feature_engineering(raw_df)

    # Разделяем на Обучение (до 1 января 2025) и Тест (с января по сегодня)
    split_date = pd.to_datetime("2025-01-01")
    train = df[df['Date'] < split_date].copy()
    test = df[df['Date'] >= split_date].copy()

    print(f"📈 Обучение на {len(train)} матчах. Тестирование на {len(test)} матчах.")

    features = ['H_Pts', 'H_Goals', 'A_Pts', 'A_Goals']
    cat_features = [] # В этом упрощенном тесте не берем ID команд, только стат.показатели

    model = CatBoostClassifier(iterations=500, learning_rate=0.03, depth=5, verbose=False)
    model.fit(train[features], train['Target'])

    # Предсказания на тесте
    probs = model.predict_proba(test[features])

    # Результаты бэктеста
    bankroll = 10000.0  # Стартовый капитал
    bet_size = 100.0    # Ставка 100 единиц
    bets_count = 0
    wins_count = 0

    print("\n💰 Начинаем виртуальные ставки (Value Betting)...")

    results = []

    for i, (idx, row) in enumerate(test.iterrows()):
        p_away, p_draw, p_home = probs[i]

        # Считаем наши кэфы
        my_odd_h = 1 / p_home
        my_odd_a = 1 / p_away

        # Ищем валуй (выгода > 10%)
        THRESHOLD = 0.10

        chosen_bet = None
        bk_odd = 0

        if row['B365H'] / my_odd_h - 1 > THRESHOLD:
            chosen_bet = 'H'
            bk_odd = row['B365H']
        elif row['B365A'] / my_odd_a - 1 > THRESHOLD:
            chosen_bet = 'A'
            bk_odd = row['B365A']

        if chosen_bet:
            bets_count += 1
            is_win = (row['FTR'] == chosen_bet)

            if is_win:
                profit = (bet_size * bk_odd) - bet_size
                bankroll += profit
                wins_count += 1
            else:
                bankroll -= bet_size

            results.append(bankroll)

    # Итоговая статистика
    total_return = bankroll - 10000
    roi = (total_return / (bets_count * bet_size)) * 100 if bets_count > 0 else 0

    print("-" * 40)
    print(f"📊 ИТОГИ БЭКТЕСТА (Январь 2025 - Март 2025):")
    print(f"🔹 Всего ставок: {bets_count}")
    print(f"🔹 Угадано: {wins_count} (Winrate: {wins_count/bets_count*100:.1f}%)")
    print(f"🔹 Стартовый банк: 10,000")
    print(f"🔹 Финальный банк: {bankroll:.2f}")
    print(f"🔹 Чистая прибыль: {total_return:.2f}")
    print(f"🔹 ROI: {roi:.2f}%")
    print("-" * 40)

    if roi > 0:
        print("🚀 СТРАТЕГИЯ ПРИБЫЛЬНА! Можно переходить к продакшну.")
    else:
        print("📉 Нужно докручивать модель (добавлять фичи xG, травмы и т.д.).")

if __name__ == "__main__":
    run_backtest()