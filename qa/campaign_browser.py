"""Local Chrome + Django campaign smoke test. Run python -m qa.campaign_browser with Playwright installed."""
import os
import re
import html
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
from threading import Thread
from wsgiref.simple_server import make_server
import secrets

SITE = 'http://localhost:3004'
TENANT = 'qa_campaign'
DB = 'file:campaign_qa?mode=memory&cache=shared'


def setup():
    os.environ['DJANGO_SETTINGS_MODULE'] = 'CRM.settings'
    from django.conf import settings
    import django
    settings.DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': DB}}
    settings.DATABASE_ROUTERS = []
    settings.CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}
    settings.EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
    settings.DEFAULT_FROM_EMAIL = 'qa@example.org'
    settings.SECRET_KEY = secrets.token_urlsafe(64)
    settings.SIMPLE_JWT = {**settings.SIMPLE_JWT, 'SIGNING_KEY': settings.SECRET_KEY}
    settings.ALLOWED_HOSTS = ['127.0.0.1']
    settings.DEBUG = False
    django.setup()
    from django.db import connection
    from django.contrib.auth import get_user_model
    from django.core import mail
    from rest_framework_simplejwt.tokens import AccessToken
    from django.core.wsgi import get_wsgi_application
    from CRMSuperAdmin.models import (Campaign, Leads, Account, Userorganizationmaster,
                                      ProductMaster, UserMailConfiguration)
    from CRMSuperAdmin.models import PartnerRecruitmentApplication, CommunicationTemplate
    from partner.models import Partner
    from partneracademy.models import Certificate
    assert connection.vendor == 'sqlite' and connection.settings_dict['NAME'] == DB
    seen = set()
    with connection.schema_editor() as editor:
        def create(model):
            if model in seen:
                return
            seen.add(model)
            for field in [*model._meta.local_fields, *model._meta.local_many_to_many]:
                if field.is_relation:
                    create(field.related_model)
            editor.create_model(model)
        for model in [Campaign, Leads, Account, ProductMaster, Partner, UserMailConfiguration,
                      PartnerRecruitmentApplication, Certificate, CommunicationTemplate]:
            create(model)
    org = Userorganizationmaster.objects.create(Organization_Name='QA', DateFormat='YYYY-MM-DD', Currencies='INR')
    user = get_user_model().objects.create(username='qa-manager', Organization_Id=org.pk, UserType='SuperAdmin')
    Leads.objects.create(Organization_Id=org, LeadFirstName='QA Lead', EmailId='lead@example.org')
    Account.objects.create(Organization_Id=org, Account_Id='A-1', Organization_Name='QA Customer', Mail='customer@example.org')
    Partner.objects.create(Legal_Name='QA Partner', Primary_Email='partner@example.org')
    token = str(AccessToken.for_user(user))
    mail.get_connection()
    application = get_wsgi_application()

    def serve(environ, start_response):
        if not environ['PATH_INFO'].startswith(tuple('/' + TENANT + '/superadmin/' + name
                                                    for name in ('Campaign', 'PartnerRecruitment', 'CommunicationTemplate'))):
            start_response('404 Not Found', [])
            return [b'']
        return application(environ, start_response)

    def inbox(recruitment=False):
        if recruitment == 'save-only':
            assert len(mail.outbox) == 8
            return
        if isinstance(recruitment, str):
            previous = 5 if recruitment == 'partner@example.org' else 0
            assert [m.to for m in mail.outbox[previous:]] == [[recruitment]], [m.to for m in mail.outbox]
            message = mail.outbox.pop()
            body = message.alternatives[0][0]
            greeting = 'Hello Partner Admin,' if previous else 'Hello QA Lead,'
            assert greeting in body and '/campaign-register?' in body and '{{' not in body, body
            assert message.subject.startswith('Invitation to QA ') and len(message.attachments) == 1
            print('PASS: Create & Send', recruitment)
            return
        batch = mail.outbox[5:] if recruitment else mail.outbox
        imported = next(m for m in batch if m.to[0].lower() == 'import@example.org')
        content = imported.alternatives[0][0]
        assert len(imported.attachments) == 1 and imported.attachments[0][:2] == ('invite.pdf', b'%PDF-1.4\n%%EOF')
        assert imported.subject.startswith('Invitation to ') and '{{' not in imported.subject, imported.subject
        assert 'Hello Imported Person, join ' in content and 'Sign me up' in content and '{{' not in content, content
        if recruitment:
            assert len(mail.outbox) == 8
            messages = mail.outbox[5:]
            assert all(len(m.to) == 1 for m in messages)
            assert {m.to[0].lower() for m in messages} == {
                'partner@example.org', 'additional@example.org', 'import@example.org'}
            return messages[0].alternatives[0][0]
        assert len(mail.outbox) == 5
        assert all(len(m.to) == 1 for m in mail.outbox)
        assert {m.to[0].lower() for m in mail.outbox} == {
            'lead@example.org', 'customer@example.org', 'partner@example.org', 'additional@example.org', 'import@example.org'}
        return mail.outbox[0].alternatives[0][0]

    def verify(reviewed):
        reg = Leads.objects.get(EmailId='new@example.org')
        assert reg.Campaign_Id == Campaign.objects.get(Campaign_Name='QA Campaign').Campaign_ID
        assert reg.Notes == 'QA request' and reg.LeadSource == 'Email Campaign'
        assert Leads.objects.count() == 2
        if reviewed:
            assert reg.Lead_Stage == 'Qualified'
            assert reg.Lead_Owner_Id_id == user.pk and reg.Lead_Json['campaign_remarks'] == 'Ready for CRM'
        else:
            assert reg.Lead_Stage == 'New'
    return serve, token, inbox, verify


