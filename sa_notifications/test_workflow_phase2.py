from datetime import datetime, timezone as dt_tz
from types import SimpleNamespace
from unittest.mock import MagicMock

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import SimpleTestCase, TestCase
from django.urls import resolve
from rest_framework.test import APIClient

from CRMUserAdmin.models import Business_Hours, Userorganizationmaster
from sa_notifications.models import (
    AssignmentRule,
    AssignmentRule_I,
    AutoTaskRule,
    AutoTaskRule_I,
    SLABusinessHours,
    SLABusinessHours_I,
    SLAEscalationLevel,
    SLAEscalationLevel_I,
    SLAHoliday,
    SLAHoliday_I,
    SLAPolicy,
    SLAPolicy_I,
    SLARule,
    SLARule_I,
    TaskDefault,
    TaskDefault_I,
    WorkflowDefault,
    WorkflowDefault_I,
    WorkflowStage,
    WorkflowTemplate,
)
from sa_notifications.workflow_engine import compute_sla_deadlines
from sa_notifications.serializers import (
    AssignmentRuleSerializer,
    AssignmentRuleSerializers,
    AutoTaskRuleSerializer,
    AutoTaskRuleSerializers,
    SLABusinessHoursSerializer,
    SLABusinessHoursSerializers,
    SLAEscalationLevelSerializer,
    SLAEscalationLevelSerializers,
    SLAHolidaySerializer,
    SLAHolidaySerializers,
    SLAPolicySerializer,
    SLAPolicySerializers,
    SLARuleSerializer,
    SLARuleSerializers,
    TaskDefaultSerializer,
    TaskDefaultSerializers,
    WorkflowDefaultSerializer,
    WorkflowDefaultSerializers,
)
from sa_notifications.views import (
    AssignmentRuleCRUD,
    AssignmentRuleExportAPI,
    AssignmentRuleFilter,
    AssignmentRuleListwithPagination,
    AssignmentRuleResolve,
    AssignmentRuleSearch,
    AssignmentRulelistwithoutpaginaton,
    AutoTaskRuleCRUD,
    AutoTaskRuleExportAPI,
    AutoTaskRuleFilter,
    AutoTaskRuleListwithPagination,
    AutoTaskRuleSearch,
    AutoTaskRulelistwithoutpaginaton,
    NotificationWorkflowSaveAPI,
    SLABusinessHoursCRUD,
    SLABusinessHoursExportAPI,
    SLABusinessHoursFilter,
    SLABusinessHoursListwithPagination,
    SLABusinessHoursSearch,
    SLABusinessHourslistwithoutpaginaton,
    SLAEscalationBulkSave,
    SLAEscalationEvaluate,
    SLAEscalationLevelCRUD,
    SLAEscalationLevelExportAPI,
    SLAEscalationLevelFilter,
    SLAEscalationLevelListwithPagination,
    SLAEscalationLevelSearch,
    SLAEscalationLevellistwithoutpaginaton,
    SLAHolidayCRUD,
    SLAHolidayExportAPI,
    SLAHolidayFilter,
    SLAHolidayListwithPagination,
    SLAHolidaySearch,
    SLAHolidaylistwithoutpaginaton,
    SLAPolicyCRUD,
    SLAPolicyExportAPI,
    SLAPolicyFilter,
    SLAPolicyListwithPagination,
    SLAPolicySearch,
    SLAPolicylistwithoutpaginaton,
    SLAPriorityMatrixAPI,
    SLARuleCRUD,
    SLARuleEvaluate,
    SLARuleExportAPI,
    SLARuleFilter,
    SLARuleListwithPagination,
    SLARuleSearch,
    SLARulelistwithoutpaginaton,
    TaskDefaultCRUD,
    TaskDefaultExportAPI,
    TaskDefaultFilter,
    TaskDefaultListwithPagination,
    TaskDefaultSearch,
    TaskDefaultlistwithoutpaginaton,
    WorkflowDefaultCRUD,
    WorkflowDefaultExportAPI,
    WorkflowDefaultFilter,
    WorkflowDefaultListwithPagination,
    WorkflowDefaultPublish,
    WorkflowDefaultResolve,
    WorkflowDefaultSearch,
    WorkflowDefaultlistwithoutpaginaton,
    WorkflowInstancePhase2Start,
)


