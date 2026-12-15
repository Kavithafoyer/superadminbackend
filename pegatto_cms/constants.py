"""Constants, choices, upload limits, and formatting helpers for pegatto_cms."""

import re

MAX_IMAGE_UPLOAD_BYTES = 2 * 1024 * 1024  # 2 MB
MAX_VIDEO_UPLOAD_BYTES = 80 * 1024 * 1024  # 80 MB

AUTHOR_ROLE_CHOICES = (
    ("super_admin", "Super Admin"),
    ("admin", "Admin"),
    ("content_manager", "Content Manager"),
    ("author", "Author"),
    ("reviewer", "Reviewer"),
)

MEDIA_RESOURCE_TYPE_CHOICES = (
    ("image", "Image"),
    ("video", "Video"),
)

PUBLISH_STATUS_CHOICES = (
    ("draft", "Draft"),
    ("published", "Published"),
)

CTA_VARIANT_CHOICES = (
    ("primary", "Primary"),
    ("secondary", "Secondary"),
    ("accent", "Accent"),
)

LANDING_INDUSTRY_CHOICES = (
    ("pegatto-education", "Pegatto Education"),
    ("pegatto-it", "Pegatto IT"),
    ("pegatto-people", "Pegatto People"),
    ("pegatto-retail", "Pegatto Retail"),
    ("pegatto-real-estate", "Pegatto Real Estate"),
)

PRODUCT_DEMO_CHOICES = (
    ("education", "Education"),
    ("it", "IT"),
    ("retail", "Retail"),
    ("real-estate", "Real Estate"),
    ("people", "People"),
    ("qintra", "Qintra"),
)

ASSESSMENT_PRODUCT_CHOICES = (
    ("education", "Education"),
    ("it", "IT"),
    ("retail", "Retail"),
    ("real-estate", "Real Estate"),
    ("people", "People"),
)

COMMENT_STATUS_CHOICES = (
    ("published", "Published"),
    ("pending", "Pending"),
    ("spam", "Spam"),
)

CRM_SYNC_STATUS_CHOICES = (
    ("pending", "Pending"),
    ("synced", "Synced"),
    ("failed", "Failed"),
)

NEWSLETTER_STATUS_CHOICES = (
    ("active", "Active"),
    ("unsubscribed", "Unsubscribed"),
)

NEWSLETTER_SOURCE_CHOICES = (
    ("blog_cta", "Blog CTA"),
    ("contact_form", "Contact Form"),
    ("product_enquiry", "Product Enquiry"),
    ("footer", "Footer"),
    ("other", "Other"),
)

ASSESSMENT_BAND_CHOICES = (
    ("WELL CONNECTED", "Well Connected"),
    ("PARTLY CONNECTED", "Partly Connected"),
    ("MOSTLY MANUAL", "Mostly Manual"),
)

EMAIL_PURPOSE_CHOICES = (
    ("default", "Default"),
    ("notifications", "Notifications"),
    ("newsletters", "Newsletters"),
    ("partners", "Partners"),
    ("other", "Other"),
)

PAGE_TITLES: dict[str, str] = {
    "home-page": "Home Page",
    "about-page": "About Us Page",
    "products-page": "Products & Solutions Hub",
    "partners-page": "Implementation Partners Page",
    "contact-page": "Contact Us & Channel Guides",
    "site-settings": "Site Settings & Footer",
}

PAGE_SLUG_CHOICES: tuple[tuple[str, str], ...] = tuple(
    (slug, label) for slug, label in PAGE_TITLES.items()
)
VALID_PAGE_SLUGS: frozenset[str] = frozenset(PAGE_TITLES.keys())

PRODUCT_PAGE_META = (
    {
        "slug": "education",
        "title": "Pegatto Education",
        "order": 1,
        "route": "/industries/pegatto-education",
    },
    {
        "slug": "it",
        "title": "Pegatto IT",
        "order": 2,
        "route": "/industries/pegatto-it",
    },
    {
        "slug": "retail",
        "title": "Pegatto Retail",
        "order": 3,
        "route": "/industries/pegatto-retail",
    },
    {
        "slug": "real-estate",
        "title": "Pegatto Real Estate",
        "order": 4,
        "route": "/industries/pegatto-real-estate",
    },
    {
        "slug": "people",
        "title": "Pegatto People",
        "order": 5,
        "route": "/products/pegatto-people",
    },
)

PRODUCT_PAGE_SLUG_CHOICES: tuple[tuple[str, str], ...] = tuple(
    (item["slug"], item["title"]) for item in PRODUCT_PAGE_META
)
VALID_PRODUCT_PAGE_SLUGS: frozenset[str] = frozenset(
    item["slug"] for item in PRODUCT_PAGE_META
)


def format_slug(value: str) -> str:
    """Normalize arbitrary text into a lowercase hyphenated URL slug."""
    text = (value or "").lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", "-", text)
    return text.strip("-")


def normalize_tag_name(value: str) -> str:
    """Normalize tag labels into compact lowercase `#tag` strings."""
    cleaned = re.sub(r"\s+", "", value or "").lstrip("#").lower()
    if not cleaned:
        return ""
    return f"#{cleaned}"
