import streamlit as st
import pandas as pd
import numpy as np
from src.analysis.ml_model import get_ml_predictions
from src.services.decision_service import get_value_bets
from src.services.bet_decision_service import process_and_save_bet, get_clv_history, get_match_ai_summary
from src.analysis.backtest_engine import run_historical_backtest
from src.utils.time_utils import utc_now

# --- IMPORTS FOR AUTH ---
from src.db.database import SessionLocal
from src.db.models import User
from src.utils.security import verify_password

st.set_page_config(page_title="QUANT BETTING TERMINAL", page_icon="📈", layout="wide")

st.markdown("""
    <style>
    .value-box { padding: 15px; border-radius: 8px; background-color: #f0fdf4; border-left: 5px solid #2ecc71; margin-bottom: 15px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }
    .stat-text { font-size: 13px; color: #475569 !important; margin: 0;}
    .v-allow { color: #166534; background-color: #dcfce7; padding: 12px; border-radius: 5px; }
    .v-reduce { color: #854d0e; background-color: #fef08a; padding: 12px; border-radius: 5px; }
    .v-block { color: #991b1b; background-color: #fee2e2; padding: 12px; border-radius: 5px; }
    .v-block_limit { color: #ffffff; background-color: #000000; padding: 12px; border-radius: 5px; }
    .group-header { padding: 10px; background: #e2e8f0; border-radius: 5px; margin-top: 25px; margin-bottom: 15px; font-weight: bold; color: #1e293b; border-left: 5px solid #3b82f6;}
    .ai-box { background-color: #f8fafc; padding: 12px; border-left: 4px solid #3b82f6; border-radius: 4px; margin-top: 10px; font-size: 14px;}
    .login-container { max-width: 400px; margin: 100px auto; padding: 30px; background: white; border-radius: 10px; box-shadow: 0 4px 15px rgba(0,0,0,0.1); text-align: center; color: #0f172a;}
    </style>
""", unsafe_allow_html=True)

# ==========================================
# ЛОГИКА АВТОРИЗАЦИИ (LOGIN SCREEN) - ТОЛЬКО ДЛЯ АДМИНОВ
# ==========================================
if 'authenticated' not in st.session_state:
    st.session_state['authenticated'] = False

if not st.session_state['authenticated']:
    st.markdown("<div class='login-container'>", unsafe_allow_html=True)
    st.title("🔐 ADMIN TERMINAL")
    st.markdown("Введите учетные данные администратора.")

    with st.form("login_form"):
        email_input = st.text_input("Email", placeholder="admin@quant.com")
        password_input = st.text_input("Пароль", type="password")
        submit_button = st.form_submit_button("Войти", use_container_width=True)

        if submit_button:
            with SessionLocal() as db:
                user = db.query(User).filter(User.email == email_input).first()
                if user and verify_password(password_input, user.hashed_password):
                    if not user.is_active:
                        st.error("❌ Ваш аккаунт заблокирован.")
                    elif user.role != "admin":
                        st.error("⛔ Доступ запрещен. Дашборд только для администраторов.")
                    else:
                        st.session_state['authenticated'] = True
                        st.session_state['user_email'] = user.email
                        st.session_state['user_role'] = user.role
                        st.rerun()
                else:
                    st.error("❌ Неверный email или пароль.")

    st.markdown("</div>", unsafe_allow_html=True)
    st.stop()

# ==========================================
# ОСНОВНОЙ КОД ДАШБОРДА
# ==========================================
st.sidebar.markdown(f"👤 **Пользователь:** {st.session_state['user_email']}")

if st.sidebar.button("🚪 Выйти", use_container_width=True):
    st.session_state['authenticated'] = False
    st.rerun()

st.sidebar.divider()
st.title("📈 QUANT BETTING TERMINAL (ADMIN)")

st.sidebar.header("⚙️ Настройки Стратегии")
days_ahead = st.sidebar.slider("Горизонт матчей (Дней вперед)", 1, 14, 3)
min_confidence = st.sidebar.slider("Мин. Вероятность для Аналитики (%)", 30, 95, 45)
min_value = st.sidebar.slider("Мин. Валуй (Edge %)", 1, 15, 2)

