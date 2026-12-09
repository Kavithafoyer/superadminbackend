from datetime import date, timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import SimpleTestCase, TestCase
from django.urls import resolve
from rest_framework import status
from rest_framework.test import APIClient

from CRMUserAdmin.models import Business_Hours, Userorganizationmaster
from sa_notifications.models import (
    ApprovalLevel,
    ApprovalLevel_I,
    ApprovalRule,
    ApprovalRule_I,
    WorkflowApprovalAction,
    WorkflowApprovalAction_I,
    WorkflowInstance,
    WorkflowInstanceStage,
    WorkflowInstanceStage_I,
    WorkflowInstance_I,
    WorkflowStage,
    WorkflowStage_I,
    WorkflowTemplate,
    WorkflowTemplate_I,
)
from sa_notifications.workflow_engine import evaluate_conditions_payload, validate_conditions_payload
from sa_notifications.workflow_serializers import (
    ApprovalLevelSerializer,
    ApprovalLevelSerializers,
    ApprovalRuleSerializer,
    ApprovalRuleSerializers,
    WorkflowApprovalActionSerializer,
    WorkflowApprovalActionSerializers,
    WorkflowInstanceSerializer,
    WorkflowInstanceSerializers,
    WorkflowInstanceStageSerializer,
    WorkflowInstanceStageSerializers,
    WorkflowStageSerializer,
    WorkflowStageSerializers,
    WorkflowTemplateSerializer,
    WorkflowTemplateSerializers,
)
from sa_notifications.workflow_views import (
    ApprovalLevelBulkSave,
    ApprovalLevelCRUD,
    ApprovalLevelExportAPI,
    ApprovalLevelFilter,
    ApprovalLevelListwithPagination,
    ApprovalLevelReorder,
    ApprovalLevelSearch,
    ApprovalLevellistwithoutpaginaton,
    ApprovalRuleActivate,
    ApprovalRuleCRUD,
    ApprovalRuleDeactivate,
    ApprovalRuleExportAPI,
    ApprovalRuleFilter,
    ApprovalRuleListwithPagination,
    ApprovalRuleSearch,
    ApprovalRulelistwithoutpaginaton,
    WorkflowApprovalActionCRUD,
    WorkflowApprovalActionExportAPI,
    WorkflowApprovalActionFilter,
    WorkflowApprovalActionListwithPagination,
    WorkflowApprovalActionSearch,
    WorkflowApprovalActionlistwithoutpaginaton,
    WorkflowInstanceApprove,
    WorkflowInstanceCRUD,
    WorkflowInstanceCancel,
    WorkflowInstanceDelegate,
    WorkflowInstanceExportAPI,
    WorkflowInstanceFilter,
    WorkflowInstanceHold,
    WorkflowInstanceListwithPagination,
    WorkflowInstanceMyInitiated,
    WorkflowInstanceMyPendingApprovals,
    WorkflowInstanceReassign,
    WorkflowInstanceReject,
    WorkflowInstanceRequestChanges,
    WorkflowInstanceResume,
    WorkflowInstanceSearch,
    WorkflowInstanceStageCRUD,
    WorkflowInstanceStageExportAPI,
    WorkflowInstanceStageFilter,
    WorkflowInstanceStageListwithPagination,
    WorkflowInstanceStageSearch,
    WorkflowInstanceStagelistwithoutpaginaton,
    WorkflowInstanceStart,
    WorkflowInstancelistwithoutpaginaton,
    WorkflowStageBulkSave,
    WorkflowStageCRUD,
    WorkflowStageExportAPI,
    WorkflowStageFilter,
    WorkflowStageListwithPagination,
    WorkflowStageReorder,
    WorkflowStageSearch,
    WorkflowStagelistwithoutpaginaton,
    WorkflowTemplateActivate,
    WorkflowTemplateArchive,
    WorkflowTemplateCRUD,
    WorkflowTemplateDeactivate,
    WorkflowTemplateDuplicate,
    WorkflowTemplateExportAPI,
    WorkflowTemplateFilter,
    WorkflowTemplateListwithPagination,
    WorkflowTemplateSearch,
    WorkflowTemplatelistwithoutpaginaton,
)

User = get_user_model()


