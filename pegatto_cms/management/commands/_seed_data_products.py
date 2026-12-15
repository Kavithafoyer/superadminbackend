"""Self-contained canonical seed data builders for the 5 PegattoProductPage documents."""

from collections.abc import Callable
import re
from typing import Any

AssetResolverFn = Callable[..., int | None]

_HEX_RE = re.compile(r"#([0-9A-Fa-f]{6})")

TAILWIND_TO_HEX: dict[str, str] = {
    "bg-zinc-950": "#09090b",
    "bg-zinc-900": "#18181b",
    "bg-[#09090b]": "#09090b",
    "text-emerald-500": "#10b981",
    "text-rose-500": "#f43f5e",
    "text-[#CAFB01]": "#CAFB01",
    "text-[#fade64]": "#fade64",
    "text-[#fba9fc]": "#fba9fc",
    "text-[#f3df89]": "#f3df89",
    "text-[#c9a7fc]": "#c9a7fc",
}


def tailwind_to_hex(token: str) -> str:
    """Convert Tailwind color class or arbitrary hex token into a #RRGGBB hex color."""
    cleaned = (token or "").strip()
    if not cleaned:
        return ""
    if cleaned in TAILWIND_TO_HEX:
        return TAILWIND_TO_HEX[cleaned]
    match = _HEX_RE.search(cleaned)
    if match:
        return f"#{match.group(1)}"
    return ""


def _resolve_optional(
    resolve_asset: AssetResolverFn, source: str | None, *, alt: str
) -> int | None:
    if not source:
        return None
    return resolve_asset(source, alt=alt)


def _map_icon_items(items: list[dict[str, Any]]) -> list[dict[str, str]]:
    return [
        {"text": item["text"], "icon": str(item.get("icon") or "")}
        for item in items
    ]


def _map_text_items(items: list[str]) -> list[dict[str, str]]:
    return [{"text": text} for text in items]


