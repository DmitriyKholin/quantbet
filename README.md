# ⚽ QuantBet

> Приватная full-stack платформа для поиска **value bets** в футболе на основе математики, машинного обучения и AI-анализа контекста матча.

QuantBet находит ставки с положительным математическим ожиданием (**+EV**), считает fair odds и edge, управляет банкроллом по Келли, отслеживает **Closing Line Value (CLV)** и даёт пользователю кабинет с аналитикой. Работает в Docker, ML-пайплайн переобучается автоматически.

---

## 📑 Содержание
- [Обзор](#-обзор)
- [Ключевые возможности](#-ключевые-возможности)
- [Технологический стек](#-технологический-стек)
- [Архитектура](#-архитектура)
- [Структура репозитория](#-структура-репозитория)
- [Требования](#-требования)
- [Настройка окружения (.env)](#-настройка-окружения-env)
- [Запуск через Docker](#-запуск-через-docker)
- [ML-пайплайн и переобучение](#-ml-пайплайн-и-переобучение)
- [Развёртывание на новом сервере](#-развёртывание-на-новом-сервере)
- [Что НЕ хранится в репозитории](#-что-не-хранится-в-репозитории)
- [Разработка](#-разработка)
- [Безопасность](#-безопасность)

---

## 🎯 Обзор

QuantBet объединяет несколько подходов к анализу футбольных матчей:

- математические модели (Poisson / Dixon-Coles);
- ML-прогнозирование (CatBoost) с калибровкой вероятностей;
- AI-анализ новостей и контекста матча через LLM;
- риск-менеджмент и контроль размера ставки;
- трекинг CLV и исторические бэктесты;
- клиентский кабинет, подписки и платный доступ к аналитике.

Система делится на две части:
- **`frontend/`** — интерфейс на Next.js (лендинг, SEO-страницы, betting-инструменты, кабинет, админка);
- **`backend/`** — API, бизнес-логика, ETL, ML, аналитика и фоновые задачи.

---

## ✨ Ключевые возможности

| Категория | Что делает |
|---|---|
| **Value bets** | Поиск ставок с +EV, расчёт edge и fair odds |
| **Модели** | Ансамбль ML (CatBoost) + Poisson / Dixon-Coles |
| **AI-анализ** | Оценка контекста матча через LLM (новости, форма, мотивация) |
| **Риск-менеджмент** | Контроль размера ставки, банкролл, Kelly, shrinkage |
| **CLV** | Отслеживание Closing Line Value по каждому сигналу |
| **Аналитика** | История сигналов, PnL, backtests, валидация моделей |
| **Кабинет** | Регистрация, OAuth (Google/Yandex), подписки, биллинг (YooKassa) |
| **Админка** | Пользователи, платежи, подписки, мониторинг signal funnel |
| **Автоматизация** | Переобучение моделей и фоновое расписание задач |
| **SEO** | Guides, feature-страницы, betting-tools, structured data |

---

## 🧱 Технологический стек

**Frontend:** Next.js · React · TypeScript · Tailwind CSS
**Backend:** Python · FastAPI · SQLAlchemy · Pydantic · Alembic · APScheduler · CatBoost · Streamlit (внутренний dashboard)
**Инфраструктура:** Docker · Docker Compose · PostgreSQL · Redis · Nginx
**Внешние интеграции:** The Odds API · Football-Data.org · NewsAPI · OpenRouter (LLM) · YooKassa · OAuth (Google, Yandex)

---

## 🏗 Архитектура

```text
                    ┌─────────────────────────┐
   Пользователь ──► │   Nginx (reverse proxy) │
                    └───────────┬─────────────┘
                    ┌───────────┴─────────────┐
                    ▼                         ▼
          ┌──────────────────┐      ┌───────────────────┐
          │  frontend (Next) │      │  backend (FastAPI)│
          └──────────────────┘      └─────────┬─────────┘
                                               │
        ┌──────────────┬───────────────┬───────┴────────┬──────────────┐
        ▼              ▼               ▼                ▼              ▼
  ┌───────────┐  ┌──────────┐   ┌────────────┐   ┌──────────┐  ┌────────────┐
  │ PostgreSQL│  │  Redis   │   │ ML pipeline│   │ ETL / API│  │ AI / LLM   │
  │ (данные)  │  │ (кэш/оч.)│   │ (CatBoost) │   │(odds,    │  │ (контекст) │
  └───────────┘  └──────────┘   └────────────┘   │ matches) │  └────────────┘
                                                  └──────────┘
```

**Поток данных:** ETL тянет матчи и котировки → модели считают вероятности → decision engine сравнивает с рынком, находит edge → AI добавляет контекст → сигнал сохраняется и показывается в кабинете → после матча считается CLV и PnL.

---

## 📂 Структура репозитория

```text
/opt/quantbet
├── backend/               # API, бизнес-логика, ML, ETL, скрипты
│   ├── src/
│   │   ├── api/           # FastAPI: routers (auth, bets, billing, admin, clv…)
│   │   ├── analysis/      # ML-модель, Poisson, backtest, CLV, риск, math
│   │   ├── services/      # decision engine, prediction, odds, cache, email
│   │   ├── ingestion/     # ETL матчей и котировок, клиенты внешних API
│   │   ├── db/            # подключение к PostgreSQL, SQLAlchemy-модели
│   │   ├── schemas/       # Pydantic-схемы
│   │   ├── scripts/       # scheduler, train_pipeline, retrain, create_admin
│   │   └── utils/         # security, logger, time_utils
│   └── models/            # калибраторы, метаданные, отчёты переобучения
├── frontend/              # Next.js: лендинг, SEO, tools, dashboard, admin
├── migrations/            # Alembic
├── tools/                 # nginx-конфиг, smoke_test, утилиты DevOps
├── config/               # blend_weights.json (веса ансамбля) и пр.
├── docker-compose.yml
├── Dockerfile.backend
├── alembic.ini
├── .env.example           # шаблон переменных окружения (без секретов)
└── README.md
```

---

## ⚙️ Требования

- **Docker** и **Docker Compose**
- Для локальной разработки без Docker: **Python 3.11+**, **Node.js 18+**
- API-ключи внешних сервисов (см. ниже): The Odds API, Football-Data.org, NewsAPI, OpenRouter, YooKassa, OAuth Google/Yandex

---

## 🔐 Настройка окружения (.env)

Секреты в репозитории **не хранятся**. В корне и в `backend/` лежат шаблоны `.env.example` — скопируйте их и заполните реальными значениями:

```bash
cp .env.example .env
cp backend/.env.example backend/.env
# затем откройте .env и впишите реальные значения
```

Группы переменных (точный список — в `.env.example`):

- **База данных** — строка подключения к PostgreSQL
- **Auth / JWT** — секретный ключ, время жизни токенов
- **Внешние API** — The Odds API, Football-Data.org, NewsAPI
- **LLM** — ключ OpenRouter и модель
- **Платежи** — ключи YooKassa
- **OAuth** — client id/secret для Google и Yandex
- **Аналитика (frontend)** — `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_YANDEX_METRIKA_ID`

> ⚠️ Никогда не коммитьте `.env` с реальными значениями. Если секрет утёк — перевыпустите его и считайте старый скомпрометированным.

---

## 🚀 Запуск через Docker

```bash
cd /opt/quantbet

docker compose up -d          # запустить всё в фоне
docker compose ps             # статус контейнеров
docker compose logs -f        # смотреть логи
docker compose up -d --build  # пересобрать и перезапустить
docker compose down           # остановить
docker compose restart backend   # перезапустить один сервис
```

Применение миграций БД:

```bash
docker compose exec backend alembic upgrade head
```

Создание администратора:

```bash
docker compose exec backend python -m src.scripts.create_admin
```

---

## 🤖 ML-пайплайн и переобучение

- Обучение: `backend/src/scripts/train_pipeline.py`
- Калибровка рынка: `backend/src/scripts/train_market_calibration.py`
- Единый цикл с отчётом: `backend/src/scripts/retrain_and_report.py`
- Планировщик фоновых задач: `backend/src/scripts/scheduler.py`
- Артефакты моделей: `backend/models/` (в репозиторий попадает только baseline-калибратор; веса, отчёты и предсказания игнорируются)

Веса ансамбля ML + Poisson задаются в `config/blend_weights.json`.

---

## 🌐 Развёртывание на новом сервере

Полный разворот «с нуля»:

```bash
# 1. Клонировать
git clone git@github.com:DmitriyKholin/quantbet.git /opt/quantbet
cd /opt/quantbet

# 2. Установить Docker и Docker Compose (если ещё нет)

# 3. Заполнить окружение
cp .env.example .env && cp backend/.env.example backend/.env
#    → вписать реальные значения

# 4. Восстановить базу данных из дампа (дамп переносится ОТДЕЛЬНО, см. ниже)
#    пример: gunzip -c dump.sql.gz | docker compose exec -T db psql -U <user> <db>

# 5. Поднять сервисы
docker compose up -d --build

# 6. Применить миграции
docker compose exec backend alembic upgrade head

# 7. Настроить Nginx (образец: tools/nginx.quantbet.conf) и SSL
```

---

## 🧹 Что НЕ хранится в репозитории

Эти данные переносятся **отдельно** (rsync/scp/бэкап), их нет в git:

| Что | Где на сервере | Как переносить |
|---|---|---|
| Дамп базы данных | вне репозитория | `pg_dump` → восстановить на новом сервере |
| `uploads/` (3.2 ГБ) | `/opt/quantbet/uploads/` | `rsync -av uploads/ new:/opt/quantbet/uploads/` |
| Медиа/видео (`*.mp4`, `*.mp3`) | корень проекта | переносятся с uploads |
| Обученные модели (веса) | `backend/models/*.pkl` | пересоздаются переобучением или переносятся отдельно |
| `.env` с секретами | корень / `backend/` | заполняется вручную по `.env.example` |

---

## 👨‍💻 Разработка

```bash
git checkout -b feature/название
# ... изменения ...
git add .
git commit -m "feat: краткое описание"
git push -u origin feature/название
# затем Pull Request в main
```

Типы веток: `feature/` · `fix/` · `hotfix/` · `refactor/` · `docs/` · `chore/`

---

## 🛡 Безопасность

- Все секреты — только в `.env` (в git не попадают)
- Дампы БД и пользовательские данные не хранятся в репозитории
- Пароли хешируются, токены выдаются по JWT, доступ к API — через auth guards
- PostgreSQL/Redis рекомендуется биндить на `127.0.0.1`

---

*QuantBet — приватный проект. Материалы носят аналитический характер; ставки связаны с риском. Играйте ответственно.*