class WorkflowSerializerAndRoutingUnitTests(SimpleTestCase):
    """Verifies standard two-class Serializer/Serializers format and CRUD URL routing."""

    def test_serializer_pair_conventions(self):
        pairs = [
            (WorkflowTemplateSerializer, WorkflowTemplateSerializers, WorkflowTemplate),
            (WorkflowStageSerializer, WorkflowStageSerializers, WorkflowStage),
            (ApprovalRuleSerializer, ApprovalRuleSerializers, ApprovalRule),
            (ApprovalLevelSerializer, ApprovalLevelSerializers, ApprovalLevel),
            (WorkflowInstanceSerializer, WorkflowInstanceSerializers, WorkflowInstance),
            (WorkflowInstanceStageSerializer, WorkflowInstanceStageSerializers, WorkflowInstanceStage),
            (WorkflowApprovalActionSerializer, WorkflowApprovalActionSerializers, WorkflowApprovalAction),
        ]
        for ser_cls, depth_ser_cls, model_cls in pairs:
            self.assertEqual(ser_cls.Meta.model, model_cls)
            self.assertEqual(ser_cls.Meta.fields, '__all__')
            self.assertIsNone(getattr(ser_cls.Meta, 'depth', None))
            self.assertEqual(depth_ser_cls.Meta.model, model_cls)
            self.assertEqual(depth_ser_cls.Meta.fields, '__all__')
            self.assertEqual(depth_ser_cls.Meta.depth, 1)

    def test_all_workflow_urls_resolve_properly(self):
        expected_routes = [
            ('/api/WorkflowTemplateCRUD/', WorkflowTemplateCRUD),
            ('/api/WorkflowTemplateListwithPagination/', WorkflowTemplateListwithPagination),
            ('/api/WorkflowTemplateSearch/', WorkflowTemplateSearch),
            ('/api/WorkflowTemplatelistwithoutpaginaton/', WorkflowTemplatelistwithoutpaginaton),
            ('/api/WorkflowTemplateFilter/', WorkflowTemplateFilter),
            ('/api/WorkflowTemplateExport/', WorkflowTemplateExportAPI),
            ('/api/WorkflowTemplateActivate/', WorkflowTemplateActivate),
            ('/api/WorkflowTemplateDeactivate/', WorkflowTemplateDeactivate),
            ('/api/WorkflowTemplateArchive/', WorkflowTemplateArchive),
            ('/api/WorkflowTemplateDuplicate/', WorkflowTemplateDuplicate),
            ('/api/WorkflowStageCRUD/', WorkflowStageCRUD),
            ('/api/WorkflowStageListwithPagination/', WorkflowStageListwithPagination),
            ('/api/WorkflowStageSearch/', WorkflowStageSearch),
            ('/api/WorkflowStagelistwithoutpaginaton/', WorkflowStagelistwithoutpaginaton),
            ('/api/WorkflowStageFilter/', WorkflowStageFilter),
            ('/api/WorkflowStageExport/', WorkflowStageExportAPI),
            ('/api/WorkflowStageReorder/', WorkflowStageReorder),
            ('/api/WorkflowStageBulkSave/', WorkflowStageBulkSave),
            ('/api/ApprovalRuleCRUD/', ApprovalRuleCRUD),
            ('/api/ApprovalRuleListwithPagination/', ApprovalRuleListwithPagination),
            ('/api/ApprovalRuleSearch/', ApprovalRuleSearch),
            ('/api/ApprovalRulelistwithoutpaginaton/', ApprovalRulelistwithoutpaginaton),
            ('/api/ApprovalRuleFilter/', ApprovalRuleFilter),
            ('/api/ApprovalRuleExport/', ApprovalRuleExportAPI),
            ('/api/ApprovalRuleActivate/', ApprovalRuleActivate),
            ('/api/ApprovalRuleDeactivate/', ApprovalRuleDeactivate),
            ('/api/ApprovalLevelCRUD/', ApprovalLevelCRUD),
            ('/api/ApprovalLevelListwithPagination/', ApprovalLevelListwithPagination),
            ('/api/ApprovalLevelSearch/', ApprovalLevelSearch),
            ('/api/ApprovalLevellistwithoutpaginaton/', ApprovalLevellistwithoutpaginaton),
            ('/api/ApprovalLevelFilter/', ApprovalLevelFilter),
            ('/api/ApprovalLevelExport/', ApprovalLevelExportAPI),
            ('/api/ApprovalLevelReorder/', ApprovalLevelReorder),
            ('/api/ApprovalLevelBulkSave/', ApprovalLevelBulkSave),
            ('/api/WorkflowInstanceCRUD/', WorkflowInstanceCRUD),
            ('/api/WorkflowInstanceListwithPagination/', WorkflowInstanceListwithPagination),
            ('/api/WorkflowInstanceSearch/', WorkflowInstanceSearch),
            ('/api/WorkflowInstancelistwithoutpaginaton/', WorkflowInstancelistwithoutpaginaton),
            ('/api/WorkflowInstanceFilter/', WorkflowInstanceFilter),
            ('/api/WorkflowInstanceExport/', WorkflowInstanceExportAPI),
            ('/api/WorkflowInstanceStart/', WorkflowInstanceStart),
            ('/api/WorkflowInstanceCancel/', WorkflowInstanceCancel),
            ('/api/WorkflowInstanceHold/', WorkflowInstanceHold),
            ('/api/WorkflowInstanceResume/', WorkflowInstanceResume),
            ('/api/WorkflowInstanceApprove/', WorkflowInstanceApprove),
            ('/api/WorkflowInstanceReject/', WorkflowInstanceReject),
            ('/api/WorkflowInstanceRequestChanges/', WorkflowInstanceRequestChanges),
            ('/api/WorkflowInstanceReassign/', WorkflowInstanceReassign),
            ('/api/WorkflowInstanceDelegate/', WorkflowInstanceDelegate),
            ('/api/WorkflowInstanceMyPendingApprovals/', WorkflowInstanceMyPendingApprovals),
            ('/api/WorkflowInstanceMyInitiated/', WorkflowInstanceMyInitiated),
            ('/api/WorkflowInstanceStageCRUD/', WorkflowInstanceStageCRUD),
            ('/api/WorkflowInstanceStageListwithPagination/', WorkflowInstanceStageListwithPagination),
            ('/api/WorkflowInstanceStageSearch/', WorkflowInstanceStageSearch),
            ('/api/WorkflowInstanceStagelistwithoutpaginaton/', WorkflowInstanceStagelistwithoutpaginaton),
            ('/api/WorkflowInstanceStageFilter/', WorkflowInstanceStageFilter),
            ('/api/WorkflowInstanceStageExport/', WorkflowInstanceStageExportAPI),
            ('/api/WorkflowApprovalActionCRUD/', WorkflowApprovalActionCRUD),
            ('/api/WorkflowApprovalActionListwithPagination/', WorkflowApprovalActionListwithPagination),
            ('/api/WorkflowApprovalActionSearch/', WorkflowApprovalActionSearch),
            ('/api/WorkflowApprovalActionlistwithoutpaginaton/', WorkflowApprovalActionlistwithoutpaginaton),
            ('/api/WorkflowApprovalActionFilter/', WorkflowApprovalActionFilter),
            ('/api/WorkflowApprovalActionExport/', WorkflowApprovalActionExportAPI),
            ('/api/sa/notifications/WorkflowTemplateCRUD/', WorkflowTemplateCRUD),
            ('/api/sa/notifications/WorkflowInstanceListwithPagination/', WorkflowInstanceListwithPagination),
        ]
        for path, view_cls in expected_routes:
            self.assertEqual(resolve(path).func.view_class, view_cls)