def check_imports(page):
    from io import BytesIO
    from zipfile import ZipFile
    from openpyxl import Workbook
    from reportlab.pdfgen.canvas import Canvas

    picker = page.get_by_label('Import recipient file')
    def load(ext, content, expected):
        picker.set_input_files({'name': 'contacts.' + ext, 'mimeType': 'application/octet-stream', 'buffer': content})
        page.get_by_text(expected, exact=True).first.wait_for(timeout=20000)

    load('txt', b'No addresses here', 'No valid email addresses found. Check the Email column or use a document with selectable text.')
    load('txt', b'Text Person <text@example.org>', 'Text Person')
    doc = BytesIO()
    with ZipFile(doc, 'w') as archive:
        archive.writestr('word/document.xml', '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Word Person word@example.org</w:t></w:r></w:p></w:body></w:document>')
    load('docx', doc.getvalue(), 'Word Person')
    pdf = BytesIO()
    canvas = Canvas(pdf)
    canvas.drawString(50, 740, 'PDF Person pdf@example.org')
    canvas.save()
    load('pdf', pdf.getvalue(), 'PDF Person')
    book = Workbook()
    book.active.append(['Name', 'Email', 'Comments'])
    book.active.append(['Excel Person', 'excel@example.org', 'ignored@example.org'])
    buf = BytesIO()
    book.save(buf)
    load('xlsx', buf.getvalue(), 'Excel Person')
    assert not page.get_by_text('ignored@example.org').count()
    page.get_by_role('button', name='Remove file').click()
    load('csv', b'Name,Email\nImported Person,import@example.org\nRepeat,IMPORT@example.org\nAdditional,additional@example.org\nDirectory,PARTNER@example.org\nInvalid,broken@\nSkip,skip@example.org', 'Imported Person')
    page.get_by_text('4 unique · 1 duplicate · 1 invalid or missing · 0 selected').wait_for()
    page.get_by_label('Select all imported addresses').check()
    page.get_by_role('checkbox', name=re.compile('skip@example.org')).uncheck()
    print('PASS: TXT, Word, PDF, Excel and CSV import, duplicates, invalid entries and exclusions')


