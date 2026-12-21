from decimal import Decimal
from django.core.management.base import BaseCommand
from CRMSuperAdmin.models import ProductMaster, ProjectExtensionComponent


IT_CRM_EXTENSIONS = [
    {
        'Component_Key': 'chat',
        'Component_Name': 'Team Chat',
        'Category': 'Communication',
        'Route_Path': '/chats',
        'Description': 'Real-time internal team messaging, group channels, presence, and file sharing across departments.',
        'Tagline': 'Real-time collaboration for IT sales & delivery teams',
        'Monthly_Price': Decimal('599.00'),
        'Annual_Price': Decimal('5990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'call-management',
        'Component_Name': 'Call Center & Call Management System',
        'Category': 'Communication',
        'Route_Path': '/call-management',
        'Description': 'Manage outbound/inbound sales calls, call lists, agent assignment, summaries, and Knowlarity integration.',
        'Tagline': 'Complete telephony & sales call tracking',
        'Monthly_Price': Decimal('1499.00'),
        'Annual_Price': Decimal('14990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'help-and-support',
        'Component_Name': 'Help & Support',
        'Category': 'Support & Operations',
        'Route_Path': '/marketing/help-and-support',
        'Description': 'Self-service help topics, workflow guides, search, and support ticket submission.',
        'Tagline': 'In-app documentation & support desk',
        'Monthly_Price': Decimal('499.00'),
        'Annual_Price': Decimal('4990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'marketing-campaigns',
        'Component_Name': 'Marketing Campaigns',
        'Category': 'Marketing & Social',
        'Route_Path': '/marketing/campaigns',
        'Description': 'Plan, execute, and track IT B2B marketing campaigns across channels.',
        'Tagline': 'Multi-channel campaign management',
        'Monthly_Price': Decimal('1199.00'),
        'Annual_Price': Decimal('11990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'facebook',
        'Component_Name': 'Facebook Integration',
        'Category': 'Marketing & Social',
        'Route_Path': '/facebook',
        'Description': 'Connect Facebook pages, capture lead forms, and manage social engagement inside IT CRM.',
        'Tagline': 'Facebook lead capture & page sync',
        'Monthly_Price': Decimal('699.00'),
        'Annual_Price': Decimal('6990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'instagram',
        'Component_Name': 'Instagram Integration',
        'Category': 'Marketing & Social',
        'Route_Path': '/instagram',
        'Description': 'Connect Instagram business accounts for DMs, comments, and lead capture.',
        'Tagline': 'Instagram social inbox & lead sync',
        'Monthly_Price': Decimal('699.00'),
        'Annual_Price': Decimal('6990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'linkedin',
        'Component_Name': 'LinkedIn Integration',
        'Category': 'Marketing & Social',
        'Route_Path': '/linkedin',
        'Description': 'Connect LinkedIn company pages and capture B2B leads into IT CRM.',
        'Tagline': 'LinkedIn B2B lead & channel sync',
        'Monthly_Price': Decimal('899.00'),
        'Annual_Price': Decimal('8990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'mail-box-setting',
        'Component_Name': 'Mail Box Settings',
        'Category': 'Communication',
        'Route_Path': '/Settings/mail-box-setting',
        'Description': 'Configure SMTP/IMAP email mailboxes and header quick mail setup.',
        'Tagline': 'Unified email mailbox configuration',
        'Monthly_Price': Decimal('499.00'),
        'Annual_Price': Decimal('4990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'ai-research',
        'Component_Name': 'AI Research Assistant',
        'Category': 'AI & Automation',
        'Route_Path': '/ai-research',
        'Description': 'AI-powered account research, insights, and sales intelligence.',
        'Tagline': 'Smart AI lead & company research',
        'Monthly_Price': Decimal('1499.00'),
        'Annual_Price': Decimal('14990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'customize-forms',
        'Component_Name': 'Customize Forms',
        'Category': 'Administration',
        'Route_Path': '/customize-forms',
        'Description': 'Configure dynamic custom fields and form layouts per module.',
        'Tagline': 'No-code dynamic form builder',
        'Monthly_Price': Decimal('799.00'),
        'Annual_Price': Decimal('7990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'application-approval',
        'Component_Name': 'Application Approval',
        'Category': 'Workflows & Approvals',
        'Route_Path': '/application-approval',
        'Description': 'Review, approve, or reject submitted applications and requests.',
        'Tagline': 'Structured approval queues',
        'Monthly_Price': Decimal('699.00'),
        'Annual_Price': Decimal('6990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'workflow-approval',
        'Component_Name': 'Workflow Approval Engine',
        'Category': 'Workflows & Approvals',
        'Route_Path': '/administration/workflow-approval',
        'Description': 'Build multi-level approval workflows across CRM modules.',
        'Tagline': 'Configurable multi-step approvals',
        'Monthly_Price': Decimal('999.00'),
        'Annual_Price': Decimal('9990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'user-management',
        'Component_Name': 'User Management',
        'Category': 'Administration',
        'Route_Path': '/user-management/user-list',
        'Description': 'Create, edit, activate, and manage IT CRM tenant users.',
        'Tagline': 'Centralized user directory & lifecycle',
        'Monthly_Price': Decimal('499.00'),
        'Annual_Price': Decimal('4990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'roles',
        'Component_Name': 'Roles & Permissions',
        'Category': 'Administration',
        'Route_Path': '/system/roles',
        'Description': 'Define RBAC roles and granular module permissions.',
        'Tagline': 'Role-based access control',
        'Monthly_Price': Decimal('499.00'),
        'Annual_Price': Decimal('4990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'organisation',
        'Component_Name': 'Organisation Master',
        'Category': 'Administration',
        'Route_Path': '/administration/organisation',
        'Description': 'Manage tenant organization profile, branches, and billing info.',
        'Tagline': 'Tenant organisation profile',
        'Monthly_Price': Decimal('399.00'),
        'Annual_Price': Decimal('3990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'templates',
        'Component_Name': 'Templates',
        'Category': 'Productivity',
        'Route_Path': '/Templates',
        'Description': 'Create and reuse email, message, and document templates.',
        'Tagline': 'Reusable communication templates',
        'Monthly_Price': Decimal('499.00'),
        'Annual_Price': Decimal('4990.00'),
        'Annual_Free_Months': 2,
    },
    {
        'Component_Key': 'add-on-purchase',
        'Component_Name': 'Add-on Purchase',
        'Category': 'Add-ons & Billing',
        'Route_Path': '/add-ons/add-on-purchase',
        'Description': 'Request and purchase add-on packages from SuperAdmin.',
        'Tagline': 'Self-service add-on purchasing',
        'Monthly_Price': Decimal('0.00'),
        'Annual_Price': Decimal('0.00'),
        'Annual_Free_Months': 0,
        'Is_Free': True,
    },
    {
        'Component_Key': 'additional-storage',
        'Component_Name': 'Additional Storage',
        'Category': 'Add-ons & Billing',
        'Route_Path': '/add-ons/additional-storage',
        'Description': 'Request extra cloud storage capacity for your tenant.',
        'Tagline': 'On-demand storage expansion',
        'Monthly_Price': Decimal('0.00'),
        'Annual_Price': Decimal('0.00'),
        'Annual_Free_Months': 0,
        'Is_Free': True,
    },
    {
        'Component_Key': 'additional-user-license',
        'Component_Name': 'Additional User License',
        'Category': 'Add-ons & Billing',
        'Route_Path': '/add-ons/additional-user-license-request',
        'Description': 'Request additional user seats for your IT CRM tenant.',
        'Tagline': 'Scalable user licensing',
        'Monthly_Price': Decimal('0.00'),
        'Annual_Price': Decimal('0.00'),
        'Annual_Free_Months': 0,
        'Is_Free': True,
    },
    {
        'Component_Key': 'add-reduce-users',
        'Component_Name': 'Add / Reduce Users',
        'Category': 'Add-ons & Billing',
        'Route_Path': '/add-ons/add-reduce-users',
        'Description': 'Adjust active user seat counts up or down.',
        'Tagline': 'Flexible seat adjustment',
        'Monthly_Price': Decimal('0.00'),
        'Annual_Price': Decimal('0.00'),
        'Annual_Free_Months': 0,
        'Is_Free': True,
    },
    {
        'Component_Key': 'crm-license-request',
        'Component_Name': 'CRM License Request',
        'Category': 'Add-ons & Billing',
        'Route_Path': '/add-ons/crm-license-request',
        'Description': 'Submit CRM license upgrade or modification requests.',
        'Tagline': 'CRM license request workflow',
        'Monthly_Price': Decimal('0.00'),
        'Annual_Price': Decimal('0.00'),
        'Annual_Free_Months': 0,
        'Is_Free': True,
    },
    {
        'Component_Key': 'increase-workspace',
        'Component_Name': 'Increase Workspace',
        'Category': 'Add-ons & Billing',
        'Route_Path': '/add-ons/increase-workspace',
        'Description': 'Request additional workspace quotas for your organization.',
        'Tagline': 'Workspace capacity requests',
        'Monthly_Price': Decimal('0.00'),
        'Annual_Price': Decimal('0.00'),
        'Annual_Free_Months': 0,
        'Is_Free': True,
    },
    {
        'Component_Key': 'renewal-request',
        'Component_Name': 'Subscription Renewal',
        'Category': 'Add-ons & Billing',
        'Route_Path': '/add-ons/renewal-request',
        'Description': 'Request subscription renewal or plan extension.',
        'Tagline': 'Self-service subscription renewals',
        'Monthly_Price': Decimal('0.00'),
        'Annual_Price': Decimal('0.00'),
        'Annual_Free_Months': 0,
        'Is_Free': True,
    },
]


class Command(BaseCommand):
    help = 'Seed all IT_CRM extension components used in nextjs-itcrm into ProjectExtensionComponent.'

    def handle(self, *args, **options):
        it_product = (
            ProductMaster.objects.filter(Product_Name__icontains='IT').first()
            or ProductMaster.objects.filter(Product_Code__icontains='IT').first()
        )
        created_count = 0
        updated_count = 0

        for item in IT_CRM_EXTENSIONS:
            key = item['Component_Key']
            defaults = {
                'Component_Key': key,
                'Component_Name': item['Component_Name'],
                'Category': item['Category'],
                'Route_Path': item['Route_Path'],
                'Description': item['Description'],
                'Tagline': item['Tagline'],
                'Publisher_Name': 'Foyer CRM Core',
                'Verified_Badge_Text': 'Verified for IT CRM',
                'Support_Email': 'support@foyertech.com',
                'Version': 'v1.0.0',
                'Overview_Content': (
                    f"{item['Component_Name']} (@foyer/crm-core) — {item['Description']} "
                    f"Configured for IT CRM at route {item['Route_Path']}."
                ),
                'Whats_New': [
                    f"Integrated {item['Component_Name']} from @foyer/crm-core",
                    'Free Extension (Is_Free) & role-based tenant entitlement support',
                    'Improved responsive layout and SuperAdmin billing sync',
                ],
                'Feature_Tags': [
                    item['Category'],
                    'Foyer CRM Core',
                    'IT CRM',
                    'Instant Activation',
                ],
                'Module_Requirements': [
                    'Active IT CRM tenant subscription',
                    'Admin role required for purchase & activation (Free extensions unlock for all users)',
                ],
                'Data_Safety_Items': [
                    'Tenant-isolated PostgreSQL storage',
                    'Encrypted API transport & JWT authentication',
                    'Audit logging for all activation events',
                ],
            }
            existing = ProjectExtensionComponent.objects.filter(
                Project_Code='IT_CRM',
                Component_Key__iexact=key,
                Is_Deleted=False,
            ).first()

            if existing:
                for field, value in defaults.items():
                    setattr(existing, field, value)
                if it_product and not existing.Product_Id_id:
                    existing.Product_Id = it_product
                existing.Is_Active = True
                existing.save()
                updated_count += 1
            else:
                ProjectExtensionComponent.objects.create(
                    Project_Code='IT_CRM',
                    Product_Id=it_product,
                    Monthly_Price=item['Monthly_Price'],
                    Annual_Price=item['Annual_Price'],
                    Annual_Free_Months=item['Annual_Free_Months'],
                    Is_Free=item.get('Is_Free', False),
                    Is_Active=True,
                    Is_Deleted=False,
                    **defaults,
                )
                created_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'IT_CRM extensions seeded: created={created_count}, updated={updated_count}'
            )
        )
