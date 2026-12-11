from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from partner.models import Partner
from pegatto_cms.models import (
    PegattoAssessmentSubmission,
    PegattoComment,
    PegattoNewsletterSubscriber,
    PegattoPost,
)

User = get_user_model()


class PegattoAdminInteractiveApiTests(APITestCase):
    BASE = "/pegatto/pegatto-cms/admin"

    def setUp(self):
        self.client = APIClient()
        self.admin_user = User.objects.create_user(
            username="pegatto_superadmin",
            email="admin@pegatto.in",
            password="StrongPassword123!",
            first_name="Asha",
            last_name="Rao",
            UserType="SuperAdmin",
        )
        self.partner = Partner.objects.create(
            Partner_Code="PEGPART02",
            Legal_Name="Pegatto Interactive Partner LLC",
            Primary_Email="partner2@pegatto.in",
        )
        self.partner_user = User.objects.create_user(
            username="pegatto_partner_user_2",
            email="partner2user@pegatto.in",
            password="StrongPassword123!",
            UserType="Admin",
            Partner_Id=self.partner,
        )
        self.admin_token = str(AccessToken.for_user(self.admin_user))
        self.partner_token = str(AccessToken.for_user(self.partner_user))

    def _auth_admin(self, token: str | None = None):
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {token or self.admin_token}"
        )

    def _auth_partner(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.partner_token}")

    def test_all_interactive_admin_endpoints_reject_unauthenticated_and_partner_users(self):
        post = PegattoPost.objects.create(title="Interactive Seed Post")
        comment = PegattoComment.objects.create(
            post=post,
            commenter_name="Reader",
            commenter_email="reader@example.com",
            content="Nice article!",
        )
        subscriber = PegattoNewsletterSubscriber.objects.create(
            email="sub@example.com",
            name="Subscriber One",
        )
        submission = PegattoAssessmentSubmission.objects.create(
            submitter_name="Riya Sen",
            submitter_email="riya@school.edu",
            submitter_company="Sunrise Academy",
            product="education",
            score=6,
            max_score=10,
            band="PARTLY CONNECTED",
        )

        endpoints = [
            ("get", f"{self.BASE}/comments/overview/"),
            ("get", f"{self.BASE}/comments/thread/{post.pk}/"),
            ("post", f"{self.BASE}/comments/reply/"),
            ("patch", f"{self.BASE}/comments/{comment.pk}/status/"),
            ("delete", f"{self.BASE}/comments/{comment.pk}/"),
            ("get", f"{self.BASE}/newsletter-subscribers/"),
            ("post", f"{self.BASE}/newsletter-subscribers/"),
            ("get", f"{self.BASE}/newsletter-subscribers/{subscriber.pk}/"),
            ("patch", f"{self.BASE}/newsletter-subscribers/{subscriber.pk}/"),
            ("delete", f"{self.BASE}/newsletter-subscribers/{subscriber.pk}/"),
            ("get", f"{self.BASE}/assessment-submissions/"),
            ("get", f"{self.BASE}/assessment-submissions/{submission.pk}/"),
            ("delete", f"{self.BASE}/assessment-submissions/{submission.pk}/"),
        ]

        self.client.credentials()
        for method, url in endpoints:
            resp = getattr(self.client, method)(url)
            self.assertEqual(
                resp.status_code,
                status.HTTP_401_UNAUTHORIZED,
                f"Expected 401 for unauthenticated {method.upper()} {url}, got {resp.status_code}",
            )

        self._auth_partner()
        for method, url in endpoints:
            resp = getattr(self.client, method)(url)
            self.assertEqual(
                resp.status_code,
                status.HTTP_403_FORBIDDEN,
                f"Expected 403 for partner {method.upper()} {url}, got {resp.status_code}",
            )

        self._auth_admin()
        for url in [
            f"{self.BASE}/comments/overview/",
            f"{self.BASE}/comments/thread/{post.pk}/",
            f"{self.BASE}/newsletter-subscribers/",
            f"{self.BASE}/newsletter-subscribers/{subscriber.pk}/",
            f"{self.BASE}/assessment-submissions/",
            f"{self.BASE}/assessment-submissions/{submission.pk}/",
        ]:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, status.HTTP_200_OK, f"Expected 200 for {url}")

        # Single-source-of-truth CRM lead architecture: no admin/leads/ endpoint
        self.assertEqual(
            self.client.get(f"{self.BASE}/leads/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_comments_overview_ordering_counts_and_latest_timestamp(self):
        self._auth_admin()

        post_empty_old = PegattoPost.objects.create(title="Empty Old Post")
        post_published_only = PegattoPost.objects.create(title="Published Only Post")
        post_one_pending = PegattoPost.objects.create(title="One Pending Post")
        post_two_pending = PegattoPost.objects.create(title="Two Pending Post")
        post_empty_new = PegattoPost.objects.create(title="Empty New Post")

        for i in range(3):
            PegattoComment.objects.create(
                post=post_published_only,
                commenter_name=f"Pub {i}",
                commenter_email=f"pub{i}@example.com",
                content=f"Published comment {i}",
                status="published",
            )

        PegattoComment.objects.create(
            post=post_one_pending,
            commenter_name="Pend One",
            commenter_email="p1@example.com",
            content="Pending 1",
            status="pending",
        )
        PegattoComment.objects.create(
            post=post_one_pending,
            commenter_name="Spam One",
            commenter_email="s1@example.com",
            content="Spam 1",
            status="spam",
        )

        c_two_a = PegattoComment.objects.create(
            post=post_two_pending,
            commenter_name="Pend A",
            commenter_email="pa@example.com",
            content="Pending A",
            status="pending",
        )
        c_two_b = PegattoComment.objects.create(
            post=post_two_pending,
            commenter_name="Pend B",
            commenter_email="pb@example.com",
            content="Pending B",
            status="pending",
        )
        t_later = timezone.now() + timedelta(minutes=5)
        PegattoComment.objects.filter(pk=c_two_b.pk).update(created_at=t_later)
        c_two_b.refresh_from_db()

        resp = self.client.get(f"{self.BASE}/comments/overview/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIsInstance(resp.data, list)  # unpaginated

        ordered_ids = [row["id"] for row in resp.data]
        self.assertEqual(
            ordered_ids,
            [
                post_two_pending.pk,
                post_one_pending.pk,
                post_published_only.pk,
                post_empty_new.pk,
                post_empty_old.pk,
            ],
        )

        two_pending_row = resp.data[0]
        self.assertEqual(
            set(two_pending_row.keys()),
            {
                "id",
                "title",
                "slug",
                "total_comments",
                "pending_comments",
                "published_comments",
                "spam_comments",
                "latest_comment_at",
            },
        )
        self.assertEqual(two_pending_row["title"], "Two Pending Post")
        self.assertEqual(two_pending_row["slug"], "two-pending-post")
        self.assertEqual(two_pending_row["total_comments"], 2)
        self.assertEqual(two_pending_row["pending_comments"], 2)
        self.assertEqual(two_pending_row["published_comments"], 0)
        self.assertEqual(two_pending_row["spam_comments"], 0)
        self.assertIsNotNone(two_pending_row["latest_comment_at"])
        self.assertNotEqual(c_two_a.created_at, c_two_b.created_at)

        one_pending_row = resp.data[1]
        self.assertEqual(one_pending_row["total_comments"], 2)
        self.assertEqual(one_pending_row["pending_comments"], 1)
        self.assertEqual(one_pending_row["published_comments"], 0)
        self.assertEqual(one_pending_row["spam_comments"], 1)

        pub_only_row = resp.data[2]
        self.assertEqual(pub_only_row["total_comments"], 3)
        self.assertEqual(pub_only_row["pending_comments"], 0)
        self.assertEqual(pub_only_row["published_comments"], 3)

        empty_row = resp.data[3]
        self.assertEqual(empty_row["total_comments"], 0)
        self.assertIsNone(empty_row["latest_comment_at"])

    def test_comment_thread_nested_tree_real_emails_all_statuses_and_orphan_promotion(self):
        self._auth_admin()

        self.assertEqual(
            self.client.get(f"{self.BASE}/comments/thread/999999/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

        post = PegattoPost.objects.create(title="Thread Post")
        other_post = PegattoPost.objects.create(title="Other Post")

        self.assertEqual(
            self.client.get(f"{self.BASE}/comments/thread/{post.pk}/").data,
            [],
        )

        foreign_parent = PegattoComment.objects.create(
            post=other_post,
            commenter_name="Foreign",
            commenter_email="foreign@example.com",
            content="Foreign comment",
        )

        root_pub = PegattoComment.objects.create(
            post=post,
            commenter_name="Alice",
            commenter_email="alice@school.edu",
            content="First published comment",
            status="published",
            likes_count=4,
        )
        child_pending = PegattoComment.objects.create(
            post=post,
            parent=root_pub,
            commenter_name="Bob",
            commenter_email="bob@school.edu",
            content="Pending reply to Alice",
            status="pending",
            is_author=False,
        )
        grandchild_author = PegattoComment.objects.create(
            post=post,
            parent=child_pending,
            commenter_name="Pegatto Team",
            commenter_email="team@pegatto.in",
            content="Author follow-up reply",
            status="published",
            is_author=True,
        )
        root_spam = PegattoComment.objects.create(
            post=post,
            commenter_name="Spammer",
            commenter_email="spam@bot.invalid",
            content="Buy cheap links",
            status="spam",
        )
        orphan_reply = PegattoComment.objects.create(
            post=post,
            parent=foreign_parent,
            commenter_name="Orphan",
            commenter_email="orphan@example.com",
            content="Reply whose parent belongs to another post",
            status="published",
        )

        resp = self.client.get(f"{self.BASE}/comments/thread/{post.pk}/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIsInstance(resp.data, list)  # unpaginated

        top_ids = [c["id"] for c in resp.data]
        self.assertEqual(top_ids, [root_pub.pk, root_spam.pk, orphan_reply.pk])

        first = resp.data[0]
        self.assertEqual(first["commenter_email"], "alice@school.edu")
        self.assertEqual(first["status"], "published")
        self.assertEqual(first["likes_count"], 4)
        self.assertFalse(first["is_author"])
        self.assertIsNone(first["parent"])
        self.assertEqual(len(first["replies"]), 1)

        nested = first["replies"][0]
        self.assertEqual(nested["id"], child_pending.pk)
        self.assertEqual(nested["commenter_email"], "bob@school.edu")
        self.assertEqual(nested["status"], "pending")
        self.assertEqual(nested["parent"], root_pub.pk)
        self.assertEqual(len(nested["replies"]), 1)

        grand = nested["replies"][0]
        self.assertEqual(grand["id"], grandchild_author.pk)
        self.assertEqual(grand["commenter_email"], "team@pegatto.in")
        self.assertTrue(grand["is_author"])
        self.assertEqual(grand["parent"], child_pending.pk)

        self.assertEqual(resp.data[1]["status"], "spam")
        self.assertEqual(resp.data[1]["commenter_email"], "spam@bot.invalid")
        self.assertEqual(resp.data[2]["id"], orphan_reply.pk)

    def test_admin_comment_reply_sanitization_identity_validation_and_revalidation(self):
        self._auth_admin()
        post = PegattoPost.objects.create(title="Reply Target Post")
        other_post = PegattoPost.objects.create(title="Unrelated Post")
        parent_comment = PegattoComment.objects.create(
            post=post,
            commenter_name="Reader",
            commenter_email="reader@example.com",
            content="Does this support multi-campus fees?",
        )
        other_comment = PegattoComment.objects.create(
            post=other_post,
            commenter_name="Other",
            commenter_email="other@example.com",
            content="Other post comment",
        )

        # Validation errors -> 400 / 404
        self.assertEqual(
            self.client.post(
                f"{self.BASE}/comments/reply/",
                {"post_id": post.pk, "parent_id": parent_comment.pk, "content": "<b>x</b>"},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(
                f"{self.BASE}/comments/reply/",
                {"post_id": post.pk, "parent_id": parent_comment.pk, "content": "  <>  "},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(
                f"{self.BASE}/comments/reply/",
                {"post_id": post.pk, "parent_id": parent_comment.pk, "content": "a" * 3001},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertIn(
            self.client.post(
                f"{self.BASE}/comments/reply/",
                {"post_id": 999999, "parent_id": None, "content": "Valid reply"},
                format="json",
            ).status_code,
            (status.HTTP_400_BAD_REQUEST, status.HTTP_404_NOT_FOUND),
        )
        self.assertEqual(
            self.client.post(
                f"{self.BASE}/comments/reply/",
                {"post_id": post.pk, "parent_id": 999999, "content": "Valid reply"},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(
                f"{self.BASE}/comments/reply/",
                {"post_id": post.pk, "parent_id": other_comment.pk, "content": "Wrong post parent"},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Valid nested admin reply with HTML tags stripped + revalidation
        with patch(
            "pegatto_cms.views.trigger_revalidation",
            return_value={
                "triggered": True,
                "tags": [f"pegatto:comments:{post.slug}"],
                "error": None,
            },
        ) as mock_reval:
            resp = self.client.post(
                f"{self.BASE}/comments/reply/",
                {
                    "post_id": post.pk,
                    "parent_id": parent_comment.pk,
                    "content": "  <strong>Yes!</strong> Multi-campus > single campus.  ",
                },
                format="json",
            )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["post"], post.pk)
        self.assertEqual(resp.data["parent"], parent_comment.pk)
        self.assertEqual(resp.data["commenter_name"], "Asha Rao")
        self.assertEqual(resp.data["commenter_email"], "admin@pegatto.in")
        self.assertEqual(resp.data["content"], "Yes! Multi-campus  single campus.")
        self.assertEqual(resp.data["status"], "published")
        self.assertTrue(resp.data["is_author"])
        self.assertTrue(resp.data["revalidation"]["triggered"])
        mock_reval.assert_called_once_with([f"pegatto:comments:{post.slug}"])

        # Fallback identity when full_name/first_name/email are blank + non-blocking revalidation failure
        fallback_user = User.objects.create_user(
            username="ops_moderator",
            email="",
            password="StrongPassword123!",
            UserType="SuperAdmin",
        )
        self._auth_admin(str(AccessToken.for_user(fallback_user)))
        with patch(
            "pegatto_cms.views.trigger_revalidation",
            side_effect=RuntimeError("Webhook offline"),
        ):
            top_reply = self.client.post(
                f"{self.BASE}/comments/reply/",
                {
                    "post_id": post.pk,
                    "parent_id": None,
                    "content": "<b>Hi</b>",
                },
                format="json",
            )
        self.assertEqual(top_reply.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(top_reply.data["parent"])
        self.assertEqual(top_reply.data["commenter_name"], "ops_moderator")
        self.assertEqual(top_reply.data["commenter_email"], "admin@pegatto.in")
        self.assertEqual(top_reply.data["content"], "Hi")
        self.assertFalse(top_reply.data["revalidation"]["triggered"])

    def test_comment_status_update_and_cascade_delete(self):
        self._auth_admin()
        post = PegattoPost.objects.create(title="Moderation Post")
        parent = PegattoComment.objects.create(
            post=post,
            commenter_name="Parent",
            commenter_email="parent@example.com",
            content="Parent comment",
            status="published",
        )
        child = PegattoComment.objects.create(
            post=post,
            parent=parent,
            commenter_name="Child",
            commenter_email="child@example.com",
            content="Child reply",
            status="published",
        )
        grandchild = PegattoComment.objects.create(
            post=post,
            parent=child,
            commenter_name="Grandchild",
            commenter_email="grand@example.com",
            content="Nested reply",
            status="published",
        )

        # Invalid status -> 400; missing comment -> 404
        self.assertEqual(
            self.client.patch(
                f"{self.BASE}/comments/{parent.pk}/status/",
                {"status": "archived"},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.patch(
                f"{self.BASE}/comments/999999/status/",
                {"status": "spam"},
                format="json",
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # Valid status change: published -> spam + revalidation
        with patch(
            "pegatto_cms.views.trigger_revalidation",
            return_value={
                "triggered": True,
                "tags": [f"pegatto:comments:{post.slug}"],
                "error": None,
            },
        ) as mock_status_reval:
            patch_resp = self.client.patch(
                f"{self.BASE}/comments/{parent.pk}/status/",
                {"status": "spam"},
                format="json",
            )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data["status"], "spam")
        self.assertEqual(patch_resp.data["commenter_email"], "parent@example.com")
        self.assertTrue(patch_resp.data["revalidation"]["triggered"])
        mock_status_reval.assert_called_once_with([f"pegatto:comments:{post.slug}"])

        parent.refresh_from_db()
        self.assertEqual(parent.status, "spam")

        # Delete missing comment -> 404
        self.assertEqual(
            self.client.delete(f"{self.BASE}/comments/999999/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # Delete parent -> cascade deletes child & grandchild + triggers revalidation (non-blocking)
        with patch(
            "pegatto_cms.views.trigger_revalidation",
            side_effect=RuntimeError("Webhook timeout"),
        ) as mock_del_reval:
            del_resp = self.client.delete(f"{self.BASE}/comments/{parent.pk}/")
        self.assertEqual(del_resp.status_code, status.HTTP_204_NO_CONTENT)
        mock_del_reval.assert_called_once_with([f"pegatto:comments:{post.slug}"])
        self.assertFalse(
            PegattoComment.objects.filter(
                pk__in=[parent.pk, child.pk, grandchild.pk]
            ).exists()
        )

    def test_newsletter_subscribers_crud_filters_normalization_and_unsubscribed_at_toggle(self):
        self._auth_admin()

        # Create normalizes email to lowercase
        create_resp = self.client.post(
            f"{self.BASE}/newsletter-subscribers/?status=unsubscribed",
            {
                "email": "  Rohan.Mehta@School.EDU  ",
                "name": "Rohan Mehta",
                "source": "footer",
            },
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        sub_id = create_resp.data["id"]
        self.assertEqual(create_resp.data["email"], "rohan.mehta@school.edu")
        self.assertEqual(create_resp.data["status"], "active")
        self.assertEqual(create_resp.data["source"], "footer")
        self.assertIsNone(create_resp.data["unsubscribed_at"])

        # Case-insensitive duplicate -> 400 (no 500 IntegrityError)
        dup_resp = self.client.post(
            f"{self.BASE}/newsletter-subscribers/",
            {"email": "ROHAN.MEHTA@SCHOOL.EDU"},
            format="json",
        )
        self.assertEqual(dup_resp.status_code, status.HTTP_400_BAD_REQUEST)

        second_resp = self.client.post(
            f"{self.BASE}/newsletter-subscribers/",
            {
                "email": "anita@retail.co",
                "name": "Anita Verma",
                "status": "unsubscribed",
                "source": "blog_cta",
            },
            format="json",
        )
        self.assertEqual(second_resp.status_code, status.HTTP_201_CREATED)
        self.assertIsNotNone(second_resp.data["unsubscribed_at"])
        second_id = second_resp.data["id"]

        # Paginated list ordering (-created_at, -id) and filters
        list_resp = self.client.get(f"{self.BASE}/newsletter-subscribers/")
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(list_resp.data["count"], 2)
        self.assertEqual(
            [row["id"] for row in list_resp.data["results"]],
            [second_id, sub_id],
        )

        self.assertEqual(
            self.client.get(f"{self.BASE}/newsletter-subscribers/?status=active").data["count"],
            1,
        )
        self.assertEqual(
            self.client.get(f"{self.BASE}/newsletter-subscribers/?source=blog_cta").data["count"],
            1,
        )
        self.assertEqual(
            self.client.get(f"{self.BASE}/newsletter-subscribers/?search=anita").data["results"][0]["id"],
            second_id,
        )
        self.assertEqual(
            self.client.get(f"{self.BASE}/newsletter-subscribers/?search=school.edu").data["results"][0]["id"],
            sub_id,
        )

        # PATCH active -> unsubscribed auto-sets unsubscribed_at (even with mismatched ?status=active query)
        unsub_resp = self.client.patch(
            f"{self.BASE}/newsletter-subscribers/{sub_id}/?status=active",
            {"status": "unsubscribed"},
            format="json",
        )
        self.assertEqual(unsub_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(unsub_resp.data["status"], "unsubscribed")
        self.assertIsNotNone(unsub_resp.data["unsubscribed_at"])
        first_unsub_ts = unsub_resp.data["unsubscribed_at"]

        # Updating another field while remaining unsubscribed preserves unsubscribed_at
        name_patch = self.client.patch(
            f"{self.BASE}/newsletter-subscribers/{sub_id}/",
            {"name": "Rohan M."},
            format="json",
        )
        self.assertEqual(name_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(name_patch.data["unsubscribed_at"], first_unsub_ts)

        # Reactivating to active clears unsubscribed_at to None
        reactivate_resp = self.client.patch(
            f"{self.BASE}/newsletter-subscribers/{sub_id}/",
            {"status": "active"},
            format="json",
        )
        self.assertEqual(reactivate_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(reactivate_resp.data["status"], "active")
        self.assertIsNone(reactivate_resp.data["unsubscribed_at"])

        # Delete
        self.assertEqual(
            self.client.delete(
                f"{self.BASE}/newsletter-subscribers/{sub_id}/?status=unsubscribed"
            ).status_code,
            status.HTTP_204_NO_CONTENT,
        )
        self.assertFalse(PegattoNewsletterSubscriber.objects.filter(pk=sub_id).exists())

    def test_assessment_submissions_list_filters_search_detail_delete_and_method_restrictions(self):
        self._auth_admin()

        sub1 = PegattoAssessmentSubmission.objects.create(
            submitter_name="Kavita Nair",
            submitter_email="kavita@oakridge.edu",
            submitter_company="Oakridge Public School",
            submitter_phone="9876543210",
            country_code="+91",
            page_url="https://pegatto.in/assessment/education",
            requested_demo=True,
            demo_requested_at=timezone.now(),
            product="education",
            score=4,
            max_score=10,
            band="MOSTLY MANUAL",
            answers=[{"questionId": "education-q1", "score": 0}],
            gap_findings=["Manual fee reconciliation"],
            strengths=["Digital parent circulars"],
            crm_sync_status="synced",
            crm_lead_id="LEAD-101",
        )
        sub2 = PegattoAssessmentSubmission.objects.create(
            submitter_name="Vikram Shah",
            submitter_email="vikram@technova.io",
            submitter_company="TechNova Managed IT",
            requested_demo=False,
            product="it",
            score=8,
            max_score=10,
            band="WELL CONNECTED",
            answers=[{"questionId": "it-q1", "score": 2}],
            gap_findings=[],
            strengths=["Automated SLA routing"],
            crm_sync_status="failed",
            crm_error="CRM 503 timeout",
        )

        # List ordered -created_at, -id + FlexiblePageNumberPagination
        list_resp = self.client.get(f"{self.BASE}/assessment-submissions/")
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(list_resp.data["count"], 2)
        self.assertEqual(
            [row["id"] for row in list_resp.data["results"]],
            [sub2.pk, sub1.pk],
        )

        # Filters: product, band, requested_demo, crm_sync_status, search across name/email/company
        self.assertEqual(
            self.client.get(f"{self.BASE}/assessment-submissions/?product=education").data["results"][0]["id"],
            sub1.pk,
        )
        self.assertEqual(
            self.client.get(f"{self.BASE}/assessment-submissions/?band=WELL%20CONNECTED").data["results"][0]["id"],
            sub2.pk,
        )
        self.assertEqual(
            self.client.get(f"{self.BASE}/assessment-submissions/?requested_demo=true").data["results"][0]["id"],
            sub1.pk,
        )
        self.assertEqual(
            self.client.get(f"{self.BASE}/assessment-submissions/?requested_demo=false").data["results"][0]["id"],
            sub2.pk,
        )
        self.assertEqual(
            self.client.get(f"{self.BASE}/assessment-submissions/?crm_sync_status=failed").data["results"][0]["id"],
            sub2.pk,
        )
        self.assertEqual(
            self.client.get(f"{self.BASE}/assessment-submissions/?search=Kavita").data["results"][0]["id"],
            sub1.pk,
        )
        self.assertEqual(
            self.client.get(f"{self.BASE}/assessment-submissions/?search=technova.io").data["results"][0]["id"],
            sub2.pk,
        )
        self.assertEqual(
            self.client.get(f"{self.BASE}/assessment-submissions/?search=Oakridge").data["results"][0]["id"],
            sub1.pk,
        )

        # Detail GET ignores list query params & returns full diagnostic snapshot
        detail_resp = self.client.get(
            f"{self.BASE}/assessment-submissions/{sub1.pk}/?product=it"
        )
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_resp.data["crm_lead_id"], "LEAD-101")
        self.assertEqual(detail_resp.data["gap_findings"], ["Manual fee reconciliation"])
        self.assertEqual(detail_resp.data["answers"], [{"questionId": "education-q1", "score": 0}])

        # Read/Delete only: POST list and PATCH/PUT detail return 405
        self.assertEqual(
            self.client.post(f"{self.BASE}/assessment-submissions/", {}, format="json").status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            self.client.patch(
                f"{self.BASE}/assessment-submissions/{sub1.pk}/",
                {"band": "WELL CONNECTED"},
                format="json",
            ).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            self.client.put(
                f"{self.BASE}/assessment-submissions/{sub1.pk}/",
                {},
                format="json",
            ).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

        # Delete
        self.assertEqual(
            self.client.delete(
                f"{self.BASE}/assessment-submissions/{sub2.pk}/?product=education"
            ).status_code,
            status.HTTP_204_NO_CONTENT,
        )
        self.assertFalse(PegattoAssessmentSubmission.objects.filter(pk=sub2.pk).exists())