PRODUCT_RAW_DATA: dict[str, dict[str, Any]] = {'education': {'name': 'Pegatto Education',
               'metadata': {'title': 'Pegatto Education — Complete Campus & Student Lifecycle '
                                     'Platform',
                            'description': 'Empowering Education. Improving Student Success. One '
                                           'Connected Platform for Schools, Colleges, Coaching '
                                           'Centres, Educational Institutions and Universities.'},
               'theme': {'accentColor': '#CAFB01',
                         'accentGlow': 'rgba(202,251,1,0.15)',
                         'blobColors': ['#CAFB01', '#84cc16', '#CAFB01']},
               'hero': {'badge': 'PEGATTO EDUCATION',
                        'title': 'Empowering Education.',
                        'titleHighlight': 'Improving Student Success.',
                        'description': 'One Connected Platform for Schools, Colleges, Coaching '
                                       'Centres, Educational Institutions and Universities.',
                        'primaryCta': {'text': 'Book a Demo', 'href': '/contact'},
                        'secondaryCta': {'text': 'Talk to Our Education Solutions Team',
                                         'href': '#product-enquiry'}},
               'intro': {'badge': 'INTELLIGENT EDUCATION PLATFORM',
                         'headline': 'An intelligent',
                         'headlineHighlight': 'platform connecting',
                         'headlineLine1': 'An intelligent',
                         'headlineLine2': 'platform connecting',
                         'highlightLine1': 'admissions, academics,',
                         'highlightLine2': 'and operations.',
                         'imageSrc': '/images/education/overview-introduction-1.png',
                         'description': 'An intelligent, all-in-one education management and '
                                        'student intelligence platform designed for modern '
                                        'educational institutions. From the first enquiry to the '
                                        'final examination, Pegatto Education helps institutions '
                                        'simplify administration, understand student performance, '
                                        'and guide every learner towards better outcomes.',
                         'pipelineFlow': 'Enquiry → Application → Verification → Admission → Fee '
                                         'Payment → Timetable → Attendance → LMS / Academics → '
                                         'Exams & Marks → AI Analytics → Alumni',
                         'flowSummary': '',
                         'sectorsHeadline': {'line1': 'Built Around the',
                                             'line2': 'Way Your Institution Works'},
                         'sectorsDescription': 'Every educational institution has different '
                                               'academic structures, operational processes and '
                                               'student-engagement requirements.',
                         'sectors': [{'title': 'Schools',
                                      'desc': 'Manage admissions, attendance, timetables, '
                                              'homework, examinations, fees, transport, parent '
                                              'communication and student performance from one '
                                              'connected platform.',
                                      'image': '/images/education/Institutional Accordion -1.png',
                                      'icon': 'School'},
                                     {'title': 'Colleges',
                                      'desc': 'Connect admissions, departments, courses, '
                                              'semesters, attendance, internal assessments, '
                                              'examinations, fees, faculty and student services.',
                                      'image': '/images/education/Institutional Accordion -2.png',
                                      'icon': 'GraduationCap'},
                                     {'title': 'Coaching Centres',
                                      'desc': 'Manage enquiries, batches, class schedules, '
                                              'attendance, study materials, mock tests, fee '
                                              'collection and student-performance tracking.',
                                      'image': '/images/education/Institutional Accordion -3.png',
                                      'icon': 'BookOpen'},
                                     {'title': 'Educational Institutions',
                                      'desc': 'Digitise administration, academic delivery, student '
                                              'engagement, communication and reporting across '
                                              'single or multiple locations.',
                                      'image': '/images/education/Institutional Accordion -4.png',
                                      'icon': 'Building2'},
                                     {'title': 'Universities',
                                      'desc': 'Manage faculties, departments, programmes, courses, '
                                              'credits, semesters, examinations, student records '
                                              'and campus-wide academic operations.',
                                      'image': '/images/education/Institutional Accordion -5.png',
                                      'icon': 'Library'}]},
               'lifecycle': {'badge': 'A COMPLETE LIFECYCLE PLATFORM',
                             'title': 'The Complete',
                             'titleHighlight': 'Student Lifecycle',
                             'description': 'Pegatto Education supports the entire learner and '
                                            'institutional journey:',
                             'pipelineFlow': 'Enquiry → Application → Verification → Admission → '
                                             'Fee Payment → Timetable → Attendance → LMS / '
                                             'Academics → Exams & Marks → AI Analytics → Alumni',
                             'flowSummary': 'Every stage is connected. No duplicate entry. No '
                                            'missing information.',
                             'stages': [{'title': 'Enquiry, Application & Admission',
                                         'desc': 'The critical first steps of the student journey. '
                                                 'Manage the entire pipeline from initial interest '
                                                 'to verified enrolment.',
                                         'bg': 'bg-zinc-950',
                                         'accent': 'text-[#CAFB01]',
                                         'iconImage': '/images/education/1-enquiry-application.png',
                                         'fallbackIcon': 'https://cdn3d.iconscout.com/3d/premium/thumb/clipboard-4993527-4160509.png',
                                         'items': ['Enquiry and lead management',
                                                   'Application submission and tracking',
                                                   'Document verification and qualification check',
                                                   'Admission confirmation and student '
                                                   'onboarding']},
                                        {'title': 'Fee Payment, Timetable & Academics',
                                         'desc': 'Seamlessly handle daily educational operations. '
                                                 'Keep courses organised, faculty scheduled, and '
                                                 'academic activities on track.',
                                         'bg': 'bg-zinc-900',
                                         'accent': 'text-emerald-500',
                                         'iconImage': '/images/education/2. Fee Payment.png',
                                         'fallbackIcon': 'https://cdn3d.iconscout.com/3d/premium/thumb/book-4993516-4160498.png',
                                         'items': ['Fee payment and instalment scheduling',
                                                   'Class and faculty timetable allocation',
                                                   'Daily and period-wise attendance',
                                                   'LMS, course materials and academic '
                                                   'activities']},
                                        {'title': 'Exams, AI Analytics & Alumni',
                                         'desc': 'Ensure long-term student success. Track '
                                                 'performance, predict risks, guide learners, and '
                                                 'maintain lifelong alumni connections.',
                                         'bg': 'bg-[#09090b]',
                                         'accent': 'text-rose-500',
                                         'iconImage': '/images/education/3-exams-ai-analytics.png',
                                         'fallbackIcon': 'https://cdn3d.iconscout.com/3d/premium/thumb/trophy-4993498-4160480.png',
                                         'items': ['Internal assessments, examinations and marks',
                                                   'AI performance analytics and risk detection',
                                                   'Personalised guidance and study '
                                                   'recommendations',
                                                   'Certification, completion and alumni '
                                                   'records']}]},
               'features': {'badge': 'CORE MODULES',
                            'title': 'Comprehensive Features for',
                            'titleHighlight': 'Educational Excellence',
                            'description': 'Everything you need to run high-performing schools, '
                                           'colleges, and university campuses.',
                            'clusters': [{'id': 'admissions',
                                          'badge': 'ADMISSIONS AND ENQUIRY MANAGEMENT',
                                          'title': 'Convert More Enquiries into Admissions',
                                          'desc': 'Capture enquiries from websites, calls, '
                                                  'walk-ins, campaigns, referrals and education '
                                                  'fairs in one place. Ensure that every genuine '
                                                  'admission opportunity receives timely '
                                                  'attention.',
                                          'items': [{'text': 'Automatically assign enquiries to '
                                                             'counsellors',
                                                     'icon': 'UserCheck'},
                                                    {'text': 'Schedule calls, meetings and '
                                                             'follow-ups',
                                                     'icon': 'CalendarClock'},
                                                    {'text': 'Record every interaction with '
                                                             'students and parents',
                                                     'icon': 'MessageSquare'},
                                                    {'text': 'Manage applications and document '
                                                             'collection',
                                                     'icon': 'FolderCheck'},
                                                    {'text': 'Track enquiries through the '
                                                             'admission pipeline',
                                                     'icon': 'Compass'},
                                                    {'text': 'Identify unattended or delayed '
                                                             'follow-ups',
                                                     'icon': 'ClockAlert'},
                                                    {'text': 'Monitor counsellor and campaign '
                                                             'performance',
                                                     'icon': 'LineChart'},
                                                    {'text': 'Analyse enquiry-to-admission '
                                                             'conversion',
                                                     'icon': 'TrendingUp'}]},
                                         {'id': 'predictions',
                                          'badge': 'AI-POWERED STUDENT PERFORMANCE PREDICTION',
                                          'title': 'Identify Learning Gaps Before the Examination',
                                          'desc': 'Pegatto Education analyses available academic '
                                                  'information such as attendance, assignments, '
                                                  'internal assessments, mock tests and previous '
                                                  'examination results to identify performance '
                                                  'patterns.',
                                          'items': [{'text': 'Predict likely student performance '
                                                             'in upcoming examinations',
                                                     'icon': 'Sparkles'},
                                                    {'text': 'Identify students who may require '
                                                             'additional academic support',
                                                     'icon': 'ShieldAlert'},
                                                    {'text': 'Detect weak subjects, topics and '
                                                             'learning areas',
                                                     'icon': 'FileSearch'},
                                                    {'text': 'Compare current performance with '
                                                             'previous assessments',
                                                     'icon': 'ArrowLeftRight'},
                                                    {'text': 'Monitor improvement or decline over '
                                                             'time',
                                                     'icon': 'TrendingDown'},
                                                    {'text': 'Alert teachers about students '
                                                             'needing early intervention',
                                                     'icon': 'BellRing'},
                                                    {'text': 'Group students according to their '
                                                             'support requirements',
                                                     'icon': 'Users'},
                                                    {'text': 'Provide management with class-wise '
                                                             'and subject-wise insights',
                                                     'icon': 'BarChart3'}]},
                                         {'id': 'guidance',
                                          'badge': 'PERSONALISED GUIDANCE FOR BETTER SCORES',
                                          'title': 'Turn Performance Insights into Practical '
                                                   'Action',
                                          'desc': 'Prediction alone is not enough. Pegatto '
                                                  'Education helps teachers and students '
                                                  'understand what actions can improve academic '
                                                  'performance. Students receive clear guidance on '
                                                  'where to focus, while teachers can provide '
                                                  'timely and personalised support.',
                                          'items': [{'text': 'Subject-wise improvement '
                                                             'recommendations',
                                                     'icon': 'BookCheck'},
                                                    {'text': 'Identification of topics requiring '
                                                             'revision',
                                                     'icon': 'ListFilter'},
                                                    {'text': 'Personalised study priorities',
                                                     'icon': 'Target'},
                                                    {'text': 'Practice-test and assignment '
                                                             'recommendations',
                                                     'icon': 'FileEdit'},
                                                    {'text': 'Targeted remedial classes',
                                                     'icon': 'GraduationCap'},
                                                    {'text': 'Attendance improvement guidance',
                                                     'icon': 'CheckCircle2'},
                                                    {'text': 'Progress goals for upcoming '
                                                             'examinations',
                                                     'icon': 'CalendarCheck'},
                                                    {'text': 'Regular feedback from teachers',
                                                     'icon': 'MessageCircle'},
                                                    {'text': 'Performance reviews for students and '
                                                             'parents',
                                                     'icon': 'Award'}]}]},
               'portals': {'badge': 'PORTALS',
                           'portals': [{'eyebrow': 'STUDENT PORTAL',
                                        'title': 'Everything Students Need, in One Place',
                                        'desc': 'The Student Portal gives every learner secure '
                                                'access to important academic information and '
                                                'learning resources. The portal encourages '
                                                'students to take greater responsibility for their '
                                                'learning and progress.',
                                        'bullets': ['View class and examination timetables',
                                                    'Access homework, assignments and study '
                                                    'materials',
                                                    'Submit assignments online',
                                                    'View attendance records',
                                                    'Check marks, grades and report cards',
                                                    'Review subject-wise performance',
                                                    'Receive personalised improvement guidance',
                                                    'Track progress towards academic goals',
                                                    'View fee details and payment status',
                                                    'Receive announcements, reminders and '
                                                    'notifications',
                                                    'Communicate with teachers and the '
                                                    'institution'],
                                        'imageSrc': '/images/education/Everything Students.png',
                                        'imageAlt': 'Student Portal 3D Abstract Representation'},
                                       {'eyebrow': 'PARENT PORTAL',
                                        'title': 'Keep Parents Informed and Involved',
                                        'desc': 'The Parent Portal creates a transparent '
                                                'connection between the institution and the '
                                                'family. Parents stay informed without repeatedly '
                                                'calling or visiting the institution.',
                                        'bullets': ['Monitor their child’s attendance',
                                                    'View homework and assignment status',
                                                    'Check examination schedules and results',
                                                    'Understand academic strengths and learning '
                                                    'gaps',
                                                    'Review performance predictions and teacher '
                                                    'guidance',
                                                    'Track progress and improvement',
                                                    'View fee dues and make payments',
                                                    'Download receipts and academic documents',
                                                    'Receive circulars, alerts and announcements',
                                                    'Communicate with teachers and administrators',
                                                    'Schedule parent–teacher meetings'],
                                        'imageSrc': '/images/education/Keep Parents Informed.png',
                                        'imageAlt': 'Parent Portal 3D Abstract Representation'}]},
               'operations': {'badge': 'OPERATIONS',
                              'title': 'Simplify Everyday Academic Operations',
                              'description': 'Pegatto Education reduces repetitive administrative '
                                             'work and gives faculty more time to focus on '
                                             'teaching.',
                              'modules': [{'id': 'academics',
                                           'title': 'Attendance and Academic Management',
                                           'subtitle': 'Simplify Everyday Academic Operations',
                                           'badge': 'DAILY OPERATIONS',
                                           'imageSrc': '/images/education/Attendance and '
                                                       'Academic.png',
                                           'imageAlt': 'Academic Gradebook and Daily Attendance '
                                                       'Management Dashboard',
                                           'items': ['Daily and period-wise attendance',
                                                     'Student absence notifications',
                                                     'Class, course and batch management',
                                                     'Subject and faculty allocation',
                                                     'Academic calendar',
                                                     'Homework and assignment management',
                                                     'Lesson and activity planning',
                                                     'Internal assessments and examinations',
                                                     'Marks and grade management',
                                                     'Report card generation',
                                                     'Certificates and academic documents']},
                                          {'id': 'timetable',
                                           'title': 'Timetable and Faculty Management',
                                           'subtitle': 'Organise Classes, Faculty and Resources '
                                                       'Efficiently',
                                           'badge': 'RESOURCE SCHEDULING',
                                           'imageSrc': '/images/education/Timetable and '
                                                       'Faculty.png',
                                           'imageAlt': 'Classroom Schedule and Faculty Allocation '
                                                       'Matrix',
                                           'items': ['Class, course and batch timetables',
                                                     'Faculty workload allocation',
                                                     'Classroom and laboratory scheduling',
                                                     'Subject and period allocation',
                                                     'Substitute faculty management',
                                                     'Conflict identification',
                                                     'Schedule updates and notifications',
                                                     'Faculty performance and activity tracking']},
                                          {'id': 'fees',
                                           'title': 'Fees Management',
                                           'subtitle': 'Make Fee Collection Simple and Transparent',
                                           'badge': 'FINANCIAL LEDGER',
                                           'imageSrc': '/images/education/Fees Management.png',
                                           'imageAlt': 'Fee Collection, Installments and Receipts '
                                                       'Ledger',
                                           'items': ['Programme, course or class-wise fee '
                                                     'structures',
                                                     'Student-specific fee plans',
                                                     'Instalment schedules',
                                                     'Online and offline payment recording',
                                                     'Automated receipts',
                                                     'Due-date reminders',
                                                     'Concessions and scholarship management',
                                                     'Outstanding-fee tracking',
                                                     'Collection and financial reports']}]},
               'analytics': {'badge': 'OMNICHANNEL ENGAGEMENT',
                             'title': 'Connect Management, Faculty, Students and Parents',
                             'description': 'Deliver timely and relevant communication through a '
                                            'structured platform.',
                             'commBadge': 'OMNICHANNEL ENGAGEMENT',
                             'commTitle': 'Connect Management, Faculty, Students and Parents',
                             'commDesc': 'Deliver timely and relevant communication through a '
                                         'structured platform.',
                             'commImageSrc': '/images/education/connect-management-faculty.png',
                             'commItems': [{'text': 'Announcements and circulars', 'icon': 'Bell'},
                                           {'text': 'Attendance alerts', 'icon': 'AlertCircle'},
                                           {'text': 'Homework and assignment notifications',
                                            'icon': 'BookOpen'},
                                           {'text': 'Examination schedules and reminders',
                                            'icon': 'Calendar'},
                                           {'text': 'Result and progress updates',
                                            'icon': 'TrendingUp'},
                                           {'text': 'Fee reminders', 'icon': 'Receipt'},
                                           {'text': 'Event notifications', 'icon': 'CalendarDays'},
                                           {'text': 'Parent–teacher meeting schedules',
                                            'icon': 'Users'},
                                           {'text': 'Email, SMS and WhatsApp integration',
                                            'icon': 'Smartphone'},
                                           {'text': 'Individual, class-wise or institution-wide '
                                                    'communication',
                                            'icon': 'Layers'}],
                             'analyticsBadge': 'INSTITUTIONAL INTELLIGENCE',
                             'analyticsTitle': 'See What Is Happening Across Your Institution',
                             'analyticsDesc': 'Pegatto Education transforms operational and '
                                              'academic data into meaningful insights. Management '
                                              'can monitor:',
                             'analyticsImageSrc': '/images/education/See What Is Happening.png',
                             'analyticsItems': [{'text': 'Admission enquiries and conversions',
                                                 'icon': 'UserPlus'},
                                                {'text': 'Student enrolment',
                                                 'icon': 'GraduationCap'},
                                                {'text': 'Attendance trends', 'icon': 'LineChart'},
                                                {'text': 'Examination performance',
                                                 'icon': 'BarChart3'},
                                                {'text': 'Students requiring academic support',
                                                 'icon': 'HeartHandshake'},
                                                {'text': 'Subject-wise and faculty-wise '
                                                         'performance',
                                                 'icon': 'PieChart'},
                                                {'text': 'Fee collections and outstanding dues',
                                                 'icon': 'Wallet'},
                                                {'text': 'Faculty workload', 'icon': 'Clock'},
                                                {'text': 'Parent and student engagement',
                                                 'icon': 'Target'},
                                                {'text': 'Branch, department and campus '
                                                         'performance',
                                                 'icon': 'Building2'}]},
               'showcase': {'badge': 'MULTI-CAMPUS AND MULTI-INSTITUTION MANAGEMENT',
                            'title': 'One View Across Your Education Network',
                            'description': 'Educational groups and universities can manage '
                                           'multiple schools, colleges, coaching centres, '
                                           'departments or campuses through a centralised '
                                           'platform.',
                            'features': [{'text': 'Centralised administration',
                                          'icon': 'Building2'},
                                         {'text': 'Institution and campus-level access',
                                          'icon': 'ShieldCheck'},
                                         {'text': 'Standardised academic processes',
                                          'icon': 'FileCheck2'},
                                         {'text': 'Consolidated dashboards',
                                          'icon': 'LayoutDashboard'},
                                         {'text': 'Campus-wise performance comparison',
                                          'icon': 'BarChart3'},
                                         {'text': 'Central communication and reporting',
                                          'icon': 'MessageSquare'},
                                         {'text': 'Role-based data access', 'icon': 'KeyRound'},
                                         {'text': 'Independent operational control for each '
                                                  'location',
                                          'icon': 'Settings2'}]},
               'whyPegatto': {'badge': 'WHY PEGATTO EDUCATION?',
                              'title': 'Technology Designed Around Education',
                              'features': [{'title': 'Connected',
                                            'desc': 'Bring admissions, academics, fees, '
                                                    'communication and student engagement '
                                                    'together.',
                                            'imageSrc': '/images/education/Connected -1.png'},
                                           {'title': 'Intelligent',
                                            'desc': 'Use performance insights and AI-assisted '
                                                    'predictions to support better academic '
                                                    'decisions.',
                                            'imageSrc': '/images/education/Intelligent.png'},
                                           {'title': 'Student-Focused',
                                            'desc': 'Guide students with personalised insights, '
                                                    'priorities and improvement plans.',
                                            'imageSrc': '/images/education/Student-Focused.png'},
                                           {'title': 'Parent-Connected',
                                            'desc': 'Give parents transparent access to '
                                                    'attendance, academics, fees and '
                                                    'communication.',
                                            'imageSrc': '/images/education/Parent-Connected.png'},
                                           {'title': 'Flexible',
                                            'desc': 'Configure the platform for schools, colleges, '
                                                    'coaching centres, institutions and '
                                                    'universities.',
                                            'imageSrc': '/images/education/Flexible.png'},
                                           {'title': 'Automated',
                                            'desc': 'Reduce repetitive work through alerts, '
                                                    'reminders, workflows and notifications.',
                                            'imageSrc': '/images/education/Automate.png'},
                                           {'title': 'Scalable',
                                            'desc': 'Start with your immediate requirements and '
                                                    'expand across departments, campuses and '
                                                    'institutions.',
                                            'imageSrc': '/images/education/Scalable.png'},
                                           {'title': 'Secure',
                                            'desc': 'Protect student and institutional information '
                                                    'through role-based access and controlled '
                                                    'permissions.',
                                            'imageSrc': '/images/education/Secure.png'}]},
               'implementation': {'badge': 'IMPLEMENTATION AND SUPPORT',
                                  'title': 'We Help You Move from Software Installation to '
                                           'Successful Adoption',
                                  'description': 'Our team works with your institution to '
                                                 'understand its processes and configure Pegatto '
                                                 'Education accordingly.',
                                  'steps': ['Requirement and process study',
                                            'Platform configuration',
                                            'Data migration support',
                                            'Integration with existing applications',
                                            'Management and user training',
                                            'Role-based onboarding',
                                            'Implementation assistance',
                                            'Ongoing technical support']},
               'finalCta': {'badge': 'FINAL CALL TO ACTION',
                            'headline': 'Build a Smarter Institution.',
                            'subheadline': 'Guide Every Student Towards Better Performance.',
                            'description': 'Connect your management, faculty, students and '
                                           'parents. Simplify administration, predict '
                                           'student-performance risks and deliver timely guidance '
                                           'that can help every learner improve.',
                            'tagline': 'Pegatto Education • Connect. Automate. Educate. Grow.',
                            'primaryBtn': {'text': 'Book a Demo', 'href': '/contact'},
                            'secondaryBtn': {'text': 'Request More Information',
                                             'href': '#product-enquiry'}}},
 'it': {'name': 'Pegatto IT',
        'metadata': {'title': 'Pegatto IT — Connect Your Sales Pipeline with Successful Project '
                              'Delivery',
                     'description': 'Manage leads, prepare estimates and proposals, deliver '
                                    'projects, predict risks, improve software quality and '
                                    'collaborate with customers—all through Pegatto IT.'},
        'theme': {'accentColor': '#fade64',
                  'accentGlow': 'rgba(250,222,100,0.15)',
                  'blobColors': ['#fade64', '#eab308', '#fade64']},
        'hero': {'badge': 'PEGATTO IT',
                 'title': 'From Lead to Successful Project Delivery—',
                 'titleHighlight': 'All on One Platform.',
                 'description': 'An Intelligent Business and Project Management Platform for IT '
                                'and Software Companies.',
                 'primaryCta': {'text': 'Book a Demo', 'href': '/contact'},
                 'secondaryCta': {'text': 'Talk to Our IT Solutions Team',
                                  'href': '#product-enquiry'}},
        'intro': {'badge': 'IT BUSINESS PLATFORM',
                  'headline': 'Manage Sales,',
                  'headlineHighlight': 'from One Place.',
                  'headlineLine1': 'Manage Sales,',
                  'headlineLine2': 'Projects, People',
                  'highlightLine1': 'and Delivery',
                  'highlightLine2': 'from One Place.',
                  'imageSrc': '/images/IT/Manage Sales-11.png',
                  'description': 'IT companies often use separate applications for CRM, '
                                 'estimation, project management, testing, communication and '
                                 'reporting. This creates disconnected information, duplicated '
                                 'work and limited visibility.',
                  'pipelineFlow': 'Lead → Opportunity → Estimation → Proposal → Project → Sprint → '
                                  'Testing → Delivery → Support',
                  'flowSummary': '',
                  'sectorsHeadline': {'line1': 'Built For Modern',
                                      'line2': 'Technology Organisations'},
                  'sectorsDescription': 'Pegatto IT can be configured for:',
                  'sectors': [{'title': 'Software development companies',
                               'desc': 'Manage backlogs, agile sprints, continuous delivery, and '
                                       'full-lifecycle client projects.',
                               'image': '/images/IT/Software development companies.png',
                               'icon': 'Code2'},
                              {'title': 'IT consulting organisations',
                               'desc': 'Prepare proposals, track billable utilisation, manage '
                                       'client engagements and SLAs.',
                               'image': '/images/IT/IT consulting organisations.png',
                               'icon': 'Briefcase'},
                              {'title': 'SaaS businesses',
                               'desc': 'Align roadmap features, customer feedback, release '
                                       'deployments, and support operations.',
                               'image': '/images/IT/SaaS businesses.png',
                               'icon': 'Cloud'},
                              {'title': 'Managed service providers',
                               'desc': 'Automated ticketing, SLA compliance tracking, incident '
                                       'escalations, and client reporting.',
                               'image': '/images/IT/Managed service providers.png',
                               'icon': 'Server'},
                              {'title': 'Enterprise IT departments',
                               'desc': 'Portfolio-wide visibility, resource governance, '
                                       'compliance, and department alignment.',
                               'image': '/images/IT/Enterprise IT departments.png',
                               'icon': 'Building2'}]},
        'lifecycle': {'badge': 'A COMPLETE LIFECYCLE PLATFORM',
                      'title': 'The Complete',
                      'titleHighlight': 'IT Delivery Lifecycle',
                      'description': 'Pegatto IT brings every stage of the IT business lifecycle '
                                     'together:',
                      'pipelineFlow': 'Lead → Opportunity → Estimation → Proposal → Project → '
                                      'Sprint → Testing → Delivery → Support',
                      'flowSummary': 'One connected platform. One reliable source of information. '
                                     'Better control over every project.',
                      'stages': [{'title': 'Lead, Opportunity & Estimation',
                                  'desc': 'Pegatto IT brings every stage of the sales and scoping '
                                          'lifecycle together.',
                                  'bg': 'bg-zinc-950',
                                  'accent': 'text-[#fade64]',
                                  'iconImage': '/images/IT/Lead, Opportunity.png',
                                  'fallbackIcon': 'https://cdn3d.iconscout.com/3d/premium/thumb/clipboard-4993527-4160509.png',
                                  'items': ['Lead management',
                                            'Sales pipeline management',
                                            'Requirement management',
                                            'Project estimation',
                                            'Proposal management']},
                                 {'title': 'Projects, Sprints & Delivery Control',
                                  'desc': 'One connected platform. One reliable source of '
                                          'information. Better control over every project.',
                                  'bg': 'bg-zinc-900',
                                  'accent': 'text-[#fade64]',
                                  'iconImage': '/images/IT/Projects, Sprints.png',
                                  'fallbackIcon': 'https://cdn3d.iconscout.com/3d/premium/thumb/book-4993516-4160498.png',
                                  'items': ['Complete project management',
                                            'Interactive Gantt chart',
                                            'Scrum and sprint management',
                                            'Resource and capacity management',
                                            'AI-powered delivery predictions']},
                                 {'title': 'Quality, Release & Customer Support',
                                  'desc': 'Gain complete visibility from the first customer '
                                          'enquiry to the final project delivery.',
                                  'bg': 'bg-[#09090b]',
                                  'accent': 'text-rose-500',
                                  'iconImage': '/images/IT/Quality, Release.png',
                                  'fallbackIcon': 'https://cdn3d.iconscout.com/3d/premium/thumb/trophy-4993498-4160480.png',
                                  'items': ['Software testing and quality management',
                                            'Release and delivery management',
                                            'Team chat and Pegatto Meet',
                                            'Customer and support management']}]},
        'features': {'badge': 'DELIVERY SYSTEM',
                     'title': 'Engineered for Agile Teams &',
                     'titleHighlight': 'IT Organisations',
                     'description': 'Connect pre-sales estimation directly to sprint backlogs and '
                                    'quality gates.',
                     'clusters': [{'id': 'sales-pipeline',
                                   'badge': 'LEAD MANAGEMENT & SALES PIPELINE',
                                   'title': 'Capture Every Opportunity. Never Miss a Follow-Up.',
                                   'desc': 'Capture and manage leads from websites, campaigns, '
                                           'emails, calls, referrals, events and digital channels. '
                                           'Help your sales team focus on the opportunities most '
                                           'likely to convert.',
                                   'items': [{'text': 'Centralised lead database',
                                              'icon': 'Database'},
                                             {'text': 'Automatic lead assignment',
                                              'icon': 'UserCheck'},
                                             {'text': 'Lead-source tracking', 'icon': 'Compass'},
                                             {'text': 'Follow-up scheduling',
                                              'icon': 'CalendarClock'},
                                             {'text': 'Call, email and meeting history',
                                              'icon': 'History'},
                                             {'text': 'Lead qualification and scoring',
                                              'icon': 'CheckSquare'},
                                             {'text': 'Sales activity reminders', 'icon': 'Bell'},
                                             {'text': 'Pipeline-stage management',
                                              'icon': 'Sliders'},
                                             {'text': 'Lead ageing and inactivity alerts',
                                              'icon': 'AlertTriangle'},
                                             {'text': 'AI-assisted conversion insights',
                                              'icon': 'TrendingUp'}]},
                                  {'id': 'predictions',
                                   'badge': 'AI-POWERED DELIVERY PREDICTIONS',
                                   'title': 'Identify Delivery Risks Before They Become Delays',
                                   'desc': 'Pegatto IT analyses project progress, pending tasks, '
                                           'dependencies, resource availability, sprint velocity, '
                                           'defect trends and historical performance to highlight '
                                           'potential delivery risks.',
                                   'items': [{'text': 'Predict possible project delays',
                                              'icon': 'Sparkles'},
                                             {'text': 'Estimate likely completion dates',
                                              'icon': 'Clock'},
                                             {'text': 'Identify milestones at risk',
                                              'icon': 'Calendar'},
                                             {'text': 'Detect tasks affecting the critical path',
                                              'icon': 'ShieldAlert'},
                                             {'text': 'Highlight overloaded or unavailable '
                                                      'resources',
                                              'icon': 'FileSearch'},
                                             {'text': 'Identify declining sprint velocity',
                                              'icon': 'TrendingDown'},
                                             {'text': 'Analyse the impact of unresolved defects',
                                              'icon': 'Bug'},
                                             {'text': 'Recommend corrective actions',
                                              'icon': 'Lightbulb'},
                                             {'text': 'Alert project managers about emerging risks',
                                              'icon': 'BellRing'},
                                             {'text': 'Support realistic customer commitments',
                                              'icon': 'ThumbsUp'}]},
                                  {'id': 'agile',
                                   'badge': 'SCRUM AND SPRINT MANAGEMENT',
                                   'title': 'Empower Agile Teams to Deliver Continuously',
                                   'desc': 'Plan and manage software development using structured '
                                           'Scrum and agile practices. Give product owners, Scrum '
                                           'masters and development teams a shared view of '
                                           'progress and priorities.',
                                   'items': [{'text': 'Product backlog', 'icon': 'Layers'},
                                             {'text': 'Epics and user stories', 'icon': 'FileText'},
                                             {'text': 'Story points and priorities',
                                              'icon': 'Hash'},
                                             {'text': 'Sprint planning', 'icon': 'CalendarClock'},
                                             {'text': 'Sprint backlog', 'icon': 'ListFilter'},
                                             {'text': 'Task assignment', 'icon': 'UserCheck'},
                                             {'text': 'Daily Scrum updates', 'icon': 'Target'},
                                             {'text': 'Kanban and Scrum boards', 'icon': 'Kanban'},
                                             {'text': 'Blocker and dependency tracking',
                                              'icon': 'AlertCircle'},
                                             {'text': 'Burndown and velocity charts',
                                              'icon': 'TrendingUp'},
                                             {'text': 'Sprint review', 'icon': 'CheckCircle2'},
                                             {'text': 'Retrospective actions', 'icon': 'RotateCcw'},
                                             {'text': 'Release planning', 'icon': 'Rocket'}]}]},
        'portals': {'badge': 'COLLABORATION',
                    'portals': [{'eyebrow': 'TEAM CHAT',
                                 'title': 'Keep Project Conversations Connected to Work',
                                 'desc': 'Pegatto Chat enables teams to communicate without losing '
                                         'important project context. Keep decisions, discussions '
                                         'and documents connected to the relevant project, sprint '
                                         'or task.',
                                 'bullets': ['One-to-one messaging',
                                             'Project and department groups',
                                             'Task-linked conversations',
                                             'File and document sharing',
                                             'Mentions and notifications',
                                             'Searchable conversation history',
                                             'Customer and partner collaboration',
                                             'Mobile and web access'],
                                 'imageSrc': '/images/IT/Keep Project Conversations.png',
                                 'imageAlt': 'IT Team Collaboration and Meeting Platform'},
                                {'eyebrow': 'CUSTOMER AND SUPPORT MANAGEMENT',
                                 'title': 'Continue the Relationship After Delivery',
                                 'desc': 'Manage customer questions, incidents, service requests '
                                         'and support commitments through a structured ticketing '
                                         'system.',
                                 'bullets': ['Customer support portal',
                                             'Email-to-ticket conversion',
                                             'Ticket classification and priority',
                                             'Automatic assignment',
                                             'Service-level tracking',
                                             'Escalation management',
                                             'Product and project mapping',
                                             'Resolution knowledge base',
                                             'Customer communication history',
                                             'Support-effort tracking',
                                             'SLA and support dashboards'],
                                 'imageSrc': '/images/IT/Continue the Relationship.png',
                                 'imageAlt': 'IT Customer Support and Ticketing System'}]},
        'operations': {'badge': 'OPERATIONS',
                       'title': 'Simplify Everyday Technical Operations',
                       'description': 'Streamline team allocation, ensure code quality, and '
                                      'control releases across all client environments.',
                       'modules': [{'id': 'resource',
                                    'title': 'Resource and Capacity Management',
                                    'subtitle': 'Assign the Right People to the Right Work',
                                    'badge': 'WORKFORCE & CAPACITY',
                                    'imageSrc': '/images/IT/Resource and Capacity Management.png',
                                    'imageAlt': 'Resource Allocation Matrix and Timesheet '
                                                'Management',
                                    'items': ['Employee skill profiles',
                                              'Role and competency mapping',
                                              'Resource availability',
                                              'Capacity planning',
                                              'Project allocation',
                                              'Billable and non-billable utilisation',
                                              'Workload balancing',
                                              'Planned versus actual effort',
                                              'Timesheet management',
                                              'Resource-cost tracking',
                                              'Over-allocation alerts']},
                                   {'id': 'testing',
                                    'title': 'Software Testing and Quality Management',
                                    'subtitle': 'Build Quality into Every Release',
                                    'badge': 'QUALITY ASSURANCE',
                                    'imageSrc': '/images/IT/Software Testing and Quality.png',
                                    'imageAlt': 'QA Test Run and Defect Management Dashboard',
                                    'items': ['Test planning',
                                              'AI-assisted test-case generation',
                                              'Manual and automated test cases',
                                              'Functional and regression testing',
                                              'Unit and integration testing',
                                              'Performance and security testing',
                                              'Test-cycle management',
                                              'Test execution tracking',
                                              'Defect reporting and assignment',
                                              'Severity and priority management',
                                              'Retesting and closure',
                                              'Requirement-to-test traceability',
                                              'Release-readiness reports',
                                              'Quality dashboards']},
                                   {'id': 'release',
                                    'title': 'Release and Delivery Management',
                                    'subtitle': 'Deliver with Greater Confidence and Control',
                                    'badge': 'DEPLOYMENT & RELEASE',
                                    'imageSrc': '/images/IT/Release and Delivery Management.png',
                                    'imageAlt': 'Release Pipeline and Deployment Checklist',
                                    'items': ['Release planning',
                                              'Feature and issue mapping',
                                              'Build and version tracking',
                                              'Deployment checklists',
                                              'Testing and approval gates',
                                              'Pending-defect monitoring',
                                              'Release notes',
                                              'Customer acceptance',
                                              'Go-live planning',
                                              'Delivery confirmation',
                                              'Warranty and support transition']}]},
        'analytics': {'badge': 'ECOSYSTEM INTEGRATIONS',
                      'title': 'Connect Pegatto IT with Your Existing Technology Ecosystem',
                      'description': 'Integrate with the tools your teams and customers already '
                                     'use.',
                      'commBadge': 'ECOSYSTEM INTEGRATIONS',
                      'commTitle': 'Connect Pegatto IT with Your Existing Technology Ecosystem',
                      'commDesc': 'Integrate with the tools your teams and customers already use.',
                      'commImageSrc': '/images/IT/Connect Pegatto IT with Your Existing Technology '
                                      'Ecosystem.png',
                      'commItems': [{'text': 'Email and calendar applications', 'icon': 'Mail'},
                                    {'text': 'WhatsApp and communication channels',
                                     'icon': 'Smartphone'},
                                    {'text': 'GitHub, GitLab and Bitbucket', 'icon': 'GitBranch'},
                                    {'text': 'CI/CD and DevOps tools', 'icon': 'Terminal'},
                                    {'text': 'Cloud platforms', 'icon': 'Cloud'},
                                    {'text': 'Accounting and finance applications',
                                     'icon': 'Wallet'},
                                    {'text': 'Customer-support tools', 'icon': 'HeartHandshake'},
                                    {'text': 'Third-party APIs', 'icon': 'Layers'},
                                    {'text': 'Business intelligence platforms',
                                     'icon': 'BarChart3'},
                                    {'text': 'Single sign-on and identity providers',
                                     'icon': 'ShieldCheck'}],
                      'analyticsBadge': 'PROJECT INTELLIGENCE',
                      'analyticsTitle': 'Understand Project Health at a Glance',
                      'analyticsDesc': 'Real-time dashboards convert project data into actionable '
                                       'insights. Management receives an organisation-wide view, '
                                       'while project managers see the actions requiring immediate '
                                       'attention.',
                      'analyticsImageSrc': '/images/IT/Understand Project Health at a Glance.png',
                      'analyticsItems': [{'text': 'Overall project health', 'icon': 'Activity'},
                                         {'text': 'Schedule and milestone status',
                                          'icon': 'Calendar'},
                                         {'text': 'Planned versus actual effort', 'icon': 'Clock'},
                                         {'text': 'Budget utilisation', 'icon': 'DollarSign'},
                                         {'text': 'Resource productivity', 'icon': 'Users'},
                                         {'text': 'Sprint progress and velocity',
                                          'icon': 'TrendingUp'},
                                         {'text': 'Open risks and issues', 'icon': 'AlertCircle'},
                                         {'text': 'Defect status and trends', 'icon': 'PieChart'},
                                         {'text': 'Change requests', 'icon': 'CheckSquare'},
                                         {'text': 'Customer approvals', 'icon': 'Target'},
                                         {'text': 'Delivery confidence', 'icon': 'ShieldCheck'},
                                         {'text': 'Project profitability', 'icon': 'BarChart3'}]},
        'showcase': {'badge': 'INTERACTIVE GANTT CHART',
                     'title': 'Visualise the Complete Project Timeline',
                     'description': 'Plan and monitor project activities through an interactive '
                                    'Gantt chart. Understand how one delay may affect dependent '
                                    'tasks, milestones and the final delivery date.',
                     'features': [{'text': 'Tasks, phases and milestones', 'icon': 'Milestone'},
                                  {'text': 'Start and completion dates', 'icon': 'Clock'},
                                  {'text': 'Task dependencies', 'icon': 'GitMerge'},
                                  {'text': 'Critical-path visibility', 'icon': 'Activity'},
                                  {'text': 'Planned versus actual progress', 'icon': 'BarChart3'},
                                  {'text': 'Resource allocation', 'icon': 'Users'},
                                  {'text': 'Timeline changes', 'icon': 'Clock'},
                                  {'text': 'Delayed-task highlighting', 'icon': 'AlertTriangle'},
                                  {'text': 'Project-baseline comparison', 'icon': 'Sliders'},
                                  {'text': 'Drag-and-drop schedule updates', 'icon': 'Sliders'}]},
        'whyPegatto': {'badge': 'WHY PEGATTO IT?',
                       'title': 'One Platform for Business Growth and Project Success',
                       'features': [{'title': 'Connected',
                                     'desc': 'Bring CRM, sales, requirements, projects, testing, '
                                             'collaboration and support together.',
                                     'imageSrc': '/images/IT/Connected.png'},
                                    {'title': 'Intelligent',
                                     'desc': 'Use AI-powered insights to identify risks, predict '
                                             'delivery outcomes and support informed decisions.',
                                     'imageSrc': '/images/IT/Intelligent.png'},
                                    {'title': 'Agile',
                                     'desc': 'Manage backlogs, Scrum teams, sprints, releases and '
                                             'continuous delivery.',
                                     'imageSrc': '/images/IT/Agile.png'},
                                    {'title': 'Transparent',
                                     'desc': 'Give management, teams and customers appropriate '
                                             'visibility into project progress.',
                                     'imageSrc': '/images/IT/Transparent.png'},
                                    {'title': 'Automated',
                                     'desc': 'Reduce repetitive work through workflows, '
                                             'notifications, document generation and reminders.',
                                     'imageSrc': '/images/IT/Automated.png'},
                                    {'title': 'Flexible',
                                     'desc': 'Configure sales and delivery processes around your '
                                             'organisation’s operating model.',
                                     'imageSrc': '/images/IT/Flexible.png'},
                                    {'title': 'Scalable',
                                     'desc': 'Manage a single project or an entire portfolio '
                                             'across multiple teams and locations.',
                                     'imageSrc': '/images/IT/Scalable.png'},
                                    {'title': 'Insightful',
                                     'desc': 'Track delivery performance, resource utilisation, '
                                             'quality, revenue and profitability in real time.',
                                     'imageSrc': '/images/IT/Insightful.png'}]},
        'implementation': {'badge': 'IMPLEMENTATION AND SUPPORT',
                           'title': 'We Help You Move from Software Setup to High-Velocity '
                                    'Delivery',
                           'description': 'Our team works with your organisation to understand '
                                          'your engineering workflows and configure Pegatto IT '
                                          'accordingly.',
                           'steps': ['Requirement and workflow study',
                                     'Platform configuration & workspace setup',
                                     'CI/CD and repository integrations (GitHub, GitLab, '
                                     'Bitbucket)',
                                     'Data and project migration support',
                                     'Engineering, QA and PM team onboarding',
                                     'Role-based permissions and SLA setup',
                                     'Pilot project rollout assistance',
                                     'Ongoing technical and customer support']},
        'finalCta': {'badge': 'FINAL CALL TO ACTION',
                     'headline': 'Connect Your Sales Pipeline with Successful Project Delivery',
                     'description': 'Manage leads, prepare estimates and proposals, deliver '
                                    'projects, predict risks, improve software quality and '
                                    'collaborate with customers—all through Pegatto IT.',
                     'tagline': 'Pegatto IT • Connect. Plan. Deliver. Grow.',
                     'primaryBtn': {'text': 'Book a Demo', 'href': '/contact'},
                     'secondaryBtn': {'text': 'Request More Information',
                                      'href': '#product-enquiry'}}},
 'retail': {'name': 'Pegatto Retail',
            'metadata': {'title': 'Pegatto Retail — Smarter Retail. Connected Stores. Better '
                                  'Customer Experiences.',
                         'description': 'One intelligent platform for leads, sales, billing, '
                                        'inventory, loyalty and retail analytics. Connect every '
                                        'store, understand every customer, and make every sale '
                                        'count.'},
            'theme': {'accentColor': '#fba9fc',
                      'accentGlow': 'rgba(251,169,252,0.15)',
                      'blobColors': ['#fba9fc', '#ec4899', '#fba9fc']},
            'hero': {'badge': 'PEGATTO RETAIL',
                     'title': 'Smarter Retail.',
                     'titleHighlight': 'Connected Stores.',
                     'description': 'One Intelligent Platform for Leads, Sales, Billing, '
                                    'Inventory, Loyalty and Retail Analytics.',
                     'primaryCta': {'text': 'Book a Demo', 'href': '/contact'},
                     'secondaryCta': {'text': 'Talk to Our Retail Solutions Team',
                                      'href': '#product-enquiry'}},
            'intro': {'badge': 'AN INTELLIGENT PLATFORM',
                      'headline': 'One connected',
                      'headlineHighlight': 'platform managing',
                      'headlineLine1': 'One connected',
                      'headlineLine2': 'platform managing',
                      'highlightLine1': 'leads, billing, inventory,',
                      'highlightLine2': 'loyalty and analytics.',
                      'imageSrc': '/images/retail/One connected.png',
                      'description': 'Pegatto Retail connects customer acquisition, point of sale, '
                                     'billing, inventory, pricing, promotions, loyalty, feedback, '
                                     'returns and store operations in one integrated platform. '
                                     'Whether you operate a single outlet or a multi-store retail '
                                     'network, Pegatto Retail gives you real-time control over '
                                     'sales, stock, customers and profitability.',
                      'pipelineFlow': 'Lead → Customer → Offer → Sale → Billing → Loyalty → '
                                      'Feedback → Support → Repeat Purchase',
                      'flowSummary': 'Every stage is connected. Every transaction is visible.',
                      'sectorsHeadline': {'line1': 'Built for Modern',
                                          'line2': 'Retail Businesses'},
                      'sectorsDescription': 'Pegatto Retail can be configured for:',
                      'sectors': [{'title': 'Fashion and apparel stores',
                                   'desc': 'Manage styles, variants, sizes, inventory, promotions, '
                                           'loyalty and omnichannel customer experience.',
                                   'image': '/images/retail/Fashion and apparel stores.png',
                                   'icon': 'ShoppingBag'},
                                  {'title': 'Footwear retailers',
                                   'desc': 'Handle product variants, barcode-based billing, stock '
                                           'transfers, returns and customer loyalty rewards.',
                                   'image': '/images/retail/Footwear retailers.png',
                                   'icon': 'Footprints'},
                                  {'title': 'Jewellery showrooms',
                                   'desc': 'Manage product catalogues, custom pricing, secure '
                                           'billing, customer engagement and showroom operations.',
                                   'image': '/images/retail/Jewellery showrooms.png',
                                   'icon': 'Gem'},
                                  {'title': 'Electronics and appliance stores',
                                   'desc': 'Control serial numbers, warranties, service tickets, '
                                           'multi-store inventory and technical support workflows.',
                                   'image': '/images/retail/Electronics and appliance stores.png',
                                   'icon': 'Cpu'},
                                  {'title': 'Supermarkets and grocery stores',
                                   'desc': 'Operate high-volume POS, barcode scanning, category '
                                           'management, promotions and reorder automation.',
                                   'image': '/images/retail/Supermarkets and grocery stores.png',
                                   'icon': 'ShoppingCart'}]},
            'lifecycle': {'badge': 'RETAIL OPERATIONS',
                          'title': 'A Complete',
                          'titleHighlight': 'Retail Lifecycle Platform',
                          'description': 'Pegatto Retail supports the entire customer and retail '
                                         'operations lifecycle:',
                          'pipelineFlow': 'Lead → Customer → Offer → Sale → Billing → Loyalty → '
                                          'Feedback → Support → Repeat Purchase',
                          'flowSummary': 'Every stage is connected. Every transaction is visible.',
                          'stages': [{'title': 'Lead, Customer & Offers',
                                      'desc': 'From customer interest to qualified demand, connect '
                                              'lead capture, customer segmentation and promotional '
                                              'offers.',
                                      'bg': 'bg-zinc-950',
                                      'accent': 'text-[#fba9fc]',
                                      'iconImage': '/images/retail/lead-customer-offers.png',
                                      'fallbackIcon': 'https://cdn3d.iconscout.com/3d/premium/thumb/clipboard-4993527-4160509.png',
                                      'items': ['Lead and customer management',
                                                'Customer-interest recording',
                                                'Offers and discount management',
                                                'Promotional campaigns']},
                                     {'title': 'Sale, Billing & Loyalty',
                                      'desc': 'Manage every store, counter, product and customer '
                                              'interaction from one connected platform.',
                                      'bg': 'bg-zinc-900',
                                      'accent': 'text-[#fba9fc]',
                                      'iconImage': '/images/retail/sale-billing-loyalty.png',
                                      'fallbackIcon': 'https://cdn3d.iconscout.com/3d/premium/thumb/book-4993516-4160498.png',
                                      'items': ['Point of sale and fast checkout',
                                                'Billing management and GST invoices',
                                                'Barcode scanning and stock retrieval',
                                                'Loyalty point allocation and redemption']},
                                     {'title': 'Feedback, Support & Repeat Purchase',
                                      'desc': 'Listen to customers, resolve issues faster, and '
                                              'turn one-time buyers into loyal repeat customers.',
                                      'bg': 'bg-[#09090b]',
                                      'accent': 'text-rose-500',
                                      'iconImage': '/images/retail/feedback-support-repeat-purchase.png',
                                      'fallbackIcon': 'https://cdn3d.iconscout.com/3d/premium/thumb/trophy-4993498-4160480.png',
                                      'items': ['Customer feedback management',
                                                'Ticket and customer support management',
                                                'Returns, exchanges and refunds',
                                                'Omnichannel customer experience']}]},
            'features': {'badge': 'RETAIL PLATFORM',
                         'title': 'Engineered for High-Volume',
                         'titleHighlight': 'Retail Excellence',
                         'description': 'Keep checkout lines moving fast while collecting '
                                        'actionable customer preference data.',
                         'clusters': [{'id': 'leads',
                                       'badge': 'LEAD AND CUSTOMER MANAGEMENT',
                                       'title': 'Convert Customer Interest into Sales',
                                       'desc': 'Capture and manage potential customers from '
                                               'websites, social media, campaigns, calls, '
                                               'walk-ins, referrals and events in one place. Help '
                                               'sales teams follow up at the right time with the '
                                               'right product or offer.',
                                       'items': [{'text': 'Centralised lead database',
                                                  'icon': 'Database'},
                                                 {'text': 'Automatic lead assignment',
                                                  'icon': 'UserCheck'},
                                                 {'text': 'Lead-source tracking',
                                                  'icon': 'Compass'},
                                                 {'text': 'Follow-up scheduling',
                                                  'icon': 'CalendarClock'},
                                                 {'text': 'Customer-interest recording',
                                                  'icon': 'HeartHandshake'},
                                                 {'text': 'Product enquiry management',
                                                  'icon': 'PackageSearch'},
                                                 {'text': 'Call, message and meeting history',
                                                  'icon': 'History'},
                                                 {'text': 'Lead scoring and prioritisation',
                                                  'icon': 'Target'},
                                                 {'text': 'Sales conversion tracking',
                                                  'icon': 'TrendingUp'},
                                                 {'text': 'Customer segmentation', 'icon': 'Users'},
                                                 {'text': 'Campaign-performance analysis',
                                                  'icon': 'LineChart'},
                                                 {'text': 'Lost-opportunity analysis',
                                                  'icon': 'AlertTriangle'}]},
                                      {'id': 'ai',
                                       'badge': 'AI-POWERED RETAIL INSIGHTS',
                                       'title': 'Turn Retail Data into Timely Business Decisions',
                                       'desc': 'Pegatto Retail analyses sales, inventory, pricing, '
                                               'promotions and customer behaviour to identify '
                                               'patterns and opportunities. Move from reviewing '
                                               'past performance to preparing for future demand.',
                                       'items': [{'text': 'Predict product demand',
                                                  'icon': 'Sparkles'},
                                                 {'text': 'Project future sales',
                                                  'icon': 'TrendingUp'},
                                                 {'text': 'Identify potential stockouts',
                                                  'icon': 'ShieldAlert'},
                                                 {'text': 'Recommend replenishment quantities',
                                                  'icon': 'RefreshCw'},
                                                 {'text': 'Detect slow-moving and dead stock',
                                                  'icon': 'FileSearch'},
                                                 {'text': 'Identify fast-selling products',
                                                  'icon': 'ArrowUpRight'},
                                                 {'text': 'Analyse seasonal demand',
                                                  'icon': 'Calendar'},
                                                 {'text': 'Highlight unusual sales or discount '
                                                          'activity',
                                                  'icon': 'AlertTriangle'},
                                                 {'text': 'Identify customers at risk of becoming '
                                                          'inactive',
                                                  'icon': 'BellRing'},
                                                 {'text': 'Recommend relevant products and offers',
                                                  'icon': 'Gift'},
                                                 {'text': 'Predict the likely performance of '
                                                          'promotions',
                                                  'icon': 'LineChart'},
                                                 {'text': 'Highlight stores requiring management '
                                                          'attention',
                                                  'icon': 'Target'},
                                                 {'text': 'Support pricing and margin decisions',
                                                  'icon': 'Tag'}]},
                                      {'id': 'loyalty',
                                       'badge': 'LOYALTY POINT MANAGEMENT',
                                       'title': 'Turn One-Time Buyers into Loyal Customers',
                                       'desc': 'Create flexible loyalty programmes that reward '
                                               'customers and encourage repeat purchases. Build '
                                               'long-term customer relationships through relevant '
                                               'and personalised rewards.',
                                       'items': [{'text': 'Loyalty-member registration',
                                                  'icon': 'UserCheck'},
                                                 {'text': 'Purchase-based point allocation',
                                                  'icon': 'Gift'},
                                                 {'text': 'Product or category-specific points',
                                                  'icon': 'Tag'},
                                                 {'text': 'Membership tiers', 'icon': 'Layers'},
                                                 {'text': 'Bonus-point campaigns', 'icon': 'Star'},
                                                 {'text': 'Birthday and anniversary rewards',
                                                  'icon': 'Award'},
                                                 {'text': 'Referral rewards', 'icon': 'Users'},
                                                 {'text': 'Point redemption during billing',
                                                  'icon': 'RefreshCw'},
                                                 {'text': 'Point-expiry rules', 'icon': 'Clock'},
                                                 {'text': 'Loyalty balance notifications',
                                                  'icon': 'Bell'},
                                                 {'text': 'Customer purchase history',
                                                  'icon': 'History'},
                                                 {'text': 'Redemption and programme analytics',
                                                  'icon': 'BarChart3'}]}]},
            'portals': {'badge': 'STORE & CUSTOMER APPS',
                        'portals': [{'eyebrow': 'POINT OF SALE',
                                     'title': 'Fast, Simple and Reliable Checkout',
                                     'desc': 'Pegatto POS helps store teams complete transactions '
                                             'quickly while maintaining accurate product, tax, '
                                             'customer and inventory information.',
                                     'bullets': ['Fast product search',
                                                 'Barcode-based billing',
                                                 'Customer identification',
                                                 'Multiple payment methods',
                                                 'Cash, card, UPI and digital payments',
                                                 'Split-payment support',
                                                 'Tax and GST calculation',
                                                 'Product variants',
                                                 'Offers and discount application',
                                                 'Loyalty-point redemption',
                                                 'Salesperson mapping',
                                                 'Hold and resume billing',
                                                 'Digital and printed receipts',
                                                 'Offline billing support, where configured',
                                                 'Cash-counter opening and closing'],
                                     'imageSrc': '/images/retail/Fast, Simple and Reliable '
                                                 'Checkout.png',
                                     'imageAlt': 'Point of Sale Terminal 3D Abstract '
                                                 'Representation'},
                                    {'eyebrow': 'TICKET AND CUSTOMER SUPPORT MANAGEMENT',
                                     'title': 'Resolve Customer Issues Faster',
                                     'desc': 'Manage complaints, service requests, warranty '
                                             'queries and product-related issues through a '
                                             'structured ticketing system.',
                                     'bullets': ['Ticket creation from store, web, email or '
                                                 'chatbot',
                                                 'Automatic ticket assignment',
                                                 'Category and priority management',
                                                 'SLA tracking',
                                                 'Escalation workflows',
                                                 'Customer communication history',
                                                 'Product and invoice mapping',
                                                 'Resolution tracking',
                                                 'Warranty and service management',
                                                 'Knowledge base',
                                                 'Customer-satisfaction feedback',
                                                 'Ticket-performance dashboards'],
                                     'imageSrc': '/images/retail/Resolve Customer Issues '
                                                 'Faster.png',
                                     'imageAlt': 'Customer Support Portal 3D Abstract '
                                                 'Representation'}]},
            'operations': {'badge': 'OPERATIONS',
                           'title': 'Simplify Everyday Retail Operations',
                           'description': 'Pegatto Retail reduces repetitive administrative work '
                                          'and gives store teams more time to focus on serving '
                                          'customers.',
                           'modules': [{'id': 'billing',
                                        'title': 'Billing Management',
                                        'subtitle': 'Accurate Billing Across Every Store',
                                        'badge': 'FINANCIAL LEDGER',
                                        'imageSrc': '/images/retail/Billing Management.png',
                                        'imageAlt': 'Retail Billing and Invoice Management '
                                                    'Dashboard',
                                        'items': ['Retail and tax invoices',
                                                  'GST-compliant billing',
                                                  'Automatic tax calculation',
                                                  'Discounts and promotional pricing',
                                                  'Credit notes and debit notes',
                                                  'Multiple payment modes',
                                                  'Advance-payment adjustment',
                                                  'Invoice cancellation controls',
                                                  'E-invoice integration, where applicable',
                                                  'Receipt sharing through email or WhatsApp',
                                                  'Store-wise invoice numbering',
                                                  'Billing audit trail',
                                                  'Daily billing summaries']},
                                       {'id': 'inventory',
                                        'title': 'Multi-Store Inventory Management',
                                        'subtitle': 'Know What Is Available, Where It Is Available',
                                        'badge': 'STOCK CONTROL',
                                        'imageSrc': '/images/retail/Multi-Store Inventory '
                                                    'Management.png',
                                        'imageAlt': 'Multi-Store Inventory and Stock Transfer '
                                                    'Dashboard',
                                        'items': ['Store-wise stock availability',
                                                  'Warehouse-wise inventory',
                                                  'Centralised stock view',
                                                  'Goods receipt and inward entry',
                                                  'Stock transfer between stores',
                                                  'Transfer requests and approvals',
                                                  'Stock reservations',
                                                  'Damaged and expired stock',
                                                  'Batch and serial-number tracking',
                                                  'Physical stock verification',
                                                  'Stock adjustments',
                                                  'Transit-stock visibility',
                                                  'Inventory valuation',
                                                  'Stock movement history']},
                                       {'id': 'operations',
                                        'title': 'Store Operations Management',
                                        'subtitle': 'Standardise and Monitor Daily Retail '
                                                    'Activities',
                                        'badge': 'DAILY OPERATIONS',
                                        'imageSrc': '/images/retail/Store Operations '
                                                    'Management.png',
                                        'imageAlt': 'Retail Store Operations and Checklist '
                                                    'Management',
                                        'items': ['Store opening and closing checklists',
                                                  'Cash-counter reconciliation',
                                                  'Shift and staff allocation',
                                                  'Daily task management',
                                                  'Stock verification',
                                                  'Price and promotion audits',
                                                  'Store-expense recording',
                                                  'Target allocation',
                                                  'Salesperson performance',
                                                  'Incident and issue reporting',
                                                  'Store-compliance monitoring',
                                                  'Manager approvals']}]},
            'analytics': {'badge': 'STORE DASHBOARDS',
                          'title': 'See the Performance of Every Store in Real Time',
                          'description': 'Store managers can monitor the information that matters '
                                         'most. Central management can compare multiple stores '
                                         'from one consolidated dashboard.',
                          'commBadge': 'STORE DASHBOARDS',
                          'commTitle': 'See the Performance of Every Store in Real Time',
                          'commDesc': 'Store managers can monitor the information that matters '
                                      'most. Central management can compare multiple stores from '
                                      'one consolidated dashboard.',
                          'commItems': [{'text': 'Daily, weekly and monthly sales',
                                         'icon': 'TrendingUp'},
                                        {'text': 'Sales versus target', 'icon': 'Target'},
                                        {'text': 'Number of bills', 'icon': 'ReceiptText'},
                                        {'text': 'Average bill value', 'icon': 'DollarSign'},
                                        {'text': 'Units per transaction', 'icon': 'ShoppingBag'},
                                        {'text': 'Product and category performance',
                                         'icon': 'BarChart3'},
                                        {'text': 'Available and low stock', 'icon': 'Package'},
                                        {'text': 'Returns and refunds', 'icon': 'RotateCcw'},
                                        {'text': 'Discounts provided', 'icon': 'Tag'},
                                        {'text': 'Loyalty enrolment and redemption',
                                         'icon': 'Star'},
                                        {'text': 'Staff performance', 'icon': 'Users'},
                                        {'text': 'Customer feedback', 'icon': 'MessageSquare'},
                                        {'text': 'Pending tickets', 'icon': 'AlertCircle'},
                                        {'text': 'Store profitability', 'icon': 'LineChart'}],
                          'analyticsBadge': 'ANALYTICS, PROJECTIONS AND TRENDS',
                          'analyticsTitle': 'Understand What Happened and What May Happen Next',
                          'analyticsDesc': 'Access detailed retail analytics across stores, '
                                           'products, customers and time periods. Use interactive '
                                           'dashboards and reports to make faster, evidence-based '
                                           'decisions.',
                          'analyticsItems': [{'text': 'Sales trends', 'icon': 'LineChart'},
                                             {'text': 'Revenue and margin analysis',
                                              'icon': 'DollarSign'},
                                             {'text': 'Store-wise comparison', 'icon': 'Store'},
                                             {'text': 'Product and category performance',
                                              'icon': 'BarChart3'},
                                             {'text': 'Hourly, daily, weekly and seasonal trends',
                                              'icon': 'Clock'},
                                             {'text': 'Customer purchase behaviour',
                                              'icon': 'Users'},
                                             {'text': 'New and repeat customer analysis',
                                              'icon': 'ArrowUpRight'},
                                             {'text': 'Offer and discount effectiveness',
                                              'icon': 'Tag'},
                                             {'text': 'Loyalty-programme performance',
                                              'icon': 'Star'},
                                             {'text': 'Inventory turnover', 'icon': 'RefreshCw'},
                                             {'text': 'Stock ageing', 'icon': 'Layers'},
                                             {'text': 'Return and refund trends',
                                              'icon': 'BarChart3'},
                                             {'text': 'Sales forecasts and projections',
                                              'icon': 'PieChart'},
                                             {'text': 'Demand and replenishment trends',
                                              'icon': 'TrendingUp'},
                                             {'text': 'Staff and counter performance',
                                              'icon': 'Users'}],
                          'commImageSrc': '/images/retail/See the Performance of Every Store in '
                                          'Real Time.png',
                          'analyticsImageSrc': '/images/retail/Understand What Happened and What '
                                               'May Happen Next.png'},
            'showcase': {'badge': 'OMNICHANNEL CUSTOMER EXPERIENCE',
                         'title': 'Connect Store and Digital Retail Journeys',
                         'description': 'Create a consistent customer experience across physical '
                                        'stores and digital channels. Whether your customers shop '
                                        'online, in-store, or both — Pegatto Retail keeps every '
                                        'interaction connected.',
                         'features': [{'text': 'Unified customer profiles', 'icon': 'Users'},
                                      {'text': 'Centralised product catalogue', 'icon': 'Package'},
                                      {'text': 'Store stock visibility', 'icon': 'Store'},
                                      {'text': 'Click and collect', 'icon': 'ShoppingCart'},
                                      {'text': 'Order from one store and collect from another',
                                       'icon': 'ArrowLeftRight'},
                                      {'text': 'Cross-store returns and exchanges',
                                       'icon': 'ArrowLeftRight'},
                                      {'text': 'Digital receipts', 'icon': 'Receipt'},
                                      {'text': 'Online and in-store loyalty points',
                                       'icon': 'Star'},
                                      {'text': 'Customer order history', 'icon': 'Receipt'},
                                      {'text': 'Consistent pricing and promotions',
                                       'icon': 'Tag'}]},
            'whyPegatto': {'badge': 'WHY PEGATTO RETAIL?',
                           'title': 'Designed for Retail.',
                           'titleHighlight': 'Built for Seamless Transactions.',
                           'description': 'Explore how Pegatto Retail unifies billing, inventory '
                                          'and customer loyalty.',
                           'features': [{'title': 'Connected',
                                         'desc': 'Bring customers, billing, inventory, offers, '
                                                 'loyalty and support together.',
                                         'imageSrc': '/images/retail/Connected.png'},
                                        {'title': 'Real-Time',
                                         'desc': 'See sales, stock and store performance as '
                                                 'transactions happen.',
                                         'imageSrc': '/images/retail/Real-Time.png'},
                                        {'title': 'Intelligent',
                                         'desc': 'Use AI-assisted insights, projections and trends '
                                                 'to improve retail decisions.',
                                         'imageSrc': '/images/retail/Intelligent.png'},
                                        {'title': 'Customer-Focused',
                                         'desc': 'Deliver personalised offers, meaningful rewards '
                                                 'and faster service.',
                                         'imageSrc': '/images/retail/Customer-Focused.png'},
                                        {'title': 'Multi-Store Ready',
                                         'desc': 'Control products, prices, stock and performance '
                                                 'across every location.',
                                         'imageSrc': '/images/retail/Multi-Store Ready.png'},
                                        {'title': 'Automated',
                                         'desc': 'Reduce manual work through alerts, workflows, '
                                                 'replenishment recommendations and notifications.',
                                         'imageSrc': '/images/retail/Automated.png'},
                                        {'title': 'Flexible',
                                         'desc': 'Configure the platform around your products, '
                                                 'stores and operational processes.',
                                         'imageSrc': '/images/retail/Flexible.png'},
                                        {'title': 'Scalable',
                                         'desc': 'Start with one store and expand across '
                                                 'locations, warehouses and sales channels.',
                                         'imageSrc': '/images/retail/Scalable.png'}]},
            'implementation': {'badge': 'IMPLEMENTATION AND SUPPORT',
                               'title': 'We Help You Move from Store Setup to Confident Retail '
                                        'Operations',
                               'description': 'Our team works with your retail business to '
                                              'understand its processes and configure Pegatto '
                                              'Retail accordingly.',
                               'steps': ['Requirement and retail-process study',
                                         'Platform configuration and store setup',
                                         'POS, billing and payment integrations',
                                         'Product, pricing and inventory migration',
                                         'Staff and management onboarding',
                                         'Loyalty programme and promotions setup',
                                         'Pilot store rollout assistance',
                                         'Ongoing technical and customer support']},
            'finalCta': {'badge': 'FINAL CALL TO ACTION',
                         'headline': 'Connect Every Store.',
                         'subheadline': 'Understand Every Customer. Make Every Sale Count.',
                         'description': 'Manage leads, billing, POS, inventory, pricing, offers, '
                                        'loyalty, feedback, returns and store performance through '
                                        'Pegatto Retail. Use real-time analytics and AI-powered '
                                        'insights to improve sales, optimise inventory and build '
                                        'stronger customer relationships.',
                         'tagline': 'Pegatto Retail • Connect. Sell. Analyse. Grow.',
                         'primaryBtn': {'text': 'Book a Demo', 'href': '/contact'},
                         'secondaryBtn': {'text': 'Request More Information',
                                          'href': '#product-enquiry'}}},
 'real-estate': {'name': 'Pegatto Real Estate',
                 'metadata': {'title': 'Pegatto Real Estate — From Lead Generation to Property '
                                       'Handover',
                              'description': 'One connected platform for flats, villas, plots, '
                                             'rentals and coworking spaces. Connect leads, '
                                             'bookings, payments, registrations and handovers in '
                                             'one platform.'},
                 'theme': {'accentColor': '#f3df89',
                           'accentGlow': 'rgba(243,223,137,0.15)',
                           'blobColors': ['#f3df89', '#eab308', '#f3df89']},
                 'hero': {'badge': 'PEGATTO REAL ESTATE',
                          'title': 'From Lead Generation',
                          'titleHighlight': 'to Property Handover.',
                          'description': 'One Connected Platform for Flats, Villas, Plots, Rentals '
                                         'and Coworking Spaces.',
                          'primaryCta': {'text': 'Book a Demo', 'href': '/contact'},
                          'secondaryCta': {'text': 'Talk to Our Real Estate Solutions Team',
                                           'href': '#product-enquiry'}},
                 'intro': {'badge': 'REAL ESTATE PLATFORM',
                           'headline': 'One connected',
                           'headlineHighlight': 'platform for',
                           'headlineLine1': 'One connected',
                           'headlineLine2': 'platform for',
                           'highlightLine1': 'real estate — leads,',
                           'highlightLine2': 'bookings and handovers.',
                           'imageSrc': '/images/realestate/overview-introduction.png',
                           'description': 'Pegatto Real Estate connects lead generation, property '
                                          'inventory, campaigns, site visits, reservations, '
                                          'bookings, payments, registrations, documentation and '
                                          'handovers. Gain complete visibility across customers, '
                                          'properties, sales teams, collections and projects.',
                           'pipelineFlow': 'Lead → Enquiry → Property Matching → Site Visit → '
                                           'Quotation & Cost Sheet → Token & Reservation → Booking '
                                           '→ Payment Plan & Instalments → Agreement & '
                                           'Registration → Construction Updates → Snag List → Key '
                                           'Handover',
                           'flowSummary': 'Every stage is connected. Prevent double-bookings, '
                                          'automate collection notices, and track handover '
                                          'readiness.',
                           'sectorsHeadline': {'line1': 'One Platform for Every',
                                               'line2': 'Real Estate Business'},
                           'sectorsDescription': 'Whether you develop residential projects, manage '
                                                 'rental portfolios or operate flexible workspaces '
                                                 '— Pegatto Real Estate is built for your '
                                                 'business.',
                           'sectors': [{'title': 'Flats and Villas',
                                        'desc': 'Manage projects, towers, floors, units, pricing, '
                                                'bookings, instalments, registrations and '
                                                'handovers.',
                                        'image': '/images/realestate/sector-flats-and-villas.png',
                                        'icon': 'Building2'},
                                       {'title': 'Plots',
                                        'desc': 'Manage layouts, phases, plot dimensions, '
                                                'availability, pricing, reservations, bookings and '
                                                'registrations.',
                                        'image': '/images/realestate/sector-plots.png',
                                        'icon': 'Map'},
                                       {'title': 'Rentals',
                                        'desc': 'Manage properties, tenant enquiries, visits, '
                                                'agreements, deposits, rent collection, renewals '
                                                'and maintenance.',
                                        'image': '/images/realestate/sector-rentals.png',
                                        'icon': 'Home'},
                                       {'title': 'Coworking Spaces',
                                        'desc': 'Manage workstations, cabins, meeting rooms, '
                                                'memberships, contracts, recurring billing and '
                                                'occupancy.',
                                        'image': '/images/realestate/sector-coworking-spaces.png',
                                        'icon': 'Briefcase'}]},
                 'lifecycle': {'badge': 'COMPLETE PROPERTY LIFECYCLE',
                               'title': 'The Complete',
                               'titleHighlight': 'Property Sales Lifecycle',
                               'description': 'Pegatto Real Estate supports the entire property '
                                              'sales and ownership lifecycle:',
                               'pipelineFlow': 'Lead → Enquiry → Property Matching → Site Visit → '
                                               'Quotation & Cost Sheet → Token & Reservation → '
                                               'Booking → Payment Plan & Instalments → Agreement & '
                                               'Registration → Construction Updates → Snag List → '
                                               'Key Handover',
                               'flowSummary': 'Every stage is connected. Prevent double-bookings, '
                                              'automate collection notices, and track handover '
                                              'readiness.',
                               'stages': [{'title': 'Leads, Campaigns & Inventory',
                                           'desc': 'Pegatto Real Estate connects lead generation, '
                                                   'property inventory, campaigns, site visits, '
                                                   'reservations, bookings, payments, '
                                                   'registrations, documentation and handovers.',
                                           'bg': 'bg-zinc-950',
                                           'accent': 'text-[#f3df89]',
                                           'iconImage': '/images/realestate/1-leads-campaigns-inventory.png',
                                           'fallbackIcon': 'https://cdn3d.iconscout.com/3d/premium/thumb/clipboard-4993527-4160509.png',
                                           'items': ['Multi-channel lead management',
                                                     'Campaigns and sales pipeline',
                                                     'Property inventory and pricing',
                                                     'Real-time inventory updates']},
                                          {'title': 'Site Visits, Reservations & Bookings',
                                           'desc': 'Guide customers from interest to confirmation. '
                                                   'Manage the complete sales journey through one '
                                                   'structured process.',
                                           'bg': 'bg-zinc-900',
                                           'accent': 'text-[#f3df89]',
                                           'iconImage': '/images/realestate/2-site-visits-reservations-bookings.png',
                                           'fallbackIcon': 'https://cdn3d.iconscout.com/3d/premium/thumb/book-4993516-4160498.png',
                                           'items': ['Schedule and assign site visits',
                                                     'Reserve properties for a defined period',
                                                     'Collect and track token payments',
                                                     'Prepare cost sheets and booking forms',
                                                     'Manage customer KYC and documents',
                                                     'Convert reservations into confirmed bookings',
                                                     'Prevent duplicate property commitments']},
                                          {'title': 'Payments, Registration & Handover',
                                           'desc': 'Manage all legal, financial and operational '
                                                   'activities until possession.',
                                           'bg': 'bg-[#09090b]',
                                           'accent': 'text-rose-500',
                                           'iconImage': '/images/realestate/3-payments-registration-handover.png',
                                           'fallbackIcon': 'https://cdn3d.iconscout.com/3d/premium/thumb/trophy-4993498-4160480.png',
                                           'items': ['Payments, instalments and collections',
                                                     'Registration, documents and handover',
                                                     'Property inspection and snag tracking',
                                                     'Possession letters and final handover '
                                                     'checklists']}]},
                 'features': {'badge': 'REAL ESTATE MODULES',
                              'title': 'Engineered for Developers &',
                              'titleHighlight': 'Sales Agencies',
                              'description': 'Gain total control over unit availability, payment '
                                             'milestones, and channel partner networks.',
                              'clusters': [{'id': 'leads',
                                            'badge': 'MULTI-CHANNEL LEAD MANAGEMENT',
                                            'title': 'Capture Every Property Enquiry',
                                            'desc': 'Capture leads automatically from all '
                                                    'channels. Automatically assign leads, '
                                                    'schedule follow-ups and track every customer '
                                                    'interaction from enquiry to conversion.',
                                            'items': [{'text': 'Websites and landing pages',
                                                       'icon': 'Globe'},
                                                      {'text': 'Property portals',
                                                       'icon': 'Compass'},
                                                      {'text': 'Google and social media campaigns',
                                                       'icon': 'Share2'},
                                                      {'text': 'WhatsApp, email and phone calls',
                                                       'icon': 'Phone'},
                                                      {'text': 'Walk-ins and site enquiries',
                                                       'icon': 'MapPin'},
                                                      {'text': 'Referrals, brokers and channel '
                                                               'partners',
                                                       'icon': 'Users'},
                                                      {'text': 'Exhibitions and offline campaigns',
                                                       'icon': 'Building2'}]},
                                           {'id': 'ai',
                                            'badge': 'AI INSIGHTS AND ANALYTICS',
                                            'title': 'Turn Real Estate Data into Better Decisions',
                                            'desc': 'Pegatto Real Estate uses AI-assisted insights '
                                                    'and dashboards to help management predict '
                                                    'bookings, identify opportunities and monitor '
                                                    'team performance.',
                                            'items': [{'text': 'Identify high-potential leads',
                                                       'icon': 'Sparkles'},
                                                      {'text': 'Predict booking possibilities',
                                                       'icon': 'TrendingUp'},
                                                      {'text': 'Recommend follow-up actions',
                                                       'icon': 'MessageSquare'},
                                                      {'text': 'Forecast sales and collections',
                                                       'icon': 'BarChart3'},
                                                      {'text': 'Identify slow-moving properties',
                                                       'icon': 'Eye'},
                                                      {'text': 'Analyse customer preferences',
                                                       'icon': 'Users'},
                                                      {'text': 'Compare campaigns and lead sources',
                                                       'icon': 'LineChart'},
                                                      {'text': 'Monitor team and channel '
                                                               'performance',
                                                       'icon': 'Activity'},
                                                      {'text': 'Highlight possible payment delays',
                                                       'icon': 'AlertCircle'},
                                                      {'text': 'Understand property-demand trends',
                                                       'icon': 'Compass'}]},
                                           {'id': 'inventory',
                                            'badge': 'PROPERTY INVENTORY AND PRICING',
                                            'title': 'Know What Is Available in Real Time',
                                            'desc': 'Maintain complete information about projects, '
                                                    'properties and spaces. Give your sales team '
                                                    'instant access to accurate availability, '
                                                    'pricing and property details.',
                                            'items': [{'text': 'Flats, villas, plots and '
                                                               'commercial units',
                                                       'icon': 'Building2'},
                                                      {'text': 'Rental properties and coworking '
                                                               'spaces',
                                                       'icon': 'Home'},
                                                      {'text': 'Project, tower, block, floor and '
                                                               'unit details',
                                                       'icon': 'Map'},
                                                      {'text': 'Available, reserved, booked and '
                                                               'sold status',
                                                       'icon': 'CheckSquare'},
                                                      {'text': 'Property specifications, plans and '
                                                               'images',
                                                       'icon': 'Image'},
                                                      {'text': 'Base price, additional charges and '
                                                               'taxes',
                                                       'icon': 'Tag'},
                                                      {'text': 'Discounts, offers and approval '
                                                               'workflows',
                                                       'icon': 'FileText'},
                                                      {'text': 'Real-time inventory updates',
                                                       'icon': 'Clock'}]}]},
                 'portals': {'badge': 'PORTALS',
                             'portals': [{'eyebrow': 'CUSTOMER MANAGEMENT',
                                          'title': 'Provide Customers with Transparent Access',
                                          'desc': 'Provide customers with transparent access to '
                                                  'relevant booking, payment and property '
                                                  'information.',
                                          'bullets': ['Customer booking and payment details',
                                                      'Online payments and receipt downloads',
                                                      'Construction and handover updates',
                                                      'Document access'],
                                          'imageSrc': '/images/realestate/customer-portal.png',
                                          'imageAlt': 'Customer Portal 3D Abstract Representation'},
                                         {'eyebrow': 'CHANNEL-PARTNER MANAGEMENT',
                                          'title': 'Empower Brokers and Channel Partners',
                                          'desc': 'Provide brokers and channel partners with '
                                                  'transparent access to relevant lead, booking '
                                                  'and commission information.',
                                          'bullets': ['Broker lead registration',
                                                      'Site-visit and booking attribution',
                                                      'Commission calculation',
                                                      'Partner-performance dashboards'],
                                          'imageSrc': '/images/realestate/channel-partner-portal.png',
                                          'imageAlt': 'Channel Partner Portal 3D Abstract '
                                                      'Representation'}]},
                 'operations': {'badge': 'OPERATIONS',
                                'title': 'Manage Every Aspect of Real Estate Operations',
                                'description': 'Pegatto Real Estate handles rentals, coworking '
                                               'spaces and legal documentation so your teams can '
                                               'focus on delivering a better customer experience.',
                                'modules': [{'id': 'rental',
                                             'title': 'Rental Management',
                                             'subtitle': 'Simplify Tenant and Lease Operations',
                                             'badge': 'RENTAL LIFECYCLE',
                                             'imageSrc': '/images/realestate/rental-management.png',
                                             'imageAlt': 'Rental and Tenant Management Dashboard',
                                             'items': ['Tenant enquiries and property visits',
                                                       'Tenant verification and KYC',
                                                       'Rental quotations',
                                                       'Lease agreements',
                                                       'Security deposits',
                                                       'Rent schedules and collections',
                                                       'Renewal and expiry alerts',
                                                       'Maintenance requests',
                                                       'Move-in and move-out',
                                                       'Refunds and settlements',
                                                       'Occupancy and rental-income reports']},
                                            {'id': 'coworking',
                                             'title': 'Coworking Space Management',
                                             'subtitle': 'Manage Flexible Workspaces Efficiently',
                                             'badge': 'WORKSPACE OPERATIONS',
                                             'imageSrc': '/images/realestate/coworking-management.png',
                                             'imageAlt': 'Coworking Space Availability and '
                                                         'Membership Dashboard',
                                             'items': ['Hot desks and dedicated desks',
                                                       'Private cabins',
                                                       'Meeting and conference rooms',
                                                       'Workspace availability',
                                                       'Tours and enquiries',
                                                       'Membership plans',
                                                       'Reservations and contracts',
                                                       'Recurring billing',
                                                       'Security deposits',
                                                       'Renewals and expiry alerts',
                                                       'Occupancy and revenue tracking']},
                                            {'id': 'handover',
                                             'title': 'Registration, Documents and Handover',
                                             'subtitle': 'Complete Every Property Transaction '
                                                         'Smoothly',
                                             'badge': 'LEGAL AND POSSESSION',
                                             'imageSrc': '/images/realestate/registration-documents-handover.png',
                                             'imageAlt': 'Property Registration, Documents and '
                                                         'Handover Checklist',
                                             'items': ['Customer KYC and booking documents',
                                                       'Agreements and allotment letters',
                                                       'Payment and clearance documents',
                                                       'Registration scheduling',
                                                       'Stamp-duty and legal-document tracking',
                                                       'Sale deeds and registered documents',
                                                       'Property inspection and snag tracking',
                                                       'Possession letters',
                                                       'Final handover checklists',
                                                       'Customer acknowledgement',
                                                       'Secure document storage']}]},
                 'analytics': {'badge': 'CAMPAIGNS & INSIGHTS',
                               'title': 'Marketing Pipelines &',
                               'titleHighlight': 'Sales Intelligence',
                               'description': 'Track return on ad spend across portals and measure '
                                              'sales velocity across towers and unit types.',
                               'commBadge': 'CAMPAIGNS AND SALES PIPELINE',
                               'commTitle': 'Track Every Opportunity from Lead to Booking',
                               'commDesc': 'Give marketing and sales teams a clear view of enquiry '
                                           'sources, follow-ups, site visits and conversions.',
                               'commItems': [{'text': 'Track leads by source and campaign',
                                              'icon': 'TrendingUp'},
                                             {'text': 'Qualify and prioritise opportunities',
                                              'icon': 'Target'},
                                             {'text': 'Record customer preferences and budgets',
                                              'icon': 'Users'},
                                             {'text': 'Schedule calls, meetings and follow-ups',
                                              'icon': 'Clock'},
                                             {'text': 'Monitor sales-pipeline stages',
                                              'icon': 'GitBranch'},
                                             {'text': 'Measure campaign costs and conversions',
                                              'icon': 'BarChart3'},
                                             {'text': 'Analyse salesperson and channel performance',
                                              'icon': 'LineChart'}],
                               'analyticsBadge': 'AI-ASSISTED SALES INSIGHTS',
                               'analyticsTitle': 'Make Smarter Sales and Marketing Decisions',
                               'analyticsDesc': 'Use AI-assisted insights and predictive '
                                                'indicators to improve lead follow-up, sales '
                                                'conversion and inventory planning.',
                               'analyticsItems': [{'text': 'Identify high-potential leads',
                                                   'icon': 'Sparkles'},
                                                  {'text': 'Predict booking possibilities',
                                                   'icon': 'TrendingUp'},
                                                  {'text': 'Recommend follow-up actions',
                                                   'icon': 'MessageSquare'},
                                                  {'text': 'Forecast sales and collections',
                                                   'icon': 'BarChart3'},
                                                  {'text': 'Identify slow-moving properties',
                                                   'icon': 'Eye'},
                                                  {'text': 'Analyse customer preferences',
                                                   'icon': 'Users'},
                                                  {'text': 'Compare campaigns and lead sources',
                                                   'icon': 'GitBranch'},
                                                  {'text': 'Monitor team and channel performance',
                                                   'icon': 'Activity'},
                                                  {'text': 'Highlight possible payment delays',
                                                   'icon': 'AlertCircle'},
                                                  {'text': 'Understand property-demand trends',
                                                   'icon': 'LineChart'}],
                               'commImageSrc': '/images/realestate/campaigns-sales-pipeline.png',
                               'analyticsImageSrc': '/images/realestate/ai-sales-insights.png'},
                 'showcase': {'badge': 'PAYMENTS, INSTALMENTS AND COLLECTIONS',
                              'title': 'Improve Collection Visibility and Cash Flow',
                              'description': 'Create flexible payment plans and monitor every '
                                             'customer commitment. Know exactly what is due, what '
                                             'has been collected and what is outstanding — across '
                                             'every project and customer.',
                              'features': [{'text': 'Booking and reservation amounts',
                                            'icon': 'Wallet'},
                                           {'text': 'Construction-linked payment plans',
                                            'icon': 'Calendar'},
                                           {'text': 'Time-linked instalments', 'icon': 'Clock'},
                                           {'text': 'Custom payment schedules',
                                            'icon': 'RefreshCw'},
                                           {'text': 'Due-date and overdue-payment alerts',
                                            'icon': 'Bell'},
                                           {'text': 'Automated payment reminders',
                                            'icon': 'FileText'},
                                           {'text': 'Interest and late-fee calculation',
                                            'icon': 'TrendingUp'},
                                           {'text': 'Receipt and account-statement generation',
                                            'icon': 'FileText'},
                                           {'text': 'Outstanding-payment tracking',
                                            'icon': 'Clock'},
                                           {'text': 'Project-wise collection forecasts',
                                            'icon': 'BarChart3'}]},
                 'whyPegatto': {'badge': 'WHY PEGATTO REAL ESTATE?',
                                'title': 'Designed for Real Estate.',
                                'titleHighlight': 'Built for Better Property Sales.',
                                'description': 'Explore how Pegatto Real Estate unifies inventory, '
                                               'sales and operations.',
                                'features': [{'title': 'Connected',
                                              'desc': 'Manage leads, properties, bookings, '
                                                      'payments and documents together.',
                                              'imageSrc': '/images/realestate/why-connected.png'},
                                             {'title': 'Real-Time',
                                              'desc': 'Give teams accurate visibility into '
                                                      'inventory and customer status.',
                                              'imageSrc': '/images/realestate/why-real-time.png'},
                                             {'title': 'Automated',
                                              'desc': 'Reduce manual work through workflows, '
                                                      'alerts and reminders.',
                                              'imageSrc': '/images/realestate/why-automated.png'},
                                             {'title': 'Intelligent',
                                              'desc': 'Use AI-assisted insights to improve '
                                                      'conversions and collections.',
                                              'imageSrc': '/images/realestate/why-intelligent.png'},
                                             {'title': 'Flexible',
                                              'desc': 'Configure the platform for sales, rentals '
                                                      'and coworking operations.',
                                              'imageSrc': '/images/realestate/why-flexible.png'},
                                             {'title': 'Scalable',
                                              'desc': 'Manage multiple projects, properties, teams '
                                                      'and locations.',
                                              'imageSrc': '/images/realestate/why-scalable.png'}]},
                 'implementation': {'badge': 'IMPLEMENTATION AND SUPPORT',
                                    'title': 'We Help You Move from Project Setup to Confident '
                                             'Operations',
                                    'description': 'Our team works with your real estate business '
                                                   'to understand its processes and configure '
                                                   'Pegatto Real Estate accordingly.',
                                    'steps': ['Requirement and real estate process study',
                                              'Platform configuration and project setup',
                                              'Property inventory and pricing migration',
                                              'Lead management and campaign configuration',
                                              'Team and channel-partner onboarding',
                                              'Payment plan and collection workflow setup',
                                              'Pilot project rollout assistance',
                                              'Ongoing technical and customer support']},
                 'finalCta': {'badge': 'FINAL CALL TO ACTION',
                              'headline': 'Build a Smarter Real Estate Business.',
                              'subheadline': 'Book Your Personalised Demo Today',
                              'description': 'Generate leads, conduct site visits, reserve and '
                                             'book properties, collect payments, complete '
                                             'registrations and deliver a professional handover '
                                             'experience through Pegatto Real Estate.',
                              'tagline': 'Pegatto Real Estate • Connect. Sell. Deliver. Grow.',
                              'primaryBtn': {'text': 'Book a Demo', 'href': '/contact'},
                              'secondaryBtn': {'text': 'Talk to Our Real Estate Solutions Team',
                                               'href': '#product-enquiry'}}},
 'people': {'name': 'Pegatto People',
            'metadata': {'title': 'Pegatto People — Simplify HR. Automate Payroll. Empower Your '
                                  'People.',
                         'description': 'The Complete Employee and Payroll Management Platform. '
                                        'Previously known as HRMFarm, Pegatto People brings '
                                        'employee management, attendance, leave, payroll, '
                                        'appraisals, employee self-service and exit management '
                                        'together in one connected platform.'},
            'theme': {'accentColor': '#c9a7fc',
                      'accentGlow': 'rgba(201,167,252,0.15)',
                      'blobColors': ['#c9a7fc', '#a855f7', '#c9a7fc']},
            'hero': {'badge': 'PEGATTO PEOPLE',
                     'title': 'Simplify HR. Automate Payroll.',
                     'titleHighlight': 'Empower Your People.',
                     'description': 'The Complete Employee and Payroll Management Platform. '
                                    'Previously known as HRMFarm, Pegatto People brings employee '
                                    'management, attendance, leave, payroll, appraisals, employee '
                                    'self-service and exit management together in one connected '
                                    'platform.',
                     'primaryCta': {'text': 'Book a Demo', 'href': '/contact'},
                     'secondaryCta': {'text': 'Talk to Our HR Solutions Team',
                                      'href': '#product-enquiry'}},
            'intro': {'badge': 'HR & PAYROLL PLATFORM',
                      'headline': 'An intelligent',
                      'headlineHighlight': 'platform managing',
                      'headlineLine1': 'An intelligent',
                      'headlineLine2': 'platform managing',
                      'highlightLine1': 'workforce, attendance,',
                      'highlightLine2': 'and automated payroll.',
                      'imageSrc': '/images/people/people_intro_section.png',
                      'description': 'An intelligent, all-in-one employee and payroll management '
                                     'platform. From recruitment and onboarding to attendance, '
                                     'leave, payroll, appraisals and full and final settlement, '
                                     'Pegatto People helps HR teams reduce administrative work, '
                                     'automate routine processes and provide employees with a '
                                     'better workplace experience.',
                      'pipelineFlow': 'Recruitment → Offer → Document Collection → Onboarding → '
                                      'Attendance → Leave → Payroll → Appraisals → Promotions → '
                                      'Resignation → Exit Clearance → Full & Final Settlement',
                      'flowSummary': '',
                      'sectorsHeadline': {'line1': 'Built for Modern',
                                          'line2': 'Workforces & Enterprises'},
                      'sectorsDescription': 'Pegatto People can be configured for:',
                      'sectors': [{'title': 'Corporate & Technology Companies',
                                   'desc': 'Manage hybrid and remote teams, project-linked '
                                           'timesheets, multi-level appraisals, flexible '
                                           'allowances and digital employee self-service.',
                                   'image': '/images/people/corporate-tech.png',
                                   'icon': 'Building2'},
                                  {'title': 'Retail Chains & Multi-Store Businesses',
                                   'desc': 'Handle store-wise shifts, rosters, biometric '
                                           'attendance, overtime tracking, multi-location payroll '
                                           'and branch-wise statutory compliance.',
                                   'image': '/images/people/retail-chains.png',
                                   'icon': 'Store'},
                                  {'title': 'Educational Institutions',
                                   'desc': 'Manage faculty workloads, teaching and non-teaching '
                                           'staff records, leave rules, academic vacation '
                                           'calendars and payroll from one connected platform.',
                                   'image': '/images/people/education-campuses.png',
                                   'icon': 'GraduationCap'},
                                  {'title': 'Healthcare & Manufacturing',
                                   'desc': 'Manage 24/7 rotational shifts, overtime calculations, '
                                           'statutory compliance (PF, ESI, LWF), contract workers '
                                           'and structured full and final settlements.',
                                   'image': '/images/people/healthcare-manufacturing.png',
                                   'icon': 'Activity'},
                                  {'title': 'Startups & Growing Businesses',
                                   'desc': 'Move from manual spreadsheets to automated onboarding, '
                                           'attendance, instant salary slips, tax compliance and '
                                           'structured HR processes.',
                                   'image': '/images/people/startups-growth.png',
                                   'icon': 'Rocket'}]},
            'lifecycle': {'badge': 'A COMPLETE LIFECYCLE PLATFORM',
                          'title': 'The Complete',
                          'titleHighlight': 'Employee Lifecycle',
                          'description': 'Pegatto People manages every stage of the employee '
                                         'relationship from candidate onboarding to '
                                         'post-employment clearance:',
                          'pipelineFlow': 'Recruitment → Offer → Document Collection → Onboarding '
                                          '→ Attendance → Leave → Payroll → Appraisals → '
                                          'Promotions → Resignation → Exit Clearance → Full & '
                                          'Final Settlement',
                          'flowSummary': 'Every stage is connected. Complete visibility from '
                                         'pre-joining documents to tax compliance and alumni '
                                         'management.',
                          'stages': [{'title': 'Recruit, Onboard & Employee Records',
                                      'desc': 'The critical first steps of the employee journey. '
                                              'Manage the entire pipeline from candidate offer to '
                                              'verified workforce records.',
                                      'bg': 'bg-zinc-950',
                                      'accent': 'text-[#c9a7fc]',
                                      'iconImage': '/images/people/1. Recruit, Onboard & '
                                                   'Assign.png',
                                      'fallbackIcon': 'https://cdn3d.iconscout.com/3d/premium/thumb/clipboard-4993527-4160509.png',
                                      'items': ['Offer and appointment letters',
                                                'Pre-joining information and document verification',
                                                'Employee-code generation and profile creation',
                                                'Induction plans, policy acknowledgement and asset '
                                                'allocation']},
                                     {'title': 'Attendance, Leave & Payroll Automation',
                                      'desc': 'Seamlessly handle everyday workforce operations. '
                                              'Keep time tracking accurate, leave approvals '
                                              'simple, and payroll calculations precise.',
                                      'bg': 'bg-zinc-900',
                                      'accent': 'text-[#c9a7fc]',
                                      'iconImage': '/images/people/2. Track, Pay & Comply.png',
                                      'fallbackIcon': 'https://cdn3d.iconscout.com/3d/premium/thumb/book-4993516-4160498.png',
                                      'items': ['Biometric-device, web and mobile attendance '
                                                'tracking',
                                                'Shift, roster, overtime and regularisation '
                                                'management',
                                                'Configurable leave policies and multi-level '
                                                'approvals',
                                                'Attendance-linked monthly payroll processing and '
                                                'salary slips']},
                                     {'title': 'Performance, Appraisals & Exit Settlement',
                                      'desc': 'Align employee contribution with business goals and '
                                              'complete employee departures with complete '
                                              'financial and legal accuracy.',
                                      'bg': 'bg-[#09090b]',
                                      'accent': 'text-rose-500',
                                      'iconImage': '/images/people/3. Appraise, Retain & Exit.png',
                                      'fallbackIcon': 'https://cdn3d.iconscout.com/3d/premium/thumb/trophy-4993498-4160480.png',
                                      'items': ['Goal and KPI setting, reviews and continuous '
                                                'feedback',
                                                'Appraisal letters, increments and promotion '
                                                'recommendations',
                                                'Online resignation, department clearances and '
                                                'asset return',
                                                'Full and final settlement calculation, tax '
                                                'adjustment and no-dues']}]},
            'features': {'badge': 'CORE MODULES',
                         'title': 'Complete Features for Modern',
                         'titleHighlight': 'HR and Payroll Teams',
                         'description': 'Transform complex workforce operations into an automated, '
                                        'error-free employee experience.',
                         'clusters': [{'id': 'records',
                                       'badge': 'EMPLOYEE MANAGEMENT',
                                       'title': 'One Reliable Record for Every Employee',
                                       'desc': 'Maintain complete and up-to-date employee '
                                               'information throughout the employment lifecycle.',
                                       'items': [{'text': 'Personal and contact information',
                                                  'icon': 'Contact'},
                                                 {'text': 'Employment and organisational details',
                                                  'icon': 'Building2'},
                                                 {'text': 'Department, designation and reporting '
                                                          'structure',
                                                  'icon': 'GitFork'},
                                                 {'text': 'Qualification, experience and skills',
                                                  'icon': 'GraduationCap'},
                                                 {'text': 'Bank, tax and statutory information',
                                                  'icon': 'Landmark'},
                                                 {'text': 'Employee contracts and documents',
                                                  'icon': 'FileText'},
                                                 {'text': 'Confirmation, transfer and promotion '
                                                          'history',
                                                  'icon': 'History'},
                                                 {'text': 'Compensation and salary revision '
                                                          'history',
                                                  'icon': 'DollarSign'},
                                                 {'text': 'Asset allocation', 'icon': 'Laptop'},
                                                 {'text': 'Emergency contacts',
                                                  'icon': 'PhoneCall'},
                                                 {'text': 'Role-based document access',
                                                  'icon': 'ShieldCheck'},
                                                 {'text': 'Employee directory and organisation '
                                                          'chart',
                                                  'icon': 'FolderTree'}]},
                                      {'id': 'onboarding',
                                       'badge': 'ONBOARDING MANAGEMENT',
                                       'title': 'Give Every New Employee a Structured Start',
                                       'desc': 'Digitise and monitor the complete employee '
                                               'onboarding process.',
                                       'items': [{'text': 'Offer and appointment letters',
                                                  'icon': 'Mail'},
                                                 {'text': 'Pre-joining information',
                                                  'icon': 'FileText'},
                                                 {'text': 'Document collection and verification',
                                                  'icon': 'FileCheck'},
                                                 {'text': 'Employee-code generation',
                                                  'icon': 'IdCard'},
                                                 {'text': 'Department and manager allocation',
                                                  'icon': 'UserPlus'},
                                                 {'text': 'Induction and training plans',
                                                  'icon': 'BookOpen'},
                                                 {'text': 'Policy acknowledgement',
                                                  'icon': 'CheckSquare'},
                                                 {'text': 'Asset and access allocation',
                                                  'icon': 'Key'},
                                                 {'text': 'Probation-period tracking',
                                                  'icon': 'Clock'},
                                                 {'text': 'Confirmation reminders', 'icon': 'Bell'},
                                                 {'text': 'Onboarding checklists',
                                                  'icon': 'ListChecks'}]},
                                      {'id': 'appraisals',
                                       'badge': 'PERFORMANCE AND APPRAISAL MANAGEMENT',
                                       'title': 'Align Employee Performance with Business Goals',
                                       'desc': 'Manage employee goals, reviews, feedback and '
                                               'development plans through a structured appraisal '
                                               'process.',
                                       'items': [{'text': 'Goal and KPI setting', 'icon': 'Target'},
                                                 {'text': 'Competency-based assessments',
                                                  'icon': 'Award'},
                                                 {'text': 'Self-appraisal', 'icon': 'User'},
                                                 {'text': 'Manager appraisal',
                                                  'icon': 'CheckCircle2'},
                                                 {'text': 'Multi-level review',
                                                  'icon': 'CheckSquare'},
                                                 {'text': 'Continuous feedback',
                                                  'icon': 'MessageSquare'},
                                                 {'text': 'Rating and score calculation',
                                                  'icon': 'BarChart3'},
                                                 {'text': 'Performance improvement plans',
                                                  'icon': 'Lightbulb'},
                                                 {'text': 'Training and development '
                                                          'recommendations',
                                                  'icon': 'Sparkles'},
                                                 {'text': 'Promotion and increment recommendations',
                                                  'icon': 'ArrowUpRight'},
                                                 {'text': 'Appraisal letters', 'icon': 'Send'},
                                                 {'text': 'Performance dashboards',
                                                  'icon': 'PieChart'}]}]},
            'portals': {'badge': 'SELF-SERVICE',
                        'portals': [{'eyebrow': 'EMPLOYEE SELF-SERVICE PORTAL',
                                     'title': 'Give Employees Convenient Access to HR Services',
                                     'desc': 'The Employee Self-Service Portal gives every team '
                                             'member secure access to their personal records, '
                                             'payroll documents, and everyday HR services without '
                                             'delays.',
                                     'bullets': ['View and update personal information',
                                                 'Mark and review attendance',
                                                 'Apply for leave and regularisation',
                                                 'View leave balances',
                                                 'Download salary slips',
                                                 'Submit reimbursement claims',
                                                 'Access tax and payroll documents',
                                                 'View company policies',
                                                 'Participate in appraisals',
                                                 'Submit HR requests',
                                                 'Track request status',
                                                 'Access letters and certificates'],
                                     'imageSrc': '/images/people/ess_portal_mockup.png',
                                     'imageAlt': 'Employee Self-Service Portal Representation'},
                                    {'eyebrow': 'MANAGER SELF-SERVICE PORTAL',
                                     'title': 'Review, Approve and Guide Your Team',
                                     'desc': 'Managers can review attendance, leave, goals, '
                                             'appraisals and approvals for their teams through a '
                                             'dedicated management view.',
                                     'bullets': ['Review team daily attendance and shift schedules',
                                                 'Approve leave and regularisation requests',
                                                 'Conduct objective manager appraisals and reviews',
                                                 'Track team goals, deliverables and project '
                                                 'milestones',
                                                 'Provide continuous feedback and coaching notes',
                                                 'Monitor probation periods and confirmation '
                                                 'milestones',
                                                 'Submit promotion and increment recommendations',
                                                 'Review department headcount and workforce '
                                                 'reports',
                                                 'Approve expense and reimbursement claims',
                                                 'Coordinate team exit checklists and clearances'],
                                     'imageSrc': '/images/people/mss_portal_mockup.png',
                                     'imageAlt': 'Manager and HR Portal Representation'}]},
            'operations': {'badge': 'OPERATIONS',
                           'title': 'Simplify Everyday HR Operations',
                           'description': 'Pegatto People reduces repetitive administrative work '
                                          'and helps HR teams focus on people.',
                           'modules': [{'id': 'attendance',
                                        'title': 'Attendance Management',
                                        'subtitle': 'Track Employee Time Accurately',
                                        'badge': 'TIME & ATTENDANCE',
                                        'imageSrc': '/images/people/attendance_ui.png',
                                        'imageAlt': 'Biometric and Mobile Attendance Management '
                                                    'Dashboard',
                                        'items': ['Biometric-device integration',
                                                  'Web and mobile attendance',
                                                  'Check-in and check-out',
                                                  'Shift and roster management',
                                                  'Late arrival and early departure',
                                                  'Overtime tracking',
                                                  'Attendance regularisation',
                                                  'Work-from-home attendance',
                                                  'On-duty and travel requests',
                                                  'Compensatory-off management',
                                                  'Monthly attendance processing',
                                                  'Attendance reports and dashboards']},
                                       {'id': 'leave',
                                        'title': 'Leave Management',
                                        'subtitle': 'Make Leave Requests Simple and Transparent',
                                        'badge': 'LEAVE & ABSENCE',
                                        'imageSrc': 'https://images.unsplash.com/photo-1454165804606-c3d57bc86b40?q=80&w=2000&auto=format&fit=crop',
                                        'imageAlt': 'Leave Balance and Multi-Level Approvals '
                                                    'Dashboard',
                                        'items': ['Configurable leave types',
                                                  'Leave-policy management',
                                                  'Online leave applications',
                                                  'Multi-level approvals',
                                                  'Leave balances',
                                                  'Holiday calendars',
                                                  'Accrual and carry-forward rules',
                                                  'Encashment and lapse rules',
                                                  'Team leave calendar',
                                                  'Leave-without-pay calculation',
                                                  'Leave reports and trends']},
                                       {'id': 'payroll',
                                        'title': 'Payroll Management',
                                        'subtitle': 'Process Payroll with Speed and Accuracy',
                                        'badge': 'PAYROLL PROCESSING',
                                        'imageSrc': 'https://images.unsplash.com/photo-1554224155-6726b3ff858f?q=80&w=2000&auto=format&fit=crop',
                                        'imageAlt': 'Automated Payroll Calculation and Salary '
                                                    'Slips Ledger',
                                        'items': ['Monthly payroll processing',
                                                  'Attendance-linked salary calculation',
                                                  'Prorated salary',
                                                  'Overtime calculation',
                                                  'Leave-without-pay processing',
                                                  'Incentives and variable pay',
                                                  'Bonus and arrears',
                                                  'Loans and advances',
                                                  'Reimbursements',
                                                  'Salary revisions',
                                                  'Tax and statutory deductions',
                                                  'Payroll validation and approval',
                                                  'Payroll locking and reopening controls',
                                                  'Bank-transfer statements',
                                                  'Payroll journals and reports',
                                                  'Multi-company and multi-location payroll']}]},
            'analytics': {'badge': 'PAYROLL ELEMENTS',
                          'title': 'Configure Payroll Around Your Salary Structure',
                          'description': 'Create flexible salary structures using '
                                         'organisation-specific payroll components. Configure '
                                         'fixed, percentage-based, formula-driven and conditional '
                                         'payroll elements.',
                          'commBadge': 'PAYROLL ELEMENTS',
                          'commTitle': 'Configure Payroll Around Your Salary Structure',
                          'commDesc': 'Create flexible salary structures using '
                                      'organisation-specific payroll components. Configure fixed, '
                                      'percentage-based, formula-driven and conditional payroll '
                                      'elements.',
                          'commItems': [{'text': 'Basic salary & HRA components',
                                         'icon': 'DollarSign'},
                                        {'text': 'Special & conveyance allowances', 'icon': 'Car'},
                                        {'text': 'Medical & health allowances', 'icon': 'Heart'},
                                        {'text': 'Incentives, commissions & variable pay',
                                         'icon': 'TrendingUp'},
                                        {'text': 'Bonus, overtime & arrears calculation',
                                         'icon': 'Gift'},
                                        {'text': 'Provident Fund (PF) statutory contributions',
                                         'icon': 'Building'},
                                        {'text': 'Employee State Insurance (ESI) deductions',
                                         'icon': 'ShieldCheck'},
                                        {'text': 'Professional Tax & Labour Welfare Fund',
                                         'icon': 'Receipt'},
                                        {'text': 'Income Tax and TDS automated deductions',
                                         'icon': 'LineChart'},
                                        {'text': 'Loan, advance & notice-period recoveries',
                                         'icon': 'RotateCcw'}],
                          'analyticsBadge': 'HR DASHBOARDS AND ANALYTICS',
                          'analyticsTitle': 'Turn Workforce Data into Better Decisions',
                          'analyticsDesc': 'Monitor important workforce information through '
                                           'real-time dashboards. Pegatto People transforms '
                                           'attendance, payroll and performance data into clear '
                                           'operational insights:',
                          'analyticsItems': [{'text': 'Employee strength & active headcount',
                                              'icon': 'Users'},
                                             {'text': 'Department and location-wise headcount',
                                              'icon': 'Building'},
                                             {'text': 'Attendance and absenteeism trends',
                                              'icon': 'Clock'},
                                             {'text': 'Late arrivals and overtime reports',
                                              'icon': 'Calendar'},
                                             {'text': 'Leave utilisation and balance analytics',
                                              'icon': 'CalendarX'},
                                             {'text': 'Payroll cost & compensation trends',
                                              'icon': 'DollarSign'},
                                             {'text': 'Salary and deduction summaries',
                                              'icon': 'LineChart'},
                                             {'text': 'Employee turnover and retention rate',
                                              'icon': 'ArrowUpRight'},
                                             {'text': 'Probation and confirmation status',
                                              'icon': 'UserCheck'},
                                             {'text': 'Appraisal performance & exit metrics',
                                              'icon': 'Award'}],
                          'commImageSrc': 'https://images.unsplash.com/photo-1460925895917-afdab827c52f?q=80&w=2000&auto=format&fit=crop',
                          'analyticsImageSrc': 'https://images.unsplash.com/photo-1551288049-bebda4e38f71?q=80&w=2000&auto=format&fit=crop'},
            'showcase': {'badge': 'STATUTORY COMPLIANCE AND REPORTS',
                         'title': 'Simplify Payroll Compliance',
                         'description': 'Generate statutory calculations, statements and reports '
                                        'based on configured organisational rules and applicable '
                                        'regulations.',
                         'features': [{'text': 'Provident Fund reports', 'icon': 'Landmark'},
                                      {'text': 'Employee State Insurance reports',
                                       'icon': 'ShieldAlert'},
                                      {'text': 'Professional Tax reports', 'icon': 'Building'},
                                      {'text': 'Labour Welfare Fund reports', 'icon': 'Users'},
                                      {'text': 'Income Tax and TDS reports',
                                       'icon': 'FileSpreadsheet'},
                                      {'text': 'Form 16 data support', 'icon': 'FileText'},
                                      {'text': 'Bonus and gratuity reports', 'icon': 'Award'},
                                      {'text': 'Payroll registers', 'icon': 'Layers'},
                                      {'text': 'Salary and wage registers', 'icon': 'Receipt'},
                                      {'text': 'Attendance and leave registers',
                                       'icon': 'Calendar'},
                                      {'text': 'Bank-transfer statements', 'icon': 'Wallet'},
                                      {'text': 'Statutory contribution summaries',
                                       'icon': 'ShieldCheck'},
                                      {'text': 'Employee tax declarations', 'icon': 'FileCheck'},
                                      {'text': 'Compliance due-date reminders', 'icon': 'Bell'}]},
            'whyPegatto': {'badge': 'WHY PEGATTO PEOPLE?',
                           'title': 'Technology Designed Around Your People',
                           'features': [{'title': 'Connected',
                                         'desc': 'Bring employee records, attendance, leave, '
                                                 'payroll, performance and exits together.',
                                         'imageSrc': 'https://images.unsplash.com/photo-1522071820081-009f0129c71c?q=80&w=1000&auto=format&fit=crop'},
                                        {'title': 'Automated',
                                         'desc': 'Reduce repetitive HR work through workflows, '
                                                 'calculations, alerts and document generation.',
                                         'imageSrc': 'https://images.unsplash.com/photo-1518770660439-4636190af475?q=80&w=1000&auto=format&fit=crop'},
                                        {'title': 'Accurate',
                                         'desc': 'Improve payroll accuracy using approved '
                                                 'attendance, leave and compensation data.',
                                         'imageSrc': 'https://images.unsplash.com/photo-1554224155-6726b3ff858f?q=80&w=1000&auto=format&fit=crop'},
                                        {'title': 'Employee-Friendly',
                                         'desc': 'Give employees self-service access to '
                                                 'information, requests and documents.',
                                         'imageSrc': 'https://images.unsplash.com/photo-1522202176988-66273c2fd55f?q=80&w=1000&auto=format&fit=crop'},
                                        {'title': 'Compliant',
                                         'desc': 'Support statutory calculations, reports and '
                                                 'payroll records.',
                                         'imageSrc': 'https://images.unsplash.com/photo-1450101499163-c8848c66ca85?q=80&w=1000&auto=format&fit=crop'},
                                        {'title': 'Flexible',
                                         'desc': 'Configure policies, salary structures, workflows '
                                                 'and approvals around your organisation.',
                                         'imageSrc': 'https://images.unsplash.com/photo-1497366216548-37526070297c?q=80&w=1000&auto=format&fit=crop'},
                                        {'title': 'Scalable',
                                         'desc': 'Manage employees across multiple companies, '
                                                 'branches and locations.',
                                         'imageSrc': 'https://images.unsplash.com/photo-1504384308090-c894fdcc538d?q=80&w=1000&auto=format&fit=crop'}]},
            'implementation': {'badge': 'IMPLEMENTATION AND SUPPORT',
                               'title': 'We Help You Move from Software Setup to Confident HR '
                                        'Operations',
                               'description': 'Our team works with your organisation to understand '
                                              'its HR processes and configure Pegatto People '
                                              'accordingly.',
                               'steps': ['HR process, policy and compliance study',
                                         'Organization structure & salary component configuration',
                                         'Employee master data and historical payroll migration',
                                         'Biometric device and attendance integration',
                                         'HR team, manager and employee self-service onboarding',
                                         'Leave policy, approval hierarchy & statutory rules setup',
                                         'Parallel payroll run & accuracy validation',
                                         'Ongoing technical, payroll and compliance support']},
            'finalCta': {'badge': 'FINAL CALL TO ACTION',
                         'headline': 'Build a Better Employee Experience',
                         'description': 'Manage your people, automate payroll, improve performance '
                                        'and complete employee exits efficiently through Pegatto '
                                        'People.',
                         'tagline': 'Pegatto People • Connect. Empower. Perform. Grow.',
                         'primaryBtn': {'text': 'Book a Demo', 'href': '/contact'},
                         'secondaryBtn': {'text': 'Request More Information',
                                          'href': '#product-enquiry'}}}}


