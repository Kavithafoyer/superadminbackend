"""Declarative schemas for the 9 canonical Foyertech global CMS pages."""

from typing import Any

from foyertech_cms.constants import PAGE_TITLES
from foyertech_cms.schemas.base import (
    array_field,
    checkbox_field,
    cta_fields,
    group_field,
    hex_color_field,
    media_field,
    select_field,
    tab_def,
    text_field,
    textarea_field,
)

TECH_ICON_OPTIONS: list[dict[str, str]] = [
    {"value": "react", "label": "React.js"},
    {"value": "nextjs", "label": "Next.js"},
    {"value": "typescript", "label": "TypeScript"},
    {"value": "javascript", "label": "JavaScript"},
    {"value": "tailwind", "label": "Tailwind CSS"},
    {"value": "html5", "label": "HTML5"},
    {"value": "python", "label": "Python"},
    {"value": "fastapi", "label": "FastAPI"},
    {"value": "django", "label": "Django"},
    {"value": "nodejs", "label": "Node.js"},
    {"value": "graphql", "label": "GraphQL"},
    {"value": "api", "label": "REST APIs"},
    {"value": "aws", "label": "AWS"},
    {"value": "docker", "label": "Docker"},
    {"value": "kubernetes", "label": "Kubernetes"},
    {"value": "nginx", "label": "Nginx"},
    {"value": "cicd", "label": "CI/CD"},
    {"value": "git", "label": "Git"},
    {"value": "postgres", "label": "PostgreSQL"},
    {"value": "redis", "label": "Redis"},
    {"value": "openai", "label": "OpenAI"},
    {"value": "pytorch", "label": "PyTorch"},
    {"value": "kotlin", "label": "Kotlin"},
    {"value": "react-native", "label": "React Native"},
]


