"""Declarative schemas for Foyertech Service and Industry collection documents."""

from typing import Any

from foyertech_cms.schemas.base import (
    array_field,
    cta_fields,
    group_field,
    hex_color_field,
    media_field,
    tab_def,
    text_field,
    textarea_field,
)

SERVICE_SCHEMA: dict[str, Any] = {
    "slug": "service",
    "title": "Service Page",
    "tabs": [
        tab_def(
            "heroTheme",
            "Hero & Theme",
            "Per-service accent colors and top hero section.",
            [
                group_field(
                    "theme",
                    "Accent Color Theme",
                    [
                        hex_color_field("accent", "Primary Accent (#RRGGBB)"),
                        hex_color_field("accentHover", "Hover Accent (#RRGGBB)"),
                    ],
                ),
                group_field(
                    "hero",
                    "Hero Section",
                    [
                        text_field("headline", "Headline Prefix", max_length=60),
                        text_field(
                            "headlineHighlight", "Headline Accent Suffix", max_length=55
                        ),
                        textarea_field("subheadline", "Lead Subheadline", max_length=200),
                        textarea_field(
                            "description", "Supporting Paragraph", max_length=280
                        ),
                        cta_fields("primaryCta", "Primary CTA Button"),
                        cta_fields("secondaryCta", "Secondary CTA Button"),
                        media_field("heroImage", "Hero Image"),
                        text_field("heroImageAlt", "Hero Image Alt Text", max_length=140),
                    ],
                ),
            ],
            nested=False,
        ),
        tab_def(
            "capabilities",
            "Capabilities",
            "Six specialized capability / discipline cards.",
            [
                text_field("headline", "Section Headline", max_length=65),
                text_field("headlineHighlight", "Headline Accent Suffix", max_length=55),
                textarea_field("subheadline", "Section Intro Copy", max_length=240),
                array_field(
                    "items",
                    "Capability Cards",
                    [
                        text_field("title", "Card Title", required=True, max_length=60),
                        textarea_field(
                            "description",
                            "Card Description",
                            required=True,
                            max_length=280,
                        ),
                        array_field(
                            "bullets",
                            "Capability Bullets",
                            [
                                text_field(
                                    "text", "Bullet Text", required=True, max_length=130
                                )
                            ],
                            min_rows=2,
                            max_rows=6,
                        ),
                        textarea_field(
                            "businessValue",
                            "Business Outcome Line",
                            required=True,
                            max_length=160,
                        ),
                    ],
                    min_rows=3,
                    max_rows=6,
                ),
            ],
        ),
        tab_def(
            "process",
            "Process / Lifecycle",
            "Four numbered workflow or delivery methodology stages.",
            [
                text_field("headline", "Section Headline", max_length=60),
                text_field("headlineHighlight", "Headline Accent Suffix", max_length=55),
                textarea_field("subheadline", "Section Intro Copy", max_length=240),
                array_field(
                    "steps",
                    "Stages / Steps",
                    [
                        text_field("title", "Stage Title", required=True, max_length=50),
                        text_field(
                            "deliverable", "Deliverable Label (Optional)", max_length=65
                        ),
                        textarea_field(
                            "description",
                            "Stage Description",
                            required=True,
                            max_length=260,
                        ),
                        array_field(
                            "points",
                            "Practices / Connected Systems",
                            [
                                text_field(
                                    "label", "Item Label", required=True, max_length=45
                                )
                            ],
                            min_rows=1,
                            max_rows=5,
                        ),
                    ],
                    min_rows=3,
                    max_rows=6,
                ),
            ],
        ),
        tab_def(
            "framework",
            "Framework & Standards",
            "Four pillars (Governance, Engineering Standards, Qintra Platform, SaaS Architecture, Lakehouse, or Transformation Pillars).",
            [
                text_field("headline", "Section Headline", max_length=60),
                text_field("headlineHighlight", "Headline Accent Suffix", max_length=55),
                textarea_field("subheadline", "Section Intro Copy", max_length=240),
                array_field(
                    "pillars",
                    "Pillars / Features",
                    [
                        text_field("title", "Pillar Title", required=True, max_length=50),
                        textarea_field(
                            "description",
                            "Pillar Description",
                            required=True,
                            max_length=240,
                        ),
                        array_field(
                            "focusAreas",
                            "Focus Areas (Optional — IT Consulting)",
                            [
                                text_field(
                                    "label", "Focus Area", required=True, max_length=45
                                )
                            ],
                            max_rows=5,
                        ),
                    ],
                    min_rows=2,
                    max_rows=6,
                ),
                group_field(
                    "callout",
                    "Optional Bottom Callout Bar (Used on Software Testing for Qintra)",
                    [
                        text_field("text", "Callout Copy", max_length=160),
                        text_field("ctaLabel", "Button Label", max_length=36),
                        text_field("ctaHref", "Button URL", max_length=255),
                    ],
                    callout_triplet=True,
                ),
            ],
        ),
        tab_def(
            "faq",
            "FAQs",
            "Technical and commercial FAQ accordion.",
            [
                text_field("headline", "Section Headline", max_length=60),
                text_field("headlineHighlight", "Headline Accent Suffix", max_length=55),
                textarea_field("subheadline", "Left Column Intro", max_length=220),
                array_field(
                    "items",
                    "FAQ Items",
                    [
                        text_field("question", "Question", required=True, max_length=140),
                        textarea_field("answer", "Answer", required=True, max_length=500),
                    ],
                    min_rows=1,
                    max_rows=10,
                ),
            ],
        ),
        tab_def(
            "ctaBanner",
            "CTA Banner",
            "Bottom consultation call-to-action banner.",
            [
                text_field("headline", "Banner Headline", max_length=60),
                text_field("headlineHighlight", "Headline Accent Suffix", max_length=55),
                textarea_field("subheadline", "Banner Copy", max_length=240),
                cta_fields("primaryCta", "Primary CTA Button"),
                group_field(
                    "secondaryCta",
                    "Secondary CTA Button",
                    [
                        text_field("label", "Button Label", max_length=36),
                        text_field(
                            "href", "Link URL Override (Optional)", max_length=255
                        ),
                    ],
                ),
            ],
        ),
        tab_def(
            "seo",
            "SEO",
            "Search engine metadata for this service page.",
            [
                text_field("title", "Meta Title", max_length=90),
                textarea_field("description", "Meta Description", max_length=220),
                text_field("primaryKeyword", "Primary Keyword", max_length=80),
                array_field(
                    "secondaryKeywords",
                    "Secondary Keywords",
                    [text_field("keyword", "Keyword", required=True, max_length=60)],
                    max_rows=12,
                ),
            ],
        ),
    ],
}


