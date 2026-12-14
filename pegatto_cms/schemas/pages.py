"""Declarative schemas for the 6 canonical Pegatto global CMS pages."""

from typing import Any

from pegatto_cms.constants import PAGE_TITLES
from pegatto_cms.schemas.base import (
    array_field,
    checkbox_field,
    cta_fields,
    group_field,
    hex_color_field,
    media_field,
    number_field,
    select_field,
    tab_def,
    text_field,
    textarea_field,
)


def _text_item_array(
    name: str,
    label: str,
    item_field_label: str,
    *,
    min_rows: int = 1,
    max_rows: int = 12,
    max_length: int = 1200,
    multiline: bool = False,
    item_label: str = "Item",
    hint: str = "",
) -> dict[str, Any]:
    child = (
        textarea_field(
            "text", item_field_label, required=True, max_length=max_length
        )
        if multiline
        else text_field("text", item_field_label, required=True, max_length=max_length)
    )
    return array_field(
        name,
        label,
        [child],
        min_rows=min_rows,
        max_rows=max_rows,
        item_label=item_label,
        hint=hint,
    )


def _seo_tab(page_label: str) -> dict[str, Any]:
    return tab_def(
        "seo",
        "SEO",
        f"Search engine and social sharing metadata for {page_label}.",
        [
            text_field("title", "Meta Title", max_length=200),
            textarea_field("description", "Meta Description", max_length=500, rows=3),
            text_field("primaryKeyword", "Primary Keyword", max_length=120),
            media_field("ogImage", "Open Graph Image", accept="image"),
        ],
    )


