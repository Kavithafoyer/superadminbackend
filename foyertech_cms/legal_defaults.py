"""Canonical default CMS payloads for Privacy Policy and Terms of Service pages."""

from typing import Any

PRIVACY_POLICY_DEFAULT_CONTENT: dict[str, Any] = {
    "hero": {
        "eyebrow": "Legal & Data Protection",
        "headline": "Privacy",
        "headlineHighlight": "Policy",
        "subtitle": (
            "How {{legalName}} collects, uses, safeguards, and respects your personal "
            "data across our website and enquiry workflows under India's Digital Personal "
            "Data Protection Act, 2023."
        ),
        "effectiveDateIso": "2026-12-15",
        "effectiveDateLabel": "December 15, 2026",
        "metaLabel": "Data Fiduciary",
        "metaValue": "{{legalName}}",
        "crossLinkLabel": "Read Terms of Service",
        "crossLinkHref": "/terms-of-service",
    },
    "summaryCard": {
        "enabled": True,
        "heading": "Data Fiduciary Summary",
        "entityLabel": "Legal Entity",
        "effectiveDateLabel": "Effective Date",
        "headquartersLabel": "Headquarters",
        "contactLabel": "Privacy & Grievance Contact",
    },
    "sections": {
        "sections": [
            {
                "heading": "1. Scope & Applicability",
                "paragraphs": [
                    {
                        "text": (
                            'This Privacy Policy explains how {{legalName}} ("Foyer Technology", '
                            '"we", "our", or "us") collects and processes personal data when you '
                            "visit **foyertech.com**, submit a business enquiry, or communicate with us directly."
                        )
                    },
                    {
                        "text": (
                            "Where our clients deploy our enterprise platforms—such as "
                            "[Pegatto](/products/pegatto-crm) or [Qintra](/products/qintra)—or engage us "
                            "for custom software engineering, processing of customer application data is "
                            "governed by the applicable Master Services Agreement, Statement of Work, or "
                            "Data Processing Addendum executed with that client."
                        )
                    },
                ],
                "bullets": [],
                "postBulletParagraphs": [],
                "isContactCard": False,
                "closingNote": "",
            },
            {
                "heading": "2. Personal Data We Collect",
                "paragraphs": [
                    {
                        "text": (
                            "We collect only the information you actively submit to us or that is "
                            "generated through standard website analytics when enabled in production:"
                        )
                    }
                ],
                "bullets": [
                    {
                        "lead": "Contact & Enquiry Form Data ([/contact-us](/contact-us)):",
                        "text": (
                            "Full Name, Company Name, Business Email, Mobile Number, Area of Interest "
                            "(such as Custom Software, AI & Automation, Pegatto SaaS Demo, Software QA / "
                            "Qintra, or General), Expected Timeline, Project Requirements message, "
                            "consent confirmation, and the originating page path."
                        ),
                    },
                    {
                        "lead": "Direct Communications:",
                        "text": (
                            "Information you choose to share when you email [{{email}}](mailto:{{email}}), "
                            "call [{{phone}}](tel:{{phone}}), or contact our team through published messaging channels."
                        ),
                    },
                    {
                        "lead": "Website Analytics & Technical Logs:",
                        "text": (
                            "Aggregate traffic metrics, device/browser metadata, page visits, and enquiry "
                            "submission events collected via Google Analytics 4 as described in Section 4."
                        ),
                    },
                ],
                "postBulletParagraphs": [
                    {
                        "text": (
                            "Our website and services are intended for business professionals and corporate "
                            "enquiries; we do not knowingly collect personal data from individuals under 18 years of age."
                        )
                    }
                ],
                "isContactCard": False,
                "closingNote": "",
            },
            {
                "heading": "3. Purpose & Lawful Basis of Processing",
                "paragraphs": [
                    {
                        "text": (
                            "We process personal data strictly for specified, legitimate purposes based on "
                            "your affirmative consent on our enquiry form or legitimate business communication needs:"
                        )
                    }
                ],
                "bullets": [
                    {
                        "lead": "",
                        "text": (
                            "Evaluating your technical or business requirements, scheduling consultations, "
                            "and delivering requested demos or service proposals."
                        ),
                    },
                    {
                        "lead": "",
                        "text": (
                            "Recording and routing enquiries in our internal CRM and notification systems "
                            "so our engineering and consulting team can respond promptly."
                        ),
                    },
                    {
                        "lead": "",
                        "text": (
                            "Measuring website performance, diagnosing technical issues, and improving the "
                            "clarity and usefulness of our pages."
                        ),
                    },
                    {
                        "lead": "",
                        "text": "Complying with applicable Indian statutory, regulatory, or legal obligations.",
                    },
                ],
                "postBulletParagraphs": [
                    {
                        "text": (
                            "We do not sell, rent, or trade your personal data to third-party data "
                            "brokers or advertising networks."
                        )
                    }
                ],
                "isContactCard": False,
                "closingNote": "",
            },
            {
                "heading": "4. Google Analytics 4 & Cookies",
                "paragraphs": [
                    {
                        "text": (
                            "In production, this website uses **Google Analytics 4 (GA4)** to understand "
                            "aggregate visitor traffic, page performance, and enquiry form submissions."
                        )
                    },
                    {
                        "text": (
                            "GA4 uses first-party cookies and similar browser storage technologies to "
                            "distinguish sessions and measure site usage trends. You can block or clear "
                            "cookies at any time through your browser settings or opt out using Google's "
                            "official Analytics Opt-out Browser Add-on. Blocking analytics cookies does not "
                            "prevent you from browsing our website or submitting an enquiry."
                        )
                    },
                ],
                "bullets": [],
                "postBulletParagraphs": [],
                "isContactCard": False,
                "closingNote": "",
            },
            {
                "heading": "5. Data Sharing, Retention & Security Safeguards",
                "paragraphs": [
                    {
                        "text": (
                            "Access to enquiry data is limited to authorized Foyer Technology personnel "
                            "and the core infrastructure providers required to operate our website, email "
                            "delivery, and internal CRM workflow."
                        )
                    },
                    {
                        "text": (
                            "We retain personal data only for as long as necessary to respond to your "
                            "enquiry, support an active commercial relationship, or comply with applicable "
                            "Indian law. We implement reasonable technical and organizational security "
                            "safeguards—including encrypted HTTPS/TLS transport and access-controlled "
                            "internal systems—to protect personal data from unauthorized access, alteration, or disclosure."
                        )
                    },
                ],
                "bullets": [],
                "postBulletParagraphs": [],
                "isContactCard": False,
                "closingNote": "",
            },
            {
                "heading": "6. Your Rights Under India's DPDP Act, 2023",
                "paragraphs": [
                    {
                        "text": (
                            "Under India's **Digital Personal Data Protection Act, 2023 (DPDP Act 2023)**, "
                            "you have the following rights as a Data Principal with respect to your personal data:"
                        )
                    }
                ],
                "bullets": [
                    {
                        "lead": "Right to Access:",
                        "text": (
                            "Request confirmation and a summary of the personal data we hold about you "
                            "and the processing activities undertaken."
                        ),
                    },
                    {
                        "lead": "Right to Correction, Completion & Updating:",
                        "text": (
                            "Request correction of inaccurate or misleading personal data, completion "
                            "of incomplete data, and updating of your contact records."
                        ),
                    },
                    {
                        "lead": "Right to Erasure:",
                        "text": (
                            "Request deletion of your personal data when it is no longer necessary for "
                            "the purpose for which it was collected, unless retention is required by law."
                        ),
                    },
                    {
                        "lead": "Right to Withdraw Consent:",
                        "text": (
                            "Withdraw your consent to future processing at any time by writing to "
                            "[{{email}}](mailto:{{email}}). Withdrawal does not affect the lawfulness of "
                            "processing carried out before withdrawal."
                        ),
                    },
                    {
                        "lead": "Right to Grievance Redressal:",
                        "text": (
                            "Submit any privacy question, complaint, or rights request to our Grievance "
                            "Contact listed below for timely resolution."
                        ),
                    },
                    {
                        "lead": "Right to Nominate:",
                        "text": (
                            "Nominate another individual to exercise your rights under the DPDP Act 2023 "
                            "in the event of death or incapacity."
                        ),
                    },
                ],
                "postBulletParagraphs": [],
                "isContactCard": False,
                "closingNote": "",
            },
            {
                "heading": "7. Third-Party Links & Updates to This Policy",
                "paragraphs": [
                    {
                        "text": (
                            "Our pages may link to external platforms—such as Google Maps, our social "
                            "media profiles, or external career application portals. Those third-party "
                            "services are governed by their own privacy policies and practices."
                        )
                    },
                    {
                        "text": (
                            "We may update this Privacy Policy from time to time to reflect operational "
                            "or regulatory changes. Any updates will be published on this page with an "
                            "updated Effective Date."
                        )
                    },
                ],
                "bullets": [],
                "postBulletParagraphs": [],
                "isContactCard": False,
                "closingNote": "",
            },
            {
                "heading": "8. Grievance & Privacy Contact",
                "paragraphs": [
                    {
                        "text": (
                            "To exercise your rights under the DPDP Act 2023, withdraw consent, or raise "
                            "a privacy concern, please contact our Privacy & Grievance team:"
                        )
                    }
                ],
                "bullets": [],
                "postBulletParagraphs": [],
                "isContactCard": True,
                "closingNote": "You can also reach us via our [Contact Us page](/contact-us).",
            },
        ]
    },
    "seo": {
        "title": "Privacy Policy",
        "description": (
            "Privacy Policy for Foyer Technology Pvt. Ltd. detailing contact form data, "
            "Google Analytics 4 cookies, and your rights under India's DPDP Act 2023."
        ),
    },
}