if st.sidebar.button('🔄 ОБНОВИТЬ ЛИНИЮ', use_container_width=True):
    with st.spinner('Быстрый инференс модели...'):
        st.session_state['predictions'] = get_ml_predictions()

if 'predictions' in st.session_state and st.session_state['predictions']:
    raw_preds = st.session_state['predictions']
    now = pd.Timestamp(utc_now())
    max_date = now + pd.Timedelta(days=days_ahead)

    valid_preds = [
        p for p in raw_preds
        if (now - pd.Timedelta(hours=2)) <= pd.Timestamp(p['match_date']) <= max_date
    ]
    valid_preds.sort(key=lambda x: x['match_date'])

    st.sidebar.divider()
    st.sidebar.caption(f"В базе предстоящих матчей: **{len(raw_preds)}**")
    st.sidebar.caption(f"Попало в окно ({days_ahead} дн): **{len(valid_preds)}**")

    values = []
    current_utc = utc_now()
    for row in valid_preds:
        found_bets = get_value_bets(row, current_utc, min_edge_pct=min_value)
        values.extend(found_bets)

    preds_by_id = {item["match_id"]: item for item in valid_preds}

    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "💎 ВАЛУИ", "🛡️ АНАЛИТИКА", "📊 МАТРИЦА СЧЕТА", "📈 PERFORMANCE", "🎯 CLV TRACKER"
    ])

    with tab1:
        st.subheader(f"Безопасные Валуи на ближайшие {days_ahead} дн.: {len(values)}")
        if not values:
            st.info("Перевеса над линией не найдено. Линия букмекера точна.")

        current_date_league = None
        for bet in values:
            match_row = preds_by_id[bet["match_id"]]
            match_dt = pd.Timestamp(match_row['match_date'])
            date_str = match_dt.strftime('%d.%m.%Y')
            group_key = f"{date_str} | {match_row['league_name']}"

            if group_key != current_date_league:
                st.markdown(
                    f"<div class='group-header'>📅 {date_str} — 🏆 {match_row['league_name']}</div>",
                    unsafe_allow_html=True
                )
                current_date_league = group_key

            time_str = match_dt.strftime('%H:%M (UTC)')

            # Разделение Исход / Тотал
            bet_t = bet['bet_type']
            if 'ТБ' in bet_t or 'ТМ' in bet_t:
                type_label = "Тотал"
                val_label = bet_t.replace("ТБ ", "Б ").replace("ТМ ", "М ")
            else:
                type_label = "Исход"
                val_label = bet_t

            st.markdown(f"""
            <div class="value-box">
                <h3>⚽ {bet['match_name']}</h3>
                <div class="match-meta">⏰ Начало: {time_str}</div>
                <div style="display:flex; justify-content:space-between; margin-top: 10px;">
                    <div>
                        <b>{type_label}: {val_label} @ {bet['available_odd']}</b><br>
                        <span class="stat-text">Доверие модели (Shrinkage): {bet['shrinkage_weight']*100:.0f}%</span>
                    </div>
                    <div style="text-align:right;">
                        <span style="color:#dc2626; font-size: 20px; font-weight:bold;">EDGE: +{bet['edge']*100:.1f}%</span>
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)

            col1, col2 = st.columns([1, 2])
            state_key = f"dec_{bet['match_id']}_{bet['bet_type']}"

            with col1:
                if st.button(f"🛡️ АНАЛИЗ РИСКА (LLM)", key=f"risk_{bet['match_id']}_{bet['bet_type']}"):
                    with st.spinner('Анализ контекста ИИ...'):
                        res = process_and_save_bet(bet, bankroll=100000)
                        st.session_state[state_key] = res

            if state_key in st.session_state:
                res_data = st.session_state[state_key]
                dec = res_data["decision"]
                status = res_data.get("status", "unknown").upper()
                stake_amt = res_data.get("stake_amount", 0.0)
                already_settled = res_data.get("already_settled", False)
                placed_at = res_data.get("placed_at")

                if placed_at and placed_at != "N/A" and placed_at is not None:
                    placed_at = str(placed_at)[:16].replace("T", " ")
                else:
                    placed_at = "N/A"

                short_reason = dec['msg']
                css_class = f"v-{dec['action'].lower()}"

                with col2:
                    if already_settled:
                        st.warning("🔒 Эта ставка уже рассчитана (Settled). Перезапись заблокирована, показаны исторические данные.")

                    st.markdown(f"""
                    <div class='{css_class}'>
                        <div style='display:flex; justify-content:space-between; align-items:center; gap:12px;'>
                            <div style='font-size: 24px; font-weight: 800;'>{dec['action']}</div>
                            <div style='font-size: 12px; font-weight: 700; opacity: 0.85;'>
                                CACHE: {str(res_data.get("cache_status", "unknown")).upper()}
                            </div>
                        </div>
                        <div>📊 Рекомендация: <b>{dec['final_stake_pct']*100:.2f}%</b> от банка</div>
                        <hr style='margin: 8px 0; border-color: rgba(0,0,0,0.1);'>
                        <div style='font-size: 13px; color: #333; line-height: 1.6;'>
                            <b>Статус:</b> {status} | <b>Сумма:</b> {stake_amt:.0f} RUB | <b>Исполнено:</b> {placed_at} (UTC)<br>
                            <b>Confidence:</b> {float(res_data.get("confidence_score", 0.0))*100:.0f}%<br>
                            <b>Вердикт:</b> <i>{short_reason}</i>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

    with tab2:
        st.subheader("🛡️ ГЛУБОКАЯ АНАЛИТИКА (Все матчи в линии)")

        if not valid_preds:
            st.info(f"Нет матчей в базе на ближайшие {days_ahead} дней.")
        else:
            for row in valid_preds:
                is_confident = max(row['prob_1'], row['prob_x'], row['prob_2']) >= min_confidence
                icon = "🔥" if is_confident else "⚽"

                with st.expander(f"{icon} {row['match_name']} (Начало: {pd.Timestamp(row['match_date']).strftime('%H:%M')})"):
                    st.markdown("**ОСНОВНЫЕ ИСХОДЫ (1X2)**")
                    c1, c2, c3 = st.columns(3)
                    c1.metric("Победа 1 (П1)", f"{row['prob_1']:.1f}%")
                    c2.metric("Ничья (X)", f"{row['prob_x']:.1f}%")
                    c3.metric("Победа 2 (П2)", f"{row['prob_2']:.1f}%")

                    st.markdown("**ДВОЙНЫЕ ШАНСЫ**")
                    c4, c5, c6 = st.columns(3)
                    c4.info(f"🛡️ 1X (Хозяева или Ничья): **{(row['prob_1'] + row['prob_x']):.1f}%**")
                    c5.info(f"⚔️ 12 (Кто-то победит): **{(row['prob_1'] + row['prob_2']):.1f}%**")
                    c6.info(f"🛡️ X2 (Гости или Ничья): **{(row['prob_x'] + row['prob_2']):.1f}%**")

                    if 'btts_yes' in row:
                        st.markdown("**ГОЛЫ И ТОТАЛЫ (Goal Expectation Proxy)**")
                        c7, c8, c9 = st.columns(3)
                        c7.success(f"⚽ Обе забьют (Да): **{row['btts_yes']:.1f}%**")
                        c8.success(f"🔥 Тотал Больше 2.5: **{row['over_25']:.1f}%**")
                        c9.success(f"🎯 Тотал Меньше 2.5: **{(100 - row['over_25']):.1f}%**")

                    st.markdown("**ПРОДВИНУТАЯ АНАЛИТИКА (ML + AI)**")
                    c_h, c_a = st.columns(2)
                    c_h.caption(f"💪 Power Index (Хозяева): **{row.get('h_str', 0):.2f}**")
                    c_a.caption(f"💪 Power Index (Гости): **{row.get('a_str', 0):.2f}**")

                    ai_state_key = f"ai_tab2_{row['match_id']}"

                    if st.button("🧠 Запросить сводку ИИ по матчу", key=f"btn_{ai_state_key}"):
                        with st.spinner('Анализируем новости через LLM...'):
                            ai_res = get_match_ai_summary(
                                row['match_name'],
                                row['match_date'],
                                match_context=row
                            )
                            st.session_state[ai_state_key] = ai_res

                    if ai_state_key in st.session_state:
                        ai_data = st.session_state[ai_state_key]
                        st.markdown(f"""
                        <div class='ai-box'>
                            <b>Confidence:</b> {float(ai_data.get('confidence_score', 0.0))*100:.0f}% | 
                            <b>Cache:</b> {str(ai_data.get('cache_status', 'unknown')).upper()}
                            <hr style="margin: 8px 0;">
                            <b>📝 Вердикт AI:</b> {ai_data.get('detailed_reason', '')}
                        </div>
                        """, unsafe_allow_html=True)

                    bk_odds = row.get('bk_odds')
                    if bk_odds and 'home_win' in bk_odds:
                        st.caption(f"**Рыночная линия (Букмекер):** П1: {bk_odds['home_win']} | Х: {bk_odds.get('draw', '-')} | П2: {bk_odds['away_win']}")
                    else:
                        st.caption("Линия от букмекеров еще не поступила (или матч еще не спарсен).")

    with tab3:
        st.subheader("📊 Матрица точного счета (Dixon-Coles Poisson)")
        st.markdown("Показывает вероятность конкретного счета на основе математического ожидания голов (xG).")
        for row in valid_preds:
            if 'score_matrix' in row:
                matrix = np.array(row['score_matrix'])
                with st.expander(f"⚙️ {row['match_name']} (xG: {row.get('home_xg', '-')} vs {row.get('away_xg', '-')})"):
                    df_scores = pd.DataFrame(
                        matrix * 100,
                        index=[f"Хоз. {i}" for i in range(6)],
                        columns=[f"Гос. {j}" for j in range(6)]
                    )
                    st.dataframe(
                        df_scores.style.format("{:.1f}%").background_gradient(cmap="Greens", axis=None),
                        use_container_width=True
                    )
            else:
                st.warning("Нажми кнопку 'ОБНОВИТЬ ЛИНИЮ', чтобы пересчитать матрицы счёта.")
                break

    with tab4:
        st.subheader("Анализ эффективности (Backtest Engine)")
        col1, col2 = st.columns(2)
        start_bank = col1.number_input("Начальный банк (RUB)", value=100000, step=5000)
        kelly_f = col2.slider("Множитель Келли", 0.05, 0.5, 0.2, 0.05)
        use_mock = st.checkbox("🧪 Использовать сгенерированные кэфы (Только для демо/смоук-тестов!)", value=False)

        if use_mock:
            st.warning("⚠️ ВНИМАНИЕ: Включены моковые коэффициенты. Результаты не отражают реальную доходность!")

        if st.button("🚀 ЗАПУСТИТЬ ТЕСТ", use_container_width=True):
            with st.spinner("Симуляция..."):
                hist_df = run_historical_backtest(
                    bankroll=start_bank,
                    fraction=kelly_f,
                    allow_mock=use_mock,
                    policy_mode="capped_pricing"
                )
                if hist_df is not None and not hist_df.empty:
                    roi = (hist_df['profit'].sum() / hist_df['stake'].sum()) * 100
                    st.metric("ROI Бэктеста", f"{roi:.2f}%")
                    st.dataframe(hist_df.tail(10), use_container_width=True)
                else:
                    st.warning("Нет данных для бэктеста. Подождите накопления реальной базы или включите сгенерированные кэфы.")

    with tab5:
        st.subheader("🎯 Closing Line Value (CLV)")
        clv_data = get_clv_history(limit=50)
        if clv_data:
            st.dataframe(pd.DataFrame(clv_data), use_container_width=True)
        else:
            st.info("Пока нет зафиксированных данных о закрытии линии (CLV).")