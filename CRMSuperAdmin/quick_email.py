"""Customer email sent from the account overview."""
import re
from pathlib import Path

from django.db import transaction
from django.conf import settings
from django.core.mail import EmailMessage, get_connection
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication
from CRMUserAdmin.models import Userorganizationmaster
from .models import Account, AuditHistory, CommunicationTemplate, DocumentMaster, PurchaseInvoice, UserMailConfiguration


# Starter copy is inserted only by an explicit setup action. Subsequent edits live in CommunicationTemplate.
STARTERS = (
    ("CUSTOMER_WELCOME", "Welcome email", "Welcome, {{customer_name}}",
     "Welcome! Please reply if you would like help setting up your account."),
    ("RENEWAL_REMINDER", "Renewal reminder", "Subscription renewal on {{renewal_date}}",
     "Your next subscription renewal is scheduled for {{renewal_date}}. Please let us know if you would like to make any changes."),
    ("PAYMENT_REMINDER", "Payment reminder", "Payment reminder for {{invoice_number}}",
     "Please review the attached invoice {{invoice_number}} for {{invoice_total}}. If you have already paid, please share the payment reference."),
    ("SEND_INVOICE", "Send invoice", "Invoice {{invoice_number}}",
     "Please find invoice {{invoice_number}} attached. The invoice total is {{invoice_total}}."),
    ("SUBSCRIPTION_CONFIRMATION", "Subscription confirmation", "Your {{product_name}} subscription",
     "Your subscription to {{product_name}} on the {{plan_name}} plan is confirmed."),
    ("LICENSE_CONFIRMATION", "Additional license confirmation", "Additional licenses for {{product_name}}",
     "We confirm the addition of {{additional_seats}} seats to your {{product_name}} subscription on the {{plan_name}} plan."),
)


def sender_profile(user):
    org = Userorganizationmaster.objects.filter(pk=user.Organization_Id).first()
    values = {
        "sender_name": user.get_full_name().strip() or user.username,
        "designation": user.Designation or "",
        "sender_email": user.email or "",
        "company_name": org.Organization_Name if org else "",
        "company_email": org.Organization_Mail if org else "",
        "company_phone": org.Phone if org else "",
    }
    values["email_signature"] = "\n".join(dict.fromkeys(str(v).strip() for v in values.values() if v and str(v).strip()))
    return values


def install_templates(org, user, selected=None):
    existing = CommunicationTemplate.objects.filter(Organization_Id=org, Module="communication", Channel="Email")
    created = 0
    for code, name, subject, text in STARTERS:
        if selected and code != selected:
            continue
        if existing.filter(Channel_Metadata__quick_email_code=code).exists() or existing.filter(
                Template_Name__iexact=name, Is_Deleted=False).exists():
            continue
        body = "Hello {{contact_name}},\n\n" + text + "\n\nRegards,\n{{email_signature}}"
        existing.create(Organization_Id=org, Module="communication", Channel="Email", Category="Support",
                        Template_Name=name, Subject=subject, Body_Template=body, Html_Enabled=False,
                        Channel_Metadata={"quick_email_code": code},
                        Dynamic_Variables=sorted(set(re.findall(r"{{(\w+)}}", subject + body))),
                        Created_By=user, Updated_By=user)
        created += 1
    return created


class SetupQuickEmailTemplates(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, tenant_name=None):
        existing = CommunicationTemplate.objects.filter(
            Organization_Id_id=request.user.Organization_Id, Module="communication", Channel="Email",
        ).values_list("Template_Name", "Channel_Metadata", "Is_Deleted")
        names, codes = set(), set()
        for name, metadata, deleted in existing:
            if not deleted:
                names.add(name.casefold())
            codes.add((metadata or {}).get("quick_email_code"))
        return Response([{"code": code, "name": name} for code, name, _, _ in STARTERS
                         if code not in codes and name.casefold() not in names])

    @transaction.atomic
    def post(self, request, tenant_name=None):
        from .serializer import CommunicationTemplateSerializer

        selected = request.data.get("code")
        if selected is not None and selected not in [code for code, *_ in STARTERS]:
            return Response({"message": "Unknown starter template."}, status=400)
        org = Userorganizationmaster.objects.select_for_update().filter(pk=request.user.Organization_Id).first()
        if not org:
            return Response({"message": "No organization is linked to this user."}, status=400)
        created = install_templates(org, request.user, selected)
        if not selected:
            return Response({"created": created})
        template = CommunicationTemplate.objects.filter(
            Organization_Id=org, Module="communication", Channel="Email",
            Channel_Metadata__quick_email_code=selected, Status="Active", Is_Active=True,
            Approval_Status="Approved", Is_Deleted=False,
        ).first()
        if not template:
            return Response({"message": "This template already exists or is disabled. Check Manage templates."}, status=409)
        return Response({"created": created, "template": CommunicationTemplateSerializer(template).data})


