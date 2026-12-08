# MarketIO

Мультивендорный маркетплейс с каталогом товаров, семантическим поиском на базе `pgvector`, кабинетом продавца, аналитикой продаж и уведомлениями в реальном времени.

## Основные возможности

- **Покупатели:** регистрация и аутентификация, просмотр и фильтрация каталога, семантический поиск товаров, корзина, оформление и отслеживание заказов, отзывы.
- **Продавцы (Vendors):** студия продавца (`VendorStudio`) для управления магазином и товарами, дашборд аналитики (`VendorAnalytics`) на основе материализованных представлений PostgreSQL.
- **Платформа:** асинхронная генерация эмбеддингов и пересчёт аналитики через Celery/Celery Beat, WebSocket-уведомления в реальном времени, health-check эндпоинты и Django Admin.

## Технологический стек

- **Backend:** Python, Django, Django REST Framework, Django Channels (ASGI), Celery, Celery Beat
- **База данных и кеш:** PostgreSQL + `pgvector` (HNSW-индекс), Redis
- **Frontend:** React, TypeScript, Vite, Tailwind CSS
- **Инфраструктура:** Docker, Docker Compose, Nginx
- **Тестирование:** pytest, factory_boy

## Структура проекта

```text
MarketIO/
├── backend/
│   ├── apps/
│   │   ├── analytics/       # Аналитика продаж, Materialized Views, Celery-задачи
│   │   ├── carts/           # Корзина покупателя
│   │   ├── catalog/         # Категории, товары, фильтры, pgvector-эмбеддинги и поиск
│   │   ├── notifications/   # REST + WebSocket (Channels) уведомления
│   │   ├── orders/          # Заказы и статусы выполнения
│   │   ├── payments/        # Платёжный модуль
│   │   ├── reviews/         # Отзывы и рейтинги
│   │   ├── users/           # Пользователи и аутентификация
│   │   └── vendors/         # Профили и права продавцов
│   ├── config/              # Настройки Django (base/local/prod/test), ASGI, Celery, health
│   ├── tests/               # Интеграционные и unit-тесты (REST, WS, поиск, аналитика)
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/             # HTTP-клиент, эндпоинты и типы OpenAPI (schema.d.ts)
│   │   ├── components/      # Navbar, ProductCard, ToastContainer
│   │   ├── hooks/           # useNotifications (WebSocket)
│   │   ├── pages/           # Auth, Catalog, ProductDetail, Cart, Orders, VendorStudio, VendorAnalytics
│   │   └── store/           # authStore, toastStore
│   ├── Dockerfile
│   └── package.json
├── nginx/
│   └── nginx.conf           # Reverse proxy для Frontend, API и WebSockets
├── docker-compose.yml
└── .env.example
