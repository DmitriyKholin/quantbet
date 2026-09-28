# QuantBet

QuantBet — приватная full-stack платформа для глубокого анализа футбола на основе математики, машинного обучения и AI-анализа контекста матча.

Основная цель проекта — находить **value bets** (ставки с положительным математическим ожиданием), оценивать риск, контролировать банкролл, отслеживать **Closing Line Value (CLV)** и предоставлять пользователю удобный интерфейс для принятия решений.

Проект развернут на сервере, работает через Docker / Docker Compose и включает автоматическое переобучение ML-пайплайна.

---

## Содержание

- [1. Обзор](#1-обзор)
- [2. Ключевые возможности](#2-ключевые-возможности)
- [3. Технологический стек](#3-технологический-стек)
- [4. Архитектура проекта](#4-архитектура-проекта)
- [5. Структура репозитория](#5-структура-репозитория)
- [6. Frontend](#6-frontend)
- [7. Backend](#7-backend)
- [8. Infrastructure / DevOps](#8-infrastructure--devops)
- [9. Docker и запуск](#9-docker-и-запуск)
- [10. GitHub: первая загрузка проекта](#10-github-первая-загрузка-проекта)
- [11. Ежедневная работа с Git](#11-ежедневная-работа-с-git)
- [12. Работа с ветками](#12-работа-с-ветками)
- [13. Merge в main](#13-merge-в-main)
- [14. Откат изменений](#14-откат-изменений)
- [15. Полезные Git-команды](#15-полезные-git-команды)
- [16. Что нельзя коммитить](#16-что-нельзя-коммитить)
- [17. Рекомендуемый workflow](#17-рекомендуемый-workflow)
- [18. Планы по развитию документации](#18-планы-по-развитию-документации)

---

## 1. Обзор

QuantBet объединяет несколько подходов к анализу футбольных матчей:

- математические модели;
- ML-прогнозирование;
- калибровку вероятностей;
- AI-анализ новостей и контекста;
- риск-менеджмент;
- трекинг CLV;
- исторические бэктесты;
- клиентский кабинет и платный доступ к аналитике.

Система делится на две основные части:

- `frontend/` — пользовательский интерфейс на Next.js;
- `backend/` — API, бизнес-логика, ETL, ML, аналитика и фоновые процессы.

---

## 2. Ключевые возможности

- Поиск **value bets**
- Расчет edge и fair odds
- Комбинирование ML и Poisson / Dixon-Coles модели
- Анализ контекста матча через AI / LLM
- Риск-менеджмент и контроль размера ставки
- Отслеживание **Closing Line Value**
- История сигналов и аналитика результатов
- Пользовательский кабинет
- Подписки, платежи и биллинг
- Админ-панель
- Автоматическое переобучение моделей
- Бэктесты и валидация моделей
- SEO-разделы, guides, feature pages и betting tools

---

## 3. Технологический стек

### Frontend
- Next.js
- React
- TypeScript
- Tailwind CSS

### Backend
- Python
- FastAPI
- SQLAlchemy
- Pydantic
- Alembic
- APScheduler
- Streamlit
- CatBoost / ML pipeline

### Infrastructure
- Docker
- Docker Compose
- PostgreSQL
- Redis
- Nginx

### External Integrations
- The Odds API
- Football-Data.org
- NewsAPI
- OpenRouter / LLM
- YooKassa
- OAuth (Google, Yandex)

---

## 4. Архитектура проекта

### Frontend
Отвечает за:
- лендинг;
- SEO-страницы;
- betting tools;
- dashboard пользователя;
- админ-интерфейс;
- формы авторизации, подписки и обратной связи.

### Backend
Отвечает за:
- FastAPI API;
- JWT / OAuth авторизацию;
- платежи и подписки;
- генерацию value-сигналов;
- расчет вероятностей и edge;
- ETL матчей и коэффициентов;
- AI-анализ матчей;
- бэктесты;
- переобучение моделей;
- фоновое расписание задач.

### Data / ML Layer
Содержит:
- модели и калибраторы;
- отчеты переобучения;
- прогнозы;
- бэктест-артефакты.

---

## 5. Структура репозитория

```text
/opt/quantbet
├── backend/                   # Backend: API, бизнес-логика, ML, ETL, scripts
├── frontend/                  # Frontend: Next.js application
├── migrations/                # Alembic migrations
├── tools/                     # DevOps / smoke / infra tools
├── models/                    # Корневые ML-артефакты и метаданные
├── config/                    # Конфиги проекта
├── logs/                      # Логи (не должны коммититься)
├── docker-compose.yml         # Docker Compose orchestration
├── Dockerfile.backend         # Dockerfile backend-сервиса
├── alembic.ini                # Alembic configuration
├── pyproject.toml             # Python project config
├── package.json               # Корневой package config (если используется)
├── retrain_safe.sh            # Безопасный скрипт переобучения
├── README.md                  # Основная документация
└── .gitignore                 # Исключения для Git
6. Frontend
Core & Configuration
frontend/src/app/layout.tsx — корневой layout приложения, глобальные шрифты, CSS, GlobalLoader, AuthProvider.
frontend/src/app/globals.css — глобальные стили, Tailwind, визуальные эффекты и переменные темы.
frontend/src/lib/api.ts — API-клиент с JWT, обработкой 401 и типизированными методами запросов.
frontend/src/contexts/AuthContext.tsx — управление сессией, профилем пользователя и подпиской.
frontend/next.config.ts — конфиг Next.js.
frontend/package.json — зависимости и npm scripts.
frontend/tailwind.config.ts / frontend/tailwind.config.js — конфигурация Tailwind.
frontend/postcss.config.mjs / frontend/postcss.config.js — PostCSS конфигурация.
Authentication
frontend/src/app/login/page.tsx — вход.
frontend/src/app/register/page.tsx — регистрация.
frontend/src/app/reset-password/page.tsx — восстановление / сброс пароля.
frontend/src/app/auth/callback/page.tsx — OAuth callback.
Landing / Marketing
frontend/src/app/page.tsx — основной landing page.
frontend/src/components/hero/hero-wave-transition.tsx — Hero с эффектом spotlight / liquid reveal.
frontend/src/components/hero/hero-liquid-reveal.tsx — низкоуровневая логика reveal-эффекта.
frontend/src/components/hero/hero-scroll-marquee.tsx — marquee с ключевыми технологиями.
frontend/src/components/hero/hero-scroll-stage.tsx — scroll / parallax orchestration.
frontend/src/components/hero/hero-wave-headline.tsx — анимированный headline.
frontend/src/components/hero/hero-quantum-headline.tsx — вариация headline.
frontend/src/components/hero/hero-wave-mask.tsx — mask wrapper.
frontend/src/components/hero/hero-qb-core.tsx — центральный hero-элемент.
frontend/src/components/ui/horizontal-scroll-illusion.tsx — горизонтальная scroll-иллюзия.
frontend/src/components/ui/scroll-illusion-section.tsx — контейнер для scroll-иллюзии.
frontend/src/components/ui/landing-bridge-band.tsx — декоративный bridge-блок.
frontend/src/components/ui/market-fragment-card.tsx — карточка рынка / метрик.
Dashboard
frontend/src/app/dashboard/layout.tsx — layout клиентского кабинета, protected routing.
frontend/src/app/dashboard/page.tsx — главная dashboard-страница.
frontend/src/app/dashboard/value-bets/page.tsx — список value-сигналов.
frontend/src/app/dashboard/analytics/page.tsx — продвинутая аналитика.
frontend/src/app/dashboard/history/page.tsx — история сигналов / ставок.
frontend/src/app/dashboard/clv/page.tsx — CLV dashboard.
frontend/src/app/dashboard/settings/page.tsx — настройки пользователя.
frontend/src/app/dashboard/subscription/page.tsx — управление подпиской.
frontend/src/app/dashboard/subscription/success/page.tsx — success page после оплаты.
frontend/src/app/dashboard/subscription/cancel/page.tsx — cancel page после отмены оплаты.
Admin Panel
frontend/src/app/admin/layout.tsx — layout админки.
frontend/src/app/admin/page.tsx — обзор системы.
frontend/src/app/admin/users/page.tsx — управление пользователями.
frontend/src/app/admin/subscriptions/page.tsx — управление подписками.
frontend/src/app/admin/payments/page.tsx — история платежей.
frontend/src/app/admin/signals/page.tsx — мониторинг AI / signal funnel.
frontend/src/app/admin/contacts/page.tsx — входящие обращения.
Betting / Analysis / SEO Pages
frontend/src/app/tools/page.tsx — каталог betting tools.
frontend/src/app/tools/implied-probability-calculator/page.tsx — калькулятор implied probability.
frontend/src/app/tools/value-bet-calculator/page.tsx — калькулятор value bet.
frontend/src/app/tools/implied-probability-calculator/layout.tsx — layout tool-страницы.
frontend/src/app/tools/value-bet-calculator/layout.tsx — layout tool-страницы.
frontend/src/app/betting/page.tsx — индекс betting-раздела.
frontend/src/app/betting/value-betting/page.tsx — value betting.
frontend/src/app/betting/fair-odds/page.tsx — fair odds.
frontend/src/app/betting/fair-odds-calculator/page.tsx — fair odds calculator.
frontend/src/app/betting/implied-probability-calculator/page.tsx — implied probability calculator.
frontend/src/app/betting/closing-line-value/page.tsx — CLV.
frontend/src/app/betting/odds-analysis/page.tsx — odds analysis.
frontend/src/app/analysis/football-analytics/page.tsx — football analytics page.
frontend/src/app/analysis/football-matches/page.tsx — football matches page.
frontend/src/app/features/ai-match-analysis/page.tsx — feature page AI match analysis.
frontend/src/app/features/backtesting/page.tsx — feature page backtesting.
frontend/src/app/features/bankroll-management/page.tsx — feature page bankroll management.
frontend/src/app/features/clv-tracking/page.tsx — feature page CLV tracking.
frontend/src/app/features/value-bets/page.tsx — feature page value bets.
frontend/src/app/guides/ai-match-analysis/page.tsx — guide по AI-анализу матчей.
frontend/src/app/guides/betting-edge/page.tsx — guide по edge.
frontend/src/app/guides/closing-line-value/page.tsx — guide по CLV.
frontend/src/app/guides/implied-probability/page.tsx — guide по implied probability.
frontend/src/app/guides/what-is-value-betting/page.tsx — guide по value betting.
frontend/src/app/predictions/football/page.tsx — предикты по футболу.
frontend/src/app/predictions/today/page.tsx — предикты на сегодня.
frontend/src/app/sports/football/page.tsx — football sports page.
frontend/src/app/sports/sports-betting/page.tsx — sports betting page.
frontend/src/app/leagues/champions-league/page.tsx — page по Champions League.
frontend/src/app/leagues/premier-league/page.tsx — page по Premier League.
frontend/src/app/pricing/page.tsx — тарифы.
frontend/src/app/faq/page.tsx — FAQ.
frontend/src/app/contact/page.tsx — контакты / форма обратной связи.
frontend/src/app/legal/terms/page.tsx — terms.
frontend/src/app/legal/privacy/page.tsx — privacy.
frontend/src/app/legal/responsible-gambling/page.tsx — responsible gambling.
SEO / Metadata / Analytics
frontend/src/app/robots.ts — robots configuration.
frontend/src/app/sitemap.ts — генерация sitemap.
frontend/src/app/apple-icon.tsx — apple icon.
frontend/src/app/icon.tsx — icon metadata.
frontend/src/components/seo/json-ld.tsx — JSON-LD.
frontend/src/components/seo/seo-page-layout.tsx — SEO layout wrapper.
frontend/src/components/seo/structured-data.tsx — structured SEO data.
frontend/src/components/analytics/yandex-metrika.tsx — интеграция Яндекс.Метрики.
frontend/src/components/analytics/yandex-metrika-pageview.tsx — pageview tracking.
frontend/src/components/analytics/mailru-pageview.tsx — Mail.ru tracking.
UI Components
frontend/src/components/brand/qb-mark.tsx — логотип.
frontend/src/components/brand/qb-orbit.tsx — анимированная орбитальная сфера.
frontend/src/components/brand/qb-loader.tsx — фирменный loader.
frontend/src/components/ui/global-loader.tsx — глобальный прелоадер.
frontend/src/components/ui/global-contour-pattern.tsx — фоновый SVG-паттерн.
frontend/src/components/ui/floating-dashboard-fragments.tsx — декоративные dashboard fragments.
frontend/src/components/ui/floating-particles.tsx — декоративные частицы.
frontend/src/components/ui/orbit-lines.tsx — орбитальные линии.
frontend/src/components/ui/scroll-parallax-layer.tsx — parallax-layer wrapper.
frontend/src/components/ui/subtle-parallax.tsx — hover parallax.
frontend/src/components/ui/wave-reveal-text.tsx — reveal-text effect.
frontend/src/components/ui/shimmer-highlight.tsx — shimmer effect.
frontend/src/components/ui/glow-card.tsx — glow-card.
frontend/src/components/ui/stagger-list.tsx — stagger animation list.
frontend/src/components/ui/reveal-text.tsx — animated text reveal.
frontend/src/components/ui/fade-in.tsx — fade-in animation.
frontend/src/components/ui/paywall-card.tsx — paywall card.
frontend/src/components/ui/stat-card.tsx — stat card.
frontend/src/components/ui/page-header.tsx — page header.
frontend/src/components/ui/button.tsx — button component.
frontend/src/components/ui/error-state.tsx — error state.
frontend/src/components/ui/empty-state.tsx — empty state.
frontend/src/components/ui/loading-skeleton.tsx — loading skeletons.
frontend/src/components/ui/onboarding-card.tsx — onboarding card.
frontend/src/components/ui/magnetic-button.tsx — magnetic button.
frontend/src/components/ui/analytics-chart.tsx — analytics chart.
frontend/src/components/ui/risk-lightning-chart.tsx — risk chart.
frontend/src/components/ui/scroll-scene-footer.tsx — scroll scene footer.
frontend/src/components/ui/section.tsx — section wrapper.
7. Backend
Core / Entry Points
backend/src/main.py — точка входа фонового пайплайна поиска сигналов и AI / ML-анализа.
backend/src/api/app.py — FastAPI приложение и подключение роутеров.
backend/src/dashboard.py — Streamlit-панель / внутренний dashboard.
backend/src/config.py — конфигурация приложения.
Dockerfile.backend — Dockerfile для backend.
alembic.ini — конфигурация Alembic.
retrain_safe.sh — безопасный запуск переобучения.
API / Routers
backend/src/api/routers/auth.py — JWT auth.
backend/src/api/routers/oauth.py — OAuth Google / Yandex.
backend/src/api/routers/bets.py — value bets и AI-анализ ставки.
backend/src/api/routers/analytics.py — аналитика.
backend/src/api/routers/performance.py — performance / backtests.
backend/src/api/routers/clv.py — CLV endpoints.
backend/src/api/routers/billing.py — YooKassa billing.
backend/src/api/routers/subscription.py — подписки.
backend/src/api/routers/admin.py — admin endpoints.
backend/src/api/routers/account.py — account summary.
backend/src/api/routers/history.py — история пользователя.
backend/src/api/routers/contact.py — форма обратной связи.
backend/src/api/deps.py — зависимости FastAPI, auth guards, DB session.
Analysis / Modeling
backend/src/analysis/ai_analyst.py — AI-анализ контекста матча.
backend/src/analysis/backtest_engine.py — движок исторического бэктеста.
backend/src/analysis/backtest_local.py — локальный запуск бэктеста.
backend/src/analysis/backtest_quant.py — расширенный quantitative backtest.
backend/src/analysis/clv_tracker.py — отслеживание CLV.
backend/src/analysis/market_calibration.py — применение market calibration.
backend/src/analysis/ml_model.py — работа с ML-моделью.
backend/src/analysis/model_validation.py — базовая валидация модели.
backend/src/analysis/poisson_calc.py — Poisson / Dixon-Coles расчет.
backend/src/analysis/quant_math.py — edge, Kelly, shrinkage и др. математика.
backend/src/analysis/risk_manager.py — риск-менеджмент.
Services
backend/src/services/decision_service.py — основной decision engine.
backend/src/services/bet_decision_service.py — сохранение решений, PnL, upsert.
backend/src/services/prediction_service.py — ансамблирование ML и Poisson.
backend/src/services/odds_service.py — работа с котировками.
backend/src/services/analytics_cache_service.py — кеш тяжелой аналитики.
backend/src/services/email_service.py — email после регистрации и служебные уведомления.
ETL / Integrations
backend/src/ingestion/fetch_matches.py — загрузка матчей и результатов.
backend/src/ingestion/fetch_odds.py — загрузка котировок.
backend/src/ingestion/football_api.py — синхронизация справочников.
backend/src/ingestion/team_mapping.json — mapping команд.
backend/src/integrations/api_clients.py — клиенты внешних API и retry-логика.
Database / Schemas / Utils
backend/src/db/database.py — подключение к PostgreSQL.
backend/src/db/models.py — SQLAlchemy модели.
backend/src/schemas/api_schemas.py — Pydantic-схемы API.
backend/src/utils/security.py — password hashing.
backend/src/utils/logger.py — логирование.
backend/src/utils/time_utils.py — работа со временем.
backend/src/utils/generate_history.py — генерация / подготовка истории данных.
Scripts
backend/src/scripts/scheduler.py — планировщик задач.
backend/src/scripts/train_pipeline.py — обучение модели.
backend/src/scripts/train_market_calibration.py — обучение market calibrators.
backend/src/scripts/retrain_and_report.py — единый retrain pipeline с отчетом.
backend/src/scripts/create_admin.py — создание админа.
backend/src/scripts/reset_admin_password.py — сброс пароля админа.
backend/src/scripts/import_aliases.py — импорт алиасов команд.
backend/src/scripts/check_teams.py — проверка команд в БД.
backend/src/scripts/check_odds_coverage.py — проверка покрытия рынков по odds.
backend/src/scripts/debug_odds_api_markets.py — debug внешнего API по рынкам.
backend/src/scripts/mock_historical_odds.py — генерация mock historical odds.
Models / Reports / Artifacts
backend/models/market_calibrators.pkl — market calibration artifacts.
backend/models/market_calibrators_meta.json — метаданные calibrators.
backend/models/calibrator.pkl — calibration model.
backend/models/calibrator_meta.json — метаданные calibration model.
backend/models/latest_predictions.json — последние предсказания.
backend/models/reports/*.json — отчеты пайплайна переобучения.
models/ — дополнительные корневые артефакты и служебные model-файлы.
8. Infrastructure / DevOps
docker-compose.yml — orchestration контейнеров.
tools/nginx.quantbet.conf — Nginx config.
tools/simulate_line_drop.py — утилита для теста CLV / line movement.
tools/smoke_test.py — smoke test окружения.
migrations/ — миграции Alembic.
config/blend_weights.json — веса ансамбля моделей.
logs/ — runtime logs.
catboost_info/ — артефакты обучения CatBoost.
9. Docker и запуск
Базовые команды
Показать статус контейнеров:

bash

cd /opt/quantbet
docker compose ps
Запустить проект:

bash

cd /opt/quantbet
docker compose up -d
Остановить проект:

bash

cd /opt/quantbet
docker compose down
Посмотреть логи:

bash

cd /opt/quantbet
docker compose logs -f
Пересобрать и перезапустить:

bash

cd /opt/quantbet
docker compose up -d --build
Перезапустить конкретный сервис:

bash

cd /opt/quantbet
docker compose restart backend
docker compose restart frontend
10. GitHub: первая загрузка проекта
10.1. Создать приватный репозиторий
На GitHub создать новый репозиторий, например:

quantbet
Тип:

Private
Не добавлять автоматически:

README
.gitignore
License
10.2. Инициализировать Git локально
bash

cd /opt/quantbet
git init
git branch -M main
10.3. Настроить имя и email
bash

git config user.name "DmitriyKholin"
git config user.email "YOUR_GITHUB_EMAIL"
Проверка:

bash

git config --list
10.4. Проверить .gitignore
До первого коммита обязательно убедиться, что в репозиторий не попадут:

.env
.env.production
.env.local
токены
пароли
логи
кэш
временные файлы
backup-файлы
10.5. Первый коммит
bash

cd /opt/quantbet
git add .
git status
git commit -m "Initial commit: QuantBet project"
10.6. Подключить удаленный репозиторий
SSH-вариант:

bash

git remote add origin git@github.com:DmitriyKholin/quantbet.git
HTTPS-вариант:

bash

git remote add origin https://github.com/DmitriyKholin/quantbet.git
Проверка:

bash

git remote -v
10.7. Отправить проект
bash

git push -u origin main
11. Ежедневная работа с Git
Проверить статус:

bash

git status
Посмотреть историю:

bash

git log --oneline --graph --decorate --all
Добавить изменения:

bash

git add .
Или точечно:

bash

git add backend/src/api/app.py
git add frontend/src/app/page.tsx
Сделать коммит:

bash

git commit -m "feat: improve analytics flow"
Отправить изменения:

bash

git push
Получить изменения:

bash

git pull
12. Работа с ветками
Посмотреть ветки:

bash

git branch
git branch -a
Создать новую ветку:

bash

git checkout -b feature/add-new-dashboard-widget
или

bash

git switch -c feature/add-new-dashboard-widget
Переключиться на ветку:

bash

git checkout main
или

bash

git switch main
Отправить ветку в GitHub:

bash

git push -u origin feature/add-new-dashboard-widget
13. Merge в main
Стандартный сценарий:

bash

git checkout main
git pull origin main
git merge feature/add-new-dashboard-widget
git push origin main
Удаление ветки после merge:

Локально:

bash

git branch -d feature/add-new-dashboard-widget
Удаленно:

bash

git push origin --delete feature/add-new-dashboard-widget
14. Откат изменений
Изменения еще не закоммичены
Откатить один файл:

bash

git restore path/to/file
Откатить все:

bash

git restore .
Изменения добавлены в staged, но коммита нет
Убрать все из staged:

bash

git restore --staged .
Убрать один файл:

bash

git restore --staged backend/src/api/app.py
Откатить последний коммит
Сохранить изменения staged:

bash

git reset --soft HEAD~1
Сохранить изменения unstaged:

bash

git reset --mixed HEAD~1
Полностью удалить коммит и изменения:

bash

git reset --hard HEAD~1
Безопасный откат уже отправленного коммита
bash

git revert <commit_hash>
15. Полезные Git-команды
Показать diff:

bash

git diff
Показать staged diff:

bash

git diff --cached
История файла:

bash

git log -- path/to/file
Кто менял строки:

bash

git blame path/to/file
Переименовать ветку:

bash

git branch -m old-name new-name
Удалить ветку принудительно:

bash

git branch -D branch-name
Обновить удаленные ветки:

bash

git fetch --prune
16. Что нельзя коммитить
Никогда нельзя коммитить:

.env
frontend/.env.production
frontend/.env.local
любые секреты
API keys
пароли
токены
приватные SSH-ключи
runtime logs
кэш
__pycache__
.bak файлы
временные артефакты обучения
локальные файлы IDE
Если секрет случайно попал в Git:

удалить его из истории;
перевыпустить / заменить секрет;
считать старый секрет скомпрометированным.
17. Рекомендуемый workflow
Типы веток
feature/... — новый функционал
fix/... — исправление бага
hotfix/... — срочная production-правка
refactor/... — рефакторинг
docs/... — документация
test/... — тесты
chore/... — служебные изменения
Примеры:

feature/clv-dashboard
fix/oauth-callback
hotfix/payment-webhook
docs/project-readme
Типы коммитов
feat: add CLV analytics page
fix: correct auth token refresh
docs: add GitHub setup instructions
refactor: simplify decision flow
chore: update docker compose config
Безопасный ежедневный сценарий
bash

git checkout main
git pull origin main
git checkout -b feature/my-task

# работа над кодом

git add .
git commit -m "feat: my task"
git push -u origin feature/my-task
Когда задача готова:

bash

git checkout main
git pull origin main
git merge feature/my-task
git push origin main
git branch -d feature/my-task
git push origin --delete feature/my-task
18. Планы по развитию документации
Позже можно добавить:

CONTRIBUTING.md — правила внесения изменений
DEPLOY.md — инструкция по деплою
RUNBOOK.md — действия при сбоях
ARCHITECTURE.md — детальная схема системы
CHANGELOG.md — история изменений
