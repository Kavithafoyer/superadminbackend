"""Referential integrity lookup across all PegattoMedia consumers."""

from django.db.models import Q

from pegatto_cms.models import (
    PegattoAuthor,
    PegattoLandingPage,
    PegattoMedia,
    PegattoPost,
    PegattoProductDemo,
)


def find_referencing_documents(media: PegattoMedia) -> list[dict]:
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

    return refs