class WorkflowPhase2UnitTests(SimpleTestCase):
    """Schema, serializer pair, routing, and SLA deadline unit tests (pre-migration)."""

    def test_phase2_models_tables_and_standard_fields(self):
        expected = [
            (SLAPolicy, 'SLAPolicy', 'SLAPolicy_Id', SLAPolicy_I),
            (SLAEscalationLevel, 'SLAEscalationLevel', 'SLAEscalationLevel_Id', SLAEscalationLevel_I),
            (WorkflowDefault, 'WorkflowDefault', 'WorkflowDefault_Id', WorkflowDefault_I),
            (TaskDefault, 'TaskDefault', 'TaskDefault_Id', TaskDefault_I),
            (AutoTaskRule, 'AutoTaskRule', 'AutoTaskRule_Id', AutoTaskRule_I),
            (AssignmentRule, 'AssignmentRule', 'AssignmentRule_Id', AssignmentRule_I),
        ]
        for model_cls, table_name, id_field, gen_fn in expected:
            self.assertEqual(model_cls._meta.db_table, table_name)
            self.assertEqual(model_cls._meta.get_field(id_field).default, gen_fn)
            for std_field in ('Organization_Id', 'Is_Active', 'Is_Deleted', 'Created_By', 'Created_Date', 'Updated_By', 'Updated_Date'):
                self.assertIsNotNone(model_cls._meta.get_field(std_field))

    def test_phase2_serializer_pair_conventions(self):
        pairs = [
            (SLAPolicySerializer, SLAPolicySerializers, SLAPolicy),
            (SLAEscalationLevelSerializer, SLAEscalationLevelSerializers, SLAEscalationLevel),
            (WorkflowDefaultSerializer, WorkflowDefaultSerializers, WorkflowDefault),
            (TaskDefaultSerializer, TaskDefaultSerializers, TaskDefault),
            (AutoTaskRuleSerializer, AutoTaskRuleSerializers, AutoTaskRule),
            (AssignmentRuleSerializer, AssignmentRuleSerializers, AssignmentRule),
        ]
        for ser_cls, depth_ser_cls, model_cls in pairs:
            self.assertEqual(ser_cls.Meta.model, model_cls)
            self.assertEqual(ser_cls.Meta.fields, '__all__')
            self.assertIsNone(getattr(ser_cls.Meta, 'depth', None))
            self.assertEqual(depth_ser_cls.Meta.model, model_cls)
            self.assertEqual(depth_ser_cls.Meta.fields, '__all__')
            self.assertEqual(depth_ser_cls.Meta.depth, 1)

    def test_all_phase2_urls_resolve_properly(self):
        routes = [
            ('/api/WorkflowDefaultCRUD/', WorkflowDefaultCRUD),
            ('/api/WorkflowDefaultListwithPagination/', WorkflowDefaultListwithPagination),
            ('/api/WorkflowDefaultSearch/', WorkflowDefaultSearch),
            ('/api/WorkflowDefaultlistwithoutpaginaton/', WorkflowDefaultlistwithoutpaginaton),
            ('/api/WorkflowDefaultFilter/', WorkflowDefaultFilter),
            ('/api/WorkflowDefaultExport/', WorkflowDefaultExportAPI),
            ('/api/WorkflowDefaultPublish/', WorkflowDefaultPublish),
            ('/api/WorkflowDefaultResolve/', WorkflowDefaultResolve),
            ('/api/TaskDefaultCRUD/', TaskDefaultCRUD),
            ('/api/TaskDefaultListwithPagination/', TaskDefaultListwithPagination),
            ('/api/TaskDefaultSearch/', TaskDefaultSearch),
            ('/api/TaskDefaultlistwithoutpaginaton/', TaskDefaultlistwithoutpaginaton),
            ('/api/TaskDefaultFilter/', TaskDefaultFilter),
            ('/api/TaskDefaultExport/', TaskDefaultExportAPI),
            ('/api/AutoTaskRuleCRUD/', AutoTaskRuleCRUD),
            ('/api/AutoTaskRuleListwithPagination/', AutoTaskRuleListwithPagination),
            ('/api/AutoTaskRuleSearch/', AutoTaskRuleSearch),
            ('/api/AutoTaskRulelistwithoutpaginaton/', AutoTaskRulelistwithoutpaginaton),
            ('/api/AutoTaskRuleFilter/', AutoTaskRuleFilter),
            ('/api/AutoTaskRuleExport/', AutoTaskRuleExportAPI),
            ('/api/AssignmentRuleCRUD/', AssignmentRuleCRUD),
            ('/api/AssignmentRuleListwithPagination/', AssignmentRuleListwithPagination),
            ('/api/AssignmentRuleSearch/', AssignmentRuleSearch),
            ('/api/AssignmentRulelistwithoutpaginaton/', AssignmentRulelistwithoutpaginaton),
            ('/api/AssignmentRuleFilter/', AssignmentRuleFilter),
            ('/api/AssignmentRuleExport/', AssignmentRuleExportAPI),
            ('/api/AssignmentRuleResolve/', AssignmentRuleResolve),
            ('/api/SLAPolicyCRUD/', SLAPolicyCRUD),
            ('/api/SLAPolicyListwithPagination/', SLAPolicyListwithPagination),
            ('/api/SLAPolicySearch/', SLAPolicySearch),
            ('/api/SLAPolicylistwithoutpaginaton/', SLAPolicylistwithoutpaginaton),
            ('/api/SLAPolicyFilter/', SLAPolicyFilter),
            ('/api/SLAPolicyExport/', SLAPolicyExportAPI),
            ('/api/SLAEscalationLevelCRUD/', SLAEscalationLevelCRUD),
            ('/api/SLAEscalationLevelListwithPagination/', SLAEscalationLevelListwithPagination),
            ('/api/SLAEscalationLevelSearch/', SLAEscalationLevelSearch),
            ('/api/SLAEscalationLevellistwithoutpaginaton/', SLAEscalationLevellistwithoutpaginaton),
            ('/api/SLAEscalationLevelFilter/', SLAEscalationLevelFilter),
            ('/api/SLAEscalationLevelExport/', SLAEscalationLevelExportAPI),
            ('/api/SLAEscalationBulkSave/', SLAEscalationBulkSave),
            ('/api/SLAEscalationEvaluate/', SLAEscalationEvaluate),
            ('/api/WorkflowInstancePhase2Start/', WorkflowInstancePhase2Start),
            ('/api/sa/notifications/WorkflowDefaultCRUD/', WorkflowDefaultCRUD),
            ('/api/sa/notifications/SLAPolicyCRUD/', SLAPolicyCRUD),
            ('/api/NotificationWorkflowSave/', NotificationWorkflowSaveAPI),
            ('/api/sa/notifications/NotificationWorkflowSave/', NotificationWorkflowSaveAPI),
            ('/api/SLABusinessHoursCRUD/', SLABusinessHoursCRUD),
            ('/api/SLABusinessHoursListwithPagination/', SLABusinessHoursListwithPagination),
            ('/api/SLABusinessHoursSearch/', SLABusinessHoursSearch),
            ('/api/SLABusinessHourslistwithoutpaginaton/', SLABusinessHourslistwithoutpaginaton),
            ('/api/SLABusinessHoursFilter/', SLABusinessHoursFilter),
            ('/api/SLABusinessHoursExport/', SLABusinessHoursExportAPI),
            ('/api/SLAHolidayCRUD/', SLAHolidayCRUD),
            ('/api/SLAHolidayListwithPagination/', SLAHolidayListwithPagination),
            ('/api/SLAHolidaySearch/', SLAHolidaySearch),
            ('/api/SLAHolidaylistwithoutpaginaton/', SLAHolidaylistwithoutpaginaton),
            ('/api/SLAHolidayFilter/', SLAHolidayFilter),
            ('/api/SLAHolidayExport/', SLAHolidayExportAPI),
            ('/api/SLARuleCRUD/', SLARuleCRUD),
            ('/api/SLARuleListwithPagination/', SLARuleListwithPagination),
            ('/api/SLARuleSearch/', SLARuleSearch),
            ('/api/SLARulelistwithoutpaginaton/', SLARulelistwithoutpaginaton),
            ('/api/SLARuleFilter/', SLARuleFilter),
            ('/api/SLARuleExport/', SLARuleExportAPI),
            ('/api/SLARuleEvaluate/', SLARuleEvaluate),
            ('/api/SLAPriorityMatrix/', SLAPriorityMatrixAPI),
        ]
        for url_path, view_cls in routes:
            self.assertEqual(resolve(url_path).func.view_class, view_cls)

    def test_compute_sla_deadlines_calculation(self):
        escalation_mgr = MagicMock()
        escalation_mgr.filter.return_value.order_by.return_value = []
        policy = SimpleNamespace(
            id=1,
            SLAPolicy_Id='SLA000000001',
            Policy_Name='Support SLA',
            Response_Time=30,
            Response_Unit='Minutes',
            Resolution_Time=4,
            Resolution_Unit='Hours',
            Notify_Before_Breach=True,
            Warning_Minutes=15,
            escalation_levels=escalation_mgr,
        )

        start = datetime(2026, 12, 10, 9, 0, 0, tzinfo=dt_tz.utc)
        res = compute_sla_deadlines(policy, start_dt=start)
        self.assertEqual(res['response_due'], '2026-12-10T09:30:00+00:00')
        self.assertEqual(res['resolution_due'], '2026-12-10T13:00:00+00:00')
        self.assertEqual(res['warning_at'], '2026-12-10T12:45:00+00:00')