HOME_PAGE_SCHEMA: dict[str, Any] = {
    "slug": "home-page",
    "title": PAGE_TITLES["home-page"],
    "tabs": [
        tab_def(
            "hero",
            "Hero",
            "Top homepage hero headline, subtitle, CTA buttons, background video, and poster image.",
            [
                text_field("headlinePrefix", "Headline Prefix", max_length=200),
                text_field("headlineAccent", "Headline Accent Line", max_length=200),
                textarea_field("subtitle", "Subtitle", max_length=1200),
                cta_fields("primaryCta", "Primary CTA Button"),
                cta_fields("secondaryCta", "Secondary CTA Button"),
                media_field("video", "Background Video", accept="video"),
                media_field("poster", "Video Poster Image", accept="image"),
            ],
        ),
        tab_def(
            "extensions",
            "Extensions Spotlight",
            "Pinned extension deck section with copy, CTA, background video, and extension cards.",
            [
                text_field("eyebrow", "Eyebrow Label", max_length=120),
                text_field("headline", "Section Headline", max_length=200),
                textarea_field("description", "Section Description", max_length=1200),
                cta_fields("cta", "Section CTA Button"),
                media_field("backgroundVideo", "Background Video", accept="video"),
                array_field(
                    "items",
                    "Extension Cards",
                    [
                        text_field("name", "Extension Name", required=True, max_length=120),
                        text_field("group", "Group Label", required=True, max_length=80),
                        textarea_field(
                            "description", "Short Summary", required=True, max_length=600
                        ),
                        textarea_field("detail", "Highlight Heading", max_length=600),
                        textarea_field("details", "Detailed Copy", max_length=1200, rows=4),
                        text_field(
                            "icon",
                            "Lucide Icon Name",
                            max_length=80,
                            hint="e.g. UsersRound, Send, Gauge",
                        ),
                        text_field(
                            "color",
                            "Accent Token",
                            max_length=40,
                            hint="e.g. mint, gold, blue, lavender, peach",
                        ),
                    ],
                    min_rows=1,
                    max_rows=16,
                    item_label="Extension",
                ),
            ],
        ),
        tab_def(
            "howItWorks",
            "How It Works",
            "Horizontal timeline section showing how organizations start and scale on Pegatto.",
            [
                text_field("eyebrow", "Eyebrow Label", max_length=120),
                text_field("headline", "Headline", max_length=200),
                text_field("headlineAccent", "Headline Accent", max_length=200),
                textarea_field("description", "Description", max_length=1200),
                array_field(
                    "steps",
                    "Timeline Steps",
                    [
                        text_field("number", "Step Number", required=True, max_length=20),
                        text_field("title", "Step Title", required=True, max_length=200),
                        textarea_field(
                            "description", "Step Description", required=True, max_length=800
                        ),
                        text_field("icon", "Lucide Icon Name", max_length=80),
                    ],
                    min_rows=1,
                    max_rows=8,
                    item_label="Step",
                ),
            ],
        ),
        tab_def(
            "core",
            "Pegatto Core",
            "Core platform foundation pills, copy, CTA, and feature walkthrough video.",
            [
                text_field("eyebrow", "Eyebrow Label", max_length=120),
                text_field("headline", "Headline", max_length=200),
                textarea_field("description", "Description", max_length=1200),
                cta_fields("cta", "Section CTA Button"),
                media_field("video", "Core Feature Video", accept="video"),
                array_field(
                    "features",
                    "Core Capability Pills",
                    [
                        text_field("title", "Capability Title", required=True, max_length=200),
                        text_field("icon", "Lucide Icon Name", max_length=80),
                    ],
                    min_rows=1,
                    max_rows=16,
                    item_label="Core Feature",
                ),
            ],
        ),
        tab_def(
            "extensionStore",
            "Extension Store",
            "Extension Store showcase window and popular extensions grid.",
            [
                text_field("eyebrow", "Eyebrow Label", max_length=120),
                text_field("headline", "Headline", max_length=200),
                text_field("headlineAccent", "Headline Accent", max_length=200),
                textarea_field("description", "Description", max_length=1200),
                cta_fields("cta", "Section CTA Button"),
                text_field("windowTitle", "Store Window Title", max_length=120),
                text_field("windowSubtitle", "Store Window Subtitle", max_length=160),
                array_field(
                    "popularExtensions",
                    "Popular Extensions",
                    [
                        text_field("name", "Extension Name", required=True, max_length=120),
                        textarea_field("copy", "Short Copy", required=True, max_length=600),
                        text_field("icon", "Lucide Icon Name", max_length=80),
                        text_field("href", "Target Link", max_length=255),
                    ],
                    min_rows=1,
                    max_rows=16,
                    item_label="Extension",
                ),
            ],
        ),
        tab_def(
            "aiAutomation",
            "AI & Automation",
            "Pegatto AI intelligence overview, background video, and capabilities checklist.",
            [
                text_field("eyebrow", "Eyebrow Label", max_length=120),
                text_field("headline", "Headline", max_length=200),
                text_field("headlineAccent", "Headline Accent", max_length=200),
                textarea_field("description", "Description", max_length=1200),
                text_field("subheading", "Subheading", max_length=200),
                cta_fields("cta", "Section CTA Button"),
                media_field("backgroundVideo", "Background Video", accept="video"),
                _text_item_array(
                    "capabilities",
                    "AI Capabilities",
                    "Capability",
                    min_rows=1,
                    max_rows=16,
                    max_length=300,
                    item_label="Capability",
                ),
            ],
        ),
        tab_def(
            "connectedBusiness",
            "Connected Business",
            "Unified ecosystem section and interactive flow-map nodes.",
            [
                text_field("eyebrow", "Eyebrow Label", max_length=120),
                text_field("headline", "Headline", max_length=200),
                text_field("headlineAccent", "Headline Accent", max_length=200),
                textarea_field("description", "Description", max_length=1200),
                text_field("pillText", "Badge Pill Text", max_length=250),
                array_field(
                    "nodes",
                    "Flow Map Nodes",
                    [
                        text_field("label", "Node Label", required=True, max_length=100),
                        number_field(
                            "x",
                            "X Position (%)",
                            required=True,
                            min_value=0,
                            max_value=100,
                        ),
                        number_field(
                            "y",
                            "Y Position (%)",
                            required=True,
                            min_value=0,
                            max_value=100,
                        ),
                        checkbox_field("primary", "Primary Highlight", default=False),
                    ],
                    min_rows=1,
                    max_rows=20,
                    item_label="Node",
                ),
            ],
        ),
        tab_def(
            "industries",
            "Industries",
            "Industries bento grid section on the homepage.",
            [
                text_field("eyebrow", "Eyebrow Label", max_length=120),
                text_field("headline", "Headline", max_length=200),
                text_field("headlineAccent", "Headline Accent", max_length=200),
                textarea_field("description", "Description", max_length=1200),
                array_field(
                    "items",
                    "Industry Cards",
                    [
                        text_field("title", "Industry Title", required=True, max_length=120),
                        textarea_field("copy", "Summary Copy", required=True, max_length=600),
                    ],
                    min_rows=1,
                    max_rows=10,
                    item_label="Industry",
                ),
            ],
        ),
        tab_def(
            "whyPegatto",
            "Why Pegatto",
            "Why Pegatto value pillars list.",
            [
                text_field("eyebrow", "Eyebrow Label", max_length=120),
                text_field("headline", "Headline", max_length=200),
                text_field("headlineAccent", "Headline Accent", max_length=200),
                textarea_field("description", "Description", max_length=1200),
                array_field(
                    "pillars",
                    "Value Pillars",
                    [
                        text_field("title", "Pillar Title", required=True, max_length=120),
                        textarea_field("copy", "Pillar Copy", required=True, max_length=600),
                    ],
                    min_rows=1,
                    max_rows=10,
                    item_label="Pillar",
                ),
            ],
        ),
        tab_def(
            "pricing",
            "Pricing & Plans",
            "Modular pricing and deployment tiers.",
            [
                text_field("headline", "Headline", max_length=200),
                text_field("headlineAccent", "Headline Accent", max_length=200),
                array_field(
                    "tiers",
                    "Pricing Tiers",
                    [
                        text_field("eyebrow", "Tier Eyebrow", required=True, max_length=120),
                        text_field("title", "Tier Title", required=True, max_length=200),
                        textarea_field(
                            "description", "Tier Description", required=True, max_length=800
                        ),
                        text_field("featuresTitle", "Features Heading", max_length=150),
                        _text_item_array(
                            "features",
                            "Features List",
                            "Feature",
                            min_rows=1,
                            max_rows=20,
                            max_length=200,
                            item_label="Feature",
                        ),
                        text_field("buttonText", "CTA Button Text", max_length=80),
                        checkbox_field(
                            "buttonPrimary", "Primary Button Style", default=False
                        ),
                        checkbox_field("popular", "Highlight as Popular", default=False),
                        text_field("popularLabel", "Popular Badge Label", max_length=80),
                        text_field("link", "CTA Link URL", max_length=255),
                    ],
                    min_rows=1,
                    max_rows=5,
                    item_label="Tier",
                ),
            ],
        ),
        tab_def(
            "finalCta",
            "Final CTA",
            "Bottom conversion banner with primary and secondary action buttons.",
            [
                text_field("headline", "Headline", max_length=250),
                textarea_field("description", "Description", max_length=1200),
                cta_fields("primaryCta", "Primary CTA Button"),
                cta_fields("secondaryCta", "Secondary CTA Button"),
            ],
        ),
        _seo_tab("the Home Page"),
    ],
}


