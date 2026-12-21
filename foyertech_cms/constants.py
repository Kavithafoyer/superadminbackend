"""Locked slugs, titles, email purposes, and upload limits for foyertech_cms."""

MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # 50 MB

PAGE_SLUGS = (
    "home-page",
    "about-page",
    "careers-page",
    "services-page",
    "industries-page",
    "pegatto-page",
    "qintra-page",
    "contact-page",
    "privacy-policy-page",
    "terms-of-service-page",
    "site-settings",
)

PAGE_TITLES = {
    "home-page": "Home Page",
    "about-page": "About Us",
    "careers-page": "Careers",
    "services-page": "Services Page",
    "industries-page": "Industries Page",
    "pegatto-page": "Pegatto",
    "qintra-page": "Qintra",
    "contact-page": "Contact Us",
    "privacy-policy-page": "Privacy Policy",
    "terms-of-service-page": "Terms of Service",
    "site-settings": "Site Settings",
}

SERVICE_SLUGS = (
    "ai-automation",
    "custom-software-development",
    "software-testing",
    "saas-product-engineering",
    "data-analytics",
    "it-consulting",
)

SERVICE_TITLES = {
    "ai-automation": "AI & Intelligent Automation",
    "custom-software-development": "Custom Software Development",
    "software-testing": "Software Testing & QA",
    "saas-product-engineering": "SaaS & Product Engineering",
    "data-analytics": "Data Analytics & Business Intelligence",
    "it-consulting": "IT Consulting & Digital Transformation",
}

INDUSTRY_SLUGS = (
    "education",
    "manufacturing",
    "retail",
    "real-estate",
    "hr-workforce",
    "it-technology",
)

INDUSTRY_TITLES = {
    "education": "Education",
    "manufacturing": "Manufacturing & Industrial",
    "retail": "Retail & Commerce",
    "real-estate": "Real Estate & Property",
    "hr-workforce": "HR & Workforce Management",
    "it-technology": "IT Services & Technology",
}

EMAIL_PURPOSES = (
    "default",
    "notifications",
    "newsletters",
    "careers",
    "other",
)

EMAIL_PURPOSE_LABELS = {
    "default": "Default",
    "notifications": "Notifications",
    "newsletters": "Newsletters",
    "careers": "Careers",
    "other": "Other",
}

PAGE_SLUG_CHOICES = tuple((slug, PAGE_TITLES[slug]) for slug in PAGE_SLUGS)
SERVICE_SLUG_CHOICES = tuple((slug, SERVICE_TITLES[slug]) for slug in SERVICE_SLUGS)
INDUSTRY_SLUG_CHOICES = tuple((slug, INDUSTRY_TITLES[slug]) for slug in INDUSTRY_SLUGS)
EMAIL_PURPOSE_CHOICES = tuple(
    (purpose, EMAIL_PURPOSE_LABELS[purpose]) for purpose in EMAIL_PURPOSES
)

PRODUCT_LINK_SLUGS = (
    "pegatto-crm",
    "qintra",
)

PRODUCT_LINK_TITLES = {
    "pegatto-crm": "Pegatto Platform Suite",
    "qintra": "Qintra QA Platform",
}

BLOG_POST_STATUS_CHOICES = (
    ("draft", "Draft"),
    ("published", "Published"),
)

BLOG_AUTHOR_ROLE_CHOICES = (
    ("super_admin", "Super Admin"),
    ("admin", "Admin"),
    ("editor", "Editor"),
    ("contributor", "Contributor"),
)
