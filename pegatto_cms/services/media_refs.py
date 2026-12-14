"""Referential integrity lookup across all PegattoMedia consumers."""

from typing import Any

from django.db.models import Q

from pegatto_cms.models import (
    PegattoAuthor,
    PegattoLandingPage,
    PegattoMedia,
    PegattoPage,
    PegattoPost,
    PegattoProductDemo,
    PegattoProductPage,
)
from pegatto_cms.schemas import PRODUCT_PAGE_SCHEMA, get_page_schema
from pegatto_cms.services.media_resolver import (
    collect_media_ids,
    scrub_media_id_from_content,
)


def _iter_schema_consumers():
    for page in (
        PegattoPage.objects.all()
        .only("id", "slug", "title", "content")
        .order_by("id")
    ):
        try:
            schema = get_page_schema(page.slug)
        except KeyError:
            continue
        yield (
            page,
            schema,
            "page",
            ["pegatto:pages", f"pegatto:page:{page.slug}"],
        )

    for product in (
        PegattoProductPage.objects.all()
        .only("id", "slug", "title", "content")
        .order_by("display_order", "id")
    ):
        yield (
            product,
            PRODUCT_PAGE_SCHEMA,
            "product_page",
            ["pegatto:products", f"pegatto:product:{product.slug}"],
        )


def find_referencing_documents(media: PegattoMedia) -> list[dict[str, Any]]:
    """Return referencing CMS documents and cache tags for a PegattoMedia item."""
    if media is None or media.pk is None:
        return []

    refs: list[dict] = []
    seen: set[tuple[str, int]] = set()

    def _add_ref(
        doc_type: str,
        doc_id: int,
        slug: str | None,
        title: str,
        tags: list[str],
    ) -> None:
        key = (doc_type, doc_id)
        if key in seen:
            return
        seen.add(key)
        refs.append(
            {
                "type": doc_type,
                "id": doc_id,
                "slug": slug,
                "title": title,
                "tags": tags,
            }
        )

    for author in PegattoAuthor.objects.filter(avatar=media).order_by("id"):
        _add_ref(
            doc_type="author",
            doc_id=author.id,
            slug=None,
            title=author.name,
            tags=["pegatto:posts"],
        )

    for post in (
        PegattoPost.objects.filter(Q(featured_image=media) | Q(meta_image=media))
        .distinct()
        .order_by("id")
    ):
        _add_ref(
            doc_type="post",
            doc_id=post.id,
            slug=post.slug,
            title=post.title,
            tags=["pegatto:posts", f"pegatto:post:{post.slug}"],
        )

    inline_query = Q()
    r2_key = (media.r2_key or "").strip()
    url = (media.url or "").strip()
    if r2_key:
        inline_query |= Q(content_html__contains=r2_key)
    if url:
        inline_query |= Q(content_html__contains=url)

    if inline_query:
        for post in PegattoPost.objects.filter(inline_query).distinct().order_by("id"):
            _add_ref(
                doc_type="post_inline",
                doc_id=post.id,
                slug=post.slug,
                title=post.title,
                tags=["pegatto:posts", f"pegatto:post:{post.slug}"],
            )

    for lp in (
        PegattoLandingPage.objects.filter(
            Q(hero_image=media)
            | Q(inside_image=media)
            | Q(roles_image=media)
            | Q(meta_image=media)
        )
        .distinct()
        .order_by("id")
    ):
        _add_ref(
            doc_type="landing_page",
            doc_id=lp.id,
            slug=lp.slug,
            title=lp.title,
            tags=[
                f"pegatto:landing-pages:{lp.industry}",
                f"pegatto:landing-page:{lp.industry}:{lp.slug}",
            ],
        )

    for demo in (
        PegattoProductDemo.objects.filter(Q(video=media) | Q(custom_thumbnail=media))
        .distinct()
        .order_by("id")
    ):
        _add_ref(
            doc_type="product_demo",
            doc_id=demo.id,
            slug=demo.slug,
            title=demo.title,
            tags=["pegatto:product-demos"],
        )

    for doc, schema, doc_type, tags in _iter_schema_consumers():
        if media.id in collect_media_ids(schema, doc.content or {}):
            _add_ref(
                doc_type=doc_type,
                doc_id=doc.id,
                slug=doc.slug,
                title=doc.title,
                tags=tags,
            )

    return refs


def scrub_media_references(media_id: int) -> list[str]:
    """Scrub `media_id` from schema-backed page/product JSON content and return tags."""
    if not isinstance(media_id, int) or isinstance(media_id, bool):
        return []

    tags: list[str] = []
    for doc, schema, _doc_type, doc_tags in _iter_schema_consumers():
        updated_content, changed = scrub_media_id_from_content(
            schema, doc.content or {}, media_id
        )
        if changed:
            doc.content = updated_content
            doc.save(update_fields=["content", "updated_at"])
            tags.extend(doc_tags)

    return list(dict.fromkeys(tags))