HOME_PAGE_SCHEMA: dict[str, Any] = {
    "slug": "home-page",
    "title": PAGE_TITLES["home-page"],
    "tabs": [
        tab_def(
            "hero",
            "Hero",
            "Top hero headline, calls to action, background video, and poster image.",
            [
                text_field("headline", "Headline", max_length=65),
                text_field("headlineHighlight", "Headline Highlight (Accent)", max_length=35),
                textarea_field("subtitle", "Subtitle", max_length=180),
                cta_fields("primaryCta", "Primary CTA Button"),
                cta_fields("secondaryCta", "Secondary CTA Button"),
                media_field("video", "Background Video (MP4 / WebM)"),
                media_field("poster", "Video Poster / Fallback Image"),
            ],
        ),
        tab_def(
            "companyIntro",
            "Company Intro",
            'About Foyer intro, 3 stat highlights, and 5 "Why Choose Foyer Technology" items.',
            [
                text_field("headline", "Headline", max_length=55),
                text_field("headlineHighlight", "Headline Highlight (Accent)", max_length=45),
                array_field(
                    "paragraphs",
                    "Intro Paragraphs (1–3)",
                    [textarea_field("text", "Paragraph", required=True, max_length=280)],
                    min_rows=1,
                    max_rows=3,
                ),
                text_field("closingLine", "Closing Highlight Line", max_length=110),
                cta_fields("cta", "Section CTA Button"),
                media_field("image", "Editorial Feature Image"),
                array_field(
                    "facts",
                    "Key Stat Highlights (Exact 3 Columns)",
                    [
                        text_field("value", "Stat Value", required=True, max_length=6),
                        text_field("label", "Stat Label", required=True, max_length=32),
                    ],
                    min_rows=3,
                    max_rows=3,
                ),
                text_field("advantagesTitle", "Advantages Heading", max_length=25),
                text_field("advantagesHighlight", "Advantages Heading Highlight", max_length=30),
                array_field(
                    "advantages",
                    "Why Choose Foyer Items (Exact 5 Cards)",
                    [
                        text_field("title", "Title", required=True, max_length=40),
                        textarea_field("description", "Description", required=True, max_length=160),
                    ],
                    min_rows=5,
                    max_rows=5,
                ),
            ],
        ),
        tab_def(
            "capabilities",
            "Core Capabilities",
            "Services showcase cards and section header.",
            [
                text_field("headline", "Headline", max_length=45),
                text_field("headlineHighlight", "Headline Highlight", max_length=35),
                textarea_field("subtitle", "Subtitle", max_length=260),
                cta_fields("cta", "Section CTA Button"),
                text_field("linkLabel", "Card Link Label", max_length=24),
                array_field(
                    "services",
                    "Service Cards (3–6 Cards)",
                    [
                        text_field("title", "Service Title", required=True, max_length=50),
                        textarea_field("description", "Description", required=True, max_length=170),
                        text_field("label", "Category Label", required=True, max_length=28),
                        text_field("href", "Service Page Link", required=True, max_length=255),
                        array_field(
                            "tags",
                            "Capability Tags (1–4 Tags)",
                            [text_field("tag", "Tag", required=True, max_length=28)],
                            min_rows=1,
                            max_rows=4,
                        ),
                    ],
                    min_rows=3,
                    max_rows=6,
                ),
            ],
        ),
        tab_def(
            "transformation",
            "AI Transformation",
            "AI transformation overview and capability pillars.",
            [
                text_field("headline", "Headline", max_length=40),
                text_field("headlineHighlight", "Headline Highlight", max_length=45),
                textarea_field("leadText", "Lead Text", max_length=220),
                text_field("statement", "Closing Statement", max_length=130),
                cta_fields("cta", "Section CTA Button"),
                array_field(
                    "items",
                    "Transformation Pillars (4–6 Items)",
                    [
                        text_field("title", "Title", required=True, max_length=55),
                        textarea_field("description", "Description", required=True, max_length=140),
                    ],
                    min_rows=4,
                    max_rows=6,
                ),
            ],
        ),
        tab_def(
            "products",
            "Products",
            "Featured product cards (Pegatto, Qintra) with artwork and modules.",
            [
                text_field("headline", "Headline", max_length=55),
                text_field("headlineHighlight", "Headline Highlight", max_length=35),
                textarea_field("subtitle", "Subtitle", max_length=170),
                array_field(
                    "products",
                    "Featured Products (1–4 Cards)",
                    [
                        text_field("slugId", "Product Key", required=True, max_length=24),
                        text_field("name", "Product Name", required=True, max_length=24),
                        hex_color_field("accent", "Accent Hex", required=True),
                        hex_color_field("accentHover", "Hover Hex", required=True),
                        text_field("tagline", "Tagline", required=True, max_length=75),
                        textarea_field("description", "Description", required=True, max_length=240),
                        media_field("image", "Product Visual"),
                        array_field(
                            "modules",
                            "Module Chips (2–8 Items)",
                            [text_field("label", "Module Label", required=True, max_length=36)],
                            min_rows=2,
                            max_rows=8,
                        ),
                        cta_fields("cta", "Product CTA Button"),
                    ],
                    min_rows=1,
                    max_rows=4,
                ),
            ],
        ),
        tab_def(
            "industries",
            "Industries",
            "Industry showcase cards with images and links.",
            [
                text_field("headline", "Headline", max_length=45),
                text_field("headlineHighlight", "Headline Highlight", max_length=45),
                textarea_field("subtitle", "Subtitle", max_length=220),
                cta_fields("cta", "Section CTA Button"),
                array_field(
                    "industries",
                    "Industry Cards (3–6 Cards)",
                    [
                        text_field("title", "Industry Name", required=True, max_length=40),
                        textarea_field("description", "Description", required=True, max_length=140),
                        text_field("href", "Industry Page Link", required=True, max_length=255),
                        media_field("image", "Industry Card Image"),
                    ],
                    min_rows=3,
                    max_rows=6,
                ),
            ],
        ),
        tab_def(
            "methodology",
            "Methodology",
            "5-step delivery methodology timeline (fixed 5-node desktop curve).",
            [
                text_field("eyebrow", "Eyebrow Label", max_length=30),
                text_field("headline", "Headline", max_length=40),
                text_field("headlineHighlight", "Headline Highlight", max_length=35),
                array_field(
                    "steps",
                    "Delivery Steps (Exact 5 Steps)",
                    [
                        text_field("title", "Step Title", required=True, max_length=32),
                        textarea_field(
                            "description", "Step Description", required=True, max_length=145
                        ),
                    ],
                    min_rows=5,
                    max_rows=5,
                ),
                cta_fields("cta", "Section CTA Button"),
            ],
        ),
        tab_def(
            "faqCtaSeo",
            "FAQ, CTA & SEO",
            "Frequently asked questions, final contact banner, and homepage SEO metadata.",
            [
                group_field(
                    "faq",
                    "FAQ Section",
                    [
                        text_field("headline", "Headline", max_length=35),
                        text_field("headlineHighlight", "Headline Highlight", max_length=25),
                        textarea_field("subtitle", "Subtitle", max_length=150),
                        array_field(
                            "items",
                            "Questions & Answers (1–12 Items)",
                            [
                                text_field("question", "Question", required=True, max_length=110),
                                textarea_field("answer", "Answer", required=True, max_length=550),
                            ],
                            min_rows=1,
                            max_rows=12,
                        ),
                    ],
                ),
                group_field(
                    "contactCta",
                    "Final Contact CTA",
                    [
                        text_field("headline", "Headline", max_length=45),
                        text_field("headlineHighlight", "Headline Highlight", max_length=45),
                        textarea_field("subtitle", "Subtitle", max_length=180),
                        cta_fields("cta", "CTA Button"),
                    ],
                ),
                group_field(
                    "seo",
                    "Homepage SEO Metadata",
                    [
                        text_field("metaTitle", "Meta Title", max_length=70),
                        textarea_field("metaDescription", "Meta Description", max_length=180),
                    ],
                ),
            ],
            nested=False,
        ),
    ],
}


