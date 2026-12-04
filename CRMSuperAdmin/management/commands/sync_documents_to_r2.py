import mimetypes
import os
import time
import boto3
from botocore.exceptions import ClientError
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from CRMSuperAdmin.models import Account, DocumentMaster


class Command(BaseCommand):
    help = "Sync local DocumentMaster (and Account) files to Cloudflare R2 without modifying existing app code."

    def add_arguments(self, parser):
        parser.add_argument(
            "--watch",
            action="store_true",
            help="Continuously poll and upload newly saved documents to Cloudflare R2.",
        )
        parser.add_argument(
            "--interval",
            type=int,
            default=10,
            help="Polling interval in seconds when --watch is enabled (default: 10).",
        )
        parser.add_argument(
            "--force",
            action="store_true",
            help="Re-upload files even if the key already exists in R2.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="List files that would be uploaded without uploading them.",
        )
        parser.add_argument(
            "--include-accounts",
            action="store_true",
            help="Also sync Account.File attachments in addition to DocumentMaster.File.",
        )
        parser.add_argument(
            "--bucket",
            type=str,
            default=None,
            help="Override target R2 bucket name (default: R2_DOCS_BUCKET_NAME env var or 'superadmindocuments').",
        )

    def _get_r2_client(self, bucket_override=None):
        account_id = getattr(settings, "R2_ACCOUNT_ID", None) or os.getenv("R2_ACCOUNT_ID")
        access_key = (
            os.getenv("R2_DOCS_ACCESS_KEY_ID")
            or getattr(settings, "R2_ACCESS_KEY_ID", None)
            or os.getenv("R2_ACCESS_KEY_ID")
        )
        secret_key = (
            os.getenv("R2_DOCS_SECRET_ACCESS_KEY")
            or getattr(settings, "R2_SECRET_ACCESS_KEY", None)
            or os.getenv("R2_SECRET_ACCESS_KEY")
        )
        bucket = bucket_override or os.getenv("R2_DOCS_BUCKET_NAME") or "superadmindocuments"
        endpoint = getattr(settings, "R2_ENDPOINT_URL", None) or os.getenv("R2_ENDPOINT_URL")
        if not endpoint and account_id:
            endpoint = f"https://{account_id}.r2.cloudflarestorage.com"

        if not all([access_key, secret_key, bucket, endpoint]):
            raise CommandError(
                "Missing R2 configuration. Ensure R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, "
                "R2_BUCKET_NAME, and R2_ENDPOINT_URL are set in .env."
            )

        client = boto3.client(
            "s3",
            endpoint_url=endpoint,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name="auto",
        )
        return client, bucket

    def _exists_in_r2(self, client, bucket: str, key: str) -> bool:
        try:
            client.head_object(Bucket=bucket, Key=key)
            return True
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code in ("404", "NoSuchKey", "NotFound"):
                return False
            raise

    def _record_account_cloudflare_file(self, account, bucket: str, endpoint: str, key: str, content_type: str, obj):
        if not account:
            return
        existing = account.Cloudflare_File if isinstance(account.Cloudflare_File, list) else []
        r2_url = f"{endpoint.rstrip('/')}/{bucket}/{key}"
        entry = {
            "source": obj.__class__.__name__,
            "source_id": obj.pk,
            "document_id": getattr(obj, "Document_Id", None),
            "file_name": getattr(obj, "FileName", None) or os.path.basename(key),
            "file_type": getattr(obj, "File_Type", None) or content_type or "",
            "file_size": getattr(obj, "File_Size", None) or "",
            "r2_bucket": bucket,
            "r2_key": key,
            "r2_url": r2_url,
            "synced_at": timezone.now().isoformat(),
        }
        updated = [item for item in existing if not (isinstance(item, dict) and item.get("r2_key") == key)]
        updated.append(entry)
        account.Cloudflare_File = updated
        account.save(update_fields=["Cloudflare_File"])

    def _sync_once(self, client, bucket: str, endpoint: str, force: bool, dry_run: bool, include_accounts: bool):
        uploaded = 0
        skipped = 0
        missing_local = 0

        querysets = [
            (
                "DocumentMaster",
                DocumentMaster.objects.select_related("Account_Id")
                .filter(Is_Deleted=False)
                .exclude(File="")
                .exclude(File__isnull=True),
            )
        ]
        if include_accounts:
            querysets.append(("Account", Account.objects.exclude(File="").exclude(File__isnull=True)))

        for label, qs in querysets:
            for obj in qs.iterator():
                file_field = obj.File
                if not file_field or not file_field.name:
                    continue

                key = file_field.name.lstrip("/")
                try:
                    local_path = file_field.path
                except Exception:
                    local_path = os.path.join(settings.MEDIA_ROOT, key)

                if not os.path.isfile(local_path):
                    missing_local += 1
                    continue

                account = obj if isinstance(obj, Account) else getattr(obj, "Account_Id", None)
                content_type, _ = mimetypes.guess_type(local_path)
                already_in_r2 = False if force else self._exists_in_r2(client, bucket, key)

                if already_in_r2:
                    if not dry_run and account:
                        existing = account.Cloudflare_File if isinstance(account.Cloudflare_File, list) else []
                        if not any(isinstance(i, dict) and i.get("r2_key") == key for i in existing):
                            self._record_account_cloudflare_file(account, bucket, endpoint, key, content_type, obj)
                    skipped += 1
                    continue

                extra_args = {"ContentType": content_type} if content_type else {}

                if dry_run:
                    self.stdout.write(
                        f"[DRY-RUN] Would upload {label}#{obj.pk}: {local_path} -> r2://{bucket}/{key} "
                        f"and save metadata to Account#{getattr(account, 'pk', None)}.Cloudflare_File"
                    )
                else:
                    client.upload_file(local_path, bucket, key, ExtraArgs=extra_args)
                    self._record_account_cloudflare_file(account, bucket, endpoint, key, content_type, obj)
                    self.stdout.write(
                        self.style.SUCCESS(
                            f"Uploaded {label}#{obj.pk}: r2://{bucket}/{key} (saved to Account.Cloudflare_File)"
                        )
                    )
                uploaded += 1

        self.stdout.write(
            f"Sync pass complete: uploaded={uploaded}, skipped={skipped}, missing_local={missing_local}"
        )

    def handle(self, *args, **options):
        client, bucket = self._get_r2_client(options.get("bucket"))
        endpoint = getattr(settings, "R2_ENDPOINT_URL", None) or os.getenv("R2_ENDPOINT_URL") or (
            f"https://{getattr(settings, 'R2_ACCOUNT_ID', None) or os.getenv('R2_ACCOUNT_ID')}.r2.cloudflarestorage.com"
        )
        watch = options["watch"]
        interval = max(2, int(options["interval"]))
        force = options["force"]
        dry_run = options["dry_run"]
        include_accounts = options["include_accounts"]

        if not watch:
            self._sync_once(client, bucket, endpoint, force, dry_run, include_accounts)
            return

        self.stdout.write(
            self.style.NOTICE(f"Watching local documents and syncing to r2://{bucket} every {interval}s (Ctrl+C to stop)...")
        )
        try:
            while True:
                self._sync_once(client, bucket, endpoint, force, dry_run, include_accounts)
                time.sleep(interval)
        except KeyboardInterrupt:
            self.stdout.write(self.style.WARNING("Stopped R2 document watcher."))