ABOUT_PAGE_SCHEMA: dict[str, Any] = {
    "slug": "about-page",
    "title": PAGE_TITLES["about-page"],
    "tabs": [
        tab_def(
            "hero",
            "Hero",
            "Top banner headline, tagline, and introductory description.",
            [
                text_field("title", "Title", max_length=200),
                text_field("subtitle", "Subtitle", max_length=200),
                textarea_field("description", "Description", max_length=2000, rows=5),
            ],
        ),
        tab_def(
            "whoWeAre",
            "Who We Are",
            "Company identity section and narrative paragraphs.",
            [
                text_field("title", "Section Title", max_length=200),
                _text_item_array(
                    "paragraphs",
                    "Paragraphs",
                    "Paragraph",
                    min_rows=1,
                    max_rows=10,
                    max_length=2000,
                    multiline=True,
                    item_label="Paragraph",
                ),
            ],
        ),
        tab_def(
            "ourStory",
            "Our Story",
            "Origins story section, background narrative, and editorial image.",
            [
                text_field("eyebrow", "Eyebrow Label", max_length=120),
                text_field("title", "Section Title", max_length=200),
                text_field("originsLabel", "Origins Callout Label", max_length=120),
                _text_item_array(
                    "paragraphs",
                    "Story Paragraphs",
                    "Paragraph",
                    min_rows=1,
                    max_rows=12,
                    max_length=2000,
                    multiline=True,
                    item_label="Paragraph",
                ),
                media_field("image", "Story Visual Image", accept="image"),
                text_field("imageAlt", "Story Image Alt Text", max_length=255),
            ],
        ),
        tab_def(
            "capabilities",
            "Capabilities",
            "Platform capabilities bento grid and feature visual.",
            [
                text_field("eyebrow", "Eyebrow Label", max_length=120),
                text_field("title", "Section Title", max_length=200),
                textarea_field("description", "Section Description", max_length=2000, rows=4),
                text_field("visualTitle", "Visual Card Title", max_length=200),
                textarea_field(
                    "visualDescription", "Visual Card Description", max_length=1000
                ),
                media_field("visualImage", "Visual Card Image", accept="image"),
                text_field("visualImageAlt", "Visual Image Alt Text", max_length=255),
                array_field(
                    "items",
                    "Capability Items",
                    [
                        text_field("title", "Capability Title", required=True, max_length=200),
                        textarea_field(
                            "description",
                            "Capability Description",
                            required=True,
                            max_length=1000,
                        ),
                    ],
                    min_rows=1,
                    max_rows=20,
                    item_label="Capability",
                ),
            ],
        ),
        tab_def(
            "industries",
            "Industries",
            "Industry-focused Pegatto solutions overview cards.",
            [
                text_field("title", "Section Title", max_length=200),
                textarea_field("description", "Section Description", max_length=1200),
                array_field(
                    "items",
                    "Industry Cards",
                    [
                        text_field("title", "Title", required=True, max_length=200),
                        textarea_field(
                            "description", "Description", required=True, max_length=1000
                        ),
                        text_field("href", "Target Link", required=True, max_length=255),
                    ],
                    min_rows=1,
                    max_rows=12,
                    item_label="Industry",
                ),
            ],
        ),
        tab_def(
            "visionMission",
            "Vision & Mission",
            "Organization vision paragraphs and mission objectives.",
            [
                text_field("visionTitle", "Vision Title", max_length=200),
                _text_item_array(
                    "visionParagraphs",
                    "Vision Paragraphs",
                    "Paragraph",
                    min_rows=1,
                    max_rows=6,
                    max_length=2000,
                    multiline=True,
                    item_label="Paragraph",
                ),
                text_field("missionTitle", "Mission Title", max_length=200),
                textarea_field(
                    "missionDescription", "Mission Description", max_length=2000, rows=4
                ),
                _text_item_array(
                    "missionItems",
                    "Mission Objectives",
                    "Objective",
                    min_rows=1,
                    max_rows=12,
                    max_length=1000,
                    multiline=True,
                    item_label="Objective",
                ),
            ],
        ),
        tab_def(
            "whyPegatto",
            "Why Pegatto",
            "Core differentiators explaining why organizations choose Pegatto.",
            [
                text_field("title", "Section Title", max_length=200),
                array_field(
                    "items",
                    "Reasons",
                    [
                        text_field("title", "Title", required=True, max_length=200),
                        textarea_field(
                            "description", "Description", required=True, max_length=1500
                        ),
                    ],
                    min_rows=1,
                    max_rows=10,
                    item_label="Reason",
                ),
            ],
        ),
        tab_def(
            "approach",
            "Our Approach",
            "Five-stage operational transformation framework.",
            [
                text_field("title", "Section Title", max_length=200),
                text_field("subtitle", "Subtitle", max_length=300),
                array_field(
                    "items",
                    "Approach Stages",
                    [
                        text_field("title", "Stage Title", required=True, max_length=200),
                        textarea_field(
                            "description", "Description", required=True, max_length=1000
                        ),
                    ],
                    min_rows=1,
                    max_rows=10,
                    item_label="Stage",
                ),
            ],
        ),
        tab_def(
            "philosophy",
            "Philosophy",
            "Product philosophy narrative and Future of Pegatto card.",
            [
                text_field("title", "Philosophy Title", max_length=200),
                _text_item_array(
                    "paragraphs",
                    "Philosophy Paragraphs",
                    "Paragraph",
                    min_rows=1,
                    max_rows=10,
                    max_length=2000,
                    multiline=True,
                    item_label="Paragraph",
                ),
                text_field("futureTitle", "Future Card Title", max_length=200),
                textarea_field(
                    "futureDescription", "Future Card Description", max_length=2000, rows=4
                ),
                _text_item_array(
                    "futureItems",
                    "Future Outcomes",
                    "Outcome",
                    min_rows=1,
                    max_rows=10,
                    max_length=500,
                    item_label="Outcome",
                ),
            ],
        ),
        tab_def(
            "cta",
            "Final CTA",
            "Closing About page call-to-action banner and action buttons.",
            [
                text_field("title", "CTA Headline", max_length=200),
                _text_item_array(
                    "paragraphs",
                    "CTA Paragraphs",
                    "Paragraph",
                    min_rows=1,
                    max_rows=6,
                    max_length=2000,
                    multiline=True,
                    item_label="Paragraph",
                ),
                array_field(
                    "buttons",
                    "Action Buttons",
                    [
                        text_field("label", "Button Label", required=True, max_length=100),
                        text_field("href", "Link URL", required=True, max_length=255),
                    ],
                    min_rows=1,
                    max_rows=5,
                    item_label="Button",
                ),
            ],
        ),
        _seo_tab("the About Us Page"),
    ],
}


