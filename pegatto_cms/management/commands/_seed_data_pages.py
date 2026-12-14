"""Self-contained canonical seed data builders for the 6 PegattoPage documents."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

AssetResolverFn = Callable[..., int | None]


@dataclass(frozen=True)
class AssetRef:
    """Declarative media asset reference resolved during seeding."""

    source: str
    alt: str
    fallback_sources: tuple[str, ...] = ()


def _materialize(node: Any, resolve_asset: AssetResolverFn) -> Any:
    """Recursively replace AssetRef instances with resolved PegattoMedia IDs."""
    if isinstance(node, AssetRef):
        return resolve_asset(
            node.source,
            alt=node.alt,
            fallback_sources=node.fallback_sources,
        )
    if isinstance(node, list):
        return [_materialize(item, resolve_asset) for item in node]
    if isinstance(node, dict):
        return {k: _materialize(v, resolve_asset) for k, v in node.items()}
    return node


def _text_items(items: list[str]) -> list[dict[str, str]]:
    return [{"text": text} for text in items]


_HOME_PAGE_TEMPLATE: dict[str, Any] = {
    "hero": {
        "headlinePrefix": "One Platform.",
        "headlineAccent": "Connect. Automate. Grow.",
        "subtitle": (
            "Pegatto is a modular business platform that brings CRM, Marketing, Sales, "
            "HRM, Projects, Support, Assets, Inventory, Finance and AI together in one "
            "connected ecosystem."
        ),
        "primaryCta": {"text": "ASK FOR A FREE DEMO", "href": "/contact"},
        "secondaryCta": {"text": "WATCH DEMO", "href": "/products"},
        "video": AssetRef("/videos/PEGATTO_2.mp4", "Pegatto Platform Hero Video"),
        "poster": AssetRef(
            "/videos/demo/education_demo_thumbnail.png",
            "Pegatto Hero Video Poster",
            fallback_sources=("/media/education_demo_thumbnail.png",),
        ),
    },
    "extensions": {
        "eyebrow": "Your business. Your extensions.",
        "headline": "Build Pegatto around your business.",
        "description": (
            "You don't need to buy a massive software suite filled with features you don't use.\n\n"
            "With Pegatto, start with the free Core and install the capabilities your business "
            "needs when you need them."
        ),
        "cta": {"text": "Explore All Extensions", "href": "#store"},
        "backgroundVideo": AssetRef(
            "/videos/215751_medium.mp4", "Pegatto Extensions Background Video"
        ),
        "items": [
            {
                "name": "CRM",
                "group": "Growth",
                "description": (
                    "Manage leads, contacts, opportunities, customer relationships and follow-ups."
                ),
                "detail": (
                    "Build stronger customer relationships and convert more opportunities with a "
                    "unified CRM platform."
                ),
                "details": (
                    "Consolidate lead capture, pipeline tracking, and contact management into a "
                    "single platform. Gain real-time visibility into customer interactions to "
                    "prioritize prospects, respond faster, and turn opportunities into lasting "
                    "relationships."
                ),
                "icon": "UsersRound",
                "color": "mint",
            },
            {
                "name": "Marketing",
                "group": "Growth",
                "description": (
                    "Create campaigns, generate leads, automate communication and measure marketing ROI."
                ),
                "detail": "Plan and execute targeted marketing campaigns.",
                "details": (
                    "Execute targeted multi-channel campaigns with automated email, WhatsApp, and "
                    "SMS workflows. Segment your audience, personalize engagement, and track every "
                    "lead from initial inquiry to conversion while actively measuring your "
                    "marketing ROI."
                ),
                "icon": "Send",
                "color": "gold",
            },
            {
                "name": "Sales",
                "group": "Growth",
                "description": (
                    "Manage enquiries, quotations, orders, sales pipelines, targets and revenue."
                ),
                "detail": "Manage customer enquiries from a single platform.",
                "details": (
                    "Streamline the entire sales cycle from creating professional quotations to "
                    "tracking finalized orders. Assign targets, monitor pipeline stages, and "
                    "leverage real-time revenue insights to drive faster business growth."
                ),
                "icon": "Gauge",
                "color": "blue",
            },
            {
                "name": "HRM",
                "group": "People",
                "description": (
                    "Manage employees, attendance, leave, payroll, appraisal, training and HR processes."
                ),
                "detail": "Manage complete employee information in one place.",
                "details": (
                    "Centralize employee management with automated attendance tracking, leave "
                    "approvals, and accurate payroll processing. Streamline recruitment, "
                    "onboarding, and performance appraisals while maintaining complete visibility "
                    "through real-time workforce dashboards."
                ),
                "icon": "BriefcaseBusiness",
                "color": "lavender",
            },
            {
                "name": "Ticket Management",
                "group": "Operations",
                "description": (
                    "Deliver faster customer support with tickets, SLAs, assignments, escalations "
                    "and service tracking."
                ),
                "detail": "Capture customer issues and service requests as tickets.",
                "details": (
                    "Deliver exceptional support by automatically routing tickets, enforcing SLAs, "
                    "and tracking resolution progress. Maintain a complete communication history "
                    "and use automated escalations to ensure faster, higher-quality customer service."
                ),
                "icon": "Headphones",
                "color": "peach",
            },
            {
                "name": "Asset Management",
                "group": "Operations",
                "description": (
                    "Track assets from purchase and allocation to maintenance, transfer and retirement."
                ),
                "detail": "Maintain a centralised record of all business assets.",
                "details": (
                    "Manage the complete lifecycle of your assets from procurement to retirement. "
                    "Seamlessly handle allocations, schedule preventive maintenance, monitor "
                    "warranties, and track depreciation costs to maximize accountability and utilization."
                ),
                "icon": "Box",
                "color": "mint",
            },
            {
                "name": "Project Management",
                "group": "Operations",
                "description": (
                    "Plan projects, manage tasks, milestones, resources, budgets and project performance."
                ),
                "detail": "Plan and organise projects from initiation to completion.",
                "details": (
                    "Organize complex projects by assigning tasks, defining milestones, and "
                    "tracking real-time progress. Optimize resource allocation, manage budgets "
                    "tightly, and foster team collaboration through shared insights and centralized "
                    "documentation."
                ),
                "icon": "ClipboardList",
                "color": "gold",
            },
            {
                "name": "Inventory & Purchase",
                "group": "Operations",
                "description": (
                    "Manage stock, warehouses, suppliers, purchase orders, receipts, transfers "
                    "and reconciliation"
                ),
                "detail": "Maintain real-time stock visibility across all locations.",
                "details": (
                    "Maintain real-time stock visibility across multiple warehouses while "
                    "streamlining purchase orders and supplier management. Accurately record "
                    "receipts, handle transfers, and perform routine reconciliations to reduce "
                    "shortages and control inventory costs."
                ),
                "icon": "Package",
                "color": "blue",
            },
            {
                "name": "Finance",
                "group": "Control",
                "description": (
                    "Connect billing, receivables, payments, expenses and financial workflows."
                ),
                "detail": "Create and manage invoices, bills and credit notes.",
                "details": (
                    "Connect your entire financial workflow by seamlessly managing accounts "
                    "payable, receivables, and business expenses. Automate payment reminders and "
                    "track cash flow in real-time to maintain complete control over your "
                    "financial performance."
                ),
                "icon": "CircleDollarSign",
                "color": "lavender",
            },
            {
                "name": "Analytics & BI",
                "group": "Control",
                "description": (
                    "Turn business data into dashboards, KPIs, reports and actionable insights."
                ),
                "detail": "Bring business data together on a unified platform.",
                "details": (
                    "Transform complex business data into interactive dashboards and unified KPI "
                    "tracking. Uncover trends, compare actuals against targets, and drill down "
                    "into operational metrics to make faster, data-driven decisions."
                ),
                "icon": "BarChart3",
                "color": "peach",
            },
            {
                "name": "AI & Automation",
                "group": "Intelligence",
                "description": (
                    "Use AI agents, intelligent workflows and automation to reduce repetitive work "
                    "and accelerate decisions."
                ),
                "detail": "Use AI agents to support everyday business operations.",
                "details": (
                    "Accelerate operations by deploying AI agents to automate repetitive tasks and "
                    "intelligent workflows. Leverage predictive insights and data pattern "
                    "recognition to dramatically improve productivity and decision-making accuracy."
                ),
                "icon": "Bot",
                "color": "mint",
            },
        ],
    },
    "howItWorks": {
        "eyebrow": "Process section",
        "headline": "Start Small. Add More.",
        "headlineAccent": "Grow Seamlessly.",
        "description": (
            "A foundation that gets more capable as your business grows. You don't need to "
            "replace your platform—just add to it."
        ),
        "steps": [
            {
                "number": "01",
                "title": "Start with Core",
                "description": "Create your organization and get started with the free Pegatto Core.",
                "icon": "Command",
            },
            {
                "number": "02",
                "title": "Choose Extensions",
                "description": (
                    "Browse the Pegatto Extension Store and install the capabilities your business needs."
                ),
                "icon": "Store",
            },
            {
                "number": "03",
                "title": "Connect Your Business",
                "description": "Bring your teams, customers, processes and data together.",
                "icon": "Network",
            },
            {
                "number": "04",
                "title": "Automate",
                "description": "Create workflows that eliminate repetitive manual work.",
                "icon": "Zap",
            },
            {
                "number": "05",
                "title": "Scale",
                "description": (
                    "Add more extensions as your business grows—without replacing your platform."
                ),
                "icon": "Plus",
            },
        ],
    },
    "core": {
        "eyebrow": "The Pegatto Core",
        "headline": "The Foundation of Your Business",
        "description": "Pegatto Core provides the common platform services every business needs.",
        "cta": {"text": "Start Free", "href": "/contact"},
        "video": AssetRef("/videos/The_Pegatto_Core.mp4", "The Pegatto Core Feature Video"),
        "features": [
            {"title": "Users & Organizations", "icon": "Users"},
            {"title": "Roles & Permissions", "icon": "ShieldCheck"},
            {"title": "Workflow Engine", "icon": "GitMerge"},
            {"title": "Notifications", "icon": "Bell"},
            {"title": "Documents", "icon": "FileText"},
            {"title": "Search", "icon": "Search"},
            {"title": "Dashboards", "icon": "LayoutDashboard"},
            {"title": "Audit Trail", "icon": "History"},
            {"title": "API & Integrations", "icon": "Webhook"},
            {"title": "Extension Management", "icon": "Blocks"},
        ],
    },
    "extensionStore": {
        "eyebrow": "Extension Store",
        "headline": "Your Business.",
        "headlineAccent": "Your App Stack.",
        "description": (
            "Think of Pegatto Extensions like apps for your business.\n\n"
            "Browse, install and activate new capabilities without changing your core platform."
        ),
        "cta": {"text": "Visit Extension Store", "href": "/extensions"},
        "windowTitle": "Popular Extensions",
        "windowSubtitle": "Extension Store / all",
        "popularExtensions": [
            {
                "name": "CRM",
                "copy": "Build stronger customer relationships.",
                "icon": "UsersRound",
                "href": "/extensions",
            },
            {
                "name": "Marketing",
                "copy": "Generate and nurture more leads.",
                "icon": "Send",
                "href": "/extensions",
            },
            {
                "name": "Sales",
                "copy": "Convert opportunities into revenue.",
                "icon": "Gauge",
                "href": "/extensions",
            },
            {
                "name": "HRM",
                "copy": "Simplify people management.",
                "icon": "BriefcaseBusiness",
                "href": "/extensions",
            },
            {
                "name": "Projects",
                "copy": "Deliver projects efficiently.",
                "icon": "ClipboardList",
                "href": "/extensions",
            },
            {
                "name": "Ticket Management",
                "copy": "Create exceptional customer support.",
                "icon": "Headphones",
                "href": "/extensions",
            },
            {
                "name": "Asset Management",
                "copy": "Control your complete asset lifecycle.",
                "icon": "Box",
                "href": "/extensions",
            },
            {
                "name": "Inventory",
                "copy": "Know what you have, where it is and when you need it.",
                "icon": "Package",
                "href": "/extensions",
            },
            {
                "name": "Finance",
                "copy": "Stay connected to your business finances.",
                "icon": "CircleDollarSign",
                "href": "/extensions",
            },
            {
                "name": "AI",
                "copy": "Bring intelligent automation into your operations.",
                "icon": "Bot",
                "href": "/extensions",
            },
        ],
    },
    "aiAutomation": {
        "eyebrow": "Pegatto AI Intelligence",
        "headline": "Automate the mundane.",
        "headlineAccent": "Focus on the meaningful.",
        "description": "Pegatto brings AI and automation into your everyday business processes.",
        "subheading": "From Manual Work to Intelligent Workflows.",
        "cta": {"text": "Discover Pegatto AI", "href": "#ai"},
        "backgroundVideo": AssetRef(
            "/videos/pegatto_ai_intelligence.mp4", "Pegatto AI Intelligence Video"
        ),
        "capabilities": _text_items(
            [
                "Qualify and score leads",
                "Generate marketing content",
                "Automate follow-ups",
                "Predict sales opportunities",
                "Summarize customer interactions",
                "Analyze business performance",
                "Create reports",
                "Assist employees",
                "Automate repetitive workflows",
                "Identify business trends",
            ]
        ),
    },
    "connectedBusiness": {
        "eyebrow": "Unified Ecosystem",
        "headline": "One Connected Business.",
        "headlineAccent": "One Source of Truth.",
        "description": (
            "Your business functions shouldn't operate in silos. Pegatto brings everything "
            "together in one unified ecosystem."
        ),
        "pillText": "Every extension works within the same connected ecosystem",
        "nodes": [
            {"label": "Marketing", "x": 10, "y": 20, "primary": False},
            {"label": "Support", "x": 10, "y": 50, "primary": False},
            {"label": "HR", "x": 10, "y": 80, "primary": False},
            {"label": "Customers", "x": 30, "y": 50, "primary": False},
            {"label": "Employees", "x": 30, "y": 80, "primary": False},
            {"label": "CRM", "x": 50, "y": 35, "primary": True},
            {"label": "Projects", "x": 50, "y": 80, "primary": False},
            {"label": "Sales", "x": 70, "y": 20, "primary": False},
            {"label": "Inventory", "x": 70, "y": 50, "primary": False},
            {"label": "Resources", "x": 70, "y": 80, "primary": False},
            {"label": "Finance", "x": 90, "y": 35, "primary": True},
            {"label": "Purchase", "x": 90, "y": 50, "primary": False},
        ],
    },
    "industries": {
        "eyebrow": "Built For You",
        "headline": "From MSMEs to",
        "headlineAccent": "Growing Enterprises",
        "description": (
            "Pegatto adapts to different business needs and scales with you across any industry."
        ),
        "items": [
            {
                "title": "Education",
                "copy": "Admissions, students, communication, fees, operations and analytics.",
            },
            {
                "title": "IT & SaaS",
                "copy": "CRM, sales, projects, support, subscriptions and customer success.",
            },
            {
                "title": "Manufacturing",
                "copy": "Sales, purchase, inventory, production, assets and business analytics.",
            },
            {
                "title": "Retail",
                "copy": "Customers, sales, inventory, purchasing, marketing and analytics.",
            },
            {
                "title": "Real Estate",
                "copy": "Leads, properties, follow-ups, sales, documents and customer management.",
            },
            {
                "title": "Professional Services",
                "copy": "CRM, projects, timesheets, billing, support and client management.",
            },
        ],
    },
    "whyPegatto": {
        "eyebrow": "Why Pegatto",
        "headline": "Business Software",
        "headlineAccent": "Without the Complexity",
        "description": (
            "We built Pegatto differently. A foundation designed to evolve with your ambitions "
            "without slowing you down."
        ),
        "pillars": [
            {"title": "Modular", "copy": "Use only what your business needs."},
            {"title": "Connected", "copy": "Keep your teams, data and processes connected."},
            {"title": "Flexible", "copy": "Configure Pegatto around your business processes."},
            {"title": "Automated", "copy": "Reduce repetitive tasks and improve productivity."},
            {"title": "Intelligent", "copy": "Use AI to make faster, smarter decisions."},
            {"title": "Scalable", "copy": "Start small and add capabilities as you grow."},
        ],
    },
    "pricing": {
        "headline": "Start Free.",
        "headlineAccent": "Add What You Need.",
        "tiers": [
            {
                "eyebrow": "Pegatto Core",
                "title": "Free",
                "description": (
                    "The foundation for your business. Everything you need to get started without limits."
                ),
                "featuresTitle": "Included in Core:",
                "features": _text_items(
                    [
                        "Organization management",
                        "Users & roles",
                        "Permissions",
                        "Dashboard",
                        "Notifications",
                        "Workflow foundation",
                        "Extension management",
                        "Basic integrations",
                    ]
                ),
                "buttonText": "Get Started Free",
                "buttonPrimary": False,
                "popular": False,
                "popularLabel": "",
                "link": "/contact",
            },
            {
                "eyebrow": "Pegatto Extensions",
                "title": "Install only what you need.",
                "description": (
                    "Pay as you grow by adding specialized capabilities to your core foundation."
                ),
                "featuresTitle": "Available extensions:",
                "features": _text_items(
                    [
                        "CRM & Sales",
                        "Marketing",
                        "HRM & Projects",
                        "Support & Assets",
                        "Inventory & Finance",
                        "Analytics & AI",
                    ]
                ),
                "buttonText": "Explore Extensions",
                "buttonPrimary": True,
                "popular": True,
                "popularLabel": "Most popular",
                "link": "/extensions",
            },
            {
                "eyebrow": "Pegatto Business",
                "title": "Connected capability at scale.",
                "description": (
                    "For businesses that need multiple connected extensions and advanced features."
                ),
                "featuresTitle": "Enterprise capabilities:",
                "features": _text_items(
                    [
                        "Multiple connected extensions",
                        "Advanced automation",
                        "Advanced analytics",
                        "Enterprise features",
                        "Priority support",
                    ]
                ),
                "buttonText": "Talk to Us",
                "buttonPrimary": False,
                "popular": False,
                "popularLabel": "",
                "link": "/contact",
            },
        ],
    },
    "finalCta": {
        "headline": "Your Business Is Unique. Your Software Should Be Too.",
        "description": (
            "Don't change your business to fit your software. Build your software around your "
            "business with Pegatto."
        ),
        "primaryCta": {"text": "Start Free", "href": "/contact"},
        "secondaryCta": {"text": "Explore Pegatto", "href": "/products"},
    },
    "seo": {
        "title": "Pegatto - The Modular Business Operating System",
        "description": (
            "Empower your enterprise with Pegatto: an intelligent, modular business operating "
            "system combining CRM, HRM, Inventory, Finance, and AI workflows."
        ),
        "primaryKeyword": "Pegatto",
        "ogImage": AssetRef("/images/pegatto-logo.png", "Pegatto Logo"),
    },
}


_ABOUT_PAGE_TEMPLATE: dict[str, Any] = {
    "hero": {
        "title": "About Pegatto",
        "subtitle": "Connect. Automate. Grow.",
        "description": (
            "Pegatto helps businesses simplify operations, automate processes, connect teams and "
            "data, and make better decisions with AI-powered insights.\n\n"
            "Built on years of experience in business process automation and enterprise software, "
            "Pegatto brings multiple business functions together on one flexible platform—helping "
            "organizations move from disconnected systems and manual processes to connected, "
            "intelligent operations."
        ),
    },
    "whoWeAre": {
        "title": "Who Are We",
        "paragraphs": _text_items(
            [
                "Pegatto is a Business Process Automation and AI-powered business platform designed to help organizations manage, automate, and improve their day-to-day operations.",
                "We understand that every organization works differently. Processes, approval structures, reporting requirements, customer journeys, and operational challenges vary from business to business.",
                "That is why Pegatto is designed as a modular and configurable platform rather than a rigid, one-size-fits-all application.",
                "Organizations can start with the capabilities they need today and expand as their requirements grow.",
                "One Platform. Multiple Processes. Connected Business.",
            ]
        ),
    },
    "ourStory": {
        "eyebrow": "HISTORY & BACKGROUND",
        "title": "Our Story",
        "originsLabel": "Our Origins",
        "paragraphs": _text_items(
            [
                "Pegatto is built on the experience of Foyer Technology Pvt. Ltd., founded in 2011 with a focus on Business Process Automation, enterprise applications, custom software solutions, and technology consulting.",
                "Over the years, our experience working with businesses across different functions and industries revealed a common challenge:",
                "Businesses have plenty of software—but their processes, people, applications, and data often remain disconnected.",
                "Teams repeatedly enter the same information into different systems. Approvals depend on emails and phone calls. Management reports require manual consolidation. Follow-ups are missed. Data exists, but actionable insights are difficult to obtain.",
                "Pegatto was created to address this challenge.",
                "Our objective is to provide businesses with a connected platform where processes can be digitized, automated, monitored, analyzed, and continuously improved.",
            ]
        ),
        "image": AssetRef(
            "/images/about/about_story.jpg", "Pegatto Connected Architecture"
        ),
        "imageAlt": "Pegatto Connected Architecture",
    },
    "capabilities": {
        "eyebrow": "PLATFORM CAPABILITIES",
        "title": "What Pegatto Does",
        "description": (
            "Pegatto connects the complete business journey—from the first customer enquiry to "
            "sales, operations, employees, projects, service, finance, reporting, and management "
            "insights.\n\nThe platform can support capabilities including:"
        ),
        "visualTitle": "Unified Data Core",
        "visualDescription": (
            "Experience real-time synchronization across all your business functions in one "
            "powerful command center."
        ),
        "visualImage": AssetRef(
            "/images/about/about_platform.jpg", "Pegatto Platform Dashboard Abstract"
        ),
        "visualImageAlt": "Pegatto Platform Dashboard Abstract",
        "items": [
            {
                "title": "CRM & Lead Management",
                "description": (
                    "Capture enquiries, qualify leads, manage follow-ups, pipelines, opportunities, "
                    "and customer relationships."
                ),
            },
            {
                "title": "Marketing Automation",
                "description": (
                    "Plan campaigns, manage customer engagement, automate communication, and measure "
                    "campaign performance."
                ),
            },
            {
                "title": "Sales Management",
                "description": (
                    "Manage opportunities, quotations, proposals, sales activities, targets, "
                    "forecasts, and conversions."
                ),
            },
            {
                "title": "Project & Task Management",
                "description": (
                    "Plan projects, allocate resources, manage tasks and milestones, monitor "
                    "delivery, and track performance."
                ),
            },
            {
                "title": "People & HR Management",
                "description": (
                    "Manage employees, attendance, leave, payroll, performance, recruitment, and "
                    "employee lifecycle processes."
                ),
            },
            {
                "title": "Customer Service & Ticketing",
                "description": (
                    "Manage customer requests, complaints, service tickets, SLAs, escalation, and "
                    "resolution."
                ),
            },
            {
                "title": "Asset Management",
                "description": (
                    "Track organizational assets, assignments, maintenance, movement, and lifecycle."
                ),
            },
            {
                "title": "Inventory & Purchase Management",
                "description": (
                    "Manage suppliers, purchase requirements, procurement, inventory, stock "
                    "movements, and replenishment."
                ),
            },
            {
                "title": "Finance & Business Reporting",
                "description": (
                    "Connect operational and financial information to improve visibility and "
                    "management control."
                ),
            },
            {
                "title": "Analytics & Business Intelligence",
                "description": (
                    "Transform operational data into dashboards, trends, alerts, forecasts, and "
                    "actionable insights."
                ),
            },
            {
                "title": "AI & Automation",
                "description": (
                    "Use AI to assist with qualification, recommendations, predictions, summaries, "
                    "alerts, follow-ups, and decision support."
                ),
            },
        ],
    },
    "industries": {
        "title": "Built for Different Industries",
        "description": "Pegatto combines a common technology platform with industry-focused solutions.",
        "items": [
            {
                "title": "Pegatto Education",
                "description": (
                    "For schools, colleges, coaching centres, institutions, and universities—covering "
                    "admissions, students, parents, teachers, academics, fees, communication, "
                    "reporting, and institutional management."
                ),
                "href": "/industries/pegatto-education",
            },
            {
                "title": "Pegatto IT",
                "description": (
                    "For software and IT service companies—from lead management and estimation to "
                    "proposals, resource planning, project execution, testing, delivery, and "
                    "customer management."
                ),
                "href": "/industries/pegatto-it",
            },
            {
                "title": "Pegatto Retail",
                "description": (
                    "For retailers and multi-store businesses—covering POS, billing, inventory, "
                    "purchasing, loyalty, offers, customer engagement, returns, analytics, and "
                    "stock management."
                ),
                "href": "/industries/pegatto-retail",
            },
            {
                "title": "Pegatto Real Estate",
                "description": (
                    "For developers, brokers, property companies, rental businesses, and coworking "
                    "operators—covering lead generation, site visits, bookings, payments, "
                    "collections, documentation, registration, and handover."
                ),
                "href": "/industries/pegatto-real-estate",
            },
            {
                "title": "Pegatto People",
                "description": (
                    "A comprehensive people-management solution covering recruitment, employee "
                    "administration, attendance, leave, payroll, appraisal, employee exits, and "
                    "HR analytics."
                ),
                "href": "/products/pegatto-people",
            },
        ],
    },
    "visionMission": {
        "visionTitle": "Our Vision",
        "visionParagraphs": _text_items(
            [
                "To create an intelligent and connected business ecosystem where technology handles repetitive processes and people focus on decisions, relationships, innovation, and growth.",
                "We envision Pegatto becoming a platform that organizations can continuously extend as their businesses evolve.",
            ]
        ),
        "missionTitle": "Our Mission",
        "missionDescription": (
            "Our mission is to make enterprise-grade automation accessible, practical, and "
            "scalable.\n\nWe aim to:"
        ),
        "missionItems": _text_items(
            [
                "Digitize manual and fragmented business processes.",
                "Connect departments, applications, people, and information.",
                "Automate repetitive activities and workflows.",
                "Provide real-time operational visibility.",
                "Use AI to convert business data into actionable insights.",
                "Improve employee and customer experiences.",
                "Help organizations scale without unnecessarily increasing operational complexity.",
            ]
        ),
    },
    "whyPegatto": {
        "title": "Why Pegatto?",
        "items": [
            {
                "title": "Modular by Design",
                "description": (
                    "You don't have to implement everything at once.\n\n"
                    "Start with the modules and processes that matter most to your organization "
                    "and expand when you are ready."
                ),
            },
            {
                "title": "Configurable Around Your Business",
                "description": (
                    "Your business should not have to completely change the way it works simply to "
                    "fit software.\n\n"
                    "Pegatto can be configured around organizational structures, workflows, "
                    "approvals, roles, reports, and business requirements."
                ),
            },
            {
                "title": "AI at the Point of Work",
                "description": (
                    "Pegatto is designed to make AI useful inside everyday business processes—not "
                    "as a separate tool.\n\n"
                    "AI capabilities can help organizations identify opportunities, prioritize "
                    "activities, summarize information, detect exceptions, predict outcomes, "
                    "recommend actions, and improve decision-making."
                ),
            },
            {
                "title": "One Connected View",
                "description": (
                    "Instead of maintaining isolated information across multiple departments and "
                    "applications, Pegatto helps create a connected operational environment.\n\n"
                    "One customer. One process. One source of information. Multiple business functions."
                ),
            },
            {
                "title": "Built to Scale",
                "description": (
                    "Whether an organization starts with a single process, department, branch, or "
                    "business unit, Pegatto is designed to grow alongside its operations."
                ),
            },
        ],
    },
    "approach": {
        "title": "Our Approach",
        "subtitle": "Connect → Automate → Analyze → Predict → Grow",
        "items": [
            {
                "title": "Connect",
                "description": "Bring people, processes, applications, and business information together.",
            },
            {
                "title": "Automate",
                "description": (
                    "Reduce repetitive work through workflows, alerts, approvals, assignments, "
                    "and intelligent automation."
                ),
            },
            {
                "title": "Analyze",
                "description": (
                    "Use dashboards, reports, KPIs, and analytics to understand what is happening "
                    "across the organization."
                ),
            },
            {
                "title": "Predict",
                "description": (
                    "Apply AI and historical data to identify risks, opportunities, trends, and "
                    "likely outcomes."
                ),
            },
            {
                "title": "Grow",
                "description": (
                    "Use better processes and better information to improve productivity, customer "
                    "experience, profitability, and scalability."
                ),
            },
        ],
    },
    "philosophy": {
        "title": "More Than Software",
        "paragraphs": _text_items(
            [
                "Digital transformation is not simply about installing another application.",
                "It is about understanding how work actually happens, identifying unnecessary steps, connecting information, automating repetitive activities, and giving people the right information at the right time.",
                "That philosophy is at the heart of Pegatto.",
                "We combine business process understanding, software engineering, automation, analytics, and AI to help organizations build more efficient ways of working.",
            ]
        ),
        "futureTitle": "The Future of Pegatto",
        "futureDescription": (
            "We are building Pegatto as an evolving business platform with a growing ecosystem of "
            "Core Modules, Industry Solutions, Extensions, Integrations, Automation, Analytics, and "
            "AI capabilities.\n\nOur goal is simple:"
        ),
        "futureItems": _text_items(
            [
                "Less manual work.",
                "Fewer disconnected systems.",
                "Better visibility.",
                "Faster decisions.",
                "Stronger customer experiences.",
                "Smarter business growth.",
            ]
        ),
    },
    "cta": {
        "title": "Let's Build a Smarter Business",
        "paragraphs": _text_items(
            [
                "Whether you want to automate one process or transform operations across your organization, Pegatto gives you a platform to start small and scale.",
                "Connect your business.\n\nAutomate your processes.\n\nTurn your data into intelligence.\n\nGrow with confidence.\n\nPegatto — Connect. Automate. Grow.",
            ]
        ),
        "buttons": [
            {"label": "Request a Demo", "href": "/contact"},
            {"label": "Talk to Our Team", "href": "/contact"},
            {"label": "Explore Pegatto Solutions", "href": "/#extensions"},
        ],
    },
    "seo": {
        "title": "About Pegatto",
        "description": (
            "Learn why we built Pegatto: a modular, connected business platform combining CRM, "
            "HRM, Inventory, Finance, and AI on a robust, free core."
        ),
        "primaryKeyword": "About Pegatto",
        "ogImage": AssetRef("/images/pegatto-logo.png", "Pegatto Logo"),
    },
}


_PRODUCTS_PAGE_TEMPLATE: dict[str, Any] = {
    "hero": {
        "badge": "Products & Solutions",
        "headline": "Pegatto",
        "headlineAccent": "Ecosystem",
        "description": (
            "Explore intelligent modular tools, specialized industry operating systems, and "
            "autonomous workflow engines designed to connect your entire organization."
        ),
        "cta": {"text": "ASK FOR A FREE DEMO", "href": "/contact"},
        "searchPlaceholder": "Search products and solutions...",
    },
    "catalog": [
        {
            "id": "education",
            "name": "Pegatto Education",
            "category": "industry",
            "categoryLabel": "Industry Solution",
            "badge": "Campus & Academics",
            "headline": "Empowering Education. Improving Student Success.",
            "description": (
                "An all-in-one student intelligence and campus management platform. Connect "
                "enquiries, admissions, timetables, examinations, fee collection, and parent "
                "communication."
            ),
            "tags": _text_items(
                ["Student Lifecycle", "Fee Management", "LMS & Exams", "Parent Portal"]
            ),
            "href": "/industries/pegatto-education",
            "image": AssetRef(
                "/images/education/overview-introduction-1.png",
                "Pegatto Education Management Dashboard",
            ),
            "imageAlt": "Pegatto Education Management Dashboard",
            "accentColor": "#CAFB01",
            "accentGlow": "rgba(202,251,1,0.15)",
        },
        {
            "id": "it",
            "name": "Pegatto IT",
            "category": "industry",
            "categoryLabel": "Industry Solution",
            "badge": "Tech Ops & Delivery",
            "headline": "From Sales Pipeline to Successful Project Delivery.",
            "description": (
                "Connect estimation, sprint tracking, resource capacity, software QA, and client "
                "collaboration into a unified command center for tech companies."
            ),
            "tags": _text_items(
                [
                    "Sprint Planning",
                    "Pipeline to Delivery",
                    "Asset Tracking",
                    "Client Collaboration",
                ]
            ),
            "href": "/industries/pegatto-it",
            "image": AssetRef(
                "/images/IT/Manage Sales-11.png", "Pegatto IT Project Delivery & CRM"
            ),
            "imageAlt": "Pegatto IT Project Delivery & CRM",
            "accentColor": "#fade64",
            "accentGlow": "rgba(250,222,100,0.15)",
        },
        {
            "id": "retail",
            "name": "Pegatto Retail",
            "category": "industry",
            "categoryLabel": "Industry Solution",
            "badge": "Commerce & POS",
            "headline": "Connected Multi-Store Inventory & Point of Sale.",
            "description": (
                "Synchronize POS billing, warehouse inventory transfers, customer loyalty "
                "rewards, and automated reordering across all retail locations."
            ),
            "tags": _text_items(
                [
                    "POS Checkout",
                    "Multi-Store Stock",
                    "Customer Loyalty",
                    "Automated Restock",
                ]
            ),
            "href": "/industries/pegatto-retail",
            "image": AssetRef(
                "/images/retail/One connected.png", "Pegatto Retail & POS Management"
            ),
            "imageAlt": "Pegatto Retail & POS Management",
            "accentColor": "#34d399",
            "accentGlow": "rgba(52,211,153,0.15)",
        },
        {
            "id": "real-estate",
            "name": "Pegatto Real Estate",
            "category": "industry",
            "categoryLabel": "Industry Solution",
            "badge": "Property & Tenants",
            "headline": "Unified Property, Lease & Resident Operations.",
            "description": (
                "Modern real estate management made effortless. Oversee multi-property "
                "portfolios, automate lease agreements, collect rent, and resolve maintenance tickets."
            ),
            "tags": _text_items(
                [
                    "Property Inventory",
                    "Lease Automation",
                    "Tenant Portal",
                    "Maintenance Desk",
                ]
            ),
            "href": "/industries/pegatto-real-estate",
            "image": AssetRef(
                "/images/realestate/overview-introduction.png",
                "Pegatto Real Estate Portfolio Platform",
            ),
            "imageAlt": "Pegatto Real Estate Portfolio Platform",
            "accentColor": "#60a5fa",
            "accentGlow": "rgba(96,165,250,0.15)",
        },
        {
            "id": "people",
            "name": "Pegatto People",
            "category": "core",
            "categoryLabel": "Core Platform",
            "badge": "HRM & Payroll",
            "headline": "Simplify HR. Automate Payroll. Empower Your People.",
            "description": (
                "The complete employee and payroll management ecosystem. Connect recruitment, "
                "attendance, leave, automated payroll, appraisals, and employee self-service."
            ),
            "tags": _text_items(
                [
                    "Workforce Directory",
                    "Automated Payroll",
                    "Appraisals & Shifts",
                    "Self-Service Portal",
                ]
            ),
            "href": "/products/pegatto-people",
            "image": AssetRef(
                "https://images.unsplash.com/photo-1552664730-d307ca884978?q=80&w=1200&auto=format&fit=crop",
                "Pegatto People HRM & Payroll Dashboard",
            ),
            "imageAlt": "Pegatto People HRM & Payroll Dashboard",
            "accentColor": "#c9a7fc",
            "accentGlow": "rgba(201,167,252,0.15)",
        },
        {
            "id": "qintra",
            "name": "Qintra",
            "category": "core",
            "categoryLabel": "AI Engine",
            "badge": "Autonomous Intelligence",
            "headline": "Cross-Module AI Agents & Autonomous Business Ops.",
            "description": (
                "Autonomous intelligence designed to orchestrate your business data. Automate "
                "repetitive tasks, predict business anomalies, and generate real-time execution insights."
            ),
            "tags": _text_items(
                [
                    "Workflow Agents",
                    "Predictive Analysis",
                    "Anomaly Detection",
                    "Smart Automation",
                ]
            ),
            "href": "/products/qintra",
            "image": AssetRef(
                "https://images.unsplash.com/photo-1551288049-bebda4e38f71?q=80&w=1200&auto=format&fit=crop",
                "Qintra Business Intelligence Platform",
            ),
            "imageAlt": "Qintra Business Intelligence Platform",
            "accentColor": "#38bdf8",
            "accentGlow": "rgba(56,189,248,0.15)",
        },
    ],
    "seo": {
        "title": "Products & Solutions",
        "description": (
            "Explore Pegatto’s complete ecosystem of modular business platforms, autonomous AI "
            "tools, and specialized industry solutions for Education, IT, Real Estate, and Retail."
        ),
        "primaryKeyword": "Pegatto Products",
        "ogImage": AssetRef("/images/pegatto-logo.png", "Pegatto Logo"),
    },
}


_PARTNERS_PAGE_TEMPLATE: dict[str, Any] = {
    "hero": {
        "badge": "Pegatto Global Implementation Partner Program",
        "headlinePrefix": "Your Expertise.",
        "headlineAccent": "Our Technology.",
        "headlineSuffix": "Unlimited Opportunities.",
        "subtitle": (
            "Join a global partnership initiative by Foyer Technology Pvt. Ltd. Help businesses "
            "transform their operations through intelligent automation, AI-powered applications, "
            "and industry-specific software solutions—while building a profitable, sustainable "
            "consulting business of your own."
        ),
        "primaryCta": {"text": "Become a Pegatto Partner", "href": "/partners/register"},
        "secondaryCtaLabel": "Estimate Your Earnings",
    },
    "metrics": {
        "targetPartners": "100,000",
        "feeSharePercent": 50,
        "trainingHours": 50,
        "platformsCount": 6,
        "registrationFeeInr": 50,
    },
    "ecosystem": {
        "badge": "The Partnership Model",
        "headline": "One Platform. Multiple Products.",
        "headlineAccent": "Global Opportunities.",
        "description": (
            "You do not need to invest years building software products from scratch. Pegatto "
            "builds, maintains, and upgrades the technology—you focus on delivering high-value "
            "implementation and consulting services to clients."
        ),
        "pegattoProvidesTitle": "Pegatto Provides",
        "pegattoProvides": _text_items(
            [
                "6 enterprise-grade business software platforms",
                "Cloud infrastructure, security & automatic upgrades",
                "50-hour structured partner training & certification",
                "Technical documentation, playbooks & sandbox environments",
                "Qintra AI automation & modular Extension Store",
                "Centralized Partner Portal & brand marketing",
            ]
        ),
        "partnersDeliverTitle": "Partners Deliver",
        "partnersDeliver": _text_items(
            [
                "Customer discovery, onboarding & requirement mapping",
                "Platform setup, workflow & policy configuration",
                "Legacy data cleansing, migration & testing",
                "End-user and administrator training workshops",
                "Deployment assistance & first-line implementation support",
                "Add-on & paid extension recommendations",
            ]
        ),
        "flywheelSteps": [
            {
                "badge": "Stage 01",
                "title": "Free Pegatto Core",
                "desc": (
                    "Customers start with essential business features at zero subscription cost, "
                    "removing adoption friction."
                ),
            },
            {
                "badge": "Stage 02",
                "title": "Partner Implementation",
                "desc": (
                    "Customers engage certified partners for professional setup, configuration, "
                    "data migration, and training."
                ),
            },
            {
                "badge": "Stage 03",
                "title": "Adoption & Growth",
                "desc": (
                    "As teams scale, new departments, users, and complex cross-departmental "
                    "workflows emerge."
                ),
            },
            {
                "badge": "Stage 04",
                "title": "Paid Add-ons & Services",
                "desc": (
                    "Partners recommend AI tools, integrations, and extensions—creating continuous "
                    "service opportunities."
                ),
            },
        ],
    },
    "platformsSection": {
        "badge": "6 Industry Platforms",
        "headline": "Multiple Industries,",
        "headlineAccent": "One Partnership",
        "description": (
            "As a Pegatto Implementation Partner, you can specialize in one or more of our "
            "industry-tailored platforms to serve clients in your region or vertical."
        ),
        "platforms": [
            {
                "id": "education",
                "name": "Pegatto Education",
                "subtitle": "Unified Academic & Institutional Management",
                "description": (
                    "End-to-end school admissions, student management, fee collection, attendance, "
                    "assessments, parent engagement, and AI-powered academic insights."
                ),
                "targetAudience": "Schools, colleges, coaching centres, and educational institutions.",
                "keyCapabilities": _text_items(
                    [
                        "Student Admissions & Lifecycle",
                        "Automated Fee Collection & Receipts",
                        "Attendance, Grading & Assessments",
                        "Parent Engagement Portal",
                        "AI-Driven Academic Analytics",
                    ]
                ),
                "partnerRole": (
                    "Academic calendar setup, student & fee data migration, staff training, and "
                    "parent app onboarding."
                ),
                "iconName": "GraduationCap",
                "href": "/industries/pegatto-education",
            },
            {
                "id": "it",
                "name": "Pegatto IT",
                "subtitle": "Project Delivery, Sprint & Resource Operations",
                "description": (
                    "Complete lead management, sales pipelines, project estimation, resource "
                    "allocation, agile sprint planning, delivery tracking, and engineering analytics."
                ),
                "targetAudience": (
                    "IT companies, software development firms, and technology service providers."
                ),
                "keyCapabilities": _text_items(
                    [
                        "Tech Sales Pipeline & Estimation",
                        "Agile Sprint & Backlog Management",
                        "Resource Capacity & Allocation",
                        "Milestone & Billing Tracking",
                        "Delivery Velocity Analytics",
                    ]
                ),
                "partnerRole": (
                    "Workflow customization, repository/issue migration, billing integration, and "
                    "team agile onboarding."
                ),
                "iconName": "Code2",
                "href": "/industries/pegatto-it",
            },
            {
                "id": "retail",
                "name": "Pegatto Retail",
                "subtitle": "Omnichannel POS, Inventory & Loyalty Engine",
                "description": (
                    "High-speed POS billing, real-time inventory, barcode management, promotional "
                    "offers, customer loyalty programs, and multi-store retail analytics."
                ),
                "targetAudience": (
                    "Retail shops, supermarkets, boutiques, and multi-outlet retail chains."
                ),
                "keyCapabilities": _text_items(
                    [
                        "Fast Barcode & POS Billing",
                        "Multi-Store Stock & Warehouse Sync",
                        "Promotions, Discounts & Loyalty",
                        "Supplier & Purchase Automation",
                        "Real-Time Margin & Sales Insights",
                    ]
                ),
                "partnerRole": (
                    "POS hardware configuration, SKU/barcode catalog import, tax setup, and "
                    "cashier counter training."
                ),
                "iconName": "ShoppingBag",
                "href": "/industries/pegatto-retail",
            },
            {
                "id": "real-estate",
                "name": "Pegatto Real Estate",
                "subtitle": "Property Lead, Site Visit & Handover Platform",
                "description": (
                    "Specialized property lead management, automated site visit scheduling, unit "
                    "bookings, installment tracking, buyer communication, and handover workflows."
                ),
                "targetAudience": (
                    "Builders, real estate developers, channel partners, and property agencies."
                ),
                "keyCapabilities": _text_items(
                    [
                        "High-Intent Property Lead Capture",
                        "Site Visit Scheduling & Follow-ups",
                        "Tower/Unit Inventory & Bookings",
                        "Milestone & Installment Demands",
                        "Customer Handover & Documentation",
                    ]
                ),
                "partnerRole": (
                    "Project inventory mapping, payment plan configuration, CRM lead source "
                    "integration, and sales team training."
                ),
                "iconName": "Building2",
                "href": "/industries/pegatto-real-estate",
            },
            {
                "id": "people",
                "name": "Pegatto People",
                "subtitle": "Modern HRMS, Payroll & Talent Operations",
                "description": (
                    "Comprehensive HRMS covering biometric/geo attendance, leave policies, "
                    "automated payroll, recruitment pipelines, performance appraisals, and employee "
                    "self-service."
                ),
                "targetAudience": (
                    "Growing businesses, HR consultancies, and multi-branch enterprises."
                ),
                "keyCapabilities": _text_items(
                    [
                        "Core HRMS & Employee Directory",
                        "Attendance, Shifts & Leave Policies",
                        "Automated Compliance & Payroll",
                        "Applicant Tracking & Onboarding",
                        "OKRs, Appraisals & Self-Service",
                    ]
                ),
                "partnerRole": (
                    "Company policy structuring, salary/tax component configuration, historical "
                    "employee import, and HR rollout."
                ),
                "iconName": "Users",
                "href": "/products/pegatto-people",
            },
            {
                "id": "crm",
                "name": "Pegatto CRM",
                "subtitle": "Intelligent Revenue & Customer Engagement Suite",
                "description": (
                    "Omnichannel lead capture, contact lifecycle management, visual sales pipelines, "
                    "follow-up automation, customer ticketing, and AI-driven deal insights."
                ),
                "targetAudience": (
                    "Small businesses, startups, B2B sales teams, and scaling enterprises."
                ),
                "keyCapabilities": _text_items(
                    [
                        "Omnichannel Lead Capture & Routing",
                        "Visual Deal Pipelines & Forecasting",
                        "Automated Follow-up Sequences",
                        "Customer Support & SLA Ticketing",
                        "Qintra AI Sales Insights",
                    ]
                ),
                "partnerRole": (
                    "Sales pipeline design, email/WhatsApp automation setup, legacy CRM migration, "
                    "and sales rep coaching."
                ),
                "iconName": "TrendingUp",
                "href": "/products",
            },
        ],
    },
    "calculatorSection": {
        "badge": "Implementation Fee Sharing",
        "headline": "Transparent",
        "headlineAccent": "50% Revenue Share",
        "headlineSuffix": "Model",
        "description": (
            "Pegatto rewards implementation partners generously for successful customer onboarding, "
            "configuration, and deployment. Estimate your monthly and annual consulting revenue "
            "potential below."
        ),
        "partnerShareLabel": "Your Partner Share",
        "partnerShareDesc": (
            "Direct payout for customer onboarding, setup, data migration & user training."
        ),
        "platformShareLabel": "Pegatto Platform Share",
        "platformShareDesc": (
            "Covers cloud infrastructure, R&D, product updates, partner academy & ecosystem support."
        ),
        "feePresets": [
            {"amount": 10000},
            {"amount": 20000},
            {"amount": 30000},
            {"amount": 50000},
        ],
    },
    "roadmapSection": {
        "badge": "How It Works",
        "headline": "Your 4-Stage",
        "headlineAccent": "Partner Onboarding",
        "headlineSuffix": "Journey",
        "description": (
            "From initial registration to certified partner activation, we provide a structured "
            "path to launch and scale your Pegatto implementation practice."
        ),
        "steps": [
            {
                "step": "01",
                "title": "Online Registration & Profile",
                "subtitle": "Submit your partner application",
                "description": (
                    "Complete the online partner enrollment form with your professional or company "
                    "profile, location, and preferred Pegatto product specializations."
                ),
                "deliverables": _text_items(
                    [
                        "Select Individual or Company entity",
                        "Choose target industry platforms",
                        "Verify email & mobile via OTP",
                    ]
                ),
            },
            {
                "step": "02",
                "title": "Verification & Enrollment",
                "subtitle": "Complete KYC & ₹50 nominal fee",
                "description": (
                    "Submit basic identity/business verification documents, pay the proposed ₹50 "
                    "registration fee, and digitally accept the Pegatto Partner Agreement."
                ),
                "deliverables": _text_items(
                    [
                        "Proposed ₹50 nominal registration fee",
                        "Fast-track KYC & profile verification",
                        "Digital partner agreement acceptance",
                    ]
                ),
            },
            {
                "step": "03",
                "title": "50-Hour Training Academy",
                "subtitle": "Master products & implementation",
                "description": (
                    "Access the Pegatto Training Academy to complete 50 hours of structured "
                    "functional, technical, migration, and scenario-based implementation training."
                ),
                "deliverables": _text_items(
                    [
                        "7 structured learning modules",
                        "Hands-on configuration labs",
                        "Minimum 80% certification score",
                    ]
                ),
            },
            {
                "step": "04",
                "title": "Activation & Client Delivery",
                "subtitle": "Implement, earn 50% share & grow",
                "description": (
                    "Receive your official Pegatto Partner ID, access the Partner Portal, onboard "
                    "customers, deliver implementation services, and earn a 50% revenue share."
                ),
                "deliverables": _text_items(
                    [
                        "Unique Certified Partner ID",
                        "50% implementation fee revenue share",
                        "Continuous add-on & extension opportunities",
                    ]
                ),
            },
        ],
    },
    "trainingSection": {
        "badge": "Partner Academy",
        "headline": "50-Hour Training &",
        "headlineAccent": "Certification Academy",
        "description": (
            "Pegatto provides a structured 50-hour curriculum focused on practical exercises, "
            "real-world customer scenarios, and end-to-end implementation readiness."
        ),
        "credentialBadge": "Official Credential",
        "credentialTitle": "Certification Standards",
        "credentialDesc": (
            "Upon completing all 7 modules (50 hours total), partners undergo a final practical "
            "evaluation to unlock official implementation status."
        ),
        "standards": _text_items(
            [
                "Minimum 80% assessment score across modules",
                "100% completion of mandatory practical exercises",
                "Unique Partner ID & Partner Portal activation",
                "Access to recorded sessions, manuals & sandboxes",
            ]
        ),
        "curriculum": [
            {
                "moduleNo": 1,
                "title": "Pegatto Product Overview & Business Model",
                "durationHours": 5,
                "assessmentType": "Knowledge Quiz",
                "description": (
                    "Understand the Pegatto ecosystem, Free Core + Paid Extensions architecture, "
                    "value proposition, and partner code of conduct."
                ),
            },
            {
                "moduleNo": 2,
                "title": "Product Modules & Functional Training",
                "durationHours": 15,
                "assessmentType": "Module Assessment",
                "description": (
                    "Deep dive into core functional workflows across Education, IT, Retail, "
                    "Real Estate, People (HRMS), and CRM platforms."
                ),
            },
            {
                "moduleNo": 3,
                "title": "Configuration & Implementation Workflows",
                "durationHours": 10,
                "assessmentType": "Practical Exercise",
                "description": (
                    "Master tenant provisioning, organization hierarchy setup, custom fields, "
                    "role-based access control, and workflow rules."
                ),
            },
            {
                "moduleNo": 4,
                "title": "Data Migration, Integrations & Testing",
                "durationHours": 8,
                "assessmentType": "Practical Test",
                "description": (
                    "Learn structured data cleansing, CSV/API bulk imports, third-party webhook "
                    "integrations, and UAT validation checklists."
                ),
            },
            {
                "moduleNo": 5,
                "title": "Customer Onboarding & End-User Training",
                "durationHours": 5,
                "assessmentType": "Scenario Exercise",
                "description": (
                    "Best practices for conducting discovery workshops, training customer admins "
                    "and teams, and driving go-live adoption."
                ),
            },
            {
                "moduleNo": 6,
                "title": "Paid Add-ons, Extensions & Growth Opportunities",
                "durationHours": 4,
                "assessmentType": "Commercial Quiz",
                "description": (
                    "Identify genuine customer expansion needs across AI automation, extra "
                    "storage, advanced analytics, and marketplace extensions."
                ),
            },
            {
                "moduleNo": 7,
                "title": "Practical Assessment & Final Certification",
                "durationHours": 3,
                "assessmentType": "Final Evaluation",
                "description": (
                    "Complete an end-to-end capstone implementation scenario and achieve at least "
                    "an 80% score to earn official certification."
                ),
            },
        ],
    },
    "audienceSection": {
        "badge": "Partner Eligibility",
        "headline": "Who Can Become a",
        "headlineAccent": "Pegatto Partner?",
        "description": (
            "We welcome applications from individuals and organizations with a passion for "
            "technology, customer success, and entrepreneurship."
        ),
        "profiles": [
            {
                "title": "Independent IT Consultants & Freelancers",
                "description": (
                    "Software professionals and technical freelancers looking to build a recurring "
                    "implementation and advisory practice without building products from scratch."
                ),
                "iconName": "UserCheck",
                "highlights": _text_items(
                    [
                        "Zero product R&D cost",
                        "Flexible independent schedule",
                        "Direct 50% service fee split",
                    ]
                ),
            },
            {
                "title": "IT Consulting & Implementation Agencies",
                "description": (
                    "Established technology service firms seeking to expand their portfolio with "
                    "a modern, AI-ready multi-industry software suite."
                ),
                "iconName": "Building",
                "highlights": _text_items(
                    [
                        "Multi-consultant certification",
                        "6 high-demand industry verticals",
                        "Predictable delivery playbooks",
                    ]
                ),
            },
            {
                "title": "ERP, CRM & HRMS Specialists",
                "description": (
                    "Domain experts who already understand business processes in HR, finance, "
                    "sales, or operations and can translate client needs into working systems."
                ),
                "iconName": "Briefcase",
                "highlights": _text_items(
                    [
                        "Rapid functional mastery",
                        "High client conversion via Free Core",
                        "Long-term client retention",
                    ]
                ),
            },
            {
                "title": "Digital Transformation & Automation Experts",
                "description": (
                    "Workflow architects helping traditional SMBs and institutions modernize legacy "
                    "spreadsheets into connected cloud operations."
                ),
                "iconName": "Cpu",
                "highlights": _text_items(
                    [
                        "Qintra AI & automation tools",
                        "Modular extension store",
                        "Measurable client ROI",
                    ]
                ),
            },
            {
                "title": "Software Training Institutes & Entrepreneurs",
                "description": (
                    "Educators and business leaders capable of training local teams and guiding "
                    "regional organizations through digital adoption."
                ),
                "iconName": "Award",
                "highlights": _text_items(
                    [
                        "Structured 50h curriculum",
                        "Local market leadership",
                        "Scalable service model",
                    ]
                ),
            },
            {
                "title": "System Integrators & Managed Service Providers",
                "description": (
                    "Hardware, POS, and IT infrastructure providers who want to bundle Pegatto "
                    "Retail, Education, or People with their on-site deployments."
                ),
                "iconName": "Network",
                "highlights": _text_items(
                    [
                        "Turnkey software + hardware synergy",
                        "Dedicated partner portal",
                        "Ongoing support opportunities",
                    ]
                ),
            },
        ],
    },
    "faqSection": {
        "badge": "Partner FAQ",
        "headline": "Frequently Asked",
        "headlineAccent": "Questions",
        "description": (
            "Everything you need to know about eligibility, commercial terms, training, and "
            "partner delivery."
        ),
        "faqs": [
            {
                "question": "What is the Pegatto Global Implementation Partner Program?",
                "answer": (
                    "It is a global partnership initiative by Foyer Technology Pvt. Ltd. that "
                    "authorizes qualified individuals and companies to onboard, configure, train, "
                    "and support customers across Pegatto’s 6 business platforms while earning "
                    "50% of the implementation fee."
                ),
                "category": "general",
            },
            {
                "question": "How does the 50% implementation fee sharing model work?",
                "answer": (
                    "For eligible customer implementation projects delivered by a certified partner, "
                    "the implementation fee is shared transparently: 50% goes to the Implementation "
                    "Partner and 50% to Pegatto, subject to project completion milestones and "
                    "commercial terms in the Partner Agreement."
                ),
                "category": "commercials",
            },
            {
                "question": (
                    "Why does Pegatto offer a Free Core platform, and how does that help partners?"
                ),
                "answer": (
                    "Because customers can start using essential Pegatto features at zero software "
                    "subscription cost, adoption friction is dramatically lower. Customers still "
                    "require professional setup, data migration, workflow customization, staff "
                    "training, and paid extensions—creating continuous high-value work for partners."
                ),
                "category": "commercials",
            },
            {
                "question": (
                    "What is included in the 50-hour training and certification program?"
                ),
                "answer": (
                    "The 50-hour curriculum covers 7 modules: Product Overview (5h), Functional "
                    "Training (15h), Configuration (10h), Data Migration & Testing (8h), Customer "
                    "Onboarding (5h), Paid Extensions (4h), and Final Practical Certification (3h). "
                    "Partners must complete all modules and score at least 80% to be certified."
                ),
                "category": "training",
            },
            {
                "question": "What is the proposed ₹50 registration fee?",
                "answer": (
                    "To ensure genuine applicant commitment and cover basic verification workflows, "
                    "enrollment includes a proposed nominal ₹50 registration fee. Full commercial "
                    "terms, tax applicability, and regional pricing are confirmed during formal onboarding."
                ),
                "category": "general",
            },
            {
                "question": "Do I need to know how to code or build software to become a partner?",
                "answer": (
                    "No software product development from scratch is required. If you have strong "
                    "technical aptitude, business process understanding, customer communication "
                    "skills, and complete the 50-hour Pegatto certification, you can build a "
                    "thriving implementation practice."
                ),
                "category": "general",
            },
            {
                "question": "How are customer implementation projects assigned to partners?",
                "answer": (
                    "Once certified and activated with a Partner ID, partners can onboard their own "
                    "client leads as well as receive customer allocations based on product "
                    "certification, geographic region, capacity, and performance ratings as the "
                    "Partner Portal rolls out."
                ),
                "category": "delivery",
            },
        ],
    },
    "ctaSection": {
        "badge": "Register. Learn. Get Certified. Implement. Earn. Grow.",
        "headline": "Your Next Business Opportunity Starts Here.",
        "description": (
            "Turn your professional skills into a scalable technology services business. Become part "
            "of the Pegatto partner ecosystem and help organizations adopt intelligent software "
            "solutions worldwide."
        ),
        "primaryCta": {
            "text": "Join the Pegatto Partner Program",
            "href": "/partners/register",
        },
        "contactEmail": "sales@foyertech.com",
        "footnote": "Pegatto — A Product Suite from Foyer Technology Pvt. Ltd.",
    },
    "seo": {
        "title": "Pegatto Global Implementation Partner Program | Build Your Tech Practice",
        "description": (
            "Join the Pegatto Global Implementation Partner Program by Foyer Technology. Earn a "
            "50% implementation fee share across 6 intelligent business software platforms."
        ),
        "primaryKeyword": "Pegatto Partner Program",
        "ogImage": AssetRef("/images/pegatto-logo.png", "Pegatto Logo"),
    },
}


_GUIDE_PORTRAIT = AssetRef("/images/guide-portrait.jpg", "Pegatto Channel Guide Portrait")

_CONTACT_PAGE_TEMPLATE: dict[str, Any] = {
    "hero": {
        "eyebrow": "GET IN TOUCH",
        "headlineLine1": "Let’s Connect.",
        "headlineLine2": "Automate. Grow.",
        "subtitle": (
            "Whether you need a tailored walkthrough of Pegatto Core, have questions about "
            "configuring extensions, or require an enterprise consultation, our solution "
            "architects are here."
        ),
        "trustBadges": _text_items(
            [
                "Under 2-Hour Response Time",
                "Dedicated Solution Engineers",
                "Strict Enterprise Privacy",
            ]
        ),
    },
    "channelsSection": {
        "eyebrow": "DIRECT CHANNELS",
        "headline": "Connect Directly with Our Experts",
        "description": (
            "Choose the channel that best suits your needs. Our teams are distributed across "
            "global time zones to ensure continuous responsiveness."
        ),
        "channels": [
            {
                "id": "sales",
                "title": "Sales & Solutions",
                "email": "info@foyertech.com",
                "description": (
                    "Speak with our solution architects regarding tailored deployments, "
                    "multi-extension bundles, and enterprise volume plans."
                ),
                "responseTime": "< 2 hours",
                "badge": "High Priority Response",
                "guide": {
                    "name": "David L.",
                    "role": "Pegatto Solutions Architect",
                    "image": _GUIDE_PORTRAIT,
                    "eyebrow": "SALES & SOLUTIONS",
                    "headline": "We're here to scale your business",
                    "subheadline": (
                        "Every Guide is dedicated to designing tailored architecture, "
                        "multi-extension bundles, and enterprise deployment roadmaps for your team."
                    ),
                    "phone": "+1 (800) 000-0000",
                    "phoneSubtitle": "Contact our enterprise solutions team",
                    "phoneHours": "Mon – Fri, 9:00 AM – 6:00 PM EST / UTC",
                    "chatSubtitle": (
                        "Chat for tailored enterprise quotes, custom workflows, and platform "
                        "capability assessment."
                    ),
                    "chatHours": "Hours: Instant Business Chat",
                    "greeting": (
                        "Hello! 👋 I'm David from Pegatto Solutions. Looking to explore tailored "
                        "deployments or custom extension bundles for your organization?"
                    ),
                    "quickPrompts": _text_items(
                        [
                            "Request custom enterprise quote",
                            "Discuss multi-extension bundles",
                            "Book a private architecture demo",
                        ]
                    ),
                },
            },
            {
                "id": "support",
                "title": "Customer Support",
                "email": "info@foyertech.com",
                "description": (
                    "Technical support, account management, extension configuration, and "
                    "troubleshooting assistance."
                ),
                "responseTime": "24/7 Available",
                "badge": "24/7 Global Team",
                "guide": {
                    "name": "David L.",
                    "role": "Pegatto Senior Support Guide",
                    "image": _GUIDE_PORTRAIT,
                    "eyebrow": "CUSTOMER SUPPORT 24/7",
                    "headline": "We're here to help 24/7",
                    "subheadline": (
                        "Every Guide is trained and excited to work with you, whether you need "
                        "help with extension configuration, account management, or technical "
                        "troubleshooting."
                    ),
                    "phone": "+1 (800) 000-0000",
                    "phoneSubtitle": "Contact our award-winning global support team",
                    "phoneHours": "Everyday 9:00 am - 7:00 pm EST / UTC",
                    "chatSubtitle": (
                        "Chat for quick help on product issues, your account, extensions, and more."
                    ),
                    "chatHours": "Hours: 24x7 Chat",
                    "greeting": (
                        "Hi there! 👋 I'm David, your Pegatto Customer Guide. How can we help "
                        "resolve an issue or optimize your Pegatto workspace today?"
                    ),
                    "quickPrompts": _text_items(
                        [
                            "Troubleshoot extension sync",
                            "Password or account access",
                            "Speak with a technical engineer",
                        ]
                    ),
                },
            },
            {
                "id": "partners",
                "title": "Partnerships & Developers",
                "email": "info@foyertech.com",
                "description": (
                    "Extension marketplace integrations, technology alliances, affiliate "
                    "opportunities, and ecosystem development."
                ),
                "responseTime": "Same Day",
                "badge": "Ecosystem Hub",
                "guide": {
                    "name": "David L.",
                    "role": "Pegatto Ecosystem & Developer Lead",
                    "image": _GUIDE_PORTRAIT,
                    "eyebrow": "PARTNERSHIP & DEVELOPER",
                    "headline": "We're here to build together",
                    "subheadline": (
                        "Connect with our developer ecosystem team for extension marketplace "
                        "publishing, API integrations, and strategic alliances."
                    ),
                    "phone": "+1 (800) 000-0000",
                    "phoneSubtitle": "Connect with our ecosystem & developer desk",
                    "phoneHours": "Mon – Fri, 9:00 AM – 6:00 PM EST / UTC",
                    "chatSubtitle": (
                        "Chat for technical API guidance, marketplace submissions, or developer "
                        "partnerships."
                    ),
                    "chatHours": "Hours: Developer Live Desk",
                    "greeting": (
                        "Welcome developer! 🚀 I'm David from the Pegatto Ecosystem team. Looking "
                        "to build an extension, integrate our APIs, or become a verified partner?"
                    ),
                    "quickPrompts": _text_items(
                        [
                            "Marketplace extension guidelines",
                            "API documentation & keys",
                            "Affiliate & co-marketing program",
                        ]
                    ),
                },
            },
        ],
    },
    "valuesSection": {
        "values": [
            {
                "number": "01",
                "title": "Modular By Design",
                "tagline": "Your Business. Your App Stack.",
                "description": (
                    "Start with our free Core and add only the capabilities your business actually "
                    "needs. Never pay for bloated software you don't use."
                ),
            },
            {
                "number": "02",
                "title": "Connected Ecosystem",
                "tagline": "Eliminating Business Silos.",
                "description": (
                    "Keep your teams, data, and workflows unified. CRM, Sales, HR, Inventory, "
                    "Finance, and Projects operate as one single source of truth."
                ),
            },
            {
                "number": "03",
                "title": "Autonomous Workflows",
                "tagline": "Intelligent AI Automation.",
                "description": (
                    "Free your workforce from repetitive tasks. Deploy intelligent agents and "
                    "triggers to accelerate decisions and streamline day-to-day operations."
                ),
            },
            {
                "number": "04",
                "title": "Flexible Architecture",
                "tagline": "Configured Around You.",
                "description": (
                    "Don't change your business processes to fit your software. Build and adapt "
                    "your software around your specific operational workflows."
                ),
            },
            {
                "number": "05",
                "title": "Seamless Scalability",
                "tagline": "From MSMEs to Enterprises.",
                "description": (
                    "Start small without friction and seamlessly expand capacity as your team "
                    "size, complexity, and customer volume scale up."
                ),
            },
            {
                "number": "06",
                "title": "Transparent & Open",
                "tagline": "Data Ownership & Freedom.",
                "description": (
                    "Enjoy transparent extension pricing, extensible APIs, and full enterprise "
                    "sovereignty over your proprietary business records."
                ),
            },
        ]
    },
    "statsSection": {
        "stats": [
            {
                "value": "10+",
                "label": "Integrated Extensions",
                "subtext": "From CRM & HRM to Finance & Inventory",
            },
            {
                "value": "1",
                "label": "Unified Data Core",
                "subtext": "Zero silos across all business departments",
            },
            {
                "value": "100%",
                "label": "Modular Architecture",
                "subtext": "Install only what you use, when you need it",
            },
            {
                "value": "99.9%",
                "label": "Enterprise Reliability",
                "subtext": "Bank-grade security and distributed infrastructure",
            },
        ]
    },
    "seo": {
        "title": "Contact Us",
        "description": (
            "Get in touch with the Pegatto team for platform demos, sales inquiries, extension "
            "support, or enterprise partnerships."
        ),
        "primaryKeyword": "Contact Pegatto",
        "ogImage": AssetRef("/images/pegatto-logo.png", "Pegatto Logo"),
    },
}


_SITE_SETTINGS_TEMPLATE: dict[str, Any] = {
    "brand": {
        "logo": AssetRef("/images/pegatto-logo.png", "Pegatto Logo"),
        "companyName": "Pegatto",
        "legalName": "Foyer Technology Private Limited",
        "tagline": "Connect. Automate. Grow.",
        "description": (
            "Empowering modern businesses with a truly modular, connected, and AI-automated "
            "ecosystem. Start free with Pegatto Core and install only the capabilities you need."
        ),
        "copyright": "© 2026 Pegatto. All Rights Reserved.",
        "productLineTagline": (
            "Business Platform · CRM · Marketing · Sales · HRM · Projects · Support · Assets · "
            "Inventory · Finance · AI · Analytics"
        ),
    },
    "contact": {
        "email": "info@foyertech.com",
        "supportEmail": "info@foyertech.com",
        "phone": "+1 (800) 000-0000",
        "officeHours": "Mon – Fri, 9:00 AM – 6:00 PM IST",
        "hqCity": "Chennai",
        "hqCountry": "India",
        "hqStatus": "Operational • Headquarters",
        "hqAddress": (
            "Foyer Technology Pvt Ltd, Greeta Towers, Industrial Estate, Perungudi, Chennai, "
            "Tamil Nadu 600096, India"
        ),
        "mapUrl": "",
    },
    "social": {
        "linkedin": "https://www.linkedin.com/company/pegatto",
        "youtube": "",
        "facebook": "",
        "instagram": "",
        "x": "https://twitter.com/pegatto",
    },
    "footerLinks": {
        "columns": [
            {
                "title": "Products",
                "links": [
                    {"label": "Pegatto People", "href": "/products/pegatto-people"},
                    {"label": "Qintra AI", "href": "/products/qintra"},
                    {"label": "Extensions Store", "href": "/extensions"},
                    {"label": "All Solutions", "href": "/products"},
                ],
            },
            {
                "title": "Industries",
                "links": [
                    {"label": "Pegatto Education", "href": "/industries/pegatto-education"},
                    {
                        "label": "Pegatto Real Estate",
                        "href": "/industries/pegatto-real-estate",
                    },
                    {"label": "Pegatto IT & Tech", "href": "/industries/pegatto-it"},
                    {"label": "Pegatto Retail", "href": "/industries/pegatto-retail"},
                ],
            },
            {
                "title": "Company",
                "links": [
                    {"label": "About Us", "href": "/about"},
                    {"label": "Partner Program", "href": "/partners"},
                    {"label": "Partner Registration", "href": "/partners/register"},
                    {"label": "Contact Us", "href": "/contact"},
                    {"label": "Case Studies", "href": "/case-studies"},
                ],
            },
            {
                "title": "Resources",
                "links": [
                    {"label": "Blog & Insights", "href": "/blog"},
                    {"label": "Resources Hub", "href": "/resources"},
                ],
            },
        ]
    },
    "seo": {
        "defaultTitle": "Pegatto - The Modular Business Operating System",
        "titleTemplate": "%s | Pegatto",
        "defaultDescription": (
            "Empower your enterprise with Pegatto: an intelligent, modular business "
            "operating system combining CRM, HRM, Inventory, Finance, and AI workflows."
        ),
        "ogImage": AssetRef("/images/pegatto-logo.png", "Pegatto Logo"),
        "keywords": _text_items(
            [
                "Pegatto",
                "business operating system",
                "modular ERP",
                "CRM",
                "HRM",
                "inventory management",
                "finance software",
                "AI automation",
                "enterprise software",
            ]
        ),
    },
}


PAGE_TEMPLATES: dict[str, dict[str, Any]] = {
    "home-page": _HOME_PAGE_TEMPLATE,
    "about-page": _ABOUT_PAGE_TEMPLATE,
    "products-page": _PRODUCTS_PAGE_TEMPLATE,
    "partners-page": _PARTNERS_PAGE_TEMPLATE,
    "contact-page": _CONTACT_PAGE_TEMPLATE,
    "site-settings": _SITE_SETTINGS_TEMPLATE,
}


def build_page_payload(slug: str, resolve_asset: AssetResolverFn) -> dict[str, Any]:
    """Build a schema-ready JSON content dict for one of the 6 canonical PegattoPage slugs."""
    if slug not in PAGE_TEMPLATES:
        raise KeyError(f"Unknown PegattoPage seed slug: {slug!r}")
    return _materialize(PAGE_TEMPLATES[slug], resolve_asset)
