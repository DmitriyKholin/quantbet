import requests
import random
import time
import string

BASE_URL = "http://localhost:8000/api/v1"

def generate_random_email():
    chars = ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
    return f"smoketest_{chars}@quant.com"

def run_smoke_test():
    print("🚀 СТАРТ SMOKE TEST BACKEND...\n")

    email = generate_random_email()
    password = "supersecurepassword123"
    token = None
    headers = {}

    # ---------------------------------------------------------
    # 1. AUTH
    # ---------------------------------------------------------
    print("=== 1. AUTH ===")

    # 1.1 Register
    res = requests.post(f"{BASE_URL}/auth/register", json={"email": email, "password": password})
    if res.status_code == 201:
        print(f"✅ [POST /auth/register] Успешно. ID: {res.json()['id']}")
    else:
        print(f"❌ [POST /auth/register] Ошибка: {res.status_code} - {res.text}")
        return

    # 1.2 Login
    data = {"username": email, "password": password}
    res = requests.post(f"{BASE_URL}/auth/login", data=data) # OAuth2 использует form-data
    if res.status_code == 200:
        token = res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        print("✅ [POST /auth/login] Успешно получен токен.")
    else:
        print(f"❌ [POST /auth/login] Ошибка: {res.status_code} - {res.text}")
        return

    # 1.3 Me
    res = requests.get(f"{BASE_URL}/auth/me", headers=headers)
    print(f"{'✅' if res.status_code == 200 else '❌'} [GET /auth/me] Статус: {res.status_code} | Роль: {res.json().get('role')}")

    # ---------------------------------------------------------
    # 2. SUBSCRIPTION (Free Plan Verification)
    # ---------------------------------------------------------
    print("\n=== 2. SUBSCRIPTION ===")
    res = requests.get(f"{BASE_URL}/subscription/me", headers=headers)
    print(f"{'✅' if res.status_code == 200 else '❌'} [GET /subscription/me] Статус: {res.status_code} | План: {res.json().get('plan_name')}")

    # ---------------------------------------------------------
    # 3. BILLING & UPGRADE TO PRO
    # ---------------------------------------------------------
    print("\n=== 3. BILLING (Upgrade to PRO) ===")

    # 3.1 Checkout
    res = requests.post(f"{BASE_URL}/billing/checkout", json={"plan_name": "pro"}, headers=headers)
    print(f"{'✅' if res.status_code == 200 else '❌'} [POST /billing/checkout] URL: {res.json().get('checkout_url')}")

    # 3.2 Webhook (Имитация оплаты от платежки)
    user_id = requests.get(f"{BASE_URL}/auth/me", headers=headers).json()["id"]
    webhook_payload = {"status": "success", "user_id": user_id, "plan": "pro"}
    res = requests.post(f"{BASE_URL}/billing/webhook", json=webhook_payload)
    print(f"{'✅' if res.status_code == 200 else '❌'} [POST /billing/webhook] Имитация оплаты: {res.status_code}")

    # 3.3 Verify PRO
    res = requests.get(f"{BASE_URL}/subscription/me", headers=headers)
    print(f"🔄 Проверка подписки... Новый план: {res.json().get('plan_name')} (Должен быть pro)")

    # ---------------------------------------------------------
    # 4. DASHBOARD / ACCOUNT
    # ---------------------------------------------------------
    print("\n=== 4. DASHBOARD SUMMARY ===")
    res = requests.get(f"{BASE_URL}/account/summary", headers=headers)
    print(f"{'✅' if res.status_code == 200 else '❌'} [GET /account/summary] Сигналов: {res.json().get('system_total_signals')}")

    # ---------------------------------------------------------
    # 5. BETS
    # ---------------------------------------------------------
    print("\n=== 5. BETS ===")
    res = requests.get(f"{BASE_URL}/bets/value?days_ahead=3", headers=headers)
    print(f"{'✅' if res.status_code == 200 else '❌'} [GET /bets/value] Найдено валуев: {len(res.json() if res.status_code == 200 else [])}")

    bets_data = res.json() if res.status_code == 200 else []
    if bets_data:
        first_bet = bets_data[0]
        payload = {"match_id": first_bet["match_id"], "bet_type": first_bet["bet_type"], "bankroll": 100000.0}
        res_analyze = requests.post(f"{BASE_URL}/bets/analyze", json=payload, headers=headers)
        print(f"{'✅' if res_analyze.status_code == 200 else '❌'} [POST /bets/analyze] Вердикт AI: {res_analyze.json().get('status', 'Error')}")
    else:
        print("⏭️ [POST /bets/analyze] Пропущено (нет доступных валуев на данный момент).")

    # ---------------------------------------------------------
    # 6. ANALYTICS
    # ---------------------------------------------------------
    print("\n=== 6. ANALYTICS ===")
    res = requests.get(f"{BASE_URL}/clv/history", headers=headers)
    print(f"{'✅' if res.status_code == 200 else '❌'} [GET /clv/history] Записей CLV: {len(res.json() if res.status_code == 200 else [])}")

    # Backtest требует PRO подписки (которую мы выдали на шаге 3)
    # Используем use_mock=True, чтобы тест прошел даже если реальных данных мало
    res = requests.get(f"{BASE_URL}/performance/backtest?use_mock=true", headers=headers)
    print(f"{'✅' if res.status_code == 200 else '❌'} [GET /performance/backtest] ROI: {res.json().get('roi', 'Error')}%")

    # ---------------------------------------------------------
    # 7. HISTORY
    # ---------------------------------------------------------
    print("\n=== 7. HISTORY ===")
    res = requests.get(f"{BASE_URL}/history", headers=headers)
    print(f"{'✅' if res.status_code == 200 else '❌'} [GET /history] История ставок: {len(res.json() if res.status_code == 200 else [])} записей")

    print("\n🎉 SMOKE TEST ЗАВЕРШЕН!")

if __name__ == "__main__":
    run_smoke_test()