PRODUCTS_PAGE_SCHEMA: dict[str, Any] = {
    "slug": "products-page",
    "title": PAGE_TITLES["products-page"],
    "tabs": [
        tab_def(
            "hero",
            "Hero",
            "Products & Solutions Hub hero header, CTA button, and filter placeholder.",
            [
                text_field("badge", "Hero Badge", max_length=120),
                text_field("headline", "Headline", max_length=200),
                text_field("headlineAccent", "Headline Accent", max_length=200),
                textarea_field("description", "Description", max_length=1200),
                cta_fields("cta", "Hero CTA Button"),
                text_field("searchPlaceholder", "Search Placeholder", max_length=160),
            ],
        ),
        tab_def(
            "catalogTab",
            "Products Catalog",
            "Catalog cards rendered on /products with category filters, badges, tags, and theme accents.",
            [
                array_field(
                    "catalog",
                    "Product Catalog Items",
                    [
                        text_field("id", "Product Key", required=True, max_length=64),
                        text_field("name", "Product Name", required=True, max_length=120),
                        select_field(
                            "category",
                            "Category",
                            [
                                {"value": "core", "label": "Core Platform & AI"},
                                {"value": "industry", "label": "Industry Solution"},
                            ],
                            required=True,
                            default="industry",
                        ),
                        text_field(
                            "categoryLabel", "Category Label", required=True, max_length=100
                        ),
                        text_field("badge", "Badge Label", max_length=100),
                        text_field("headline", "Card Headline", required=True, max_length=250),
                        textarea_field(
                            "description",
                            "Card Description",
                            required=True,
                            max_length=1200,
                        ),
                        _text_item_array(
                            "tags",
                            "Feature Tags",
                            "Tag",
                            min_rows=0,
                            max_rows=10,
                            max_length=80,
                            item_label="Tag",
                        ),
                        text_field("href", "Product Page URL", required=True, max_length=255),
                        media_field("image", "Card Image", accept="image"),
                        text_field("imageAlt", "Card Image Alt Text", max_length=255),
                        hex_color_field("accentColor", "Accent Color (#RRGGBB)"),
                        text_field(
                            "accentGlow",
                            "Accent Glow CSS",
                            max_length=100,
                            hint="e.g. rgba(202,251,1,0.15)",
                        ),
                    ],
                    min_rows=1,
                    max_rows=16,
                    item_label="Product",
                ),
            ],
            nested=False,
        ),
        _seo_tab("the Products & Solutions Hub"),
    ],
}