ABOUT_PAGE_SCHEMA: dict[str, Any] = {
    "slug": "about-page",
    "title": PAGE_TITLES["about-page"],
    "tabs": [
        tab_def(
            "hero",
            "Hero",
            "Top hero headline (3 lines), subheadline, buttons, and workspace photo.",
            [
                text_field("headline", "Headline Line 1", max_length=35),
                text_field("headlineSecond", "Headline Line 2", max_length=35),
                text_field("highlight", "Headline Highlight (Accent)", max_length=40),
                textarea_field("subheadline", "Subheadline", max_length=240),
                cta_fields("primaryCta", "Primary CTA Button"),
                cta_fields("secondaryCta", "Secondary CTA Button"),
                media_field("image", "Hero Workspace Image"),
            ],
        ),
        tab_def(
            "identity",
            "Who We Are",
            "Company overview paragraphs and business-first philosophy callout card.",
            [
                text_field("headline", "Headline", max_length=40),
                text_field("headlineHighlight", "Headline Highlight (Accent)", max_length=40),
                array_field(
                    "paragraphs",
                    "Overview Paragraphs (1–3)",
                    [textarea_field("text", "Paragraph", required=True, max_length=300)],
                    min_rows=1,
                    max_rows=3,
                ),
                text_field("questionLead", "Card Lead-in Line", max_length=110),
                text_field("question", "Core Question", max_length=70),
                textarea_field("answer", "Answer Paragraph", max_length=280),
                text_field("creed", "Closing Creed Statement", max_length=140),
            ],
        ),
        tab_def(
            "visionMission",
            "Vision & Mission",
            "3-column Vision, Mission, and Purpose grid plus closing statement.",
            [
                text_field("headline", "Headline", max_length=50),
                text_field("headlineHighlight", "Headline Highlight (Accent)", max_length=40),
                array_field(
                    "pillars",
                    "Vision, Mission & Purpose (Exact 3 Columns)",
                    [
                        text_field("title", "Pillar Title", required=True, max_length=25),
                        textarea_field("statement", "Statement", required=True, max_length=280),
                    ],
                    min_rows=3,
                    max_rows=3,
                ),
                text_field("future", "Closing Future Line", max_length=130),
            ],
        ),
        tab_def(
            "leadership",
            "Leadership",
            "Founder profile, portrait photo, career milestones, and philosophy quote.",
            [
                text_field("headline", "Section Headline", max_length=40),
                text_field("headlineHighlight", "Headline Highlight (Accent)", max_length=45),
                text_field("description", "Section Subtitle", max_length=130),
                group_field(
                    "founder",
                    "Founder Profile",
                    [
                        text_field("name", "Name", max_length=40),
                        text_field("role", "Title / Designation", max_length=80),
                        media_field("image", "Founder Portrait Image"),
                        array_field(
                            "bioParagraphs",
                            "Bio Paragraphs (1–3)",
                            [textarea_field("text", "Paragraph", required=True, max_length=240)],
                            min_rows=1,
                            max_rows=3,
                        ),
                        text_field("leadershipIntro", "Positions Intro Line", max_length=90),
                        array_field(
                            "positions",
                            "Leadership Positions (1–5)",
                            [
                                text_field("role", "Role", required=True, max_length=45),
                                text_field(
                                    "organization", "Organization", required=True, max_length=50
                                ),
                                text_field("period", "Period (Optional)", max_length=24),
                                textarea_field(
                                    "description", "Summary", required=True, max_length=150
                                ),
                            ],
                            min_rows=1,
                            max_rows=5,
                        ),
                        array_field(
                            "closingParagraphs",
                            "Closing Paragraphs (1–3)",
                            [textarea_field("text", "Paragraph", required=True, max_length=240)],
                            min_rows=1,
                            max_rows=3,
                        ),
                        textarea_field("philosophyQuote", "Philosophy Quote", max_length=180),
                    ],
                ),
            ],
        ),
        tab_def(
            "differentiators",
            "Why Foyer",
            "6 core principles grid and customer promise card.",
            [
                text_field("headline", "Headline", max_length=45),
                text_field("headlineHighlight", "Headline Highlight (Accent)", max_length=45),
                text_field("description", "Subtitle", max_length=100),
                array_field(
                    "principles",
                    "Differentiator Principles (Exact 6 Cards)",
                    [
                        text_field("title", "Title", required=True, max_length=40),
                        textarea_field("description", "Description", required=True, max_length=160),
                    ],
                    min_rows=6,
                    max_rows=6,
                ),
                group_field(
                    "promise",
                    "Customer Promise Banner",
                    [
                        text_field("headline", "Promise Headline", max_length=65),
                        textarea_field("description", "Promise Description", max_length=230),
                        text_field("objective", "Closing Objective Line", max_length=120),
                    ],
                ),
            ],
        ),
        tab_def(
            "culture",
            "People & Culture",
            "Team photo, 4 culture principles (also shown on the Careers page), and Careers banner.",
            [
                text_field("headline", "Headline", max_length=40),
                text_field("headlineHighlight", "Headline Highlight (Accent)", max_length=35),
                textarea_field("description", "Intro Description", max_length=220),
                media_field("image", "Team Culture Photo"),
                array_field(
                    "principles",
                    "Culture Principles (Exact 4 — Shared with Careers Page)",
                    [
                        text_field("title", "Title", required=True, max_length=40),
                        textarea_field("description", "Description", required=True, max_length=140),
                    ],
                    min_rows=4,
                    max_rows=4,
                ),
                group_field(
                    "careers",
                    "Careers Callout Box",
                    [
                        text_field("headline", "Callout Headline", max_length=65),
                        cta_fields("cta", "Callout Button"),
                    ],
                ),
            ],
        ),
        tab_def(
            "finalCtaSeo",
            "Final CTA & SEO",
            "Bottom contact CTA section and About Us SEO metadata.",
            [
                group_field(
                    "contactCta",
                    "Bottom Contact CTA",
                    [
                        text_field("headline", "Headline", max_length=50),
                        text_field("headlineHighlight", "Headline Highlight (Accent)", max_length=30),
                        textarea_field("description", "Description", max_length=260),
                        cta_fields("primaryCta", "Primary CTA Button"),
                        cta_fields("secondaryCta", "Secondary CTA Button"),
                    ],
                ),
                group_field(
                    "seo",
                    "About Us SEO Metadata",
                    [
                        text_field("title", "Meta Title", max_length=75),
                        textarea_field("description", "Meta Description", max_length=180),
                        array_field(
                            "keywords",
                            "SEO Keywords (0–10)",
                            [text_field("keyword", "Keyword", required=True, max_length=45)],
                            max_rows=10,
                        ),
                    ],
                ),
            ],
            nested=False,
        ),
    ],
}