class WorkflowManagementTests(TestCase):
    """End-to-end tests for Workflow Templates, Approval Rules, and Workflow Instances in sa_notifications."""

    def setUp(self):
        bh = Business_Hours.objects.create()
        self.org1 = Userorganizationmaster.objects.create(
            Organization_Name='Alpha Corp',
            Organization_Mail='alpha@example.com',
            Organization_Contact_Number=[],
            Business_Hour=bh,
        )
        self.org2 = Userorganizationmaster.objects.create(
            Organization_Name='Beta Corp',
            Organization_Mail='beta@example.com',
            Organization_Contact_Number=[],
            Business_Hour=bh,
        )
        self.superadmin = User.objects.create_user(
            username='wf_superadmin',
            email='sa@example.com',
            password='Password123',
            UserType='SuperAdmin',
            Organization_Id=self.org1.id,
            is_staff=True,
        )
        self.org1_admin = User.objects.create_user(
            username='org1_admin',
            email='org1_admin@example.com',
            password='Password123',
            UserType='Admin',
            Organization_Id=self.org1.id,
        )
        self.org2_admin = User.objects.create_user(
            username='org2_admin',
            email='org2_admin@example.com',
            password='Password123',
            UserType='Admin',
            Organization_Id=self.org2.id,
        )
        self.dept_approver = User.objects.create_user(
            username='dept_mgr',
            email='dept@example.com',
            password='Password123',
            UserType='User',
            Roll_Name='Department Manager',
            Organization_Id=self.org1.id,
        )
        self.finance_approver = User.objects.create_user(
            username='fin_mgr',
            email='fin@example.com',
            password='Password123',
            UserType='User',
            Roll_Name='Finance Manager',
            Organization_Id=self.org1.id,
        )
        self.requester = User.objects.create_user(
            username='requester_u',
            email='req@example.com',
            password='Password123',
            UserType='User',
            Organization_Id=self.org1.id,
        )
        self.client = APIClient()

    def _auth(self, user):
        self.client.force_authenticate(user=user)

    def _create_valid_template(self, org=None, code='PUR_WF', name='Purchase Approval Workflow'):
        self._auth(self.superadmin)
        org_obj = org or self.org1
        res = self.client.post(
            '/api/WorkflowTemplateCRUD/',
            {
                'Organization_Id': org_obj.id,
                'Template_Name': name,
                'Template_Code': code,
                'Business_Process': 'Procurement',
                'Workflow_Type': 'Approval Workflow',
                'Applies_To': ['Purchase Request', 'Vendor Onboarding'],
                'Effective_From': str(date.today() - timedelta(days=1)),
                'Effective_To': str(date.today() + timedelta(days=30)),
            },
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.content)
        tid = res.json()['id']
        stages_payload = {
            'WorkflowTemplate_Id': tid,
            'stages': [
                {'Stage_Name': 'Submit Request', 'Sequence_No': 1, 'Stage_Type': 'Start', 'Is_Approval_Required': False},
                {
                    'Stage_Name': 'Department Approval',
                    'Sequence_No': 2,
                    'Stage_Type': 'Approval',
                    'Is_Approval_Required': True,
                    'Assigned_User': self.dept_approver.id,
                },
                {
                    'Stage_Name': 'Finance Approval',
                    'Sequence_No': 3,
                    'Stage_Type': 'Final Approval',
                    'Is_Approval_Required': True,
                    'Assigned_Role': 'Finance Manager',
                },
                {'Stage_Name': 'Completed', 'Sequence_No': 4, 'Stage_Type': 'End', 'Is_Approval_Required': False},
            ],
        }
        bulk_res = self.client.post('/api/WorkflowStageBulkSave/', stages_payload, format='json')
        self.assertEqual(bulk_res.status_code, status.HTTP_200_OK, bulk_res.content)
        act_res = self.client.post('/api/WorkflowTemplateActivate/', {'id': tid}, format='json')
        self.assertEqual(act_res.status_code, status.HTTP_200_OK, act_res.content)
        return WorkflowTemplate.objects.get(pk=tid)

    def test_tables_exist_and_id_generators_handle_out_of_order_and_concurrency(self):
        tables = set(connection.introspection.table_names())
        for tbl in (
            'WorkflowTemplate',
            'WorkflowStage',
            'ApprovalRule',
            'ApprovalLevel',
            'WorkflowInstance',
            'WorkflowInstanceStage',
            'WorkflowApprovalAction',
        ):
            self.assertIn(tbl, tables)

        self.assertEqual(WorkflowTemplate_I(), 'WFT000000001')
        self.assertEqual(WorkflowStage_I(), 'WFS000000001')
        self.assertEqual(ApprovalRule_I(), 'APR000000001')
        self.assertEqual(ApprovalLevel_I(), 'APL000000001')
        self.assertEqual(WorkflowInstance_I(), 'WFI000000001')
        self.assertEqual(WorkflowInstanceStage_I(), 'WIS000000001')
        self.assertEqual(WorkflowApprovalAction_I(), 'WAA000000001')

        t_high = WorkflowTemplate.objects.create(
            WorkflowTemplate_Id='WFT000000010',
            Organization_Id=self.org1,
            Template_Name='High ID',
            Template_Code='HIGH_1',
            Business_Process='Procurement',
        )
        WorkflowTemplate.objects.create(
            WorkflowTemplate_Id='WFT000000002',
            Organization_Id=self.org1,
            Template_Name='Lower ID inserted later',
            Template_Code='LOW_2',
            Business_Process='Procurement',
        )
        self.assertEqual(WorkflowTemplate_I(), 'WFT000000011')

        with patch('sa_notifications.models._generate_workflow_code', return_value='WFT000000099'):
            t_coll = WorkflowTemplate.objects.create(
                WorkflowTemplate_Id=t_high.WorkflowTemplate_Id,
                Organization_Id=self.org1,
                Template_Name='Concurrent',
                Template_Code='CONC_1',
                Business_Process='Sales',
            )
        self.assertEqual(t_coll.WorkflowTemplate_Id, 'WFT000000099')

    def test_workflow_template_crud_stages_list_search_filter_export_and_isolation(self):
        self._auth(self.org1_admin)
        res = self.client.post(
            '/api/WorkflowTemplateCRUD/',
            {
                'Organization_Id': self.org1.id,
                'Template_Name': 'Procurement Flow',
                'Template_Code': 'PROC_01',
                'Business_Process': 'Procurement',
                'Workflow_Type': 'Approval Workflow',
                'Applies_To': ['Purchase Request'],
            },
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.content)
        tid = res.json()['id']

        bad_act = self.client.post('/api/WorkflowTemplateActivate/', {'id': tid}, format='json')
        self.assertEqual(bad_act.status_code, status.HTTP_400_BAD_REQUEST)

        s1 = self.client.post(
            '/api/WorkflowStageCRUD/',
            {'WorkflowTemplate_Id': tid, 'Stage_Name': 'Start', 'Sequence_No': 1, 'Stage_Type': 'Start'},
            format='json',
        )
        self.assertEqual(s1.status_code, status.HTTP_200_OK, s1.content)
        s2 = self.client.post(
            '/api/WorkflowStageCRUD/',
            {'WorkflowTemplate_Id': tid, 'Stage_Name': 'Approve', 'Sequence_No': 2, 'Stage_Type': 'Approval', 'Is_Approval_Required': True},
            format='json',
        )
        self.assertEqual(s2.status_code, status.HTTP_200_OK, s2.content)

        dup_s = self.client.post(
            '/api/WorkflowStageCRUD/',
            {'WorkflowTemplate_Id': tid, 'Stage_Name': 'Dup', 'Sequence_No': 2, 'Stage_Type': 'End'},
            format='json',
        )
        self.assertEqual(dup_s.status_code, status.HTTP_400_BAD_REQUEST)

        s3 = self.client.post(
            '/api/WorkflowStageCRUD/',
            {'WorkflowTemplate_Id': tid, 'Stage_Name': 'End', 'Sequence_No': 3, 'Stage_Type': 'End'},
            format='json',
        )
        self.assertEqual(s3.status_code, status.HTTP_200_OK)

        reorder = self.client.post(
            '/api/WorkflowStageReorder/',
            {
                'WorkflowTemplate_Id': tid,
                'stages': [
                    {'id': s1.json()['id'], 'Sequence_No': 1},
                    {'id': s3.json()['id'], 'Sequence_No': 2},
                    {'id': s2.json()['id'], 'Sequence_No': 3},
                ],
            },
            format='json',
        )
        self.assertEqual(reorder.status_code, status.HTTP_200_OK)
        self.assertEqual([st['Sequence_No'] for st in reorder.json()], [1, 2, 3])

        self.client.post(
            '/api/WorkflowStageReorder/',
            {
                'WorkflowTemplate_Id': tid,
                'stages': [
                    {'id': s1.json()['id'], 'Sequence_No': 1},
                    {'id': s2.json()['id'], 'Sequence_No': 2},
                    {'id': s3.json()['id'], 'Sequence_No': 3},
                ],
            },
            format='json',
        )
        self.assertEqual(self.client.post('/api/WorkflowTemplateActivate/', {'id': tid}, format='json').status_code, 200)

        # Standard list / search / filter / export endpoints
        self.assertEqual(self.client.get(f'/api/WorkflowTemplateCRUD/?id={tid}').status_code, 200)
        self.assertEqual(self.client.get('/api/WorkflowTemplateListwithPagination/').json()['count'], 1)
        self.assertEqual(self.client.get('/api/WorkflowTemplateSearch/?search=Procurement').json()['count'], 1)
        self.assertEqual(len(self.client.get('/api/WorkflowTemplatelistwithoutpaginaton/').json()), 1)
        self.assertEqual(
            self.client.post('/api/WorkflowTemplateFilter/', {'Template_Code': 'PROC_01', 'page': 1}, format='json').json()['count'],
            1,
        )
        exp = self.client.get('/api/WorkflowTemplateExport/')
        self.assertEqual(exp.status_code, 200)
        self.assertIn('PROC_01', exp.content.decode('utf-8'))

        # Cross-organization isolation
        self._auth(self.org2_admin)
        self.assertEqual(self.client.get(f'/api/WorkflowTemplateCRUD/?id={tid}').status_code, status.HTTP_404_NOT_FOUND)
        cross_create = self.client.post(
            '/api/WorkflowTemplateCRUD/',
            {'Organization_Id': self.org1.id, 'Template_Name': 'Hijack', 'Template_Code': 'HJ_1', 'Business_Process': 'Sales'},
            format='json',
        )
        self.assertEqual(cross_create.status_code, status.HTTP_403_FORBIDDEN)

        # Duplicate creates v2 Draft preserving v1
        self._auth(self.org1_admin)
        dup_res = self.client.post('/api/WorkflowTemplateDuplicate/', {'id': tid}, format='json')
        self.assertEqual(dup_res.status_code, status.HTTP_200_OK)
        self.assertEqual(dup_res.json()['Version'], 2)
        self.assertEqual(dup_res.json()['Status'], 'Draft')

    def test_approval_rules_conditions_and_parallel_sequential_behaviors(self):
        with self.assertRaises(ValueError):
            validate_conditions_payload([{'field': '__class__.__mro__', 'operator': 'Equals', 'value': 'x'}])
        with self.assertRaises(ValueError):
            validate_conditions_payload([{'field': 'Amount', 'operator': 'eval', 'value': '1'}])

        conds = [
            {'field': 'Amount', 'operator': 'Greater Than', 'value': 100000, 'logical_operator': 'AND'},
            {'field': 'Category', 'operator': 'Equals', 'value': 'IT Assets', 'logical_operator': 'AND'},
        ]
        validate_conditions_payload(conds)
        self.assertTrue(evaluate_conditions_payload(conds, {'Amount': 200000, 'Category': 'IT Assets'}))
        self.assertFalse(evaluate_conditions_payload(conds, {'Amount': 50000, 'Category': 'IT Assets'}))

        self._auth(self.org1_admin)
        rule_res = self.client.post(
            '/api/ApprovalRuleCRUD/',
            {
                'Organization_Id': self.org1.id,
                'Rule_Name': 'High Value IT Purchase',
                'Rule_Code': 'HV_IT_PUR',
                'Applicable_Module': 'Procurement',
                'Transaction_Type': 'Purchase Request',
                'Approval_Type': 'Sequential',
                'Conditions': conds,
                'Priority': 1,
            },
            format='json',
        )
        self.assertEqual(rule_res.status_code, status.HTTP_200_OK, rule_res.content)
        rid = rule_res.json()['id']

        self.assertEqual(self.client.post('/api/ApprovalRuleActivate/', {'id': rid}, format='json').status_code, 400)

        bad_lvl = self.client.post(
            '/api/ApprovalLevelCRUD/',
            {'ApprovalRule_Id': rid, 'Level_Name': 'Bad', 'Level_No': 1, 'Approver_Type': 'Specific User'},
            format='json',
        )
        self.assertEqual(bad_lvl.status_code, status.HTTP_400_BAD_REQUEST)

        bulk_lvl = self.client.post(
            '/api/ApprovalLevelBulkSave/',
            {
                'ApprovalRule_Id': rid,
                'levels': [
                    {
                        'Level_Name': 'Manager Approval',
                        'Level_No': 1,
                        'Approver_Type': 'Specific User',
                        'Approver_User': self.dept_approver.id,
                        'Can_Delegate': True,
                    },
                    {
                        'Level_Name': 'Finance Head Approval',
                        'Level_No': 2,
                        'Approver_Type': 'Role Based',
                        'Approver_Role': 'Finance Manager',
                    },
                ],
            },
            format='json',
        )
        self.assertEqual(bulk_lvl.status_code, status.HTTP_200_OK, bulk_lvl.content)
        self.assertEqual(self.client.post('/api/ApprovalRuleActivate/', {'id': rid}, format='json').status_code, 200)

        tmpl = self._create_valid_template(code='SEQ_TMPL')
        self._auth(self.requester)
        start_res = self.client.post(
            '/api/WorkflowInstanceStart/',
            {
                'WorkflowTemplate_Id': tmpl.id,
                'Organization_Id': self.org1.id,
                'ApprovalRule_Id': rid,
                'Source_Module': 'Procurement',
                'Source_Record_Id': 'PR-000123',
                'Transaction_Type': 'Purchase Request',
                'Context_Data': {'Amount': 200000, 'Category': 'IT Assets'},
            },
            format='json',
        )
        self.assertEqual(start_res.status_code, status.HTTP_200_OK, start_res.content)
        inst_id = start_res.json()['id']

        self._auth(self.finance_approver)
        early = self.client.post('/api/WorkflowInstanceApprove/', {'id': inst_id, 'remarks': 'Early'}, format='json')
        self.assertEqual(early.status_code, status.HTTP_403_FORBIDDEN)

        self._auth(self.dept_approver)
        a1 = self.client.post('/api/WorkflowInstanceApprove/', {'id': inst_id, 'remarks': 'Mgr ok'}, format='json')
        self.assertEqual(a1.status_code, status.HTTP_200_OK)
        self.assertEqual(a1.json()['Workflow_Status'], 'In Progress')

        self._auth(self.finance_approver)
        a2 = self.client.post('/api/WorkflowInstanceApprove/', {'id': inst_id, 'remarks': 'Fin L2 ok'}, format='json')
        self.assertEqual(a2.status_code, status.HTTP_200_OK)
        self.assertEqual(a2.json()['Current_Stage_No'], 3)

        a3 = self.client.post('/api/WorkflowInstanceApprove/', {'id': inst_id, 'remarks': 'Final ok'}, format='json')
        self.assertEqual(a3.status_code, status.HTTP_200_OK)
        self.assertEqual(a3.json()['Workflow_Status'], 'Approved')
        self.assertIsNotNone(a3.json()['Completed_Date'])

        dup_app = self.client.post('/api/WorkflowInstanceApprove/', {'id': inst_id, 'remarks': 'Again'}, format='json')
        self.assertEqual(dup_app.status_code, status.HTTP_400_BAD_REQUEST)

        self._auth(self.org1_admin)
        p_any_rule = ApprovalRule.objects.create(
            Organization_Id=self.org1,
            Rule_Name='Parallel Any Rule',
            Rule_Code='PAR_ANY',
            Applicable_Module='Procurement',
            Transaction_Type='Purchase Request',
            Approval_Type='Parallel Any',
            Status='Active',
        )
        ApprovalLevel.objects.create(
            ApprovalRule_Id=p_any_rule, Level_Name='L1', Level_No=1, Approver_Type='Specific User', Approver_User=self.dept_approver
        )
        ApprovalLevel.objects.create(
            ApprovalRule_Id=p_any_rule, Level_Name='L2', Level_No=2, Approver_Type='Specific User', Approver_User=self.finance_approver
        )
        self._auth(self.requester)
        any_start = self.client.post(
            '/api/WorkflowInstanceStart/',
            {
                'WorkflowTemplate_Id': tmpl.id,
                'Organization_Id': self.org1.id,
                'ApprovalRule_Id': p_any_rule.id,
                'Source_Module': 'Procurement',
                'Source_Record_Id': 'PR-PAR-ANY',
            },
            format='json',
        )
        self.assertEqual(any_start.status_code, status.HTTP_200_OK)
        any_id = any_start.json()['id']
        self._auth(self.finance_approver)
        any_app = self.client.post('/api/WorkflowInstanceApprove/', {'id': any_id, 'remarks': 'Any ok'}, format='json')
        self.assertEqual(any_app.status_code, status.HTTP_200_OK)
        self.assertEqual(any_app.json()['Current_Stage_No'], 3)

        self._auth(self.org1_admin)
        p_all_rule = ApprovalRule.objects.create(
            Organization_Id=self.org1,
            Rule_Name='Parallel All Rule',
            Rule_Code='PAR_ALL',
            Applicable_Module='Procurement',
            Transaction_Type='Purchase Request',
            Approval_Type='Parallel All',
            Status='Active',
        )
        ApprovalLevel.objects.create(
            ApprovalRule_Id=p_all_rule, Level_Name='L1', Level_No=1, Approver_Type='Specific User', Approver_User=self.dept_approver
        )
        ApprovalLevel.objects.create(
            ApprovalRule_Id=p_all_rule, Level_Name='L2', Level_No=2, Approver_Type='Specific User', Approver_User=self.finance_approver
        )
        self._auth(self.requester)
        all_start = self.client.post(
            '/api/WorkflowInstanceStart/',
            {
                'WorkflowTemplate_Id': tmpl.id,
                'Organization_Id': self.org1.id,
                'ApprovalRule_Id': p_all_rule.id,
                'Source_Module': 'Procurement',
                'Source_Record_Id': 'PR-PAR-ALL',
            },
            format='json',
        )
        all_id = all_start.json()['id']
        self._auth(self.dept_approver)
        self.assertEqual(self.client.post('/api/WorkflowInstanceApprove/', {'id': all_id}, format='json').json()['Current_Stage_No'], 2)
        self.assertEqual(self.client.post('/api/WorkflowInstanceApprove/', {'id': all_id}, format='json').status_code, 400)
        self._auth(self.finance_approver)
        all_app2 = self.client.post('/api/WorkflowInstanceApprove/', {'id': all_id}, format='json')
        self.assertEqual(all_app2.status_code, 200)
        self.assertEqual(all_app2.json()['Current_Stage_No'], 3)

    def test_workflow_instance_reject_changes_hold_resume_history_and_protections(self):
        tmpl = self._create_valid_template(code='EXEC_TMPL')

        self._auth(self.requester)
        bad_src = self.client.post(
            '/api/WorkflowInstanceStart/',
            {
                'WorkflowTemplate_Id': tmpl.id,
                'Organization_Id': self.org1.id,
                'Source_Module': 'Procurement',
                'Source_Record_Id': '1',
                'Source_Model': 'auth.User',
            },
            format='json',
        )
        self.assertEqual(bad_src.status_code, status.HTTP_400_BAD_REQUEST)

        start_res = self.client.post(
            '/api/WorkflowInstanceStart/',
            {
                'WorkflowTemplate_Id': tmpl.id,
                'Organization_Id': self.org1.id,
                'Source_Module': 'Procurement',
                'Source_Record_Id': 'PR-999',
            },
            format='json',
        )
        self.assertEqual(start_res.status_code, status.HTTP_200_OK)
        inst_id = start_res.json()['id']

        dup_start = self.client.post(
            '/api/WorkflowInstanceStart/',
            {
                'WorkflowTemplate_Id': tmpl.id,
                'Organization_Id': self.org1.id,
                'Source_Module': 'Procurement',
                'Source_Record_Id': 'PR-999',
            },
            format='json',
        )
        self.assertEqual(dup_start.status_code, status.HTTP_400_BAD_REQUEST)

        self._auth(self.org1_admin)
        edit_active = self.client.patch(
            '/api/WorkflowTemplateCRUD/',
            {'id': tmpl.id, 'Description': 'Mutated while running'},
            format='json',
        )
        self.assertEqual(edit_active.status_code, status.HTTP_400_BAD_REQUEST)

        self._auth(self.dept_approver)
        pending = self.client.get('/api/WorkflowInstanceMyPendingApprovals/')
        self.assertEqual(pending.status_code, status.HTTP_200_OK)
        self.assertEqual(pending.json()['count'], 1)

        self._auth(self.requester)
        unauth_rej = self.client.post('/api/WorkflowInstanceReject/', {'id': inst_id, 'remarks': 'No'}, format='json')
        self.assertEqual(unauth_rej.status_code, status.HTTP_403_FORBIDDEN)

        self._auth(self.dept_approver)
        chg_res = self.client.post(
            '/api/WorkflowInstanceRequestChanges/',
            {'id': inst_id, 'remarks': 'Attach vendor quote'},
            format='json',
        )
        self.assertEqual(chg_res.status_code, status.HTTP_200_OK)
        self.assertEqual(chg_res.json()['Workflow_Status'], 'On Hold')

        res_res = self.client.post('/api/WorkflowInstanceResume/', {'id': inst_id, 'remarks': 'Quote attached'}, format='json')
        self.assertEqual(res_res.status_code, status.HTTP_200_OK)
        self.assertEqual(res_res.json()['Workflow_Status'], 'In Progress')

        no_rem = self.client.post('/api/WorkflowInstanceReject/', {'id': inst_id}, format='json')
        self.assertEqual(no_rem.status_code, status.HTTP_400_BAD_REQUEST)
        rej = self.client.post('/api/WorkflowInstanceReject/', {'id': inst_id, 'remarks': 'Over budget'}, format='json')
        self.assertEqual(rej.status_code, status.HTTP_200_OK)
        self.assertEqual(rej.json()['Workflow_Status'], 'Rejected')
        self.assertIsNotNone(rej.json()['Rejected_Date'])

        hist = self.client.get(f'/api/WorkflowApprovalActionlistwithoutpaginaton/?WorkflowInstance_Id={inst_id}')
        self.assertEqual(hist.status_code, status.HTTP_200_OK)
        self.assertEqual([h['Action_Type'] for h in hist.json()][::-1], ['Changes Requested', 'Rejected'])

        direct_patch = self.client.patch(
            '/api/WorkflowInstanceCRUD/',
            {'id': inst_id, 'Workflow_Status': 'Approved'},
            format='json',
        )
        self.assertEqual(direct_patch.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        action_del = self.client.delete(f'/api/WorkflowApprovalActionCRUD/?id={hist.json()[0]["id"]}')
        self.assertEqual(action_del.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

        self._auth(self.requester)
        mine = self.client.get('/api/WorkflowInstanceMyInitiated/')
        self.assertEqual(mine.status_code, status.HTTP_200_OK)
        self.assertEqual(mine.json()['count'], 1)
        alias = self.client.get('/api/sa/notifications/WorkflowInstanceListwithPagination/')
        self.assertEqual(alias.status_code, status.HTTP_200_OK)