class WorkflowPhase2DBTests(TestCase):
    """PostgreSQL migration & end-to-end API tests for Phase 2 workflow automation models."""

    def setUp(self):
        user_model = get_user_model()
        bh = Business_Hours.objects.create()
        self.org = Userorganizationmaster.objects.create(
            Organization_Name='Phase 2 Org',
            Organization_Mail='phase2@example.com',
            Organization_Contact_Number=[],
            Business_Hour=bh,
        )
        self.admin = user_model.objects.create_user(
            username='p2_admin',
            email='p2_admin@example.com',
            password='Password123',
            UserType='SuperAdmin',
            Organization_Id=self.org.id,
            is_staff=True,
        )
        self.u1 = user_model.objects.create_user(
            username='p2_u1', email='u1@example.com', password='Password123', Organization_Id=self.org.id
        )
        self.u2 = user_model.objects.create_user(
            username='p2_u2', email='u2@example.com', password='Password123', Organization_Id=self.org.id
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.admin)

    def test_phase2_tables_crud_round_robin_sla_and_orchestrated_start(self):
        tables = set(connection.introspection.table_names())
        for tbl in ('SLAPolicy', 'SLAEscalationLevel', 'WorkflowDefault', 'TaskDefault', 'AutoTaskRule', 'AssignmentRule'):
            self.assertIn(tbl, tables)

        # 1. Create SLA Policy + Escalation Matrix
        sla_res = self.client.post(
            '/api/SLAPolicyCRUD/',
            {
                'Organization_Id': self.org.id,
                'Policy_Name': 'Approval Turnaround',
                'Module': 'Workflow',
                'Priority': 'High',
                'Response_Time': 30,
                'Response_Unit': 'Minutes',
                'Resolution_Time': 4,
                'Resolution_Unit': 'Hours',
            },
            format='json',
        )
        self.assertEqual(sla_res.status_code, 200, sla_res.content)
        sla_id = sla_res.json()['id']

        esc_res = self.client.post(
            '/api/SLAEscalationBulkSave/',
            {
                'SLAPolicy_Id': sla_id,
                'levels': [
                    {'Level_No': 1, 'Level_Code': 'L1', 'Escalate_To_Role': 'Team Lead', 'After_Breach_Value': 15, 'After_Breach_Unit': 'Minutes'},
                    {'Level_No': 2, 'Level_Code': 'L2', 'Escalate_To_Role': 'Department Head', 'After_Breach_Value': 30, 'After_Breach_Unit': 'Minutes'},
                ],
            },
            format='json',
        )
        self.assertEqual(esc_res.status_code, 200, esc_res.content)
        self.assertEqual(len(esc_res.json()), 2)

        # 2. Create TaskDefault & AutoTaskRule
        td_res = self.client.post(
            '/api/TaskDefaultCRUD/',
            {
                'Organization_Id': self.org.id,
                'Task_Type': 'Approval Task',
                'Module': 'Workflow',
                'Default_Owner_Role': 'Approver',
                'Default_Priority': 'High',
                'Default_Due_In': 3,
                'Due_Unit': 'Days',
                'SLA_Policy_Id': sla_id,
            },
            format='json',
        )
        self.assertEqual(td_res.status_code, 200, td_res.content)
        atr_res = self.client.post(
            '/api/AutoTaskRuleCRUD/',
            {
                'Organization_Id': self.org.id,
                'Rule_Name': 'Auto Review Task',
                'Trigger_Event': 'Approval Initiated',
                'TaskDefault_Id': td_res.json()['id'],
                'Task_To_Create': 'Approval Task',
            },
            format='json',
        )
        self.assertEqual(atr_res.status_code, 200, atr_res.content)

        # 3. AssignmentRule Round Robin rotation
        ar_res = self.client.post(
            '/api/AssignmentRuleCRUD/',
            {
                'Organization_Id': self.org.id,
                'Rule_Name': 'Procurement Round Robin',
                'Applies_To': 'Purchase Request',
                'Assignment_Type': 'Round Robin',
                'Assignee_Users': [self.u1.id, self.u2.id],
                'Criteria': [{'field': 'Category', 'operator': 'Equals', 'value': 'IT Assets'}],
            },
            format='json',
        )
        self.assertEqual(ar_res.status_code, 200, ar_res.content)

        r1 = self.client.post('/api/AssignmentRuleResolve/', {'Organization_Id': self.org.id, 'Applies_To': 'Purchase Request', 'Context_Data': {'Category': 'IT Assets'}}, format='json')
        r2 = self.client.post('/api/AssignmentRuleResolve/', {'Organization_Id': self.org.id, 'Applies_To': 'Purchase Request', 'Context_Data': {'Category': 'IT Assets'}}, format='json')
        self.assertEqual(r1.json()['assigned_user_id'], self.u1.id)
        self.assertEqual(r2.json()['assigned_user_id'], self.u2.id)

        # 4. Create Active WorkflowTemplate + Publish WorkflowDefault + Orchestrated Phase 2 Start
        tmpl = WorkflowTemplate.objects.create(
            Organization_Id=self.org,
            Template_Name='Default Fallback Flow',
            Template_Code='DEF_FB',
            Business_Process='Procurement',
            Status='Active',
        )
        WorkflowStage.objects.create(WorkflowTemplate_Id=tmpl, Stage_Name='Start', Sequence_No=1, Stage_Type='Start')
        WorkflowStage.objects.create(WorkflowTemplate_Id=tmpl, Stage_Name='Approval', Sequence_No=2, Stage_Type='Approval', Is_Approval_Required=True)
        WorkflowStage.objects.create(WorkflowTemplate_Id=tmpl, Stage_Name='End', Sequence_No=3, Stage_Type='End')

        wd_res = self.client.post(
            '/api/WorkflowDefaultCRUD/',
            {
                'Organization_Id': self.org.id,
                'Default_Workflow_Id': tmpl.id,
                'Fallback_Template_Id': tmpl.id,
                'Default_SLA_Id': sla_id,
                'Approval_Mode': 'Sequential',
            },
            format='json',
        )
        self.assertEqual(wd_res.status_code, 200, wd_res.content)
        self.assertEqual(self.client.post('/api/WorkflowDefaultPublish/', {'id': wd_res.json()['id']}, format='json').json()['Status'], 'Published')

        start_res = self.client.post(
            '/api/WorkflowInstancePhase2Start/',
            {
                'Organization_Id': self.org.id,
                'Source_Module': 'Procurement',
                'Source_Record_Id': 'PR-PHASE2-01',
                'Transaction_Type': 'Purchase Request',
                'Context_Data': {'Category': 'IT Assets'},
            },
            format='json',
        )
        self.assertEqual(start_res.status_code, 200, start_res.content)
        inst_id = start_res.json()['id']
        stages = self.client.get(f'/api/WorkflowInstanceStagelistwithoutpaginaton/?WorkflowInstance_Id={inst_id}').json()
        active_stage = next(s for s in stages if s['Stage_Status'] == 'In Progress')
        self.assertEqual(active_stage['Assigned_To'], self.u1.id)
        self.assertIsNotNone(active_stage['Due_Date'])

