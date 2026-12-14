# CaseSpin Mini App — Telegram Bot + Mini App

Красивый бот с мини-приложением для открытия кейсов в чёрно-белых тонах.

## Возможности

- Открытие кейсов с анимацией рулетки
- Инвентарь предметов
- Баланс в **GRAM**
- **Настройки** с красиво подсвеченной кнопкой «Подарок»
- При нажатии на подарок — модалка: «Привяжи Telegram + TON-кошелёк → +10 GRAM»
- Админ-панель (ID: `8272019704`)
- Чистое чёрно-белое UI с glow-эффектами

## Структура

```
casebot/
├── backend/          # FastAPI + aiogram
│   ├── main.py
│   ├── bot.py
│   ├── database.py
│   ├── cases.py
│   └── requirements.txt
├── frontend/         # Mini App (HTML/CSS/JS)
│   ├── index.html
│   ├── style.css
│   ├── app.js
│   └── tonconnect-manifest.json
├── data/             # SQLite БД
└── README.md
```

## Быстрый старт

### 1. Создай бота

1. Напиши [@BotFather](https://t.me/BotFather)
2. `/newbot` → получи токен
3. `/newapp` → создай Mini App, укажи URL (после деплоя)

### 2. Установка backend

```bash
cd backend
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Создай файл `.env`:

```env
BOT_TOKEN=123456:ABC-DEF...
ADMIN_IDS=8272019704
WEBAPP_URL=https://your-frontend-url.com
DATABASE_URL=sqlite:///../data/casebot.db
```

### 3. Запуск

```bash
# Backend + Bot
python main.py
```

### 4. Frontend

Можно открыть локально через Live Server или задеплоить на Vercel/Netlify/Cloudflare Pages.

Для локальной разработки с Telegram:

```bash
# ngrok или cloudflared
cloudflared tunnel --url http://localhost:8000
```

Укажи получившийся HTTPS URL в BotFather как Web App URL.

## TON Connect

Для работы привязки кошелька нужен `tonconnect-manifest.json` (уже есть в frontend).

В `app.js` поменяй `manifestUrl` на свой публичный URL манифеста.

## Админ

Telegram ID `8272019704` автоматически получает права администратора.

В мини-приложении появляется вкладка **Admin**.

## Важно

- Это полноценный рабочий прототип.
- Для продакшена добавь HTTPS, валидацию `initData`, rate-limit и реальные выплаты GRAM (через TON Connect sendTransaction).
- Баланс сейчас внутренний (in-app). Можно легко добавить вывод.

Сделано с 🖤 в чёрно-белых тонах.
