
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("catalog", "0003_initial"),
    ]

    operations = [
        migrations.RunSQL(
            sql=(
                "CREATE INDEX IF NOT EXISTS product_embedding_hnsw_idx "
                "ON catalog_productembedding "
                "USING hnsw (embedding vector_cosine_ops) "
                "WITH (m = 16, ef_construction = 64);"
            ),
            reverse_sql="DROP INDEX IF EXISTS product_embedding_hnsw_idx;",
        ),
    ]
