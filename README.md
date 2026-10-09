# Multi-Vendor Marketplace

Учебный production-ready multi-vendor маркетплейс с headless-архитектурой:
REST + WebSocket API на Django 5 / DRF / Channels и отдельное SPA на React 18 / TypeScript.

## Ключевые архитектурные возможности
- **Транзакционная целостность заказов:** `transaction.atomic()` + `SELECT FOR UPDATE` на уровне SKU и фиксация снапшотов цены/названия в `OrderItem`.
- **Семантический поиск и рекомендации (`pgvector`):** локальные L2-нормированные эмбеддинги (`all-MiniLM-L6-v2`, 384 dim), индекс HNSW (`vector_cosine_ops`), кэш запросов в Redis и fallback на PostgreSQL FTS.
- **Realtime-уведомления (WebSocket):** Django Channels + `channels-redis` + Daphne, аутентификация по JWT, автоматический reconnect на фронтенде.
- **Аналитика продавца (Materialized Views):** `mv_vendor_sales_daily`, `mv_vendor_top_skus`, `mv_vendor_summary` с неблокирующим `REFRESH MATERIALIZED VIEW CONCURRENTLY` через Celery Beat (актуальность данных — до 5 минут) и ручным throttled-триггером.

## Быстрый старт (будет активирован после завершения этапов бэкенда и фронтенда)
```bash
cp .env.example .env
docker compose up --build