TERMS_OF_SERVICE_DEFAULT_CONTENT: dict[str, Any] = {
    "hero": {
        "eyebrow": "Legal & Terms",
        "headline": "Terms of",
        "headlineHighlight": "Service",
        "subtitle": (
            "Terms governing access to and use of the {{legalName}} website, "
            "informational materials, intellectual property, and business enquiry channels."
        ),
        "effectiveDateIso": "2026-12-15",
        "effectiveDateLabel": "December 15, 2026",
        "metaLabel": "Jurisdiction",
        "metaValue": "Chennai, Tamil Nadu, India",
        "crossLinkLabel": "Read Privacy Policy",
        "crossLinkHref": "/privacy-policy",
    },
    "sections": {
        "sections": [
            {
                "heading": "1. Acceptance & Scope of Terms",
                "paragraphs": [
                    {
                        "text": (
                            'These Terms of Service ("Terms") govern your access to and use of '
                            '**foyertech.com** and all informational pages operated by {{legalName}} '
                            '("Foyer Technology", "we", "our", or "us"), headquartered at {{address}}. '
                            "By accessing or browsing this website, you agree to be bound by these Terms "
                            "and our [Privacy Policy](/privacy-policy)."
                        )
                    },
                    {
                        "text": (
                            "These Terms apply specifically to your use of this public website. Commercial "
                            "engagements—including custom software development, AI automation, software "
                            "testing, IT consulting, and paid subscriptions to [Pegatto](/products/pegatto-crm) "
                            "or [Qintra](/products/qintra)—are governed by separate written agreements "
                            "(such as a Master Services Agreement, Statement of Work, or product subscription "
                            "agreement), which prevail in the event of any conflict with these Terms."
                        )
                    },
                ],
                "bullets": [],
                "postBulletParagraphs": [],
                "isContactCard": False,
                "closingNote": "",
            },
            {
                "heading": "2. Permitted & Prohibited Website Use",
                "paragraphs": [
                    {
                        "text": (
                            "You may browse this website and submit genuine business or career enquiries "
                            "in compliance with applicable law. You agree not to:"
                        )
                    }
                ],
                "bullets": [
                    {
                        "lead": "",
                        "text": (
                            "Attempt to gain unauthorized access to our website infrastructure, APIs, "
                            "forms, or internal systems, or probe, scan, or test system vulnerabilities "
                            "without written authorization."
                        ),
                    },
                    {
                        "lead": "",
                        "text": (
                            "Introduce malware, automated spam, denial-of-service traffic, or excessive "
                            "scraping that impairs website availability or performance."
                        ),
                    },
                    {
                        "lead": "",
                        "text": (
                            "Submit false, misleading, or fraudulent contact information, or impersonate "
                            "another individual or organization."
                        ),
                    },
                    {
                        "lead": "",
                        "text": (
                            "Reproduce, mirror, or harvest website content or published contact details "
                            "for unsolicited commercial outreach."
                        ),
                    },
                ],
                "postBulletParagraphs": [],
                "isContactCard": False,
                "closingNote": "",
            },
            {
                "heading": "3. Intellectual Property Ownership",
                "paragraphs": [
                    {
                        "text": (
                            "All content, copy, architectural descriptions, visual designs, graphics, "
                            "logos, trademarks, service marks, and software product names featured on "
                            "this website—including **Foyer Technology**, **Pegatto** (Pegatto Platform "
                            "Suite), and **Qintra** (Qintra QA Platform)—are the intellectual property of "
                            "{{legalName}} or its licensors and are protected under applicable Indian and "
                            "international intellectual property laws."
                        )
                    },
                    {
                        "text": (
                            "No right, title, or license to any trademark, copyright, or proprietary "
                            "technology is granted by implication or estoppel through your use of this "
                            "website. You may not copy, modify, distribute, publish, or create derivative "
                            "works from any website materials for commercial purposes without our prior "
                            "written permission."
                        )
                    },
                ],
                "bullets": [],
                "postBulletParagraphs": [],
                "isContactCard": False,
                "closingNote": "",
            },
            {
                "heading": "4. Enquiries, Proposals & Third-Party Links",
                "paragraphs": [
                    {
                        "text": (
                            "Submitting an enquiry through our [Contact Us page](/contact-us) or emailing "
                            "[{{email}}](mailto:{{email}}) initiates an exploratory discussion only. It "
                            "does not create a client relationship, partnership, confidentiality/NDA "
                            "obligation, or binding service commitment unless and until confirmed in a "
                            "signed written agreement."
                        )
                    },
                    {
                        "text": (
                            "This website may include links to external resources (such as Google Maps, "
                            "our social profiles, or external recruitment portals) for convenience. Foyer "
                            "Technology does not control and is not responsible for the content, security, "
                            "availability, or policies of third-party websites."
                        )
                    },
                ],
                "bullets": [],
                "postBulletParagraphs": [],
                "isContactCard": False,
                "closingNote": "",
            },
            {
                "heading": "5. Disclaimer of Warranties",
                "paragraphs": [
                    {
                        "text": (
                            'This website and its informational content are provided on an "as is" and '
                            '"as available" basis. While we make reasonable efforts to keep service '
                            "descriptions, product overviews, and career listings accurate and current, "
                            "{{legalName}} makes no representations or warranties of any kind, express or "
                            "implied, regarding uninterrupted availability, completeness, accuracy, "
                            "non-infringement, or fitness for a particular purpose."
                        )
                    }
                ],
                "bullets": [],
                "postBulletParagraphs": [],
                "isContactCard": False,
                "closingNote": "",
            },
            {
                "heading": "6. Limitation of Liability",
                "paragraphs": [
                    {
                        "text": (
                            "To the fullest extent permitted by applicable law, {{legalName}}, its "
                            "directors, officers, employees, and affiliates shall not be liable for any "
                            "indirect, incidental, special, consequential, or punitive damages, or for "
                            "any loss of profits, revenue, data, or business goodwill arising out of or "
                            "in connection with your access to, use of, or inability to use this website "
                            "or any linked external resource."
                        )
                    }
                ],
                "bullets": [],
                "postBulletParagraphs": [],
                "isContactCard": False,
                "closingNote": "",
            },
            {
                "heading": "7. Governing Law & Jurisdiction",
                "paragraphs": [
                    {
                        "text": (
                            "These Terms of Service and any dispute or claim arising out of or in "
                            "connection with them or your use of this website shall be governed by and "
                            "construed in accordance with the **laws of India**, without regard to "
                            "conflict-of-law principles."
                        )
                    },
                    {
                        "text": (
                            "You agree that the courts located in **Chennai, Tamil Nadu, India** shall "
                            "have exclusive jurisdiction over any dispute arising out of or relating to "
                            "these Terms or this website."
                        )
                    },
                ],
                "bullets": [],
                "postBulletParagraphs": [],
                "isContactCard": False,
                "closingNote": "",
            },
            {
                "heading": "8. Changes & Contact Information",
                "paragraphs": [
                    {
                        "text": (
                            "We may revise these Terms of Service from time to time by posting an updated "
                            "version on this page and updating the Effective Date. Continued use of the "
                            "website after changes are posted constitutes acceptance of the revised Terms."
                        )
                    }
                ],
                "bullets": [],
                "postBulletParagraphs": [],
                "isContactCard": True,
                "closingNote": (
                    "Have questions about these terms? Reach out via [Contact Us](/contact-us) "
                    "or review our [Privacy Policy](/privacy-policy)."
                ),
            },
        ]
    },
    "seo": {
        "title": "Terms of Service",
        "description": (
            "Terms of Service for Foyer Technology Pvt. Ltd. covering website use, "
            "intellectual property for Pegatto and Qintra, disclaimers, and Chennai jurisdiction."
        ),
    },
}

LEGAL_PAGE_DEFAULTS: dict[str, dict[str, Any]] = {
    "privacy-policy-page": PRIVACY_POLICY_DEFAULT_CONTENT,
    "terms-of-service-page": TERMS_OF_SERVICE_DEFAULT_CONTENT,
}
