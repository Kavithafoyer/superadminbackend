from decimal import Decimal
from django.core.management.base import BaseCommand
from CRMSuperAdmin.models import ProductMaster, ProjectExtensionComponent


EDUCATION_EXTENSIONS = [
    {
        'Component_Key': 'whatsapp',
        'Component_Name': 'WhatsApp Broadcast',
        'Category': 'Communication',
        'Route_Path': '/broadcast',
        'Description': 'Send bulk WhatsApp broadcasts, templates, and student/parent notifications.',
        'Tagline': 'Bulk WhatsApp campaigns & instant parent/student messaging',
        'Monthly_Price': Decimal('999.00'),
        'Annual_Price': Decimal('9990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'jitsi',
        'Component_Name': 'Jitsi Video Conferencing',
        'Category': 'Communication',
        'Route_Path': '/counseling',
        'Description': 'Built-in video meetings for live counseling, parent-teacher meets, and online classes.',
        'Tagline': 'HD video meetings for counseling and online sessions',
        'Monthly_Price': Decimal('799.00'),
        'Annual_Price': Decimal('7990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'student-reports',
        'Component_Name': 'Student Academic Reports',
        'Category': 'Analytics & Reports',
        'Route_Path': '/reports/student-academic',
        'Description': 'Detailed academic performance, attendance, and progress analytics for students.',
        'Tagline': 'Comprehensive student academic & progress reporting',
        'Monthly_Price': Decimal('699.00'),
        'Annual_Price': Decimal('6990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'tickets',
        'Component_Name': 'Ticket Management',
        'Category': 'Support & Operations',
        'Route_Path': '/tickets',
        'Description': 'Track and resolve student, parent, and staff support tickets with SLA workflows.',
        'Tagline': 'Centralized helpdesk & SLA ticket tracking',
        'Monthly_Price': Decimal('899.00'),
        'Annual_Price': Decimal('8990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'call-management',
        'Component_Name': 'Call Center & Call Management',
        'Category': 'Communication',
        'Route_Path': '/call-management',
        'Description': 'Manage outbound/inbound counselor calls, call logs, recordings, and follow-ups.',
        'Tagline': 'Complete telephony & counselor call tracking',
        'Monthly_Price': Decimal('1499.00'),
        'Annual_Price': Decimal('14990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'chat',
        'Component_Name': 'Team Chat',
        'Category': 'Communication',
        'Route_Path': '/chats',
        'Description': 'Real-time internal team messaging, channels, and file sharing across departments.',
        'Tagline': 'Real-time collaboration for admissions & faculty teams',
        'Monthly_Price': Decimal('599.00'),
        'Annual_Price': Decimal('5990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'marketing-campaigns',
        'Component_Name': 'Marketing Campaigns',
        'Category': 'Marketing & Social',
        'Route_Path': '/marketing/campaigns',
        'Description': 'Plan, execute, and track admissions marketing campaigns across channels.',
        'Tagline': 'Multi-channel admissions campaign management',
        'Monthly_Price': Decimal('1199.00'),
        'Annual_Price': Decimal('11990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'facebook',
        'Component_Name': 'Facebook Integration',
        'Category': 'Marketing & Social',
        'Route_Path': '/facebook',
        'Description': 'Connect Facebook Lead Ads and pages directly to your admissions pipeline.',
        'Tagline': 'Sync Facebook leads & page inquiries automatically',
        'Monthly_Price': Decimal('699.00'),
        'Annual_Price': Decimal('6990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'instagram',
        'Component_Name': 'Instagram Integration',
        'Category': 'Marketing & Social',
        'Route_Path': '/instagram',
        'Description': 'Capture Instagram DMs, comments, and ad leads into Education CRM.',
        'Tagline': 'Convert Instagram engagement into student inquiries',
        'Monthly_Price': Decimal('699.00'),
        'Annual_Price': Decimal('6990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'linkedin',
        'Component_Name': 'LinkedIn Integration',
        'Category': 'Marketing & Social',
        'Route_Path': '/linkedin',
        'Description': 'Sync LinkedIn Lead Gen Forms and outreach for higher-ed and executive programs.',
        'Tagline': 'B2B & higher-education lead sync from LinkedIn',
        'Monthly_Price': Decimal('799.00'),
        'Annual_Price': Decimal('7990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'mail-box-setting',
        'Component_Name': 'Mail Box Settings',
        'Category': 'Communication',
        'Route_Path': '/Settings/mail-box-setting',
        'Description': 'Configure custom SMTP/IMAP mailboxes for automated admissions and fee emails.',
        'Tagline': 'Custom domain email & SMTP/IMAP configuration',
        'Monthly_Price': Decimal('499.00'),
        'Annual_Price': Decimal('4990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'application-approval',
        'Component_Name': 'Application Approval',
        'Category': 'Admissions & Workflow',
        'Route_Path': '/application-approval',
        'Description': 'Multi-stage student application review, document verification, and approval.',
        'Tagline': 'Streamlined admissions review & approval pipeline',
        'Monthly_Price': Decimal('999.00'),
        'Annual_Price': Decimal('9990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'workflow-approval',
        'Component_Name': 'Workflow Approval Engine',
        'Category': 'Admissions & Workflow',
        'Route_Path': '/useradmin/workflow-approval',
        'Description': 'Configure custom multi-level approval rules across admissions, fees, and requests.',
        'Tagline': 'Automated multi-level approval rules engine',
        'Monthly_Price': Decimal('1099.00'),
        'Annual_Price': Decimal('10990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'user-management',
        'Component_Name': 'User Management',
        'Category': 'Administration',
        'Route_Path': '/useradmin/user-list',
        'Description': 'Manage staff, counselor, and admin user accounts, status, and access.',
        'Tagline': 'Centralized staff & user directory control',
        'Monthly_Price': Decimal('499.00'),
        'Annual_Price': Decimal('4990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'roles',
        'Component_Name': 'Roles & Permissions',
        'Category': 'Administration',
        'Route_Path': '/useradmin/roles',
        'Description': 'Fine-grained role-based access control (RBAC) for modules and actions.',
        'Tagline': 'Granular role-based access & security policies',
        'Monthly_Price': Decimal('499.00'),
        'Annual_Price': Decimal('4990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'organisation',
        'Component_Name': 'Organisation Master',
        'Category': 'Administration',
        'Route_Path': '/useradmin/organisation',
        'Description': 'Manage branches, campuses, departments, and organization hierarchy.',
        'Tagline': 'Multi-campus & department hierarchy setup',
        'Monthly_Price': Decimal('599.00'),
        'Annual_Price': Decimal('5990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'templates',
        'Component_Name': 'Templates',
        'Category': 'Administration',
        'Route_Path': '/useradmin/Templates',
        'Description': 'Create reusable email, SMS, WhatsApp, and document templates.',
        'Tagline': 'Reusable messaging & document templates',
        'Monthly_Price': Decimal('499.00'),
        'Annual_Price': Decimal('4990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'add-on-purchase',
        'Component_Name': 'Add-on Purchase',
        'Category': 'Subscription & Billing',
        'Route_Path': '/useradmin/add-ons/add-on-purchase',
        'Description': 'Request and manage add-on modules and extra capacity for your tenant.',
        'Tagline': 'Self-service add-on & capacity requests',
        'Monthly_Price': Decimal('399.00'),
        'Annual_Price': Decimal('3990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'additional-storage',
        'Component_Name': 'Additional Storage',
        'Category': 'Subscription & Billing',
        'Route_Path': '/useradmin/add-ons/additional-storage',
        'Description': 'Expand cloud document and media storage for student records and files.',
        'Tagline': 'Expandable cloud storage for student documents',
        'Monthly_Price': Decimal('499.00'),
        'Annual_Price': Decimal('4990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'additional-user-license',
        'Component_Name': 'Additional User License',
        'Category': 'Subscription & Billing',
        'Route_Path': '/useradmin/add-ons/additional-user-license-request',
        'Description': 'Request additional user seats for counselors, teachers, and admins.',
        'Tagline': 'Scale your team with additional user licenses',
        'Monthly_Price': Decimal('599.00'),
        'Annual_Price': Decimal('5990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'add-reduce-users',
        'Component_Name': 'Add / Reduce Users',
        'Category': 'Subscription & Billing',
        'Route_Path': '/useradmin/add-ons/add-reduce-users',
        'Description': 'Adjust active user seat counts up or down based on seasonal admissions.',
        'Tagline': 'Flexible seat scaling for admissions cycles',
        'Monthly_Price': Decimal('399.00'),
        'Annual_Price': Decimal('3990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'crm-license-request',
        'Component_Name': 'CRM License Request',
        'Category': 'Subscription & Billing',
        'Route_Path': '/useradmin/add-ons/crm-license-request',
        'Description': 'Submit formal CRM license requests and track SuperAdmin approvals.',
        'Tagline': 'Manage CRM licensing requests & approvals',
        'Monthly_Price': Decimal('499.00'),
        'Annual_Price': Decimal('4990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'increase-workspace',
        'Component_Name': 'Increase Workspace',
        'Category': 'Subscription & Billing',
        'Route_Path': '/useradmin/add-ons/increase-workspace',
        'Description': 'Increase workspace limits for additional campuses or departments.',
        'Tagline': 'Expand workspace capacity for growing institutions',
        'Monthly_Price': Decimal('799.00'),
        'Annual_Price': Decimal('7990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'renewal-request',
        'Component_Name': 'Subscription Renewal',
        'Category': 'Subscription & Billing',
        'Route_Path': '/useradmin/add-ons/renewal-request',
        'Description': 'Submit and track subscription renewal requests directly with SuperAdmin.',
        'Tagline': 'Seamless subscription renewal management',
        'Monthly_Price': Decimal('499.00'),
        'Annual_Price': Decimal('4990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'ai-research',
        'Component_Name': 'AI Research Assistant',
        'Category': 'AI & Automation',
        'Route_Path': '/ai-research',
        'Description': 'AI-powered research, lead enrichment, and institutional insights from @foyer/crm-core.',
        'Tagline': 'Intelligent research & automated lead enrichment',
        'Monthly_Price': Decimal('1299.00'),
        'Annual_Price': Decimal('12990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'customize-forms',
        'Component_Name': 'Dynamic Form Builder',
        'Category': 'Administration',
        'Route_Path': '/useradmin/customize-forms',
        'Description': 'Build custom admission, inquiry, and feedback forms with drag-and-drop fields.',
        'Tagline': 'Custom admission & inquiry form builder',
        'Monthly_Price': Decimal('699.00'),
        'Annual_Price': Decimal('6990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'help-and-support',
        'Component_Name': 'Help & Support Center',
        'Category': 'Support & Operations',
        'Route_Path': '/help-and-support',
        'Description': 'Self-service knowledge base, FAQs, and support desk integration from @foyer/crm-core.',
        'Tagline': 'Built-in help center & support knowledge base',
        'Monthly_Price': Decimal('499.00'),
        'Annual_Price': Decimal('4990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'tasks',
        'Component_Name': 'Task Management',
        'Category': 'Support & Operations',
        'Route_Path': '/tasks',
        'Description': 'Assign, prioritize, and track counselor and staff follow-up tasks and deadlines.',
        'Tagline': 'Team task tracking & counselor follow-up boards',
        'Monthly_Price': Decimal('599.00'),
        'Annual_Price': Decimal('5990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'table',
        'Component_Name': 'Advanced Data Grid',
        'Category': 'Analytics & Reports',
        'Route_Path': '/reports',
        'Description': 'High-performance filterable, exportable data tables for admissions and records.',
        'Tagline': 'Interactive data tables with filtering & export',
        'Monthly_Price': Decimal('399.00'),
        'Annual_Price': Decimal('3990.00'),
        'Annual_Free_Months': 2,
    },
]


class Command(BaseCommand):
    help = 'Seed EDUCATION_CRM extension components into ProjectExtensionComponent.'

    def handle(self, *args, **options):
        edu_product = (
            ProductMaster.objects.filter(Is_Deleted=False, Product_Name__icontains='Education').first()
        )
        created_count = 0
        updated_count = 0

        for item in EDUCATION_EXTENSIONS:
            key = item['Component_Key'].strip().lower()
            enriched = {
                **item,
                'Publisher_Name': 'Foyer CRM Core',
                'Version': 'v1.0.0',
                'Verified_Badge_Text': 'Verified for Education CRM',
                'Overview_Content': (
                    f"{item['Component_Name']} (@foyer/crm-core) — {item['Description']} "
                    f"Configured for Education CRM at route {item['Route_Path']}."
                ),
                'Whats_New': [
                    f"Integrated {item['Component_Name']} from @foyer/crm-core",
                    'Role-based tenant entitlement & instant activation support',
                    'Improved responsive layout and SuperAdmin billing sync',
                ],
                'Feature_Tags': [
                    item['Category'],
                    'Foyer CRM Core',
                    'Education CRM',
                    'Instant Activation',
                ],
                'Module_Requirements': [
                    'Active Education CRM tenant subscription',
                    'UserAdmin role required for purchase & activation',
                ],
                'Data_Safety_Items': [
                    'Tenant-isolated PostgreSQL storage',
                    'Encrypted API transport & JWT authentication',
                    'Audit logging for all activation events',
                ],
            }
            existing = ProjectExtensionComponent.objects.filter(
                Project_Code='EDUCATION_CRM',
                Component_Key__iexact=key,
                Is_Deleted=False,
            ).first()

            if existing:
                for field, value in enriched.items():
                    setattr(existing, field, value)
                if edu_product and not existing.Product_Id_id:
                    existing.Product_Id = edu_product
                existing.Is_Active = True
                existing.save()
                updated_count += 1
            else:
                ProjectExtensionComponent.objects.create(
                    Project_Code='EDUCATION_CRM',
                    Product_Id=edu_product,
                    Is_Active=True,
                    Is_Deleted=False,
                    **enriched,
                )
                created_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'EDUCATION_CRM extensions seeded: created={created_count}, updated={updated_count}'
            )
        )
