
from django.db import migrations


CREATE_MV_VENDOR_SALES_DAILY = """
-- Дневные продажи по каждому продавцу.
-- Учитываются только подтвержденные финансово заказы: paid, shipped, completed.
-- Приведение created_at AT TIME ZONE 'UTC' фиксирует детерминированную границу суток.
CREATE MATERIALIZED VIEW mv_vendor_sales_daily AS
SELECT
    CONCAT(p.vendor_id, '_', TO_CHAR((o.created_at AT TIME ZONE 'UTC')::date, 'YYYY-MM-DD')) AS row_id,
    p.vendor_id AS vendor_id,
    (o.created_at AT TIME ZONE 'UTC')::date AS date,
    COUNT(DISTINCT o.id)::integer AS orders_count,
    COALESCE(SUM(oi.quantity), 0)::integer AS units_sold,
    COALESCE(SUM(oi.quantity * oi.unit_price), 0)::numeric(14, 2) AS revenue
FROM orders_orderitem oi
INNER JOIN orders_order o ON o.id = oi.order_id
INNER JOIN catalog_sku s ON s.id = oi.sku_id
INNER JOIN catalog_product p ON p.id = s.product_id
WHERE o.status IN ('paid', 'shipped', 'completed')
GROUP BY p.vendor_id, (o.created_at AT TIME ZONE 'UTC')::date
WITH DATA;

-- UNIQUE индекс ОБЯЗАТЕЛЕН для REFRESH MATERIALIZED VIEW CONCURRENTLY:
-- без него PostgreSQL берет ACCESS EXCLUSIVE LOCK и блокирует чтение дашборда.
CREATE UNIQUE INDEX mv_vendor_sales_daily_vendor_date_uidx
    ON mv_vendor_sales_daily (vendor_id, date);

-- Индекс для быстрых диапазонных выборок и таймсерий с сортировкой по убыванию даты.
CREATE INDEX mv_vendor_sales_daily_vendor_date_desc_idx
    ON mv_vendor_sales_daily (vendor_id, date DESC);
"""

CREATE_MV_VENDOR_TOP_SKUS = """
-- Топ-20 SKU на каждого продавца по суммарной выручке (затем по количеству проданных единиц).
CREATE MATERIALIZED VIEW mv_vendor_top_skus AS
WITH sku_sales AS (
    SELECT
        p.vendor_id AS vendor_id,
        oi.sku_id AS sku_id,
        COALESCE(SUM(oi.quantity), 0)::integer AS units_sold,
        COALESCE(SUM(oi.quantity * oi.unit_price), 0)::numeric(14, 2) AS revenue,
        ROW_NUMBER() OVER (
            PARTITION BY p.vendor_id
            ORDER BY
                COALESCE(SUM(oi.quantity * oi.unit_price), 0) DESC,
                COALESCE(SUM(oi.quantity), 0) DESC,
                oi.sku_id ASC
        )::integer AS rank
    FROM orders_orderitem oi
    INNER JOIN orders_order o ON o.id = oi.order_id
    INNER JOIN catalog_sku s ON s.id = oi.sku_id
    INNER JOIN catalog_product p ON p.id = s.product_id
    WHERE o.status IN ('paid', 'shipped', 'completed')
    GROUP BY p.vendor_id, oi.sku_id
)
SELECT
    CONCAT(vendor_id, '_', sku_id) AS row_id,
    vendor_id,
    sku_id,
    units_sold,
    revenue,
    rank
FROM sku_sales
WHERE rank <= 20
WITH DATA;

-- UNIQUE индекс обязателен для неблокирующего CONCURRENTLY refresh.
CREATE UNIQUE INDEX mv_vendor_top_skus_vendor_sku_uidx
    ON mv_vendor_top_skus (vendor_id, sku_id);

-- Индекс для отдачи топ-N SKU конкретного вендора в порядке ранга.
CREATE INDEX mv_vendor_top_skus_vendor_rank_idx
    ON mv_vendor_top_skus (vendor_id, rank ASC);
"""

