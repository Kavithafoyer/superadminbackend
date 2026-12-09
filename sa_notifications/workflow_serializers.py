from rest_framework import serializers

from sa_notifications.models import (
    ApprovalLevel,
    ApprovalRule,
    WorkflowApprovalAction,
    WorkflowInstance,
    WorkflowInstanceStage,
    WorkflowStage,
    WorkflowTemplate,
)


class WorkflowTemplateSerializer(serializers.ModelSerializer):

    class Meta:
        model = WorkflowTemplate
        fields = '__all__'


class WorkflowTemplateSerializers(serializers.ModelSerializer):

    class Meta:
        model = WorkflowTemplate
        fields = '__all__'
        depth = 1


class WorkflowStageSerializer(serializers.ModelSerializer):

    class Meta:
        model = WorkflowStage
        fields = '__all__'


class WorkflowStageSerializers(serializers.ModelSerializer):

    class Meta:
        model = WorkflowStage
        fields = '__all__'
        depth = 1


class ApprovalRuleSerializer(serializers.ModelSerializer):

    class Meta:
        model = ApprovalRule
        fields = '__all__'


class ApprovalRuleSerializers(serializers.ModelSerializer):

    class Meta:
        model = ApprovalRule
        fields = '__all__'
        depth = 1


class ApprovalLevelSerializer(serializers.ModelSerializer):

    class Meta:
        model = ApprovalLevel
        fields = '__all__'


class ApprovalLevelSerializers(serializers.ModelSerializer):

    class Meta:
        model = ApprovalLevel
        fields = '__all__'
        depth = 1


class WorkflowInstanceSerializer(serializers.ModelSerializer):

    class Meta:
        model = WorkflowInstance
        fields = '__all__'


class WorkflowInstanceSerializers(serializers.ModelSerializer):

    class Meta:
        model = WorkflowInstance
        fields = '__all__'
        depth = 1


class WorkflowInstanceStageSerializer(serializers.ModelSerializer):

    class Meta:
        model = WorkflowInstanceStage
        fields = '__all__'


class WorkflowInstanceStageSerializers(serializers.ModelSerializer):

    class Meta:
        model = WorkflowInstanceStage
        fields = '__all__'
        depth = 1


class WorkflowApprovalActionSerializer(serializers.ModelSerializer):

    class Meta:
        model = WorkflowApprovalAction
        fields = '__all__'


class WorkflowApprovalActionSerializers(serializers.ModelSerializer):

    class Meta:
        model = WorkflowApprovalAction
        fields = '__all__'
        depth = 1