CAREERS_PAGE_SCHEMA: dict[str, Any] = {
    "slug": "careers-page",
    "title": PAGE_TITLES["careers-page"],
    "tabs": [
        tab_def(
            "hero",
            "Hero",
            "Top Careers hero headline, description, buttons, and team photo.",
            [
                text_field("headline", "Headline", max_length=60),
                text_field("highlight", "Headline Highlight (Accent)", max_length=40),
                textarea_field("description", "Description", max_length=260),
                text_field("primaryCtaLabel", "Primary Button Label (View Openings)", max_length=36),
                text_field("secondaryCtaLabel", "Secondary Button Label (Teams)", max_length=36),
                media_field("image", "Hero Team Image"),
            ],
        ),
        tab_def(
            "openings",
            "Open Positions",
            "Section headings and empty-state message for live HRM job posts fetched from FelixHR.",
            [
                text_field("headline", "Headline", max_length=40),
                text_field("highlight", "Headline Highlight (Accent)", max_length=35),
                textarea_field("description", "Section Subtitle", max_length=180),
                text_field(
                    "emptyMessage",
                    "Message When No Active Openings Exist",
                    max_length=120,
                ),
                text_field("applyButtonLabel", "Job Detail Apply Button Label", max_length=36),
            ],
        ),
        tab_def(
            "teamsCulture",
            "Teams & Culture",
            "Teams grid and workplace culture section (reuses the 4 culture principles from About Page).",
            [
                group_field(
                    "teams",
                    "Where You Can Work",
                    [
                        text_field("headline", "Headline", max_length=35),
                        text_field("highlight", "Headline Highlight (Accent)", max_length=30),
                        textarea_field("description", "Description", max_length=230),
                        array_field(
                            "teams",
                            "Team Names (3–9 Cards)",
                            [text_field("name", "Team Name", required=True, max_length=36)],
                            min_rows=3,
                            max_rows=9,
                        ),
                    ],
                ),
                group_field(
                    "life",
                    "How We Work Together",
                    [
                        text_field("headline", "Headline", max_length=35),
                        text_field("highlight", "Headline Highlight (Accent)", max_length=35),
                        media_field("image", "Team Culture Photo"),
                    ],
                ),
            ],
            nested=False,
        ),
        tab_def(
            "sendProfileSeo",
            "Send Profile & SEO",
            "General application email section and Careers SEO metadata.",
            [
                group_field(
                    "apply",
                    "Send Us Your Profile",
                    [
                        text_field("headline", "Headline", max_length=35),
                        text_field("highlight", "Headline Highlight (Accent)", max_length=35),
                        textarea_field("description", "Description", max_length=140),
                        text_field("email", "Careers Email Address", max_length=80),
                        text_field("buttonLabel", "Email Button Label", max_length=36),
                    ],
                ),
                group_field(
                    "seo",
                    "Careers SEO Metadata",
                    [
                        text_field("title", "Meta Title", max_length=70),
                        textarea_field("description", "Meta Description", max_length=180),
                    ],
                ),
            ],
            nested=False,
        ),
    ],
}