PARTNERS_PAGE_SCHEMA: dict[str, Any] = {
    "slug": "partners-page",
    "title": PAGE_TITLES["partners-page"],
    "tabs": [
        tab_def(
            "hero",
            "Hero",
            "Partner Program hero headline, subtitle, primary CTA, and secondary label.",
            [
                text_field("badge", "Hero Badge", max_length=160),
                text_field("headlinePrefix", "Headline Prefix", max_length=200),
                text_field("headlineAccent", "Headline Accent", max_length=200),
                text_field("headlineSuffix", "Headline Suffix", max_length=200),
                textarea_field("subtitle", "Subtitle", max_length=1200),
                cta_fields("primaryCta", "Primary CTA Button"),
                text_field("secondaryCtaLabel", "Secondary Button Label", max_length=80),
            ],
        ),
        tab_def(
            "metrics",
            "Program Metrics",
            "Headline numbers displayed in the Partner hero bar, training summary, and earnings calculator.",
            [
                text_field("targetPartners", "Target Partners", max_length=40),
                number_field(
                    "feeSharePercent", "Fee Share (%)", min_value=0, max_value=100
                ),
                number_field("trainingHours", "Training Hours", min_value=0),
                number_field("platformsCount", "Platforms Count", min_value=1),
                number_field("registrationFeeInr", "Registration Fee (INR)", min_value=0),
            ],
        ),
        tab_def(
            "ecosystem",
            "Partnership Ecosystem",
            "Pegatto Provides vs Partners Deliver comparison and 4-stage flywheel.",
            [
                text_field("badge", "Section Badge", max_length=120),
                text_field("headline", "Headline", max_length=200),
                text_field("headlineAccent", "Headline Accent", max_length=200),
                textarea_field("description", "Description", max_length=1200),
                text_field(
                    "pegattoProvidesTitle", "Pegatto Provides Heading", max_length=120
                ),
                _text_item_array(
                    "pegattoProvides",
                    "Pegatto Provides Items",
                    "Item",
                    min_rows=1,
                    max_rows=12,
                    max_length=300,
                    item_label="Item",
                ),
                text_field(
                    "partnersDeliverTitle", "Partners Deliver Heading", max_length=120
                ),
                _text_item_array(
                    "partnersDeliver",
                    "Partners Deliver Items",
                    "Item",
                    min_rows=1,
                    max_rows=12,
                    max_length=300,
                    item_label="Item",
                ),
                array_field(
                    "flywheelSteps",
                    "Flywheel Stages",
                    [
                        text_field("badge", "Stage Badge", required=True, max_length=60),
                        text_field("title", "Stage Title", required=True, max_length=160),
                        textarea_field(
                            "desc", "Stage Description", required=True, max_length=600
                        ),
                    ],
                    min_rows=1,
                    max_rows=8,
                    item_label="Stage",
                ),
            ],
        ),
        tab_def(
            "platformsSection",
            "Platforms",
            "Industry platforms available for partner specialization and implementation.",
            [
                text_field("badge", "Section Badge", max_length=120),
                text_field("headline", "Headline", max_length=200),
                text_field("headlineAccent", "Headline Accent", max_length=200),
                textarea_field("description", "Description", max_length=1200),
                array_field(
                    "platforms",
                    "Partner Platforms",
                    [
                        text_field("id", "Platform ID", required=True, max_length=64),
                        text_field("name", "Platform Name", required=True, max_length=120),
                        text_field("subtitle", "Subtitle", required=True, max_length=200),
                        textarea_field(
                            "description", "Description", required=True, max_length=1000
                        ),
                        textarea_field(
                            "targetAudience",
                            "Target Audience",
                            required=True,
                            max_length=400,
                        ),
                        _text_item_array(
                            "keyCapabilities",
                            "Key Capabilities",
                            "Capability",
                            min_rows=1,
                            max_rows=12,
                            max_length=200,
                            item_label="Capability",
                        ),
                        textarea_field(
                            "partnerRole",
                            "Partner Implementation Scope",
                            required=True,
                            max_length=600,
                        ),
                        text_field("iconName", "Lucide Icon Name", max_length=80),
                        text_field("href", "Platform Link URL", required=True, max_length=255),
                    ],
                    min_rows=1,
                    max_rows=10,
                    item_label="Platform",
                ),
            ],
        ),
        tab_def(
            "calculatorSection",
            "Earnings Calculator",
            "Revenue share split copy and fee preset amounts (calculations remain in code).",
            [
                text_field("badge", "Section Badge", max_length=120),
                text_field("headline", "Headline", max_length=200),
                text_field("headlineAccent", "Headline Accent", max_length=200),
                text_field("headlineSuffix", "Headline Suffix", max_length=200),
                textarea_field("description", "Description", max_length=1200),
                text_field("partnerShareLabel", "Partner Share Label", max_length=120),
                textarea_field(
                    "partnerShareDesc", "Partner Share Description", max_length=600
                ),
                text_field("platformShareLabel", "Platform Share Label", max_length=120),
                textarea_field(
                    "platformShareDesc", "Platform Share Description", max_length=600
                ),
                array_field(
                    "feePresets",
                    "Fee Presets (INR)",
                    [
                        number_field(
                            "amount", "Preset Amount (INR)", required=True, min_value=0
                        )
                    ],
                    min_rows=1,
                    max_rows=8,
                    item_label="Preset",
                ),
            ],
        ),
        tab_def(
            "roadmapSection",
            "Onboarding Roadmap",
            "4-stage partner enrollment and activation journey.",
            [
                text_field("badge", "Section Badge", max_length=120),
                text_field("headline", "Headline", max_length=200),
                text_field("headlineAccent", "Headline Accent", max_length=200),
                text_field("headlineSuffix", "Headline Suffix", max_length=200),
                textarea_field("description", "Description", max_length=1200),
                array_field(
                    "steps",
                    "Roadmap Steps",
                    [
                        text_field("step", "Step Code", required=True, max_length=20),
                        text_field("title", "Title", required=True, max_length=160),
                        text_field("subtitle", "Subtitle", max_length=200),
                        textarea_field(
                            "description", "Description", required=True, max_length=800
                        ),
                        _text_item_array(
                            "deliverables",
                            "Deliverables",
                            "Deliverable",
                            min_rows=1,
                            max_rows=8,
                            max_length=250,
                            item_label="Deliverable",
                        ),
                    ],
                    min_rows=1,
                    max_rows=8,
                    item_label="Step",
                ),
            ],
        ),
        tab_def(
            "trainingSection",
            "Training Academy",
            "50-hour certification curriculum modules and official credential standards.",
            [
                text_field("badge", "Section Badge", max_length=120),
                text_field("headline", "Headline", max_length=200),
                text_field("headlineAccent", "Headline Accent", max_length=200),
                textarea_field("description", "Description", max_length=1200),
                text_field("credentialBadge", "Credential Badge", max_length=120),
                text_field("credentialTitle", "Credential Title", max_length=200),
                textarea_field(
                    "credentialDesc", "Credential Description", max_length=800
                ),
                _text_item_array(
                    "standards",
                    "Certification Standards",
                    "Standard",
                    min_rows=1,
                    max_rows=10,
                    max_length=300,
                    item_label="Standard",
                ),
                array_field(
                    "curriculum",
                    "Training Curriculum Modules",
                    [
                        number_field(
                            "moduleNo", "Module Number", required=True, min_value=1
                        ),
                        text_field("title", "Module Title", required=True, max_length=200),
                        number_field(
                            "durationHours", "Duration (Hours)", required=True, min_value=1
                        ),
                        text_field(
                            "assessmentType",
                            "Assessment Type",
                            required=True,
                            max_length=120,
                        ),
                        textarea_field(
                            "description", "Description", required=True, max_length=800
                        ),
                    ],
                    min_rows=1,
                    max_rows=12,
                    item_label="Module",
                ),
            ],
        ),
        tab_def(
            "audienceSection",
            "Partner Audience",
            "Partner eligibility profiles and key highlights.",
            [
                text_field("badge", "Section Badge", max_length=120),
                text_field("headline", "Headline", max_length=200),
                text_field("headlineAccent", "Headline Accent", max_length=200),
                textarea_field("description", "Description", max_length=1200),
                array_field(
                    "profiles",
                    "Eligibility Profiles",
                    [
                        text_field("title", "Profile Title", required=True, max_length=200),
                        textarea_field(
                            "description", "Description", required=True, max_length=800
                        ),
                        text_field("iconName", "Lucide Icon Name", max_length=80),
                        _text_item_array(
                            "highlights",
                            "Highlights",
                            "Highlight",
                            min_rows=1,
                            max_rows=8,
                            max_length=200,
                            item_label="Highlight",
                        ),
                    ],
                    min_rows=1,
                    max_rows=10,
                    item_label="Profile",
                ),
            ],
        ),
        tab_def(
            "faqSection",
            "Partner FAQ",
            "Frequently asked partner questions and answers.",
            [
                text_field("badge", "Section Badge", max_length=120),
                text_field("headline", "Headline", max_length=200),
                text_field("headlineAccent", "Headline Accent", max_length=200),
                textarea_field("description", "Description", max_length=1200),
                array_field(
                    "faqs",
                    "FAQ Items",
                    [
                        text_field("question", "Question", required=True, max_length=300),
                        textarea_field(
                            "answer", "Answer", required=True, max_length=2000, rows=4
                        ),
                        select_field(
                            "category",
                            "Category",
                            [
                                {"value": "general", "label": "General"},
                                {"value": "commercials", "label": "Commercials"},
                                {"value": "training", "label": "Training"},
                                {"value": "delivery", "label": "Delivery"},
                            ],
                            required=True,
                            default="general",
                        ),
                    ],
                    min_rows=1,
                    max_rows=20,
                    item_label="FAQ",
                ),
            ],
        ),
        tab_def(
            "ctaSection",
            "Bottom CTA",
            "Bottom partner registration call-to-action card.",
            [
                text_field("badge", "Badge Text", max_length=160),
                text_field("headline", "Headline", max_length=200),
                textarea_field("description", "Description", max_length=1200),
                cta_fields("primaryCta", "Primary CTA Button"),
                text_field("contactEmail", "Partner Contact Email", max_length=120),
                text_field("footnote", "Footnote Line", max_length=250),
            ],
        ),
        _seo_tab("the Implementation Partners Page"),
    ],
}


