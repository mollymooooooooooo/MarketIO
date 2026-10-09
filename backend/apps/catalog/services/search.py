
from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.db.models import Q, QuerySet

from apps.catalog.models import Product


def apply_fulltext_search(queryset: QuerySet[Product], query_text: str) -> QuerySet[Product]:
    clean_query = query_text.strip()
    if not clean_query:
        return queryset

    vector = (
        SearchVector("name", weight="A", config="russian")
        + SearchVector("category__name", weight="B", config="russian")
        + SearchVector("description", weight="C", config="russian")
    )
    search_query = SearchQuery(clean_query, config="russian", search_type="websearch")

    return (
        queryset.annotate(fts_rank=SearchRank(vector, search_query))
        .filter(
            Q(fts_rank__gt=0.0)
            | Q(name__icontains=clean_query)
            | Q(description__icontains=clean_query)
        )
        .order_by("-fts_rank", "-created_at")
    )