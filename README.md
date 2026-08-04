# 🏥 Aptechka — Home Medicine Tracker for Telegram

[![Python](https://img.shields.io/badge/Python-3.12-blue.svg)](https://www.python.org/)
[![aiogram](https://img.shields.io/badge/aiogram-3.13.x-26A5E4.svg)](https://docs.aiogram.dev/)
[![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0.x-red.svg)](https://docs.sqlalchemy.org/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](#-license)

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