CONTACT_PAGE_SCHEMA: dict[str, Any] = {
    "slug": "contact-page",
    "title": PAGE_TITLES["contact-page"],
    "tabs": [
        tab_def(
            "hero",
            "Hero",
            "Contact Us hero banner and trust assurance badges.",
            [
                text_field("eyebrow", "Eyebrow Label", max_length=120),
                text_field("headlineLine1", "Headline Line 1", max_length=200),
                text_field("headlineLine2", "Headline Line 2", max_length=200),
                textarea_field("subtitle", "Subtitle", max_length=1200),
                _text_item_array(
                    "trustBadges",
                    "Trust Badges",
                    "Badge Text",
                    min_rows=0,
                    max_rows=6,
                    max_length=120,
                    item_label="Badge",
                ),
            ],
        ),
        tab_def(
            "channelsSection",
            "Channels & Guides",
            "Direct contact channels and dedicated /contact/[channel] guide profiles.",
            [
                text_field("eyebrow", "Eyebrow Label", max_length=120),
                text_field("headline", "Section Headline", max_length=200),
                textarea_field("description", "Section Description", max_length=1200),
                array_field(
                    "channels",
                    "Contact Channels",
                    [
                        text_field("id", "Channel Slug ID", required=True, max_length=64),
                        text_field("title", "Channel Title", required=True, max_length=160),
                        text_field("email", "Channel Email", required=True, max_length=160),
                        textarea_field(
                            "description", "Description", required=True, max_length=800
                        ),
                        text_field("responseTime", "Response Time", max_length=80),
                        text_field("badge", "Channel Badge", max_length=100),
                        group_field(
                            "guide",
                            "Channel Guide Configuration",
                            [
                                text_field(
                                    "name", "Guide Name", required=True, max_length=120
                                ),
                                text_field(
                                    "role", "Guide Role", required=True, max_length=160
                                ),
                                media_field("image", "Guide Portrait", accept="image"),
                                text_field("eyebrow", "Guide Eyebrow", max_length=120),
                                text_field("headline", "Guide Headline", max_length=200),
                                textarea_field(
                                    "subheadline", "Guide Subheadline", max_length=800
                                ),
                                text_field("phone", "Phone Number", max_length=60),
                                text_field("phoneSubtitle", "Phone Subtitle", max_length=200),
                                text_field("phoneHours", "Phone Hours", max_length=160),
                                textarea_field(
                                    "chatSubtitle", "Chat Subtitle", max_length=400
                                ),
                                text_field("chatHours", "Chat Hours", max_length=160),
                                textarea_field("greeting", "Greeting Message", max_length=600),
                                _text_item_array(
                                    "quickPrompts",
                                    "Quick Chat Prompts",
                                    "Prompt",
                                    min_rows=0,
                                    max_rows=8,
                                    max_length=200,
                                    item_label="Prompt",
                                ),
                            ],
                        ),
                    ],
                    min_rows=1,
                    max_rows=6,
                    item_label="Channel",
                ),
            ],
        ),
        tab_def(
            "valuesSection",
            "Company Values",
            "Core Pegatto platform value cards shown across contact and company highlights.",
            [
                array_field(
                    "values",
                    "Values",
                    [
                        text_field("number", "Number", required=True, max_length=16),
                        text_field("title", "Title", required=True, max_length=160),
                        text_field("tagline", "Tagline", required=True, max_length=200),
                        textarea_field(
                            "description", "Description", required=True, max_length=800
                        ),
                    ],
                    min_rows=1,
                    max_rows=10,
                    item_label="Value",
                ),
            ],
        ),
        tab_def(
            "statsSection",
            "Platform Stats",
            "Platform reliability and capability metrics.",
            [
                array_field(
                    "stats",
                    "Platform Stats",
                    [
                        text_field("value", "Stat Value", required=True, max_length=40),
                        text_field("label", "Stat Label", required=True, max_length=120),
                        text_field("subtext", "Subtext", required=True, max_length=300),
                    ],
                    min_rows=1,
                    max_rows=8,
                    item_label="Stat",
                ),
            ],
        ),
        _seo_tab("the Contact Us Page"),
    ],
}