INDUSTRY_SCHEMA: dict[str, Any] = {
    "slug": "industry",
    "title": "Industry Page",
    "tabs": [
        tab_def(
            "heroTheme",
            "Hero & Theme",
            "Per-industry accent color and top hero section.",
            [
                group_field(
                    "theme",
                    "Accent Color Theme",
                    [hex_color_field("accentColor", "Primary Accent (#RRGGBB)")],
                ),
                group_field(
                    "hero",
                    "Hero Section",
                    [
                        text_field(
                            "breadcrumbLabel",
                            "Breadcrumb Current Label",
                            max_length=32,
                        ),
                        text_field("headline", "Headline Line 1", max_length=60),
                        text_field(
                            "headlineHighlight", "Headline Accent Line", max_length=55
                        ),
                        textarea_field("subheadline", "Right Column Lead", max_length=240),
                        textarea_field(
                            "description", "Supporting Paragraph", max_length=280
                        ),
                        cta_fields("primaryCta", "Primary CTA Button", label_max_length=42),
                        cta_fields(
                            "secondaryCta", "Secondary CTA Button", label_max_length=42
                        ),
                        media_field("heroImage", "Hero Image"),
                        text_field("heroImageAlt", "Hero Image Alt Text", max_length=140),
                    ],
                ),
            ],
            nested=False,
        ),
        tab_def(
            "solutions",
            "Solutions Explorer",
            "Interactive 6-tab solution explorer.",
            [
                text_field("heading", "Section Heading", max_length=85),
                textarea_field("lead", "Section Intro Copy", max_length=240),
                array_field(
                    "items",
                    "Solution Tabs",
                    [
                        text_field("title", "Tab Title", required=True, max_length=65),
                        text_field(
                            "headline", "Panel Headline", required=True, max_length=90
                        ),
                        textarea_field(
                            "description",
                            "Panel Description",
                            required=True,
                            max_length=280,
                        ),
                        array_field(
                            "capabilities",
                            "Key Capabilities",
                            [
                                text_field(
                                    "text",
                                    "Capability Bullet",
                                    required=True,
                                    max_length=110,
                                )
                            ],
                            min_rows=2,
                            max_rows=6,
                        ),
                        textarea_field(
                            "businessBenefits",
                            "Business Impact Line",
                            required=True,
                            max_length=180,
                        ),
                    ],
                    min_rows=3,
                    max_rows=8,
                ),
            ],
        ),
        tab_def(
            "platform",
            "Platform & Workflow",
            "Two-column platform module / operational workflow showcase.",
            [
                text_field("heading", "Section Heading", max_length=85),
                textarea_field("lead", "Section Intro Copy", max_length=240),
                array_field(
                    "modules",
                    "Modules / Workflow Stages",
                    [
                        text_field(
                            "title", "Module / Stage Title", required=True, max_length=55
                        ),
                        text_field(
                            "highlight",
                            "Key Highlight / Output",
                            required=True,
                            max_length=90,
                        ),
                        textarea_field(
                            "description",
                            "Module Description",
                            required=True,
                            max_length=220,
                        ),
                    ],
                    min_rows=4,
                    max_rows=10,
                ),
            ],
        ),
        tab_def(
            "methodology",
            "Methodology",
            "Four-stage implementation timeline.",
            [
                text_field("heading", "Section Heading", max_length=75),
                textarea_field("lead", "Section Intro Copy", max_length=220),
                array_field(
                    "stages",
                    "Implementation Stages",
                    [
                        text_field("title", "Stage Title", required=True, max_length=60),
                        textarea_field(
                            "description",
                            "Stage Description",
                            required=True,
                            max_length=240,
                        ),
                        array_field(
                            "deliverables",
                            "Deliverables",
                            [
                                text_field(
                                    "label", "Deliverable", required=True, max_length=80
                                )
                            ],
                            min_rows=1,
                            max_rows=5,
                        ),
                    ],
                    min_rows=3,
                    max_rows=6,
                ),
            ],
        ),
        tab_def(
            "faq",
            "FAQs",
            "Industry-specific FAQ accordion.",
            [
                text_field("heading", "Section Heading", max_length=80),
                textarea_field("lead", "Left Column Intro", max_length=220),
                array_field(
                    "items",
                    "FAQ Items",
                    [
                        text_field("question", "Question", required=True, max_length=140),
                        textarea_field("answer", "Answer", required=True, max_length=500),
                    ],
                    min_rows=1,
                    max_rows=12,
                ),
            ],
        ),
        tab_def(
            "ctaBanner",
            "CTA Banner",
            "Bottom consultation call-to-action banner.",
            [
                text_field("headline", "Banner Headline", max_length=80),
                text_field(
                    "headlineHighlight", "Accent Suffix (Optional)", max_length=55
                ),
                textarea_field("description", "Banner Copy", max_length=260),
                cta_fields("primaryCta", "Primary CTA Button", label_max_length=42),
                cta_fields("secondaryCta", "Secondary CTA Button", label_max_length=42),
            ],
        ),
        tab_def(
            "seo",
            "SEO",
            "Search engine metadata for this industry page.",
            [
                text_field("title", "Meta Title", max_length=90),
                textarea_field("description", "Meta Description", max_length=220),
                text_field("primaryKeyword", "Primary Keyword", max_length=80),
                array_field(
                    "secondaryKeywords",
                    "Secondary Keywords",
                    [text_field("keyword", "Keyword", required=True, max_length=60)],
                    max_rows=12,
                ),
            ],
        ),
    ],
}
