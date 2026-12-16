"""Declarative schema for PegattoProductPage aligned with IndustryConfig."""

from typing import Any

from pegatto_cms.schemas.base import (
    array_field,
    cta_fields,
    group_field,
    hex_color_field,
    media_field,
    tab_def,
    text_field,
    textarea_field,
)


def _icon_text_array(
    name: str,
    label: str,
    *,
    min_rows: int = 1,
    max_rows: int = 20,
    item_label: str = "Item",
) -> dict[str, Any]:
    return array_field(
        name,
        label,
        [
            text_field("text", "Text", required=True, max_length=300),
            text_field("icon", "Lucide Icon Name", max_length=80),
        ],
        min_rows=min_rows,
        max_rows=max_rows,
        item_label=item_label,
    )


def _plain_text_array(
    name: str,
    label: str,
    item_field_label: str,
    *,
    min_rows: int = 1,
    max_rows: int = 20,
    item_label: str = "Item",
) -> dict[str, Any]:
    return array_field(
        name,
        label,
        [text_field("text", item_field_label, required=True, max_length=300)],
        min_rows=min_rows,
        max_rows=max_rows,
        item_label=item_label,
    )


PRODUCT_PAGE_SCHEMA: dict[str, Any] = {
    "slug": "product-page",
    "title": "Product Overview Page",
    "tabs": [
        tab_def(
            "themeMeta",
            "Theme & SEO",
            "SEO metadata and per-product accent/wave theme colors.",
            [
                group_field(
                    "metadata",
                    "SEO Metadata",
                    [
                        text_field("title", "Meta Title", max_length=200),
                        textarea_field(
                            "description", "Meta Description", max_length=500, rows=3
                        ),
                        text_field("primaryKeyword", "Primary Keyword", max_length=120),
                        media_field("ogImage", "Open Graph Image", accept="image"),
                    ],
                ),
                group_field(
                    "theme",
                    "Product Accent Theme",
                    [
                        hex_color_field("accentColor", "Accent Color (#RRGGBB)"),
                        text_field(
                            "accentGlow",
                            "Accent Glow CSS",
                            max_length=100,
                            hint="e.g. rgba(202,251,1,0.15)",
                        ),
                        hex_color_field("blobColor1", "Wave Blob Color 1 (#RRGGBB)"),
                        hex_color_field("blobColor2", "Wave Blob Color 2 (#RRGGBB)"),
                        hex_color_field("blobColor3", "Wave Blob Color 3 (#RRGGBB)"),
                    ],
                ),
            ],
            nested=False,
        ),
        tab_def(
            "hero",
            "Hero",
            "Top hero copy and CTAs (hero demo video and poster live in Product Demos).",
            [
                text_field("badge", "Hero Badge", max_length=120),
                text_field("title", "Headline", max_length=200),
                text_field("titleHighlight", "Headline Highlight", max_length=200),
                textarea_field("description", "Description", max_length=1200),
                cta_fields("primaryCta", "Primary CTA Button"),
                cta_fields("secondaryCta", "Secondary CTA Button"),
            ],
        ),
        tab_def(
            "intro",
            "Introduction & Sectors",
            "Product introduction, visual overview, pipeline summary, and target sectors.",
            [
                text_field("badge", "Section Badge", max_length=120),
                text_field("headline", "Headline", max_length=200),
                text_field("headlineHighlight", "Headline Highlight", max_length=200),
                text_field("headlineLine1", "Headline Line 1", max_length=200),
                text_field("headlineLine2", "Headline Line 2", max_length=200),
                text_field("highlightLine1", "Highlight Line 1", max_length=200),
                text_field("highlightLine2", "Highlight Line 2", max_length=200),
                media_field("image", "Intro Visual Image", accept="image"),
                textarea_field("description", "Description", max_length=1500, rows=4),
                textarea_field("pipelineFlow", "Pipeline Flow Text", max_length=600, rows=2),
                textarea_field("flowSummary", "Flow Summary", max_length=600, rows=2),
                text_field("sectorsLine1", "Sectors Headline Line 1", max_length=200),
                text_field("sectorsLine2", "Sectors Headline Line 2", max_length=200),
                textarea_field(
                    "sectorsDescription", "Sectors Description", max_length=600
                ),
                array_field(
                    "sectors",
                    "Target Sectors",
                    [
                        text_field("title", "Sector Title", required=True, max_length=200),
                        textarea_field(
                            "desc", "Sector Description", required=True, max_length=800
                        ),
                        media_field("image", "Sector Image", accept="image"),
                        text_field("icon", "Lucide Icon Name", max_length=80),
                    ],
                    min_rows=1,
                    max_rows=12,
                    item_label="Sector",
                ),
            ],
        ),
        tab_def(
            "lifecycle",
            "Lifecycle Stages",
            "End-to-end operational lifecycle stages and deliverables.",
            [
                text_field("badge", "Section Badge", max_length=120),
                text_field("title", "Headline", max_length=200),
                text_field("titleHighlight", "Headline Highlight", max_length=200),
                textarea_field("description", "Description", max_length=1200),
                textarea_field("pipelineFlow", "Pipeline Flow Text", max_length=600, rows=2),
                textarea_field("flowSummary", "Flow Summary", max_length=600, rows=2),
                array_field(
                    "stages",
                    "Lifecycle Stages",
                    [
                        text_field("title", "Stage Title", required=True, max_length=200),
                        textarea_field(
                            "desc", "Stage Description", required=True, max_length=800
                        ),
                        hex_color_field("bg", "Card Background (#RRGGBB)"),
                        hex_color_field("accent", "Accent Color (#RRGGBB)"),
                        media_field("iconImage", "Stage Icon Image", accept="image"),
                        media_field(
                            "fallbackImage", "Fallback Icon Image", accept="image"
                        ),
                        _plain_text_array(
                            "items",
                            "Stage Capabilities",
                            "Capability",
                            min_rows=1,
                            max_rows=12,
                            item_label="Capability",
                        ),
                    ],
                    min_rows=1,
                    max_rows=8,
                    item_label="Stage",
                ),
            ],
        ),
        tab_def(
            "features",
            "Core Features",
            "Feature clusters with visuals and icon-annotated capability lists.",
            [
                text_field("badge", "Section Badge", max_length=120),
                text_field("title", "Headline", max_length=200),
                text_field("titleHighlight", "Headline Highlight", max_length=200),
                textarea_field("description", "Description", max_length=1200),
                array_field(
                    "clusters",
                    "Feature Clusters",
                    [
                        text_field("id", "Cluster ID", required=True, max_length=64),
                        text_field("badge", "Cluster Badge", max_length=160),
                        text_field("title", "Cluster Title", required=True, max_length=250),
                        textarea_field(
                            "desc", "Cluster Description", required=True, max_length=1000
                        ),
                        media_field("image", "Cluster Image", accept="image"),
                        text_field("imageAlt", "Cluster Image Alt Text", max_length=255),
                        _icon_text_array(
                            "items",
                            "Cluster Capabilities",
                            min_rows=1,
                            max_rows=20,
                            item_label="Capability",
                        ),
                    ],
                    min_rows=1,
                    max_rows=12,
                    item_label="Cluster",
                ),
            ],
        ),
        tab_def(
            "portals",
            "Portals & Experiences",
            "Role-based portals, self-service dashboards, and dedicated collaboration views.",
            [
                text_field("badge", "Section Badge", max_length=120),
                array_field(
                    "portals",
                    "Portals",
                    [
                        text_field("eyebrow", "Eyebrow Label", max_length=120),
                        text_field("title", "Portal Title", required=True, max_length=250),
                        textarea_field(
                            "desc", "Portal Description", required=True, max_length=1000
                        ),
                        _plain_text_array(
                            "bullets",
                            "Portal Capabilities",
                            "Bullet",
                            min_rows=1,
                            max_rows=20,
                            item_label="Bullet",
                        ),
                        media_field("image", "Portal Visual", accept="image"),
                        text_field("imageAlt", "Portal Image Alt Text", max_length=255),
                    ],
                    min_rows=1,
                    max_rows=10,
                    item_label="Portal",
                ),
            ],
        ),
        tab_def(
            "operations",
            "Operations Modules",
            "Day-to-day operational modules and workflow checklists.",
            [
                text_field("badge", "Section Badge", max_length=120),
                text_field("title", "Headline", max_length=200),
                text_field("titleHighlight", "Headline Highlight", max_length=200),
                textarea_field("description", "Description", max_length=1200),
                array_field(
                    "modules",
                    "Operation Modules",
                    [
                        text_field("id", "Module ID", required=True, max_length=64),
                        text_field("badge", "Module Badge", max_length=120),
                        text_field("title", "Module Title", required=True, max_length=200),
                        text_field("subtitle", "Module Subtitle", max_length=250),
                        media_field("image", "Module Image", accept="image"),
                        text_field("imageAlt", "Module Image Alt Text", max_length=255),
                        _plain_text_array(
                            "items",
                            "Module Features",
                            "Feature",
                            min_rows=1,
                            max_rows=25,
                            item_label="Feature",
                        ),
                    ],
                    min_rows=1,
                    max_rows=10,
                    item_label="Module",
                ),
            ],
        ),
        tab_def(
            "analytics",
            "Engagement & Analytics",
            "Omnichannel/integration workflows paired with real-time intelligence dashboards.",
            [
                text_field("badge", "Section Badge", max_length=120),
                text_field("title", "Headline", max_length=200),
                text_field("titleHighlight", "Headline Highlight", max_length=200),
                textarea_field("description", "Description", max_length=1200),
                text_field("commBadge", "Communication/Integration Badge", max_length=120),
                text_field("commTitle", "Communication/Integration Title", max_length=200),
                textarea_field(
                    "commDesc", "Communication/Integration Description", max_length=1200
                ),
                _icon_text_array(
                    "commItems",
                    "Communication/Integration Items",
                    min_rows=0,
                    max_rows=20,
                    item_label="Item",
                ),
                media_field(
                    "commImage", "Communication/Integration Image", accept="image"
                ),
                text_field("analyticsBadge", "Analytics Badge", max_length=120),
                text_field("analyticsTitle", "Analytics Title", max_length=200),
                textarea_field(
                    "analyticsDesc", "Analytics Description", max_length=1200
                ),
                _icon_text_array(
                    "analyticsItems",
                    "Analytics Metrics",
                    min_rows=1,
                    max_rows=20,
                    item_label="Metric",
                ),
                media_field("analyticsImage", "Analytics Image", accept="image"),
            ],
        ),
        tab_def(
            "showcase",
            "Showcase",
            "Cross-branch, compliance, or timeline showcase highlights.",
            [
                text_field("badge", "Section Badge", max_length=160),
                text_field("title", "Headline", max_length=200),
                textarea_field("description", "Description", max_length=1200),
                _icon_text_array(
                    "features",
                    "Showcase Features",
                    min_rows=1,
                    max_rows=20,
                    item_label="Feature",
                ),
            ],
        ),
        tab_def(
            "whyPegatto",
            "Why This Product",
            "Product differentiator pillars with supporting artwork.",
            [
                text_field("badge", "Section Badge", max_length=120),
                text_field("title", "Headline", max_length=200),
                text_field("titleHighlight", "Headline Highlight", max_length=200),
                textarea_field("description", "Description", max_length=1200),
                array_field(
                    "pillars",
                    "Value Pillars",
                    [
                        text_field("title", "Pillar Title", required=True, max_length=160),
                        textarea_field(
                            "desc", "Pillar Description", required=True, max_length=800
                        ),
                        media_field("image", "Pillar Image", accept="image"),
                    ],
                    min_rows=1,
                    max_rows=10,
                    item_label="Pillar",
                ),
            ],
        ),
        tab_def(
            "implementation",
            "Implementation & Support",
            "Structured onboarding, migration, and rollout steps.",
            [
                text_field("badge", "Section Badge", max_length=120),
                text_field("title", "Headline", max_length=250),
                textarea_field("description", "Description", max_length=1200),
                _plain_text_array(
                    "steps",
                    "Implementation Steps",
                    "Step",
                    min_rows=1,
                    max_rows=12,
                    item_label="Step",
                ),
            ],
        ),
        tab_def(
            "finalCta",
            "Final CTA",
            "Closing call-to-action banner and buttons.",
            [
                text_field("badge", "Badge Text", max_length=120),
                text_field("headline", "Headline", max_length=250),
                text_field("subheadline", "Subheadline", max_length=250),
                textarea_field("description", "Description", max_length=1200),
                text_field("tagline", "Tagline", max_length=250),
                cta_fields("primaryBtn", "Primary CTA Button"),
                cta_fields("secondaryBtn", "Secondary CTA Button"),
            ],
        ),
    ],
}