SITE_SETTINGS_SCHEMA: dict[str, Any] = {
    "slug": "site-settings",
    "title": PAGE_TITLES["site-settings"],
    "tabs": [
        tab_def(
            "brand",
            "Brand & Footer",
            "Site logo, company naming, tagline, footer copy, and copyright notice (header navigation stays fixed).",
            [
                media_field("logo", "Brand Logo", accept="image"),
                text_field("companyName", "Company Display Name", max_length=120),
                text_field("legalName", "Legal Entity Name", max_length=160),
                text_field("tagline", "Brand Tagline", max_length=200),
                textarea_field("description", "Brand Description", max_length=600),
                text_field("copyright", "Copyright Line", max_length=200),
                text_field(
                    "productLineTagline", "Product Line Summary", max_length=400
                ),
            ],
        ),
        tab_def(
            "contact",
            "Contact & HQ",
            "Canonical contact details and HQ address shared across Footer and Contact pages.",
            [
                text_field("email", "Primary Email", max_length=160),
                text_field("supportEmail", "Support Email", max_length=160),
                text_field("phone", "Primary Phone", max_length=60),
                text_field("officeHours", "Office Hours", max_length=160),
                text_field("hqCity", "HQ City", max_length=100),
                text_field("hqCountry", "HQ Country", max_length=100),
                text_field("hqStatus", "HQ Status Label", max_length=120),
                textarea_field("hqAddress", "HQ Street Address", max_length=500),
                text_field("mapUrl", "Google Maps URL", max_length=255),
            ],
        ),
        tab_def(
            "social",
            "Social Links",
            "Optional social profile URLs.",
            [
                text_field("linkedin", "LinkedIn URL", max_length=255),
                text_field("youtube", "YouTube URL", max_length=255),
                text_field("facebook", "Facebook URL", max_length=255),
                text_field("instagram", "Instagram URL", max_length=255),
                text_field("x", "X (Twitter) URL", max_length=255),
            ],
        ),
        tab_def(
            "footerLinks",
            "Footer Navigation",
            "Customizable Footer navigation columns and links.",
            [
                array_field(
                    "columns",
                    "Footer Columns",
                    [
                        text_field("title", "Column Title", required=True, max_length=80),
                        array_field(
                            "links",
                            "Column Links",
                            [
                                text_field(
                                    "label", "Link Label", required=True, max_length=100
                                ),
                                text_field(
                                    "href", "Link URL", required=True, max_length=255
                                ),
                            ],
                            min_rows=1,
                            max_rows=10,
                            item_label="Link",
                        ),
                    ],
                    min_rows=1,
                    max_rows=6,
                    item_label="Column",
                ),
            ],
        ),
        tab_def(
            "seo",
            "SEO & Metadata",
            "Default sitewide SEO metadata, Open Graph image, and fallback keywords used by the root layout.",
            [
                text_field("defaultTitle", "Default Meta Title", max_length=160),
                text_field(
                    "titleTemplate",
                    "Title Template",
                    max_length=100,
                    hint="Use %s for the page title placeholder, e.g. %s | Pegatto",
                ),
                textarea_field(
                    "defaultDescription",
                    "Default Meta Description",
                    max_length=400,
                    rows=3,
                ),
                media_field("ogImage", "Default Open Graph Image", accept="image"),
                _text_item_array(
                    "keywords",
                    "Default SEO Keywords",
                    "Keyword",
                    min_rows=0,
                    max_rows=30,
                    max_length=100,
                    item_label="Keyword",
                ),
            ],
        ),
    ],
}


PAGE_SCHEMAS: dict[str, dict[str, Any]] = {
    "home-page": HOME_PAGE_SCHEMA,
    "about-page": ABOUT_PAGE_SCHEMA,
    "products-page": PRODUCTS_PAGE_SCHEMA,
    "partners-page": PARTNERS_PAGE_SCHEMA,
    "contact-page": CONTACT_PAGE_SCHEMA,
    "site-settings": SITE_SETTINGS_SCHEMA,
}
