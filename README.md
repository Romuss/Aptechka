# 🏥 Aptechka — Учёт домашних лекарств в Telegram | Home Medicine Tracker

[![Python](https://img.shields.io/badge/Python-3.12-blue.svg)](https://www.python.org/)
[![aiogram](https://img.shields.io/badge/aiogram-3.13.x-26A5E4.svg)](https://docs.aiogram.dev/)
[![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0.x-red.svg)](https://docs.sqlalchemy.org/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](#-license)

> 🇷🇺 [Русская версия](#-русский) | 🇬🇧 [English version](#-english)

---

## 🇷🇺 Русский

**Открыть бота в Telegram:** 👉 [@aptechka_personal_bot](https://t.me/aptechka_personal_bot)

Telegram-бот для учёта домашних лекарств: ведёт аптечку, следит за сроками
годности, напоминает о вскрытии и истечении, помогает искать и сортировать
препараты по категориям и формам.

> «Аптечка» = личный список лекарств на нескольких аккаунтов: один бот —
> одна общая домашняя аптечка. Доступ закрыт для посторонних, список
> доверенных Telegram ID задаётся в `.env`.

---

## 📑 Содержание

- [Возможности](#-возможности)
- [Технологии](#-технологии)
- [Быстрый старт](#-быстрый-старт)
  - [Через Docker](#1-через-docker-рекомендуется)
  - [Локально (без Docker)](#2-локально-без-docker)
- [Переменные окружения](#-переменные-окружения)
- [Команды бота](#-команды-бота)
- [Категории и формы](#-категории-и-формы)
- [Архитектура](#-архитектура)
- [Безопасность](#-безопасность)
- [Миграции БД (Alembic)](#-миграции-бд-alembic)
- [TODO / Roadmap](#-todo--roadmap)
- [Разработка](#-разработка)
- [Лицензия](#-license)

---

## ✨ Возможности

- **📋 Полный учёт** — добавляй, редактируй, удаляй (soft-delete с архивом)
  лекарства.
- **📂 11 категорий** — ухо, горло, нос, живот, температура, аллергия,
  боль, сердце, кожа, первая помощь, прочее.
- **💊 7 форм** — таблетки, сироп, суспензия, жидкость, капли, крем, спрей
  (+ подтип у капель: глазные / ушные / в нос).
- **🔓 Отметить вскрытым** (1 тап на карточке) — указать дату вскрытия и
  срок хранения после вскрытия; бот автоматически следит за «expired after
  opening».
- **📅 Срок годности** — отслеживание и групповые предупреждения об
  истечении (просрочено / истекает скоро N дней / просрочено после
  вскрытия).
- **🔔 Уведомления** — почасовая проверка сроков + ежедневная сводка в
  09:00 (час настраивается); отправляются **всем** разрешённым
  пользователям. Дедупликация, чтобы не спамить каждый час.
- **🔍 Поиск** — по названию и назначению **плюс** по форме / типу капель /
  категории (кириллический case-insensitive). Находит и «глазные капли»
  даже если в названии нет слова «глаз».
- **👶 Детские отдельно** — флаг «детское» на каждое лекарство + отдельный
  раздел.
- **📊 Сводка** — мгновенный взгляд на состояние аптечки (всего /
  просрочено / истекает / просрочено после вскрытия).
- **⚙️ Настройки** — управление архивом, подтверждённая очистка аптечки с
  возможностью восстановления.
- **🔒 Allowlist ACL** — только доверенные Telegram-ID могут пользоваться
  ботом, остальные заблокированы.

---

## 🧰 Технологии

| Слой | Технология |
|------|------------|
| Bot API | [aiogram 3.x](https://docs.aiogram.dev/) (асинхронный) |
| ORM | [SQLAlchemy 2.0](https://docs.sqlalchemy.org/) (async) |
| БД | SQLite (через [aiosqlite](https://github.com/omnilib/aiosqlite)), включён WAL |
| Миграции | [Alembic](https://alembic.sqlalchemy.org/) |
| Расписание | [APScheduler](https://apscheduler.readthedocs.io/) (timezone-aware) |
| Контейнеризация | Docker + Docker Compose |

---

## 🚀 Быстрый старт

### 1. Создай бота и получи токен

Напиши [@BotFather](https://t.me/BotFather), создай нового бота, получи
`BOT_TOKEN`. Включи для бота `/setprivacy` → Disable, если хочешь, чтобы он
видел команды в группах (по умолчанию — только в личных).

### 2a. Через Docker (рекомендуется)

```bash
git clone https://github.com/Romuss/Aptechka.git aptechka
cd aptechka
cp .env.example .env
# Отредактируй .env: вставь BOT_TOKEN и ALLOWED_USER_IDS
docker compose up -d --build
```

Бот сам:
1. Запустит Alembic-миграции (`alembic upgrade head`) — таблицы создадутся,
   если их ещё нет.
2. Применит SQLite PRAGMA (`journal_mode=WAL`, `synchronous=NORMAL`).
3. Запустит polling.

### 2b. Локально (без Docker)

```bash
git clone https://github.com/Romuss/Aptechka.git aptechka
cd aptechka
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Отредактируй .env
alembic upgrade head        # применить миграции
python -m bot.main          # запустить бота
```

---

## 🔐 Переменные окружения

Все переменные читаются из `.env` (см. `.env.example`).

| Переменная | Описание | По умолчанию |
|------------|----------|-------------|
| `BOT_TOKEN` | Токен Telegram-бота от [@BotFather](https://t.me/BotFather) — **обязательно** | — |
| `ALLOWED_USER_IDS` | Список Telegram-ID (через запятую), которым разрешён доступ — **обязательно**. Пусто = никому. | — |
| `TIMEZONE` | Часовой пояс для расписания и дат | `Europe/Moscow` |
| `NOTIFICATION_HOUR` | Час ежедневной сводки (24h) | `9` |
| `NOTIFICATION_DAYS_BEFORE` | За сколько дней предупреждать об истечении | `7` |
| `DATA_DIR` | Директория для SQLite-файла | `./data` |

### Как узнать свой Telegram user_id

Если `ALLOWED_USER_IDS` пусто — бот не пустит тебя. Но он **покажет твой
user_id в сообщении-отказе**: запусти бота, отправь `/start`, получишь
«Your Telegram ID: 123456789», скопируй его в `ALLOWED_USER_IDS` и
перезапусти бота.

Альтернатива: можешь написать [@userinfobot](https://t.me/userinfobot) в
Telegram, он пришлёт твой ID.

---

## 🤖 Команды бота

| Команда | Действие |
|---------|----------|
| `/start` | Главное меню |
| `/add` | Добавить лекарство (пошаговый мастер) |
| `/list` | Все лекарства (с пагинации) |
| `/search` | Поиск по названию, назначению, форме, типу, категории |
| `/categories` | Лекарства по категориям |
| `/child` | Только детские лекарства |
| `/expiring` | Истекает скоро |
| `/summary` | Сводка по аптечке |
| `/menu` | Вернуться в главное меню |
| `/cancel` | Отменить текущее действие |
| `/help` | Помощь |

Все команды также доступны через inline-кнопки в главном меню.

---

## 📂 Категории и формы

**Категории (что лечим):**
👂 ухо · 👄 горло · 👃 нос · 🫃 живот · 🌡️ температура · 🤧 аллергия · 💊 боль ·
❤️ сердце · 🧴 кожа · 🩹 первая помощь · 📦 прочее

**Формы (что это):**
💊 таблетки · 🍯 сироп · 🧪 суспензия · 💧 жидкость · 💧 капли (+ eyedrops
подтип) · 🧴 крем · 💨 спрей

Подтипы капель: 👁️ глазные · 👂 ушные · 👃 в нос.

---

## 🏛 Архитектура

Проект построен слоями, каждый слой изолирован:

```
aptechka_bot/
├── bot/
│   ├── main.py              # Точка входа: конфиг → миграции → DI → polling
│   ├── config.py            # Конфиг из .env (Config + load_config/init_config)
│   ├── dispatcher.py        # Сборка роутеров + AllowlistMiddleware
│   ├── middleware/
│   │   └── __init__.py       # ACL: режектит всех, не из ALLOWED_USER_IDS
│   ├── models/
│   │   ├── base.py          # Engine, session, WAL PRAGMA, init_db
│   │   ├── enums.py         # Category enum + семантический поиск по категориям
│   │   └── medicine.py      # Medicine ORM модель (DropType, MedicineForm, Medicine)
│   ├── repositories/
│   │   └── medicine.py      # Слой доступа к данным (CRUD + server-side фильтры)
│   ├── services/
│   │   ├── notification.py   # Уведомления + расписание (broadcast + дедуп)
│   │   └── views.py         # Общий рендеринг списков (DRY для callback/list)
│   ├── handlers/
│   │   ├── start.py         # /start, /help, /menu
│   │   ├── add.py           # FSM добавления (мастер на 8 шагов)
│   │   ├── edit.py          # FSM редактирования + мини-мастер «отметить вскрытым» + удаление
│   │   ├── list_view.py     # Команды просмотра (list/categories/child/...)
│   │   ├── callback.py      # Callback-обработчики (поиск/навигация/пагинация/...)
│   │   └── settings.py       # Настройки → архив + восстановление + очистка
│   ├── keyboards/
│   │   ├── inline.py        # Все inline-клавиатуры
│   │   └── reply.py         # Только ReplyKeyboardRemove marker
│   └── utils/
│       ├── dates.py         # Парсинг дат в разных форматах
│       └── texts.py         # Шаблоны текстов + константы кнопок
├── alembic/
│   ├── env.py               # Async alembic env (через config.database_url)
│   ├── script.py.mako       # Шаблон для новых миграций
│   └── versions/
│       └── 0001_initial.py # Начальная схема
├── alembic.ini              # Конфиг Alembic
├── data/                    # SQLite БД (автосоздаётся, не коммитится)
├── docker-compose.yml
├── Dockerfile               # python:3.12-slim + non-root user + TZ
├── requirements.txt         # pinned versions
├── .env.example             # Шаблон конфигурации
└── .gitignore
```

### Поток данных

```mermaid
flowchart LR
    U[Telegram User] -->|update| MW[AllowlistMiddleware]
    MW -->|user_id in allowlist| CB[Callback Router]
    MW -->|refuse + show user_id| U
    CB --> H[Handlers]
    H --> S[Services / Views]
    S --> R[MedicineRepository]
    R --> DB[(SQLite WAL)]
    APS[APScheduler] -->|cron tz| NS[NotificationService]
    NS --> R
    NS -->|broadcast to allowlist| U
```

---

## 🛡 Безопасность

- **Allowlist-by-default**: бот допускает только перечисленные в
  `ALLOWED_USER_IDS` Telegram-ID. Чужакам — вежливый отказ с их собственным
  user_id (чтобы владелец мог их добавить, если нужно).
- **`.env` никогда не коммитится** — он в `.gitignore`. Реальный токен и
  user_id живут только локально.
- **Docker image не содержит токен**: `docker-compose.yml` прокидывает
  `.env` через `env_file`, а `.dockerignore` исключает `.env` из сборки.
  Токен не попадает в image layers.
- **Контейнер работает от непривилегированного пользователя** (`appuser`,
  uid 1000), а не root.
- **SQLite WAL** включён — однопоточный писатель не блокирует
  polling-читателей.
- **Парольных хешей/токенов в исходниках нет** — обязательные секреты
  берутся из окружения; ни один реальный токен не в репозитории.

---

## 📜 Миграции БД (Alembic)

Схема эволюционирует через Alembic-ревизии. На свежей установке бот
автоматически запускает `alembic upgrade head` при старте.

Для ручного управления:

```bash
# Применить все миграции
alembic upgrade head

# Откатить последнюю
alembic downgrade -1

# Создать новую ревизию из изменений моделей
alembic revision --autogenerate -m "описание изменения"

# Посмотреть текущую ревизию
alembic current
```

При переносе базы с прежнего варианта бот автоматически пытается
`upgrade head`; если в БД ещё нет таблицы `alembic_version`, fallback на
`stamp head` (отметить схему как уже применённую).

---

## 🗺 TODO / Roadmap

### Сделано ✅
- [x] Многоуровневая архитектура (handlers / services / repositories / models)
- [x] Allowlist ACL для ограничения доступа по Telegram user_id
- [x] Timezone-aware уведомления (Europe/Moscow вместо UTC в Docker)
- [x] Ежедневная сводка + почасовая проверка сроков с дедупликацией
- [x] Поиск по названию, назначению, форме, типу капель, категории
  (кириллический case-insensitive)
- [x] «🔓 Отметить вскрытым» — мини-мастер на карточке лекарства
- [x] Категория и форма как separate enums (крем, спрей — это ФОРМЫ)
- [x] Soft-delete + архив + восстановление
- [x] Docker hardening: non-root user, TZ, pinned deps, no-token-in-image
- [x] Alembic-миграции (replaces hand-rolled `_fix_schema`)
- [x] SQLite WAL PRAGMAs

### Запланировано 🚧
- [ ] 📷 Распознавание лекарств по фото (GLM/Claude Vision API)
- [ ] 📊 Статистика использования (что чаще ищут, что пропадает)
- [ ] 📤 Экспорт/импорт аптечки в CSV (чтобы сохранить список при переезде
      или поделиться им)
- [ ] 👨‍👩‍👧‍👦 Разделение на пользователей (свой список у каждого вместо
      shared aptechki) — это требует `user_id` в модели Medicine.
- [ ] 📄 Прикрепление инструкций (PDF)
- [ ] 🌐 Поддержка английского языка (EN) — сейчас только русский
- [ ] 🧪 Тесты (pytest + async fixtures на temp SQLite)

> Хочешь помочь — см. раздел [Разработка](#-разработка) и открывай PR.

---

## 🛠 Разработка

### Локальный dev loop

```bash
git clone https://github.com/Romuss/Aptechka.git
cd aptechka
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# заполни .env (токен + user_id)

# БД создаётся автоматически; для ручной инициализации:
alembic upgrade head

# Запуск
python -m bot.main
```

### Перед коммитом

```bash
# Проверить, что не коммитятся секреты
git diff --cached --name-only | xargs -I{} sh -c 'echo "[{}]"; grep -lE "[0-9]{6,}:[A-Za-z0-9_-]{30,}" "{}" 2>/dev/null'
# Должно быть пусто — никаких Telegram-токенов

# Компиляция всех .py
python -m compileall -q bot alembic
```

### Стиль кода

- Python 3.12+, типизация с `from __future__ import annotations`.
- Слои не пересекаются: handlers → services → repositories → models.
- Команды бота命名为 lowercase; тексты — на русском (RU-only пока).
- Прерывание FSM — через `/cancel` или inline-кнопку.
- Сообщения используют HTML parse_mode (`__main__` бот
  `parse_mode=ParseMode.HTML`).

---

## 📄 License

MIT — используй, форкай, адаптируй. Если сделал что-то полезное —
присылай PR 😊


---

## 🇬🇧 English

**Open bot in Telegram:** 👉 [@aptechka_personal_bot](https://t.me/aptechka_personal_bot)

A Telegram bot for tracking your home medicine cabinet: manages medicine
inventory, tracks expiry dates, reminds you when packs are opened, and helps
find and sort medicines by categories and forms.

**4 languages:** 🇷🇺 Russian, 🇬🇧 English, 🇩🇪 German, 🇨🇳 Chinese

> **Aptechka** = a personal medicine list for multiple accounts: one bot =
> one shared home medicine cabinet. Access is restricted — trusted Telegram
> IDs are configured in `.env`.

---

## 📑 Contents

- [Features](#-features)
- [Tech Stack](#-tech-stack)
- [Quick Start](#-quick-start)
  - [Docker (recommended)](#1-docker-recommended)
  - [Local (no Docker)](#2-local-no-docker)
- [Environment Variables](#-environment-variables)
- [Bot Commands](#-bot-commands)
- [Categories & Forms](#-categories--forms)
- [Architecture](#-architecture)
- [Security](#-security)
- [DB Migrations (Alembic)](#-db-migrations-alembic)
- [Roadmap](#-roadmap)
- [License](#-license)

---

## ✨ Features

- **⚡️ Quick Add** — enter just the name + expiry date; category, form,
  and child/adult are auto-detected from the drug name
- **📋 Full Add Wizard** — 9-step guide: name, category, form, child/adult,
  expiry, opened date, shelf life after opening, purpose, dosage
- **⏳ Expiry tracking** — daily summary at your chosen hour + hourly
  checks for medicines about to expire
- **🔓 Opened-pack tracking** — mark when a pack is opened, bot tracks
  the shorter shelf life automatically
- **🔍 Smart search** — finds "ear drops" even if the brand name doesn't
  contain "ear"
- **📂 Categories** — 12 categories (ear, throat, nose, stomach, fever,
  allergy, pain, heart, skin, first aid, supplements, other)
- **🩺 Symptom consultant** — describe a symptom, the bot searches your
  medicine cabinet and suggests what to take (with duplicate warnings)
- **💊 Dosage tracking** — set mg, times/day, and intake times → the bot
  sends reminders at the right times
- **🔄 Duplicate detection** — warns if you add a medicine with the same
  active ingredient (Nurofen = Ibuprofen)
- **📋 Instructions** — fetches official drug instructions from asna.ru
  (cached for speed)
- **👶 Children's section** — separate flag and view for kids' medicine
- **📊 Summary** — total count, expired, expiring soon — at a glance
- **🌐 4 languages** — Russian, English, German, Chinese
- **🔔 Weekly reminder** — nudges users who haven't added any medicines
- **📦 Archive** — soft-delete with restore capability

---

## 🧰 Tech Stack

| Component | Technology |
|-----------|-----------|
| Runtime | Python 3.12 |
| Bot framework | aiogram 3.13 |
| ORM | SQLAlchemy 2.0 (async, asyncpg) |
| Database | PostgreSQL 16 |
| Scheduler | APScheduler (async) |
| Migrations | Alembic |
| Monitoring | Prometheus + Grafana + node_exporter + cAdvisor |
| Web App | aiohttp + Telegram WebApp (React SPA) |
| Deployment | Docker Compose |
| i18n | Custom t() system (RU/EN/DE/ZH, 100+ keys) |

---

## 🚀 Quick Start

### 1. Docker (recommended)

```bash
git clone https://github.com/Romuss/Aptechka.git
cd Aptechka

# Create .env
cp .env.example .env
# Edit .env: set BOT_TOKEN, ADMIN_TG_ID, POSTGRES_PASSWORD

# Start bot + database
docker compose up -d --build
```

Bot will run migrations on startup automatically.

### 2. Local (no Docker)

```bash
git clone https://github.com/Romuss/Aptechka.git
cd Aptechka

# Create virtualenv
python3.12 -m venv .venv
source .venv/bin/activate

# Install
pip install -r requirements.txt

# Create .env
cp .env.example .env
# Edit .env: set BOT_TOKEN, ADMIN_TG_ID, BOT_DB_URL

# Run migrations
alembic upgrade head

# Start
python -m bot.main
```

---

## 🔐 Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `BOT_TOKEN` | ✅ | Telegram bot token from @BotFather |
| `ADMIN_TG_ID` | ✅ | Telegram user ID of the admin |
| `POSTGRES_DB` | ✅ | PostgreSQL database name |
| `POSTGRES_USER` | ✅ | PostgreSQL username |
| `POSTGRES_PASSWORD` | ✅ | PostgreSQL password |
| `BOT_DB_URL` | ⬜ | Override DB URL (for remote DB) |
| `DEFAULT_TIMEZONE` | ⬜ | Default timezone (Europe/Moscow) |
| `DEFAULT_NOTIFICATION_HOUR` | ⬜ | Default summary hour (9) |
| `DEFAULT_NOTIFICATION_DAYS_BEFORE` | ⬜ | Default expiry warning days (7) |
| `REGISTRATION_OPEN` | ⬜ | Allow new users (true/false) |
| `METRICS_PORT` | ⬜ | Prometheus metrics port (8080) |

### How to find your Telegram user ID

1. Message [@userinfobot](https://t.me/userinfobot)
2. It will reply with your numeric ID

---

## 🤖 Bot Commands

| Command | Description |
|---------|-------------|
| `/start` | Main menu (first visit: language selection) |
| `/quick` | Quick add — name + date only |
| `/add` | Full add wizard (9 steps) |
| `/list` | All medicines |
| `/search` | Search by name/purpose |
| `/categories` | Browse by category |
| `/child` | Children's medicines |
| `/expiring` | Expiring soon |
| `/summary` | Statistics summary |
| `/settings` | Settings (timezone, notifications, language) |
| `/language` | Change language |
| `/feedback` | Send feedback |
| `/cancel` | Cancel current action |
| `/help` | Help |

### Admin commands

| Command | Description |
|---------|-------------|
| `/stats` | Global statistics |
| `/backup` | Manual database backup |
| `/health` | Health check |
| `/ users` | List all users |
| `/reset <tg_id>` | Reset user (with confirmation) |
| `/user <tg_id> block\|unblock` | Block/unblock user |
| `/announce <text>` | Broadcast to all users |

---

## 📂 Categories & Forms

### Categories (12)

| Emoji | Category | RU | EN | DE | ZH |
|-------|----------|----|----|----|----|
| 👂 | ear | ухо | ear | Ohr | 耳 |
| 👄 | throat | горло | throat | Hals | 喉咙 |
| 👃 | nose | нос | nose | Nase | 鼻 |
| 🫃 | stomach | живот | stomach | Magen | 胃 |
| 🌡️ | fever | температура | fever | Fieber | 发烧 |
| 🤧 | allergy | аллергия | allergy | Allergie | 过敏 |
| 💊 | pain | боль | pain | Schmerz | 疼痛 |
| ❤️ | heart | сердце | heart | Herz | 心脏 |
| 🧴 | skin | кожа | skin | Haut | 皮肤 |
| 🩹 | first aid | первая помощь | first aid | Erste Hilfe | 急救 |
| 🌿 | supplements | бады | supplements | Nährstoffe | 保健品 |
| 📦 | other | прочее | other | Sonstiges | 其他 |

### Forms (7)

tablets, syrup, suspension, liquid, drops, cream, spray

---

## 🏛 Architecture

```
┌──────────────────────────────────────────────────────┐
│  Telegram                                            │
│    ├── Chat (inline buttons, /commands, /quick)     │
│    └── Mini App (React SPA via WebApp)               │
│         └── HTTPS via Caddy + Let's Encrypt          │
│              └── aiohttp serves:                      │
│                   ├── /          → React index.html   │
│                   ├── /api/*     → REST: medicines CRUD │
│                   └── /metrics   → Prometheus metrics  │
└──────────────────────────────────────────────────────┘
         │                    │
         ▼                    ▼
   PostgreSQL 16        APScheduler
   (medicines,           (hourly checks,
    users,                daily summary,
    drug_catalog)         weekly reminder,
                         dosage reminders)
```

### Key files

| Path | Purpose |
|------|---------|
| `bot/main.py` | Entry point, migrations, metrics, web server |
| `bot/dispatcher.py` | Router assembly |
| `bot/handlers/` | All message/callback handlers |
| `bot/handlers/quick.py` | Quick Add with auto-categorization |
| `bot/utils/i18n.py` | 4-language translations (100+ keys) |
| `bot/utils/autodetect.py` | Auto-detect category/form/child from name |
| `bot/utils/dates.py` | Date parsing (MM.YYYY, DD.MM.YYYY, month names) |
| `bot/keyboards/inline.py` | All inline keyboards (i18n) |
| `bot/services/notification.py` | Per-user notifications (daily, expiry, weekly) |

---

## 🛡 Security

- 🔒 **Allowlist access** — only trusted Telegram IDs can use the bot
- 🐳 **Docker, non-root** — container runs as `appuser` (uid 1000)
- 🔑 **Token in env only** — never baked into Docker image
- 📖 **MIT license** — fully open source, audit every line
- 🔄 **Soft delete** — medicines are archived, not deleted
- 🗃️ **Nightly backups** — `pg_dump` → S3 via rclone (cron)

---

## 📜 DB Migrations (Alembic)

```bash
# Apply all migrations
alembic upgrade head

# Create new migration
alembic revision --autogenerate -m "description"

# Check current revision
alembic current
```

Bot runs `alembic upgrade head` automatically on startup.

---

## 🧭 Roadmap

### Done ✅

- Multi-tenant (PostgreSQL, per-user data)
- 4-language UI (RU/EN/DE/ZH)
- Quick Add with auto-categorization + templates
- Dosage reminders (APScheduler cron jobs)
- Mini App (WebApp with REST API)
- Monitoring (Prometheus + Grafana + traffic light panel)
- Health check with Telegram alerts
- Symptom consultant
- Duplicate detection (active ingredients)
- Drug instructions from asna.ru (cached)

### Planned 🚧

- OCR: add medicine by photo of packaging
- Voice-to-text input (Whisper API)
- Drug interaction warnings
- Pharmacy ordering integration
- Family sharing (multiple users, shared cabinet)

---

## 📄 License

MIT — see [LICENSE](LICENSE)

---

> 🏥 **Aptechka** — your home medicine cabinet with a memory.
> Free, open source, no ads. [Open in Telegram →](https://t.me/aptechka_personal_bot)