class QuickEmailInput(serializers.Serializer):
    account_id = serializers.IntegerField(min_value=1)
    request_id = serializers.UUIDField()
    recipient = serializers.EmailField()
    cc = serializers.ListField(child=serializers.EmailField(), max_length=10, default=list)
    template_id = serializers.IntegerField(min_value=1, required=False)
    subject = serializers.CharField(max_length=300)
    message = serializers.CharField(max_length=20000)
    document_id = serializers.IntegerField(min_value=1, required=False)
    invoice_id = serializers.IntegerField(min_value=1, required=False)
    invoice_pdf = serializers.FileField(required=False)

    def validate(self, data):
        if any(c in data["subject"] for c in ("\r", "\n")):
            raise serializers.ValidationError("Invalid subject.")
        if ("invoice_id" in data) != ("invoice_pdf" in data):
            raise serializers.ValidationError("Select the invoice and its PDF together.")
        if re.search(r"{{[^{}]+}}", data["subject"] + data["message"]):
            raise serializers.ValidationError("Complete all placeholders before sending.")
        return data


def sender_for(user):
    from .integration_access import smtp_account, tenant
    config = smtp_account(user) or UserMailConfiguration.objects.filter(
        User_Id_id=user.pk, Organization_Id_id=tenant(user)).first()
    if config:
        port = int(config.SMTPPort)
        ssl = port == 465 or getattr(config, 'Encryption', '') == 'SSL'
        return getattr(config, 'Sender', config.MailId), get_connection(
            backend="django.core.mail.backends.smtp.EmailBackend", host=config.SMTPHost,
            port=port, username=config.MailId, password=config.MailPassword,
            use_ssl=ssl, use_tls=not ssl, timeout=25,
        )
    return settings.EMAIL_HOST_USER, get_connection(timeout=25)


class CustomerQuickEmail(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, tenant_name=None):
        return Response(sender_profile(request.user))

    def post(self, request, tenant_name=None):
        form = QuickEmailInput(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        account = get_object_or_404(Account, pk=data["account_id"], Is_Deleted=False,
                                    Organization_Id_id=getattr(request.user, 'Organization_Id', None))
        if "template_id" in data:
            template = CommunicationTemplate.objects.filter(
                pk=data["template_id"], Organization_Id_id=request.user.Organization_Id,
                Module="communication", Channel="Email", Approval_Status="Approved",
                Status="Active", Is_Active=True, Is_Deleted=False,
            ).first()
            if not template:
                return Response({"message": "Template is no longer available. Refresh Quick Email."}, status=409)
        recipient = (account.Mail or "").strip()
        if not recipient or recipient.casefold() != data["recipient"].casefold():
            return Response({"message": "The registered email changed. Refresh the account."}, status=409)
        try:
            sender, connection = sender_for(request.user)
        except (ValueError, TypeError):
            sender = None
        if not sender:
            return Response({"message": "Configure an outgoing email account first."}, status=400)
        cc = list(dict.fromkeys(address.lower() for address in data["cc"] if address.lower() != recipient.lower()))
        mail = EmailMessage(data["subject"], data["message"], sender, [recipient], cc=cc, connection=connection)
        remaining = 10 * 1024 * 1024
        names = []
        if "invoice_id" in data:
            invoice = get_object_or_404(PurchaseInvoice, pk=data["invoice_id"], Customer_Id=account, Is_Deleted=False)
            pdf = data["invoice_pdf"]
            if pdf.size > remaining or pdf.read(5) != b"%PDF-":
                return Response({"message": "Invalid invoice PDF or attachment over 10 MB."}, status=400)
            pdf.seek(0)
            remaining -= pdf.size
            names.append(invoice.Invoice_No + ".pdf")
            mail.attach(names[-1], pdf.read(), "application/pdf")
        if "document_id" in data:
            doc = get_object_or_404(DocumentMaster, pk=data["document_id"], Account_Id=account, Is_Deleted=False)
            try:
                with doc.File.open("rb") as source:
                    content = source.read(remaining + 1)
            except (OSError, ValueError):
                return Response({"message": "The document file is unavailable."}, status=400)
            if not content or len(content) > remaining:
                return Response({"message": "Select nonempty attachments totaling at most 10 MB."}, status=400)
            names.append(Path(doc.FileName or doc.File.name).name)
            mail.attach(names[-1], content, "application/octet-stream")

        audit, created = AuditHistory.objects.get_or_create(
            Audit_Id="EMAIL-" + data["request_id"].hex,
            defaults=dict(Organization_Id=account.Organization_Id, User_Id=request.user, Created_By=request.user,
                          Module_Name="Customer", Table_Name="Account", Record_Id=account.Account_Id or str(account.pk),
                          Action="EMAIL", Action_Status="Sending",
                          Description=f"Email to {recipient} - {data['subject']}",
                          New_Data={"sender": sender, "recipient": recipient, "cc": cc,
                                    "subject": data["subject"], "attachments": names, "template_id": data.get("template_id")}),
        )
        if not created:
            return Response({"message": "Request already processed. Check Activity History before resending."}, status=409)
        try:
            accepted = mail.send(fail_silently=False) == 1
        except Exception:
            accepted = False
        audit.Action_Status = "Accepted" if accepted else "Unconfirmed"
        audit.Description = f"Email {audit.Action_Status.lower()} - {recipient} - {data['subject']}"
        audit.save(update_fields=["Description", "Action_Status"])
        if not accepted:
            return Response({"message": "Mail server acceptance could not be confirmed. Check outgoing mail settings and sent mail."}, status=502)
        return Response({"status": True, "message": "Email accepted by the mail server."})