SERVICES_PAGE_SCHEMA: dict[str, Any] = {
    "slug": "services-page",
    "title": PAGE_TITLES["services-page"],
    "tabs": [
        tab_def(
            "hero",
            "Hero",
            "Top banner of /services.",
            [
                text_field("headlineLine1", "Headline Line 1", max_length=36),
                text_field("headlineLine2", "Headline Line 2", max_length=36),
                text_field("headlineHighlight", "Headline Accent Line", max_length=48),
                textarea_field("subheadline", "Hero Subheadline", max_length=260),
                cta_fields("primaryCta", "Primary CTA Button"),
                cta_fields("secondaryCta", "Secondary CTA Button"),
                media_field("heroImage", "Hero Image"),
                text_field("heroImageAlt", "Hero Image Alt Text", max_length=140),
            ],
        ),
        tab_def(
            "coreServices",
            "Core Services",
            "Six core service cards linking to each dedicated service page.",
            [
                text_field("headline", "Section Headline", max_length=60),
                text_field("headlineHighlight", "Headline Accent Suffix", max_length=48),
                textarea_field("description", "Section Intro Copy", max_length=220),
                array_field(
                    "services",
                    "Service Cards",
                    [
                        text_field("title", "Service Title", required=True, max_length=55),
                        textarea_field(
                            "description", "Service Summary", required=True, max_length=220
                        ),
                        array_field(
                            "tags",
                            "Capability Bullets",
                            [text_field("label", "Bullet Label", required=True, max_length=36)],
                            min_rows=2,
                            max_rows=6,
                        ),
                        text_field("ctaLabel", "Card Link Label", required=True, max_length=36),
                        text_field("ctaHref", "Card Link URL", required=True, max_length=255),
                    ],
                    min_rows=3,
                    max_rows=6,
                ),
            ],
        ),
        tab_def(
            "techStack",
            "Tech Stack",
            "Technology stack heading, 3 columns, and icon badges.",
            [
                text_field("headline", "Section Headline", max_length=60),
                text_field("headlineHighlight", "Headline Accent Suffix", max_length=48),
                textarea_field("description", "Section Intro Copy", max_length=220),
                array_field(
                    "columns",
                    "Technology Columns",
                    [
                        text_field("label", "Column Title", required=True, max_length=40),
                        array_field(
                            "items",
                            "Technologies",
                            [
                                text_field(
                                    "name", "Technology Name", required=True, max_length=28
                                ),
                                select_field(
                                    "icon",
                                    "Brand Icon",
                                    TECH_ICON_OPTIONS,
                                    default_value="api",
                                ),
                            ],
                            min_rows=1,
                            max_rows=10,
                        ),
                    ],
                    min_rows=1,
                    max_rows=3,
                ),
            ],
        ),
        tab_def(
            "engagementModels",
            "Engagement Models",
            "Commercial and delivery engagement model cards.",
            [
                text_field("headline", "Section Headline", max_length=60),
                text_field("headlineHighlight", "Headline Accent Suffix", max_length=48),
                textarea_field("description", "Section Intro Copy", max_length=220),
                array_field(
                    "models",
                    "Models",
                    [
                        text_field("title", "Model Title", required=True, max_length=48),
                        text_field("tag", "Category Subtitle", required=True, max_length=32),
                        textarea_field(
                            "description", "Description", required=True, max_length=240
                        ),
                        text_field(
                            "footerHighlight",
                            "Footer Summary Line",
                            required=True,
                            max_length=60,
                        ),
                        checkbox_field("isFeatured", "Highlight Border", default_value=False),
                    ],
                    min_rows=2,
                    max_rows=4,
                ),
            ],
        ),
        tab_def(
            "whyFoyer",
            "Why Foyer",
            "Four strategic value pillars.",
            [
                text_field("headline", "Section Headline", max_length=60),
                text_field("headlineHighlight", "Headline Accent Suffix", max_length=48),
                textarea_field("description", "Section Intro Copy", max_length=220),
                array_field(
                    "pillars",
                    "Pillars",
                    [
                        text_field("title", "Pillar Title", required=True, max_length=48),
                        textarea_field(
                            "description", "Pillar Description", required=True, max_length=180
                        ),
                    ],
                    min_rows=2,
                    max_rows=6,
                ),
            ],
        ),
        tab_def(
            "faq",
            "FAQs",
            "Frequently asked questions accordion.",
            [
                text_field("headline", "Section Headline", max_length=60),
                text_field("headlineHighlight", "Headline Accent Suffix", max_length=48),
                textarea_field("description", "Left Column Intro", max_length=220),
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
                text_field("headlineHighlight", "Headline Accent Suffix", max_length=48),
                textarea_field("description", "Banner Copy", max_length=260),
                cta_fields("primaryCta", "Primary CTA Button"),
                cta_fields("secondaryCta", "Secondary CTA Button"),
            ],
        ),
        tab_def(
            "seo",
            "SEO",
            "Search engine metadata for /services.",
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


def _gateway_card_fields(
    name: str, label: str, *, include_flagship: bool
) -> dict[str, Any]:
    pathway_fields: list[dict[str, Any]] = [
        text_field("title", "Pathway Title", required=True, max_length=40),
        text_field("subtitle", "Category / Badge", required=True, max_length=32),
        text_field("href", "Link URL", required=True, max_length=255),
    ]
    if include_flagship:
        pathway_fields.append(
            checkbox_field("isFlagship", "Flagship Accent Highlight", default_value=False)
        )
    return group_field(
        name,
        label,
        [
            text_field("badge", "Card Badge", max_length=32),
            text_field("title", "Card Headline", max_length=60),
            textarea_field("description", "Card Description", max_length=240),
            text_field("listHeading", "Pathways List Heading", max_length=45),
            array_field("pathways", "Pathway Chips", pathway_fields, min_rows=2, max_rows=8),
            text_field("footerNote", "Footer Note", max_length=100),
            cta_fields("cta", "Card CTA Button", label_max_length=42),
        ],
    )


INDUSTRIES_PAGE_SCHEMA: dict[str, Any] = {
    "slug": "industries-page",
    "title": PAGE_TITLES["industries-page"],
    "tabs": [
        tab_def(
            "hero",
            "Hero",
            "Top banner of /industries.",
            [
                text_field("headline", "Headline Line 1", max_length=55),
                text_field("headlineHighlight", "Headline Accent Line", max_length=55),
                textarea_field("subheadline", "Right Column Lead", max_length=200),
                textarea_field("description", "Supporting Paragraph", max_length=240),
                cta_fields("primaryCta", "Primary CTA Button", label_max_length=42),
                cta_fields("secondaryCta", "Secondary CTA Button", label_max_length=42),
                media_field("heroImage", "Hero Image"),
                text_field("heroImageAlt", "Hero Image Alt Text", max_length=140),
            ],
        ),
        tab_def(
            "verticals",
            "Industry Verticals",
            "Six sticky-indexed industry vertical chapters.",
            [
                text_field("heading", "Section Heading", max_length=80),
                textarea_field("lead", "Section Intro Copy", max_length=240),
                array_field(
                    "items",
                    "Industry Chapters",
                    [
                        text_field("title", "Industry Title", required=True, max_length=55),
                        text_field("sector", "Sector Tag", required=True, max_length=45),
                        text_field("platformName", "Platform Badge (Optional)", max_length=40),
                        text_field("headline", "Chapter Headline", required=True, max_length=100),
                        media_field("image", "Chapter Photo"),
                        textarea_field(
                            "description", "Narrative Description", required=True, max_length=320
                        ),
                        array_field(
                            "capabilities",
                            "Key Capabilities",
                            [
                                text_field(
                                    "label", "Capability Bullet", required=True, max_length=80
                                )
                            ],
                            min_rows=2,
                            max_rows=6,
                        ),
                        textarea_field(
                            "businessBenefits",
                            "Business Outcome Line",
                            required=True,
                            max_length=160,
                        ),
                        text_field("ctaLabel", "Button Label", required=True, max_length=42),
                        text_field("ctaHref", "Target Route", required=True, max_length=255),
                    ],
                    min_rows=3,
                    max_rows=8,
                ),
            ],
        ),
        tab_def(
            "dualGateway",
            "Dual Gateway",
            "Two side-by-side cards linking to Services and Products.",
            [
                text_field("heading", "Section Heading", max_length=80),
                textarea_field("lead", "Section Intro Copy", max_length=260),
                _gateway_card_fields(
                    "servicesCard",
                    "Left Card — Services & Solutions",
                    include_flagship=False,
                ),
                _gateway_card_fields(
                    "productsCard",
                    "Right Card — Platforms & Products",
                    include_flagship=True,
                ),
            ],
        ),
        tab_def(
            "faq",
            "FAQs",
            "Frequently asked questions accordion.",
            [
                text_field("heading", "Section Heading", max_length=75),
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
                text_field("headlineHighlight", "Accent Suffix (Optional)", max_length=55),
                textarea_field("description", "Banner Copy", max_length=260),
                cta_fields("primaryCta", "Primary CTA Button", label_max_length=42),
                cta_fields("secondaryCta", "Secondary CTA Button", label_max_length=42),
            ],
        ),
        tab_def(
            "seo",
            "SEO",
            "Search engine metadata for /industries.",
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


def _build_product_page_schema(
    slug: str,
    title: str,
    showcase_tab_label: str,
    foundation_tab_label: str,
) -> dict[str, Any]:
    return {
        "slug": slug,
        "title": title,
        "tabs": [
            tab_def(
                "hero",
                "Hero",
                "Top hero headline, subheadline, buttons, badges, and product visual.",
                [
                    text_field("headline", "Headline", max_length=45),
                    text_field(
                        "headlineHighlight", "Headline Highlight (Accent)", max_length=45
                    ),
                    text_field("subheadline", "Subheadline", max_length=140),
                    textarea_field("description", "Description", max_length=300),
                    cta_fields("primaryCta", "Primary CTA Button"),
                    cta_fields("secondaryCta", "Secondary CTA Button"),
                    cta_fields("externalCta", "External Link Button (Optional)"),
                    array_field(
                        "facts",
                        "Hero Highlight Badges (2–4)",
                        [text_field("label", "Badge Text", required=True, max_length=40)],
                        min_rows=2,
                        max_rows=4,
                    ),
                    media_field("image", "Hero Product Image"),
                ],
            ),
            tab_def(
                "showcase",
                showcase_tab_label,
                "Interactive showcase tabs with screenshots and capability bullets.",
                [
                    text_field("heading", "Section Heading", max_length=85),
                    textarea_field("description", "Section Description", max_length=220),
                    array_field(
                        "items",
                        f"{showcase_tab_label} Items (2–6)",
                        [
                            text_field("slugId", "Item Key", required=True, max_length=30),
                            text_field("step", "Step Number (Optional)", max_length=4),
                            text_field("tab", "Tab Label", required=True, max_length=40),
                            text_field(
                                "title", "Item Title / Headline", required=True, max_length=90
                            ),
                            text_field("lead", "Category / Lead Subtitle", max_length=75),
                            textarea_field(
                                "summary", "Summary", required=True, max_length=260
                            ),
                            media_field("image", "Visual / Screenshot"),
                            array_field(
                                "capabilities",
                                "Key Capabilities (2–6)",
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
                            group_field(
                                "link",
                                "Optional Industry / Learn More Link",
                                [
                                    text_field("label", "Link Label", max_length=45),
                                    text_field("href", "Link URL", max_length=255),
                                ],
                            ),
                        ],
                        min_rows=2,
                        max_rows=6,
                    ),
                ],
            ),
            tab_def(
                "foundation",
                foundation_tab_label,
                "4 core architectural pillars and supporting link.",
                [
                    text_field("heading", "Section Heading", max_length=80),
                    textarea_field("description", "Section Description", max_length=230),
                    group_field(
                        "link",
                        "Section Action Link",
                        [
                            text_field("label", "Link Label", max_length=55),
                            text_field("href", "Link URL", max_length=255),
                        ],
                    ),
                    array_field(
                        "pillars",
                        "Foundation Pillars (Exact 4 Cards)",
                        [
                            text_field("step", "Step", required=True, max_length=4),
                            text_field("title", "Pillar Title", required=True, max_length=42),
                            textarea_field(
                                "description", "Description", required=True, max_length=190
                            ),
                            array_field(
                                "highlights",
                                "Highlights (2–4)",
                                [
                                    text_field(
                                        "text", "Highlight", required=True, max_length=50
                                    )
                                ],
                                min_rows=2,
                                max_rows=4,
                            ),
                        ],
                        min_rows=4,
                        max_rows=4,
                    ),
                ],
            ),
            tab_def(
                "faq",
                "FAQ",
                "Frequently asked questions for this product.",
                [
                    text_field("heading", "Section Heading", max_length=80),
                    textarea_field("description", "Section Description", max_length=140),
                    array_field(
                        "items",
                        "Questions & Answers (1–10)",
                        [
                            text_field("question", "Question", required=True, max_length=110),
                            textarea_field("answer", "Answer", required=True, max_length=550),
                        ],
                        min_rows=1,
                        max_rows=10,
                    ),
                ],
            ),
            tab_def(
                "ctaSeo",
                "CTA & SEO",
                "Bottom CTA banner, accent theme colors, and SEO metadata.",
                [
                    group_field(
                        "ctaBanner",
                        "Bottom CTA Banner",
                        [
                            text_field("headline", "Headline", max_length=50),
                            text_field(
                                "headlineHighlight",
                                "Headline Highlight (Accent)",
                                max_length=45,
                            ),
                            textarea_field("description", "Description", max_length=260),
                            cta_fields("primaryCta", "Primary CTA Button"),
                            cta_fields("secondaryCta", "Secondary CTA Button"),
                            cta_fields("externalCta", "External Link Button (Optional)"),
                        ],
                    ),
                    group_field(
                        "theme",
                        "Product Accent Colors",
                        [
                            hex_color_field("accent", "Accent Hex"),
                            hex_color_field("accentHover", "Hover Hex"),
                        ],
                    ),
                    group_field(
                        "seo",
                        "Product SEO Metadata",
                        [
                            text_field("title", "Meta Title", max_length=85),
                            textarea_field("description", "Meta Description", max_length=220),
                            text_field("primaryKeyword", "Primary Keyword", max_length=50),
                            array_field(
                                "secondaryKeywords",
                                "Secondary Keywords (0–10)",
                                [
                                    text_field(
                                        "keyword", "Keyword", required=True, max_length=50
                                    )
                                ],
                                max_rows=10,
                            ),
                        ],
                    ),
                ],
                nested=False,
            ),
        ],
    }


PEGATTO_PAGE_SCHEMA: dict[str, Any] = _build_product_page_schema(
    slug="pegatto-page",
    title=PAGE_TITLES["pegatto-page"],
    showcase_tab_label="Product Suite",
    foundation_tab_label="Foundation",
)

QINTRA_PAGE_SCHEMA: dict[str, Any] = _build_product_page_schema(
    slug="qintra-page",
    title=PAGE_TITLES["qintra-page"],
    showcase_tab_label="Workspaces",
    foundation_tab_label="Architecture",
)


CONTACT_PAGE_SCHEMA: dict[str, Any] = {
    "slug": "contact-page",
    "title": PAGE_TITLES["contact-page"],
    "tabs": [
        tab_def(
            "hero",
            "Hero & Panel",
            "Page headline, intro, and Direct Contact panel labels (email/phone/address/map come from Settings → Site Settings).",
            [
                text_field("headline", "Headline", max_length=45),
                text_field("highlight", "Headline Highlight (Accent)", max_length=60),
                textarea_field("description", "Subtitle Description", max_length=160),
                text_field("panelHeading", "Direct Contact Panel Heading", max_length=40),
                text_field("mapButtonLabel", "Google Maps Button Label", max_length=36),
            ],
        ),
        tab_def(
            "journey",
            "Consultation Journey",
            '5-step "What Happens After You Contact Us" process.',
            [
                text_field("headline", "Section Headline", max_length=40),
                text_field("highlight", "Section Highlight (Accent)", max_length=35),
                array_field(
                    "stages",
                    "Consultation Steps (Exact 5 Steps)",
                    [
                        text_field("title", "Step Title", required=True, max_length=35),
                        textarea_field(
                            "description", "Step Description", required=True, max_length=160
                        ),
                    ],
                    min_rows=5,
                    max_rows=5,
                ),
            ],
        ),
        tab_def(
            "faq",
            "FAQ",
            "Frequently asked questions on the Contact Us page.",
            [
                text_field("headline", "Section Headline", max_length=35),
                text_field("highlight", "Section Highlight (Accent)", max_length=25),
                array_field(
                    "items",
                    "Questions & Answers (1–12)",
                    [
                        text_field("question", "Question", required=True, max_length=110),
                        textarea_field("answer", "Answer", required=True, max_length=450),
                    ],
                    min_rows=1,
                    max_rows=12,
                ),
            ],
        ),
        tab_def(
            "seo",
            "SEO",
            "Contact Us page meta tags and keywords.",
            [
                text_field("title", "Meta Title", max_length=85),
                textarea_field("description", "Meta Description", max_length=200),
                text_field("primaryKeyword", "Primary Keyword", max_length=50),
                array_field(
                    "secondaryKeywords",
                    "Secondary Keywords (0–10)",
                    [text_field("keyword", "Keyword", required=True, max_length=55)],
                    max_rows=10,
                ),
            ],
        ),
    ],
}


SITE_SETTINGS_SCHEMA: dict[str, Any] = {
    "slug": "site-settings",
    "title": PAGE_TITLES["site-settings"],
    "tabs": [
        tab_def(
            "brand",
            "Brand & Header",
            "Site logo, brand text in the Footer, copyright, and Header CTA button.",
            [
                media_field("logo", "Site Logo (Dark Background)"),
                text_field("companyName", "Company Display Name", max_length=40),
                text_field("legalName", "Legal Entity Name", max_length=60),
                text_field("tagline", "Footer Tagline", max_length=75),
                textarea_field("bio", "Footer Short Bio", max_length=160),
                text_field("copyright", "Footer Copyright Line", max_length=90),
                group_field(
                    "headerCta",
                    "Header CTA Button",
                    [
                        text_field("label", "Button Label", max_length=24),
                        text_field("href", "Link URL", max_length=255),
                    ],
                ),
            ],
        ),
        tab_def(
            "contact",
            "Contact Details",
            "Shared across Footer and Contact Us page. Updating here updates the entire website.",
            [
                text_field("email", "Main Business Email", max_length=80),
                text_field("phone", "Main Phone Number", max_length=24),
                text_field("whatsapp", "WhatsApp Business Number (Optional)", max_length=24),
                text_field("officeHours", "Office Days & Hours (Optional)", max_length=80),
                text_field("mapUrl", "Google Maps URL", max_length=255),
                group_field(
                    "address",
                    "Office Address",
                    [
                        text_field("street", "Building / Street", max_length=80),
                        text_field("locality", "Locality / Area", max_length=50),
                        text_field("city", "City", max_length=40),
                        text_field("state", "State", max_length=40),
                        text_field("pincode", "Postal Code", max_length=16),
                        text_field("country", "Country", max_length=40),
                    ],
                ),
            ],
        ),
        tab_def(
            "social",
            "Social Links",
            "Optional social profile URLs. Blank fields are hidden automatically.",
            [
                text_field("linkedin", "LinkedIn URL", max_length=255),
                text_field("youtube", "YouTube URL", max_length=255),
                text_field("facebook", "Facebook URL", max_length=255),
                text_field("instagram", "Instagram URL", max_length=255),
                text_field("x", "X (Twitter) URL", max_length=255),
            ],
        ),
    ],
}


def _legal_section_fields() -> list[dict[str, Any]]:
    return [
        text_field("heading", "Section Heading", required=True, max_length=120),
        array_field(
            "paragraphs",
            "Intro / Body Paragraphs",
            [textarea_field("text", "Paragraph (supports **bold**, [label](href), {{legalName}}, {{address}}, {{email}}, {{phone}})", required=True, max_length=1200)],
            min_rows=0,
            max_rows=10,
        ),
        array_field(
            "bullets",
            "Bullet Points (Optional)",
            [
                text_field("lead", "Bold Lead-In (Optional)", max_length=120),
                textarea_field("text", "Bullet Body", required=True, max_length=800),
            ],
            min_rows=0,
            max_rows=15,
        ),
        array_field(
            "postBulletParagraphs",
            "Closing Paragraphs After Bullets (Optional)",
            [textarea_field("text", "Paragraph", required=True, max_length=1200)],
            min_rows=0,
            max_rows=6,
        ),
        checkbox_field("isContactCard", "Render as Highlighted Contact Card (appends live company address, email, and phone)"),
        textarea_field("closingNote", "Closing Note Below Contact Card (Optional)", max_length=600),
    ]


PRIVACY_POLICY_PAGE_SCHEMA: dict[str, Any] = {
    "slug": "privacy-policy-page",
    "title": PAGE_TITLES["privacy-policy-page"],
    "tabs": [
        tab_def(
            "hero",
            "Hero & Dates",
            "Page header, effective date, and cross-link to Terms of Service.",
            [
                text_field("eyebrow", "Eyebrow Label", max_length=60),
                text_field("headline", "Headline", max_length=60),
                text_field("headlineHighlight", "Headline Highlight (Accent)", max_length=40),
                textarea_field("subtitle", "Subtitle", max_length=320),
                text_field("effectiveDateIso", "Effective Date (ISO YYYY-MM-DD)", max_length=20),
                text_field("effectiveDateLabel", "Effective Date Label", max_length=40),
                text_field("metaLabel", "Metadata Label (e.g. Data Fiduciary)", max_length=50),
                text_field("metaValue", "Metadata Value (supports {{legalName}})", max_length=120),
                text_field("crossLinkLabel", "Cross-Link Label", max_length=60),
                text_field("crossLinkHref", "Cross-Link Path", max_length=120),
            ],
        ),
        tab_def(
            "summaryCard",
            "Data Fiduciary Summary",
            "2x2 summary card displayed above Section 1 using live Site Settings contact details.",
            [
                checkbox_field("enabled", "Show Data Fiduciary Summary Card"),
                text_field("heading", "Card Heading", max_length=80),
                text_field("entityLabel", "Legal Entity Label", max_length=60),
                text_field("effectiveDateLabel", "Effective Date Label", max_length=60),
                text_field("headquartersLabel", "Headquarters Label", max_length=60),
                text_field("contactLabel", "Contact Label", max_length=60),
            ],
        ),
        tab_def(
            "sections",
            "Policy Sections",
            "Ordered Privacy Policy sections. Inline **bold**, [label](href), and {{legalName}}/{{address}}/{{email}}/{{phone}} tokens are supported.",
            [
                array_field(
                    "sections",
                    "Sections",
                    _legal_section_fields(),
                    min_rows=1,
                    max_rows=20,
                ),
            ],
        ),
        tab_def(
            "seo",
            "SEO",
            "Meta title and meta description for /privacy-policy.",
            [
                text_field("title", "Meta Title", max_length=70),
                textarea_field("description", "Meta Description", max_length=180),
            ],
        ),
    ],
}


TERMS_OF_SERVICE_PAGE_SCHEMA: dict[str, Any] = {
    "slug": "terms-of-service-page",
    "title": PAGE_TITLES["terms-of-service-page"],
    "tabs": [
        tab_def(
            "hero",
            "Hero & Dates",
            "Page header, effective date, jurisdiction, and cross-link to Privacy Policy.",
            [
                text_field("eyebrow", "Eyebrow Label", max_length=60),
                text_field("headline", "Headline", max_length=60),
                text_field("headlineHighlight", "Headline Highlight (Accent)", max_length=40),
                textarea_field("subtitle", "Subtitle", max_length=320),
                text_field("effectiveDateIso", "Effective Date (ISO YYYY-MM-DD)", max_length=20),
                text_field("effectiveDateLabel", "Effective Date Label", max_length=40),
                text_field("metaLabel", "Metadata Label (e.g. Jurisdiction)", max_length=50),
                text_field("metaValue", "Metadata Value", max_length=120),
                text_field("crossLinkLabel", "Cross-Link Label", max_length=60),
                text_field("crossLinkHref", "Cross-Link Path", max_length=120),
            ],
        ),
        tab_def(
            "sections",
            "Terms Sections",
            "Ordered Terms of Service sections. Inline **bold**, [label](href), and {{legalName}}/{{address}}/{{email}}/{{phone}} tokens are supported.",
            [
                array_field(
                    "sections",
                    "Sections",
                    _legal_section_fields(),
                    min_rows=1,
                    max_rows=20,
                ),
            ],
        ),
        tab_def(
            "seo",
            "SEO",
            "Meta title and meta description for /terms-of-service.",
            [
                text_field("title", "Meta Title", max_length=70),
                textarea_field("description", "Meta Description", max_length=180),
            ],
        ),
    ],
}


PAGE_SCHEMAS: dict[str, dict[str, Any]] = {
    "home-page": HOME_PAGE_SCHEMA,
    "about-page": ABOUT_PAGE_SCHEMA,
    "careers-page": CAREERS_PAGE_SCHEMA,
    "services-page": SERVICES_PAGE_SCHEMA,
    "industries-page": INDUSTRIES_PAGE_SCHEMA,
    "pegatto-page": PEGATTO_PAGE_SCHEMA,
    "qintra-page": QINTRA_PAGE_SCHEMA,
    "contact-page": CONTACT_PAGE_SCHEMA,
    "privacy-policy-page": PRIVACY_POLICY_PAGE_SCHEMA,
    "terms-of-service-page": TERMS_OF_SERVICE_PAGE_SCHEMA,
    "site-settings": SITE_SETTINGS_SCHEMA,
}