def main():
    with ThreadPoolExecutor(max_workers=1) as pool, sync_playwright() as pw:
        def call(func, *args):
            return pool.submit(func, *args).result()
        serve, token, inbox, verify = call(setup)
        server = make_server('127.0.0.1', 0, serve)
        host = 'http://127.0.0.1:' + str(server.server_port)
        Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(channel='chrome', headless=True)

        def route(handler):
            req = handler.request
            url = urlsplit(req.url)
            if req.url.startswith(host + '/') and '/superadmin/' in url.path and (
                    '/superadmin/Campaign' in url.path or '/superadmin/PartnerRecruitment' in url.path
                    or '/superadmin/CommunicationTemplate' in url.path):
                handler.continue_()
                return
            if req.url.startswith(SITE + '/') and req.method == 'GET' and not url.path.startswith('/api/'):
                handler.continue_()
            else:
                handler.fulfill(json=[], headers={'access-control-allow-origin': SITE,
                    'access-control-allow-headers': '*', 'access-control-allow-methods': '*'})

        def new_page(admin=False):
            ctx = browser.new_context(viewport={'width': 1540, 'height': 1100}, service_workers='block')
            ctx.route('**/*', route)
            ctx.add_init_script("""Object.defineProperty(window,'__ENV__',{get:()=>({NEXT_PUBLIC_API_URL:'""" + host + """',NEXT_PUBLIC_TENANT_NAME:'""" + TENANT + """'}),set:()=>{}});
                localStorage.setItem('tenant','""" + TENANT + """');""" +
                ("localStorage.setItem('token','" + token + "');" if admin else ''))
            page = ctx.new_page()
            page.set_default_timeout(10000)
            page.set_default_navigation_timeout(90000)
            page.on('pageerror', lambda e: print('Browser error',str(e)[:160]))
            return page

        page = new_page(True)
        def click(name):
            page.get_by_role('button', name=name, exact=True).click()

        def fill_template(name):
            page.get_by_placeholder('e.g. Partner Welcome Email').fill(name)
            page.get_by_placeholder('e.g. Join', exact=False).fill('Invitation to {{campaign_name}}')
            message = page.get_by_placeholder('Write your template', exact=False)
            message.fill('Hello ')
            page.get_by_label('Insert variable').select_option(value='{{name}}')
            assert message.input_value() == 'Hello {{name}}'
            message.fill('Hello {{name}}, join {{campaign_name}}.')
            page.locator('summary', has_text='Live preview').click()
            channel = page.get_by_text('Channel *', exact=True).locator('..').locator('select')
            subject = page.get_by_placeholder('e.g. Join', exact=False)
            if channel.is_enabled():
                for option in ('WhatsApp', 'Instagram', 'Facebook', 'LinkedIn', 'YouTube', 'Email'):
                    channel.select_option(value=option)
                    assert subject.is_visible() == (option == 'Email')
                    assert message.input_value() == 'Hello {{name}}, join {{campaign_name}}.'
                    page.get_by_text('Hello Aarav Sharma', exact=False).first.wait_for()
                assert subject.input_value() == 'Invitation to {{campaign_name}}'
                print('PASS: six live previews, email-only subject and message retention', name)
            else:
                page.get_by_text('Hello Aarav Sharma', exact=False).first.wait_for()
            page.locator('summary', has_text='Live preview').click()
            page.locator('summary', has_text='Button and attachments').click()
            page.get_by_placeholder('Register Now', exact=True).fill('Sign me up')
            if not page.get_by_text('invite.pdf', exact=True).count():
                page.get_by_label('Upload PDF').set_input_files(
                    {'name': 'invite.pdf', 'mimeType': 'application/pdf', 'buffer': b'%PDF-1.4\n%%EOF'})
            page.get_by_text('invite.pdf', exact=True).first.wait_for()
            click('Save Template')
            page.get_by_placeholder('e.g. Partner Welcome Email').wait_for(state='hidden')

        def template_tab(name):
            click('Templates')
            page.get_by_text('No templates found.', exact=True).wait_for()
            click('Create Template')
            fill_template(name)
            row = page.get_by_role('row').filter(has_text=name).first
            row.wait_for()
            click('View template')
            assert page.get_by_placeholder('e.g. Partner Welcome Email').is_disabled()
            click('Close template panel')
            click('Preview template')
            page.get_by_text('Hello Aarav Sharma', exact=False).first.wait_for()
            click('Close template panel')
            click('Edit template')
            fill_template(name)
            click('Deactivate template')
            page.get_by_label('Filter by status').select_option('Inactive')
            click('Activate template')
            page.get_by_text('No templates found.', exact=True).wait_for()
            page.get_by_label('Filter by status').select_option('Active')
            page.get_by_label('Filter by channel').select_option('Email')
            page.get_by_placeholder('Search templates', exact=False).fill(name)
            click('Duplicate template')
            copy = page.get_by_role('row').filter(has_text='(Copy)')
            copy.get_by_role('button', name='Delete template').click()
            click('Delete')
            copy.wait_for(state='hidden')
            print('PASS: template management and module filtering', name)
            click('Campaigns')

        def choose_email(name):
            select = page.locator('select').filter(has=page.locator('option', has_text='Select Email Template'))
            select.locator('option', has_text=name).wait_for(state='attached')
            send = form.get_by_role('button', name='Create & Send')
            assert send.is_disabled()
            assert select.locator('option').count() == 2
            select.select_option(index=1)
            select.locator('..').get_by_role('button', name='Preview').click()
            page.get_by_text('Hello Aarav Sharma', exact=False).first.wait_for()
            click('Close template panel')
            assert select.input_value()

        try:
            page.goto(SITE + '/growth/campaign-management', wait_until='domcontentloaded')
            template_tab('Sales invite')
            click('Create Campaign')
            form = page.locator('form').filter(has_text='Target Audience')
            for key, value in [('Campaign Name', 'QA Campaign'),
                               ('Objective', 'Sales'), ('Start Date', date.today().isoformat()),
                               ('End Date', (date.today() + timedelta(days=10)).isoformat())]:
                form.locator('label').filter(has_text=key).locator('..').locator('input').fill(value)
            form.locator('select').last.select_option(label='Running')
            audience = form.get_by_label('Target Audience', exact=False)
            channels = form.get_by_label('Channels', exact=False)
            audience.select_option(label='Leads')
            channels.click()
            page.get_by_role('menuitemcheckbox', name='Email').click()
            page.get_by_role('menuitemcheckbox', name='WhatsApp').click()
            page.keyboard.press('Escape')
            choose_email('Sales invite')
            page.get_by_role('button', name='Create', exact=True).last.click()
            page.get_by_placeholder('e.g. Partner Welcome Email').fill('WhatsApp invite')
            page.get_by_placeholder('Write your template', exact=False).fill('Join {{campaign_name}}')
            click('Save Template')
            form.wait_for()
            assert form.locator('input').first.input_value() == 'QA Campaign'
            form.get_by_role('button',name='Create & Send').click()
            form.wait_for(state='hidden')
            call(inbox, 'lead@example.org')
            click('Edit campaign')
            assert audience.input_value() == 'Leads'
            assert form.locator('option:checked', has_text='Sales invite').count() == 1
            assert form.locator('option:checked', has_text='WhatsApp invite').count() == 1
            assert channels.inner_text().strip() == 'Email, WhatsApp'
            audience.select_option(label='Customers')
            channels.click()
            page.get_by_role('menuitemcheckbox', name='WhatsApp').click()
            page.keyboard.press('Escape')
            click('Save Changes')
            form.wait_for(state='hidden')
            click('View campaign')
            assert audience.input_value() == 'Customers' and audience.is_disabled()
            assert channels.inner_text().strip() == 'Email' and channels.is_disabled()
            click('Close campaign panel')
            print('PASS: audience selection, multiple channels, saved edit and read-only view')
            for target in ('Customers', 'Partners', 'Leads', 'All audiences'):
                if target != 'Customers':
                    click('Edit campaign')
                    audience.select_option(label=target)
                    click('Save Changes')
                    form.wait_for(state='hidden')
                    page.locator('td').get_by_text(target, exact=True).first.wait_for()
                if target == 'All audiences':
                    break
                click('Send campaign email')
                page.get_by_text(target.lower()[:-1] + '@example.org', exact=True).wait_for()
                buttons = page.get_by_role('button', name=re.compile(r'^(leads|customers|partners)\s*\(', re.I))
                assert buttons.count() == 1 and target.lower() in buttons.first.inner_text().lower()
                click('Close email panel')
            print('PASS: each saved target shows only its own recipient group')
            click('Send campaign email')
            for source in ('leads','customers','partners'):
                page.get_by_role('button',name=re.compile('^'+source+r'\s*\(',re.I)).click()
                page.get_by_label('Select all matching '+source).check()
            assert not page.get_by_placeholder('Separate with commas', exact=False).count()
            check_imports(page)
            click('Preview')
            preview_link = page.get_by_role('link',name='Sign me up').get_attribute('href')
            click('Send now')
            page.get_by_text(re.compile('Sent 5 .* Failed 0')).wait_for()
            message = call(inbox)
            link = html.unescape(re.search(r'href="([^"]+)"', message)[1])
            assert link == preview_link and link.startswith(SITE + '/campaign-register?campaign=')
            print('PASS: 5 unique emails, matching preview and actual registration link')
            click('Done')
            guest = new_page()
            def register(url=link, email='new@example.org'):
                guest.goto(url, wait_until='domcontentloaded')
                for placeholder, value in [('Enter your full name','Visitor'), ('Enter company name','QA Ltd'),
                        ('name@company.com',email), ('+91','1234567890'), ('City','Chennai'),
                        ('Tell us','QA request')]:
                    if placeholder != 'Tell us' or url == link:
                        guest.get_by_placeholder(placeholder,exact=False).fill(value)
                guest.get_by_role('button',name='Complete Registration').click()
            register()
            guest.get_by_text('Registration submitted successfully.').wait_for()
            register()
            guest.get_by_text('You are already registered for this campaign.').wait_for()
            call(verify, False)
            print('PASS: public registration and duplicate, one direct CRM lead')
            click('Campaign Leads')
            page.get_by_placeholder('Search registrations').fill('Visitor')
            page.get_by_text('new@example.org',exact=False).first.wait_for()
            click('Review')
            dlg = page.get_by_role('dialog')
            dlg.locator('select').first.select_option(label='Qualified')
            dlg.locator('select').last.select_option(label='qa-manager')
            dlg.locator('textarea').fill('Ready for CRM')
            click('Save')
            page.locator('td').get_by_text('Qualified',exact=True).first.wait_for()
            call(verify, True)
            with page.expect_download() as download:
                click('Export CSV')
            assert 'new@example.org' in download.value.path().read_text(encoding='utf8')
            print('PASS: review, assignment, qualification and CSV export')
            page.goto(SITE + '/growth/partner-recruitment', wait_until='domcontentloaded')
            template_tab('Recruitment invite')
            click('Create Campaign')
            form = page.locator('form').filter(has_text='Target Region')
            form.get_by_placeholder('e.g. Global Partner Drive').fill('QA Partner Drive')
            assert not form.get_by_text('Target Audience', exact=False).count()
            form.locator('select').last.select_option(label='Running')
            form.get_by_label('Channels').click()
            page.get_by_role('menuitemcheckbox', name='Mail', exact=True).click()
            page.get_by_role('menuitemcheckbox', name='LinkedIn').click()
            page.keyboard.press('Escape')
            choose_email('Recruitment invite')
            form.get_by_role('button', name='Create & Send').click()
            form.wait_for(state='hidden')
            call(inbox, 'partner@example.org')
            click('Edit campaign')
            form.wait_for()
            assert form.locator('option:checked', has_text='Recruitment invite').count() == 1
            assert not form.get_by_role('button', name='Create & Send').count()
            click('Save Changes')
            form.wait_for(state='hidden')
            click('Send campaign email')
            page.get_by_label('Select all partners with email').check()
            check_imports(page)
            assert not page.get_by_placeholder('partner@example.com, contact@example.com').count()
            click('Preview')
            page.get_by_text('To (3):', exact=True).wait_for()
            click('Edit')
            assert page.get_by_role('checkbox', name=re.compile('import@example.org')).is_checked()
            click('Preview')
            click('Send Now')
            page.get_by_text(re.compile('Sent 3 .* Failed 0')).wait_for()
            invitation = call(inbox, True)
            partner_link = html.unescape(re.search(r'href="([^"]+)"', invitation)[1])
            assert partner_link.startswith(SITE + '/campaign-register?recruitment=')
            guest.goto(partner_link, wait_until='domcontentloaded')
            guest.get_by_text('QA Partner Drive', exact=True).wait_for()
            register(partner_link, 'applicant@example.org')
            guest.get_by_text('Partner application submitted successfully.').wait_for()
            click('Done')
            click('Campaign Applications')
            page.get_by_text('applicant@example.org', exact=False).first.wait_for()
            print('PASS: recruitment registration appears in Campaign Applications')
            print('PASS: partner-only form, channel dropdown, imported and directory recipients, partner link')
            for sales in [False, True]:
                path = 'campaign-management' if sales else 'partner-recruitment'
                page.goto(SITE + '/growth/' + path, wait_until='domcontentloaded')
                page.get_by_role('button', name='Campaigns', exact=True).click(timeout=30000)
                click('Create Campaign')
                form = page.locator('form').filter(has_text='Target Audience' if sales else 'Target Region')
                draft = 'Save only ' + path
                if sales:
                    for key, value in [('Campaign Name', draft), ('Objective', 'Sales'), ('Start Date', date.today().isoformat()),
                                       ('End Date', (date.today() + timedelta(days=5)).isoformat())]:
                        form.locator('label').filter(has_text=key).locator('..').locator('input').fill(value)
                    form.get_by_label('Target Audience', exact=False).select_option(label='All audiences')
                    form.locator('select').last.select_option(label='Draft')
                else:
                    form.get_by_placeholder('e.g. Global Partner Drive').fill(draft)
                form.get_by_label('Channels', exact=False).click()
                names = ['Email', 'WhatsApp', 'LinkedIn', 'Instagram', 'Facebook', 'YouTube']
                for name in names:
                    label = 'Mail' if name == 'Email' and not sales else name
                    page.get_by_role('menuitemcheckbox', name=label, exact=True).click()
                page.keyboard.press('Escape')
                for name in names:
                    form.get_by_text(name + ' Template', exact=True).wait_for()
                choose_email('Sales invite' if sales else 'Recruitment invite')
                form.get_by_text('Immediate sending requires', exact=False).wait_for()
                assert form.get_by_role('button', name='Create & Send').is_disabled()
                form.get_by_role('button', name='Create Campaign').click()
                form.wait_for(state='hidden')
                page.get_by_text(draft, exact=True).first.wait_for()
                call(inbox, 'save-only')
                print('PASS: all six template selectors and save without sending', path)
        except Exception:
            print('Admin screen',page.locator('body').inner_text()[-900:].encode('ascii','replace'))
            if 'guest' in locals():
                print('Public screen',guest.locator('body').inner_text()[-450:].encode('ascii','replace'))
            raise
        finally:
            browser.close()
            server.shutdown()
            server.server_close()


if __name__ == '__main__':
    main()