CREATE_MV_VENDOR_SUMMARY = """
-- Сводка KPI по каждому продавцу (включая новых продавцов без продаж через LEFT JOIN).
-- conversion_rate (%) = оплаченные/выполненные заказы / (все заказы + активные брошенные корзины с товарами вендора).
CREATE MATERIALIZED VIEW mv_vendor_summary AS
WITH vendor_orders AS (
    SELECT
        p.vendor_id AS vendor_id,
        COUNT(DISTINCT o.id) FILTER (
            WHERE o.status IN ('paid', 'shipped', 'completed')
        )::integer AS total_orders,
        COUNT(DISTINCT o.id)::integer AS all_orders_count,
        COALESCE(
            SUM(oi.quantity * oi.unit_price) FILTER (
                WHERE o.status IN ('paid', 'shipped', 'completed')
            ),
            0
        )::numeric(14, 2) AS total_revenue
    FROM orders_orderitem oi
    INNER JOIN orders_order o ON o.id = oi.order_id
    INNER JOIN catalog_sku s ON s.id = oi.sku_id
    INNER JOIN catalog_product p ON p.id = s.product_id
    GROUP BY p.vendor_id
),
vendor_active_carts AS (
    SELECT
        p.vendor_id AS vendor_id,
        COUNT(DISTINCT ci.cart_id)::integer AS active_carts_count
    FROM carts_cartitem ci
    INNER JOIN catalog_sku s ON s.id = ci.sku_id
    INNER JOIN catalog_product p ON p.id = s.product_id
    GROUP BY p.vendor_id
)
SELECT
    v.id AS vendor_id,
    COALESCE(vo.total_revenue, 0)::numeric(14, 2) AS total_revenue,
    COALESCE(vo.total_orders, 0)::integer AS total_orders,
    CASE
        WHEN COALESCE(vo.total_orders, 0) > 0
            THEN ROUND(vo.total_revenue / vo.total_orders, 2)
        ELSE 0.00
    END::numeric(14, 2) AS avg_order_value,
    CASE
        WHEN (COALESCE(vo.all_orders_count, 0) + COALESCE(vc.active_carts_count, 0)) > 0
            THEN ROUND(
                (
                    COALESCE(vo.total_orders, 0)::numeric
                    / (COALESCE(vo.all_orders_count, 0) + COALESCE(vc.active_carts_count, 0))
                ) * 100,
                2
            )
        ELSE 0.00
    END::numeric(5, 2) AS conversion_rate
FROM vendors_vendor v
LEFT JOIN vendor_orders vo ON vo.vendor_id = v.id
LEFT JOIN vendor_active_carts vc ON vc.vendor_id = v.id
WITH DATA;

-- UNIQUE индекс по vendor_id обязателен для CONCURRENTLY refresh и быстрого lookup по вендору.
CREATE UNIQUE INDEX mv_vendor_summary_vendor_uidx
    ON mv_vendor_summary (vendor_id);
"""


class Migration(migrations.Migration):
    dependencies = [
        ("analytics", "0002_initial"),
        ("vendors", "0001_initial"),
        ("catalog", "0004_productembedding_hnsw_index"),
        ("orders", "0002_initial"),
        ("carts", "0002_initial"),
    ]

    operations = [
        migrations.RunSQL(
            sql=CREATE_MV_VENDOR_SALES_DAILY,
            reverse_sql="DROP MATERIALIZED VIEW IF EXISTS mv_vendor_sales_daily;",
        ),
        migrations.RunSQL(
            sql=CREATE_MV_VENDOR_TOP_SKUS,
            reverse_sql="DROP MATERIALIZED VIEW IF EXISTS mv_vendor_top_skus;",
        ),
        migrations.RunSQL(
            sql=CREATE_MV_VENDOR_SUMMARY,
            reverse_sql="DROP MATERIALIZED VIEW IF EXISTS mv_vendor_summary;",
        ),
    ]