def build_product_page_payload(
    slug: str, resolve_asset: AssetResolverFn
) -> dict[str, Any]:
    """Build a PRODUCT_PAGE_SCHEMA-compliant content dict for one product slug."""
    if slug not in PRODUCT_RAW_DATA:
        raise KeyError(f"Unknown PegattoProductPage seed slug: {slug!r}")

    raw = PRODUCT_RAW_DATA[slug]
    name = raw["name"]
    blob_colors = list(raw["theme"]["blobColors"])
    while len(blob_colors) < 3:
        blob_colors.append(raw["theme"]["accentColor"])

    intro_raw = raw["intro"]
    lifecycle_raw = raw["lifecycle"]
    features_raw = raw["features"]
    portals_raw = raw["portals"]
    ops_raw = raw["operations"]
    analytics_raw = raw["analytics"]
    showcase_raw = raw["showcase"]
    why_raw = raw["whyPegatto"]
    impl_raw = raw["implementation"]
    cta_raw = raw["finalCta"]

    why_list = why_raw.get("features") or why_raw.get("pillars") or []
    secondary_btn = cta_raw.get("secondaryBtn") or {"text": "", "href": ""}

    return {
        "metadata": {
            "title": raw["metadata"]["title"],
            "description": raw["metadata"]["description"],
            "primaryKeyword": "",
            "ogImage": None,
        },
        "theme": {
            "accentColor": raw["theme"]["accentColor"],
            "accentGlow": raw["theme"]["accentGlow"],
            "blobColor1": blob_colors[0],
            "blobColor2": blob_colors[1],
            "blobColor3": blob_colors[2],
        },
        "hero": {
            "badge": raw["hero"]["badge"],
            "title": raw["hero"]["title"],
            "titleHighlight": raw["hero"]["titleHighlight"],
            "description": raw["hero"]["description"],
            "primaryCta": dict(raw["hero"]["primaryCta"]),
            "secondaryCta": dict(raw["hero"]["secondaryCta"]),
        },
        "intro": {
            "badge": intro_raw["badge"],
            "headline": intro_raw["headline"],
            "headlineHighlight": intro_raw["headlineHighlight"],
            "headlineLine1": intro_raw.get("headlineLine1", ""),
            "headlineLine2": intro_raw.get("headlineLine2", ""),
            "highlightLine1": intro_raw.get("highlightLine1", ""),
            "highlightLine2": intro_raw.get("highlightLine2", ""),
            "image": _resolve_optional(
                resolve_asset, intro_raw.get("imageSrc"), alt=f"{name} Overview"
            ),
            "description": intro_raw["description"],
            "pipelineFlow": intro_raw.get("pipelineFlow", ""),
            "flowSummary": intro_raw.get("flowSummary", ""),
            "sectorsLine1": intro_raw["sectorsHeadline"]["line1"],
            "sectorsLine2": intro_raw["sectorsHeadline"]["line2"],
            "sectorsDescription": intro_raw["sectorsDescription"],
            "sectors": [
                {
                    "title": sector["title"],
                    "desc": sector["desc"],
                    "image": _resolve_optional(
                        resolve_asset, sector.get("image"), alt=sector["title"]
                    ),
                    "icon": str(sector.get("icon") or ""),
                }
                for sector in intro_raw["sectors"]
            ],
        },
        "lifecycle": {
            "badge": lifecycle_raw["badge"],
            "title": lifecycle_raw["title"],
            "titleHighlight": lifecycle_raw["titleHighlight"],
            "description": lifecycle_raw["description"],
            "pipelineFlow": lifecycle_raw["pipelineFlow"],
            "flowSummary": lifecycle_raw["flowSummary"],
            "stages": [
                {
                    "title": stage["title"],
                    "desc": stage["desc"],
                    "bg": tailwind_to_hex(stage.get("bg", "")),
                    "accent": tailwind_to_hex(stage.get("accent", "")),
                    "iconImage": _resolve_optional(
                        resolve_asset, stage.get("iconImage"), alt=stage["title"]
                    ),
                    "fallbackImage": _resolve_optional(
                        resolve_asset,
                        stage.get("fallbackIcon"),
                        alt=f"{stage['title']} Icon",
                    ),
                    "items": _map_text_items(stage["items"]),
                }
                for stage in lifecycle_raw["stages"]
            ],
        },
        "features": {
            "badge": features_raw["badge"],
            "title": features_raw["title"],
            "titleHighlight": features_raw["titleHighlight"],
            "description": features_raw["description"],
            "clusters": [
                {
                    "id": cluster["id"],
                    "badge": cluster.get("badge", ""),
                    "title": cluster["title"],
                    "desc": cluster["desc"],
                    "image": _resolve_optional(
                        resolve_asset,
                        cluster.get("imageSrc"),
                        alt=cluster.get("imageAlt") or cluster["title"],
                    ),
                    "imageAlt": cluster.get("imageAlt", ""),
                    "items": _map_icon_items(cluster["items"]),
                }
                for cluster in features_raw["clusters"]
            ],
        },
        "portals": {
            "badge": portals_raw.get("badge", ""),
            "portals": [
                {
                    "eyebrow": portal.get("eyebrow", ""),
                    "title": portal["title"],
                    "desc": portal["desc"],
                    "bullets": _map_text_items(portal["bullets"]),
                    "image": _resolve_optional(
                        resolve_asset,
                        portal.get("imageSrc"),
                        alt=portal.get("imageAlt") or portal["title"],
                    ),
                    "imageAlt": portal.get("imageAlt", ""),
                }
                for portal in portals_raw["portals"]
            ],
        },
        "operations": {
            "badge": ops_raw["badge"],
            "title": ops_raw["title"],
            "titleHighlight": ops_raw.get("titleHighlight", ""),
            "description": ops_raw["description"],
            "modules": [
                {
                    "id": mod["id"],
                    "badge": mod.get("badge", ""),
                    "title": mod["title"],
                    "subtitle": mod.get("subtitle", ""),
                    "image": _resolve_optional(
                        resolve_asset,
                        mod.get("imageSrc"),
                        alt=mod.get("imageAlt") or mod["title"],
                    ),
                    "imageAlt": mod.get("imageAlt", ""),
                    "items": _map_text_items(mod["items"]),
                }
                for mod in ops_raw["modules"]
            ],
        },
        "analytics": {
            "badge": analytics_raw["badge"],
            "title": analytics_raw["title"],
            "titleHighlight": analytics_raw.get("titleHighlight", ""),
            "description": analytics_raw["description"],
            "commBadge": analytics_raw.get("commBadge", ""),
            "commTitle": analytics_raw.get("commTitle", ""),
            "commDesc": analytics_raw.get("commDesc", ""),
            "commItems": _map_icon_items(analytics_raw.get("commItems", [])),
            "commImage": _resolve_optional(
                resolve_asset,
                analytics_raw.get("commImageSrc"),
                alt=analytics_raw.get("commTitle") or f"{name} Communications",
            ),
            "analyticsBadge": analytics_raw["analyticsBadge"],
            "analyticsTitle": analytics_raw["analyticsTitle"],
            "analyticsDesc": analytics_raw["analyticsDesc"],
            "analyticsItems": _map_icon_items(analytics_raw["analyticsItems"]),
            "analyticsImage": _resolve_optional(
                resolve_asset,
                analytics_raw.get("analyticsImageSrc"),
                alt=analytics_raw.get("analyticsTitle") or f"{name} Analytics",
            ),
        },
        "showcase": {
            "badge": showcase_raw["badge"],
            "title": showcase_raw["title"],
            "description": showcase_raw["description"],
            "features": _map_icon_items(
                showcase_raw.get("features") or showcase_raw.get("items") or []
            ),
        },
        "whyPegatto": {
            "badge": why_raw["badge"],
            "title": why_raw["title"],
            "titleHighlight": why_raw.get("titleHighlight", ""),
            "description": why_raw.get("description", ""),
            "pillars": [
                {
                    "title": pillar["title"],
                    "desc": pillar["desc"],
                    "image": _resolve_optional(
                        resolve_asset,
                        pillar.get("imageSrc"),
                        alt=f"{name} — {pillar['title']}",
                    ),
                }
                for pillar in why_list
            ],
        },
        "implementation": {
            "badge": impl_raw["badge"],
            "title": impl_raw["title"],
            "description": impl_raw["description"],
            "steps": _map_text_items(impl_raw["steps"]),
        },
        "finalCta": {
            "badge": cta_raw["badge"],
            "headline": cta_raw["headline"],
            "subheadline": cta_raw.get("subheadline", ""),
            "description": cta_raw["description"],
            "tagline": cta_raw["tagline"],
            "primaryBtn": dict(cta_raw["primaryBtn"]),
            "secondaryBtn": dict(secondary_btn),
        },
    }
