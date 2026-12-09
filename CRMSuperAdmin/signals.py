import logging
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Callable

from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from CRMSuperAdmin.models import (
    ActivationQueueRequest,
    KnowledgeBaseApproval,
    KnowledgeBaseArticle,
    ActivationRecord,
    AddonCategory,
    AddonDiscountCoupon,
    AddonMaster,
    AddonPriceHistory,
    AddonPriceTemplate,
    AddonPricing,
    AddonProductCompatibility,
    AddonTieredPricing,
    Payments,
    Plan,
    PlanFeature,
    PlanLimit,
    ProductCategory,
    ProductConfiguration,
    ProductEdition,
    ProductFeature,
    ProductMaster,
    ProductPriceHistory,
    ProductPricing,
    PurchaseActivation,
    PurchasePaymentTransaction,
    TrialConfiguration,
)
from sa_notifications.models import (
    NotificationEvent,
    NotificationRecipient,
    NotificationTemplate,
    NotificationWorkflow,
)
from sa_notifications.publishers import EventPublisher
from sa_notifications.signals import approval_decision_recorded

logger = logging.getLogger(__name__)

# Purchase, Activation & Payment event codes
PURCHASE_CREATED_EVENT = 'PURCHASE_CREATED'
ACTIVATION_CREATED_EVENT = 'ACTIVATION_CREATED'
ACTIVATION_QUEUE_CREATED_EVENT = 'ACTIVATION_QUEUE_CREATED'
PAYMENT_CREATED_EVENT = 'PAYMENT_CREATED'

# Product Management event codes
PRODUCT_CATEGORY_CREATED_EVENT = 'PRODUCT_CATEGORY_CREATED'
PRODUCT_CREATED_EVENT = 'PRODUCT_CREATED'
PRODUCT_EDITION_CREATED_EVENT = 'PRODUCT_EDITION_CREATED'
PLAN_CREATED_EVENT = 'PLAN_CREATED'
PRODUCT_FEATURE_CREATED_EVENT = 'PRODUCT_FEATURE_CREATED'
PLAN_FEATURE_CREATED_EVENT = 'PLAN_FEATURE_CREATED'
PLAN_LIMIT_CREATED_EVENT = 'PLAN_LIMIT_CREATED'
PRODUCT_CONFIGURATION_CREATED_EVENT = 'PRODUCT_CONFIGURATION_CREATED'
PRODUCT_CONFIGURATION_UPDATED_EVENT = 'PRODUCT_CONFIGURATION_UPDATED'
PRODUCT_PRICING_CREATED_EVENT = 'PRODUCT_PRICING_CREATED'
PRODUCT_PRICE_CHANGED_EVENT = 'PRODUCT_PRICE_CHANGED'
TRIAL_CONFIGURATION_CREATED_EVENT = 'TRIAL_CONFIGURATION_CREATED'

# Addon Management event codes
ADDON_CATEGORY_CREATED_EVENT = 'ADDON_CATEGORY_CREATED'
ADDON_CREATED_EVENT = 'ADDON_CREATED'
ADDON_COMPATIBILITY_CREATED_EVENT = 'ADDON_COMPATIBILITY_CREATED'
ADDON_PRICE_TEMPLATE_CREATED_EVENT = 'ADDON_PRICE_TEMPLATE_CREATED'
ADDON_PRICING_CREATED_EVENT = 'ADDON_PRICING_CREATED'
ADDON_TIERED_PRICING_CREATED_EVENT = 'ADDON_TIERED_PRICING_CREATED'
ADDON_PRICE_CHANGED_EVENT = 'ADDON_PRICE_CHANGED'
ADDON_COUPON_CREATED_EVENT = 'ADDON_COUPON_CREATED'


@dataclass(frozen=True)
class EventSpec:
    model_cls: type
    domain: str  # 'purchase' | 'product' | 'addon'
    event_code: str
    event_name: str
    workflow_name: str
    subject: str
    body_template: str
    extra_builder: Callable
    trigger_on: str = 'created'  # 'created' | 'updated'
    actor_attr: str = 'Created_By_id'
    guard: Callable | None = None


def _rel_attr(instance, fk_attr, field_name, default=''):
    """Safely read a field from an optional ForeignKey without hitting DB when fk_id is None."""
    if not getattr(instance, f'{fk_attr}_id', None):
        return default
    rel = getattr(instance, fk_attr, None)
    return (getattr(rel, field_name, None) or default) if rel else default


def _purchase_extra(obj):
    return {
        'reference_code': obj.Purchase_Id or '',
        'customer_name': obj.Customer_Name or '',
        'product_name': obj.Product_Name or '',
        'plan_edition_name': obj.Plan_Edition_Name or '',
        'amount': float(obj.Amount or 0),
        'currency': obj.Currency or 'INR',
        'payment_status': obj.Payment_Status or '',
        'activation_status': obj.Activation_Status or '',
        'channel': obj.Purchase_Channel or '',
    }


def _activation_extra(obj):
    return {
        'reference_code': obj.Activation_Id or '',
        'customer_name': obj.Customer_Name or '',
        'product_name': obj.Product_Name or '',
        'plan_edition_name': obj.Plan_Edition_Name or '',
        'license_key': obj.License_Key or '',
        'entitled_users': int(obj.Entitled_Users or 0),
        'status': obj.Status or '',
    }


def _queue_extra(obj):
    return {
        'reference_code': obj.Request_Id or '',
        'customer_name': obj.Customer_Name or '',
        'product_name': obj.Product_Name or '',
        'plan_edition_name': obj.Plan_Edition_Name or '',
        'request_type': obj.Request_Type or '',
        'priority': obj.Priority or '',
        'status': obj.Status or '',
        'approval_status': obj.Approval_Status or '',
        'requested_by': obj.Requested_By or '',
    }


def _payment_txn_extra(obj):
    return {
        'reference_code': obj.Transaction_Id or '',
        'order_id': obj.Order_Id or '',
        'customer_name': obj.Customer_Name or '',
        'product_name': obj.Product_Name or '',
        'plan_edition_name': obj.Plan_Edition_Name or '',
        'amount': float(obj.Amount or 0),
        'currency': obj.Currency or 'INR',
        'payment_method': obj.Payment_Method or '',
        'payment_ref_no': obj.Payment_Ref_No or '',
        'status': obj.Status or '',
    }


def _product_cfg_extra(obj):
    return {
        'reference_code': obj.Configuration_Id or '',
        'product_id': obj.Product_Id_id,
        'product_name': _rel_attr(obj, 'Product_Id', 'Product_Name'),
        'product_code': _rel_attr(obj, 'Product_Id', 'Product_Code'),
        'version': int(obj.Version or 1),
        'configuration_status': obj.Configuration_Status or '',
        'is_active': bool(obj.Is_Active),
    }


def _payment_txn_guard(obj):
    return not getattr(obj, 'Legacy_Payment_Id_id', None)


def _legacy_payment_guard(obj):
    return not PurchasePaymentTransaction.objects.filter(Legacy_Payment_Id=obj, Is_Deleted=False).exists()


EVENT_SPECS = (
    # ---------------- Purchase, Activation & Payment ----------------
    EventSpec(
        model_cls=PurchaseActivation,
        domain='purchase',
        event_code=PURCHASE_CREATED_EVENT,
        event_name='Purchase Created',
        workflow_name='New Purchase Notification',
        subject='New Purchase Created: {{ reference_code }} - {{ customer_name }}',
        body_template=(
            '<p>Purchase <strong>{{ reference_code }}</strong> was created for <strong>{{ customer_name }}</strong> '
            '({{ product_name }} {{ plan_edition_name }}). Amount: {{ currency }} {{ amount }}, '
            'Payment Status: {{ payment_status }}, Activation Status: {{ activation_status }}.</p>'
        ),
        extra_builder=_purchase_extra,
    ),
    EventSpec(
        model_cls=ActivationRecord,
        domain='purchase',
        event_code=ACTIVATION_CREATED_EVENT,
        event_name='Activation Created',
        workflow_name='New Activation Notification',
        subject='Activation Created: {{ reference_code }} - {{ customer_name }}',
        body_template=(
            '<p>Activation <strong>{{ reference_code }}</strong> was created for <strong>{{ customer_name }}</strong> '
            '({{ product_name }} {{ plan_edition_name }}). License: {{ license_key }}, '
            'Entitled Users: {{ entitled_users }}, Status: {{ status }}.</p>'
        ),
        extra_builder=_activation_extra,
    ),
    EventSpec(
        model_cls=ActivationQueueRequest,
        domain='purchase',
        event_code=ACTIVATION_QUEUE_CREATED_EVENT,
        event_name='Activation Queue Created',
        workflow_name='Activation Queue Notification',
        subject='Activation Queue Request: {{ reference_code }} - {{ customer_name }}',
        body_template=(
            '<p>Activation queue request <strong>{{ reference_code }}</strong> ({{ request_type }}) was created for '
            '<strong>{{ customer_name }}</strong> ({{ product_name }} {{ plan_edition_name }}). '
            'Priority: {{ priority }}, Approval Status: {{ approval_status }}.</p>'
        ),
        extra_builder=_queue_extra,
    ),
    EventSpec(
        model_cls=PurchasePaymentTransaction,
        domain='purchase',
        event_code=PAYMENT_CREATED_EVENT,
        event_name='Payment Created',
        workflow_name='New Payment Notification',
        subject='Payment Recorded: {{ reference_code }} ({{ status }})',
        body_template=(
            '<p>Payment <strong>{{ reference_code }}</strong> was recorded for <strong>{{ customer_name }}</strong> '
            '({{ product_name }} {{ plan_edition_name }}). Amount: {{ currency }} {{ amount }}, '
            'Method: {{ payment_method }}, Ref: {{ payment_ref_no }}, Status: {{ status }}.</p>'
        ),
        extra_builder=_payment_txn_extra,
        guard=_payment_txn_guard,
    ),
    # ---------------- Product Management ----------------
    EventSpec(
        model_cls=ProductCategory,
        domain='product',
        event_code=PRODUCT_CATEGORY_CREATED_EVENT,
        event_name='Product Category Created',
        workflow_name='New Product Category Notification',
        subject='Product Category Created: {{ reference_code }} - {{ category_name }}',
        body_template=(
            '<p>Product category <strong>{{ category_name }}</strong> ({{ reference_code }}) was created.</p>'
        ),
        extra_builder=lambda obj: {
            'reference_code': obj.Category_Code or obj.Category_Id or '',
            'category_name': obj.Category_Name or '',
            'is_active': bool(obj.Is_Active),
        },
    ),
    EventSpec(
        model_cls=ProductMaster,
        domain='product',
        event_code=PRODUCT_CREATED_EVENT,
        event_name='Product Created',
        workflow_name='New Product Notification',
        subject='New Product Created: {{ reference_code }} - {{ product_name }}',
        body_template=(
            '<p>Product <strong>{{ product_name }}</strong> ({{ reference_code }}) was created in category '
            '<strong>{{ category }}</strong>. Lifecycle: {{ lifecycle_stage }}, Version: {{ version }}, '
            'Status: {{ status }}.</p>'
        ),
        extra_builder=lambda obj: {
            'reference_code': obj.Product_Code or obj.Product_Id or '',
            'product_code': obj.Product_Code or '',
            'product_name': obj.Product_Name or '',
            'category': obj.Category or _rel_attr(obj, 'Category_id', 'Category_Name'),
            'status': obj.Status or '',
            'lifecycle_stage': obj.Lifecycle_stage or '',
            'version': obj.Current_version or '',
            'is_active': bool(obj.Is_Active),
        },
    ),
    EventSpec(
        model_cls=ProductEdition,
        domain='product',
        event_code=PRODUCT_EDITION_CREATED_EVENT,
        event_name='Product Edition Created',
        workflow_name='New Product Edition Notification',
        subject='Product Edition Created: {{ reference_code }} - {{ edition_name }}',
        body_template=(
            '<p>Product edition <strong>{{ edition_name }}</strong> ({{ reference_code }}) was created for '
            'product <strong>{{ product_name }}</strong>.</p>'
        ),
        extra_builder=lambda obj: {
            'reference_code': obj.Edition_Code or obj.Edition_Id or '',
            'edition_name': obj.Edition_Name or '',
            'product_id': obj.Product_Id_id,
            'product_name': _rel_attr(obj, 'Product_Id', 'Product_Name'),
            'is_active': bool(obj.Is_Active),
        },
    ),
    EventSpec(
        model_cls=Plan,
        domain='product',
        event_code=PLAN_CREATED_EVENT,
        event_name='Plan Created',
        workflow_name='New Plan Notification',
        subject='New Plan Created: {{ reference_code }} - {{ plan_name }}',
        body_template=(
            '<p>Plan <strong>{{ plan_name }}</strong> ({{ reference_code }}) was created for '
            '<strong>{{ product_name }}</strong> ({{ edition_name }}). Billing: {{ billing_cycle }}, '
            'Total: {{ currency }} {{ total_amount }}.</p>'
        ),
        extra_builder=lambda obj: {
            'reference_code': obj.Plan_Id or '',
            'plan_name': obj.Plan_Name or '',
            'product_id': obj.Product_id,
            'product_name': _rel_attr(obj, 'Product', 'Product_Name'),
            'edition_name': obj.ProductEdition_Name or _rel_attr(obj, 'ProductEdition_id', 'Edition_Name'),
            'billing_cycle': obj.billing_cycle or '',
            'total_amount': float(obj.TotalAmount or 0),
            'currency': obj.Currency_Type or 'INR',
            'is_active': bool(obj.Is_Active_Flg),
        },
    ),
    EventSpec(
        model_cls=ProductFeature,
        domain='product',
        event_code=PRODUCT_FEATURE_CREATED_EVENT,
        event_name='Product Feature Created',
        workflow_name='New Product Feature Notification',
        subject='Product Feature Created: {{ reference_code }} - {{ feature_name }}',
        body_template=(
            '<p>Feature <strong>{{ feature_name }}</strong> ({{ reference_code }}) was added for '
            '<strong>{{ product_name }}</strong>.</p>'
        ),
        extra_builder=lambda obj: {
            'reference_code': obj.Feature_Code or obj.Feature_Id or '',
            'feature_name': obj.Feature_Name or '',
            'product_id': obj.Product_Id_id,
            'product_name': _rel_attr(obj, 'Product_Id', 'Product_Name'),
            'is_active': bool(obj.Is_Active),
        },
    ),
    EventSpec(
        model_cls=PlanFeature,
        domain='product',
        event_code=PLAN_FEATURE_CREATED_EVENT,
        event_name='Plan Feature Mapped',
        workflow_name='Plan Feature Mapping Notification',
        subject='Plan Feature Added: {{ reference_code }} ({{ plan_name }})',
        body_template=(
            '<p>Feature <strong>{{ feature_name }}</strong> was mapped to plan <strong>{{ plan_name }}</strong> '
            '({{ reference_code }}). Included: {{ is_included }}, Price: {{ feature_price }}.</p>'
        ),
        extra_builder=lambda obj: {
            'reference_code': obj.PlanFeature_Id or '',
            'plan_name': _rel_attr(obj, 'Plan_Id', 'Plan_Name'),
            'feature_name': _rel_attr(obj, 'Feature_Id', 'Feature_Name'),
            'feature_price': float(obj.Feature_Price or 0),
            'is_included': bool(obj.Is_Included),
            'is_active': bool(obj.Is_Active),
        },
    ),
    EventSpec(
        model_cls=PlanLimit,
        domain='product',
        event_code=PLAN_LIMIT_CREATED_EVENT,
        event_name='Plan Limit Created',
        workflow_name='New Plan Limit Notification',
        subject='Plan Limit Created: {{ reference_code }} - {{ limit_name }}',
        body_template=(
            '<p>Plan limit <strong>{{ limit_name }}</strong> ({{ limit_code }}) was created for plan '
            '<strong>{{ plan_name }}</strong>. Value: {{ limit_value }} {{ unit }} (Unlimited: {{ is_unlimited }}).</p>'
        ),
        extra_builder=lambda obj: {
            'reference_code': obj.PlanLimit_Id or '',
            'plan_name': _rel_attr(obj, 'Plan_Id', 'Plan_Name'),
            'limit_name': obj.Limit_Name or '',
            'limit_code': obj.Limit_Code or '',
            'limit_value': float(obj.Limit_Value) if obj.Limit_Value is not None else None,
            'unit': obj.Unit or '',
            'is_unlimited': bool(obj.Is_Unlimited),
            'is_active': bool(obj.Is_Active),
        },
    ),
    EventSpec(
        model_cls=ProductConfiguration,
        domain='product',
        event_code=PRODUCT_CONFIGURATION_CREATED_EVENT,
        event_name='Product Configuration Created',
        workflow_name='New Product Configuration Notification',
        subject='Product Configuration Created: {{ reference_code }} - {{ product_name }}',
        body_template=(
            '<p>Configuration <strong>{{ reference_code }}</strong> (v{{ version }}) was created for product '
            '<strong>{{ product_name }}</strong>. Status: {{ configuration_status }}.</p>'
        ),
        extra_builder=_product_cfg_extra,
    ),
    EventSpec(
        model_cls=ProductConfiguration,
        domain='product',
        event_code=PRODUCT_CONFIGURATION_UPDATED_EVENT,
        event_name='Product Configuration Updated',
        workflow_name='Product Configuration Update Notification',
        subject='Product Configuration Updated: {{ reference_code }} - {{ product_name }}',
        body_template=(
            '<p>Configuration <strong>{{ reference_code }}</strong> (v{{ version }}) for product '
            '<strong>{{ product_name }}</strong> was updated. Status: {{ configuration_status }}.</p>'
        ),
        extra_builder=_product_cfg_extra,
        trigger_on='updated',
        actor_attr='Updated_By_id',
    ),
    EventSpec(
        model_cls=ProductPricing,
        domain='product',
        event_code=PRODUCT_PRICING_CREATED_EVENT,
        event_name='Product Pricing Created',
        workflow_name='New Product Pricing Notification',
        subject='Product Pricing Created: {{ reference_code }} - {{ product_name }}',
        body_template=(
            '<p>Pricing <strong>{{ reference_code }}</strong> was created for product '
            '<strong>{{ product_name }}</strong>. Price: {{ currency }} {{ price }} '
            '({{ billing_cycle }} / {{ pricing_model }}), Status: {{ status }}.</p>'
        ),
        extra_builder=lambda obj: {
            'reference_code': obj.Pricing_Code or obj.Pricing_Id or '',
            'product_id': obj.Product_Id_id,
            'product_name': _rel_attr(obj, 'Product_Id', 'Product_Name'),
            'price': float(obj.Price or 0),
            'currency': obj.Currency or 'INR',
            'billing_cycle': obj.Billing_Cycle or '',
            'pricing_model': obj.Pricing_Model or '',
            'status': obj.Status or '',
            'is_active': bool(obj.Is_Active),
        },
    ),
    EventSpec(
        model_cls=ProductPriceHistory,
        domain='product',
        event_code=PRODUCT_PRICE_CHANGED_EVENT,
        event_name='Product Price Changed',
        workflow_name='Product Price Change Notification',
        subject='Product Price Changed: {{ reference_code }} - {{ product_label }}',
        body_template=(
            '<p>Product price changed for <strong>{{ product_label }}</strong> ({{ reference_code }}): '
            '{{ currency }} {{ old_price }} &rarr; {{ currency }} {{ new_price }}. '
            'Reason: {{ reason }}, Status: {{ status }}.</p>'
        ),
        extra_builder=lambda obj: {
            'reference_code': obj.History_Id or obj.Pricing_Id or '',
            'pricing_id': obj.Pricing_Id or '',
            'product_label': obj.Product_Label or '',
            'old_price': float(obj.Old_Price or 0),
            'new_price': float(obj.New_Price or 0),
            'currency': obj.Currency or 'INR',
            'reason': obj.Reason or '',
            'status': obj.Status or '',
        },
        actor_attr='Changed_By_id',
    ),
    EventSpec(
        model_cls=TrialConfiguration,
        domain='product',
        event_code=TRIAL_CONFIGURATION_CREATED_EVENT,
        event_name='Trial Configuration Created',
        workflow_name='New Trial Configuration Notification',
        subject='Trial Configuration Created: {{ reference_code }} - {{ trial_plan_name }}',
        body_template=(
            '<p>Trial plan <strong>{{ trial_plan_name }}</strong> ({{ reference_code }}) was created for '
            '<strong>{{ product_name }}</strong>. Duration: {{ trial_duration_days }} days, '
            'Status: {{ status }}.</p>'
        ),
        extra_builder=lambda obj: {
            'reference_code': obj.Trial_Code or obj.Trial_Id or '',
            'trial_plan_name': obj.Trial_Plan_Name or '',
            'product_id': obj.Product_Id_id,
            'product_name': _rel_attr(obj, 'Product_Id', 'Product_Name'),
            'trial_duration_days': int(obj.Trial_Duration_Days or 0),
            'status': obj.Status or '',
            'is_active': bool(obj.Is_Active),
        },
    ),
    # ---------------- Addon Management ----------------
    EventSpec(
        model_cls=AddonCategory,
        domain='addon',
        event_code=ADDON_CATEGORY_CREATED_EVENT,
        event_name='Addon Category Created',
        workflow_name='New Addon Category Notification',
        subject='Addon Category Created: {{ reference_code }} - {{ category_name }}',
        body_template=(
            '<p>Addon category <strong>{{ category_name }}</strong> ({{ reference_code }}) was created. '
            'Marketplace visible: {{ show_in_marketplace }}, Status: {{ status }}.</p>'
        ),
        extra_builder=lambda obj: {
            'reference_code': obj.Category_Code or obj.AddonCategory_Id or '',
            'category_name': obj.Category_Name or '',
            'status': obj.Status or '',
            'show_in_marketplace': bool(obj.Show_In_Marketplace),
        },
    ),
    EventSpec(
        model_cls=AddonMaster,
        domain='addon',
        event_code=ADDON_CREATED_EVENT,
        event_name='Addon Created',
        workflow_name='New Addon Notification',
        subject='New Addon Created: {{ reference_code }} - {{ addon_name }}',
        body_template=(
            '<p>Addon <strong>{{ addon_name }}</strong> ({{ reference_code }}) was created in category '
            '<strong>{{ category }}</strong>. Price: {{ currency }} {{ total_amount }} '
            '({{ billing_cycle }} / {{ license_model }}), Status: {{ status }}.</p>'
        ),
        extra_builder=lambda obj: {
            'reference_code': obj.Addon_Code or obj.AddonMaster_Id or '',
            'addon_code': obj.Addon_Code or '',
            'addon_name': obj.Addon_Name or '',
            'category': obj.Category or _rel_attr(obj, 'Addon_Category', 'Category_Name'),
            'billing_cycle': obj.Billing_Cycle or '',
            'price': float(obj.Price or 0),
            'total_amount': float(obj.TotalAmount or obj.Price or 0),
            'currency': obj.Currency_code or 'INR',
            'license_model': obj.License_Model or '',
            'status': obj.Status or '',
            'release_status': obj.Release_Status or '',
            'is_active': bool(obj.Is_Active),
        },
    ),
    EventSpec(
        model_cls=AddonProductCompatibility,
        domain='addon',
        event_code=ADDON_COMPATIBILITY_CREATED_EVENT,
        event_name='Addon Compatibility Created',
        workflow_name='New Addon Compatibility Notification',
        subject='Addon Compatibility Added: {{ addon_name }} + {{ product_name }}',
        body_template=(
            '<p>Compatibility rule <strong>{{ reference_code }}</strong> was created for addon '
            '<strong>{{ addon_name }}</strong> and product <strong>{{ product_name }}</strong> '
            '(Type: {{ compatibility_type }}, Compatible: {{ is_compatible }}).</p>'
        ),
        extra_builder=lambda obj: {
            'reference_code': obj.AddonProductCompatibility_Id or '',
            'addon_name': obj.Addon_Name or _rel_attr(obj, 'Addon', 'Addon_Name'),
            'product_name': obj.Product_Name or _rel_attr(obj, 'Product', 'Product_Name'),
            'compatibility_type': obj.Compatibility_Type or '',
            'is_compatible': bool(obj.Is_Compatible),
            'is_active': bool(obj.Is_Active),
        },
    ),
    EventSpec(
        model_cls=AddonPriceTemplate,
        domain='addon',
        event_code=ADDON_PRICE_TEMPLATE_CREATED_EVENT,
        event_name='Addon Price Template Created',
        workflow_name='New Addon Price Template Notification',
        subject='Addon Price Template Created: {{ reference_code }} - {{ template_name }}',
        body_template=(
            '<p>Addon price template <strong>{{ template_name }}</strong> ({{ reference_code }}) was created. '
            'Billing: {{ billing_type }} / {{ billing_cycle }} ({{ currency }}).</p>'
        ),
        extra_builder=lambda obj: {
            'reference_code': obj.Template_Code or obj.AddonPriceTemplate_Id or '',
            'template_name': obj.Template_Name or '',
            'billing_type': obj.Billing_Type or '',
            'billing_cycle': obj.Billing_Cycle or '',
            'currency': obj.Currency or 'INR',
            'is_active': bool(obj.Is_Active),
        },
    ),
    EventSpec(
        model_cls=AddonPricing,
        domain='addon',
        event_code=ADDON_PRICING_CREATED_EVENT,
        event_name='Addon Pricing Created',
        workflow_name='New Addon Pricing Notification',
        subject='Addon Pricing Created: {{ reference_code }} - {{ addon_name }}',
        body_template=(
            '<p>Pricing rule <strong>{{ reference_code }}</strong> was created for addon '
            '<strong>{{ addon_name }}</strong> using template <strong>{{ price_template_name }}</strong>. '
            'Base Price: {{ base_price }}.</p>'
        ),
        extra_builder=lambda obj: {
            'reference_code': obj.AddonPricing_Id or '',
            'addon_name': obj.Addon_Name or _rel_attr(obj, 'Addon', 'Addon_Name'),
            'price_template_name': obj.Price_Template_Name or _rel_attr(obj, 'Price_Template', 'Template_Name'),
            'base_price': float(obj.Base_Price or 0),
            'is_active': bool(obj.Is_Active),
        },
    ),
    EventSpec(
        model_cls=AddonTieredPricing,
        domain='addon',
        event_code=ADDON_TIERED_PRICING_CREATED_EVENT,
        event_name='Addon Tiered Pricing Created',
        workflow_name='New Addon Tiered Pricing Notification',
        subject='Addon Tiered Pricing Created: {{ reference_code }} - {{ tier_name }}',
        body_template=(
            '<p>Tiered pricing <strong>{{ tier_name }}</strong> ({{ reference_code }}) was created for employees '
            '{{ min_employees }}-{{ max_employees }} at price {{ tier_price }}.</p>'
        ),
        extra_builder=lambda obj: {
            'reference_code': obj.AddonTieredPricing_Id or '',
            'tier_name': obj.Name or '',
            'min_employees': int(obj.Min_Employees or 0),
            'max_employees': int(obj.Max_Employees or 0),
            'tier_price': float(obj.Tier_Price or 0),
            'is_active': bool(obj.Is_Active),
        },
    ),
    EventSpec(
        model_cls=AddonPriceHistory,
        domain='addon',
        event_code=ADDON_PRICE_CHANGED_EVENT,
        event_name='Addon Price Changed',
        workflow_name='Addon Price Change Notification',
        subject='Addon Price Changed: {{ reference_code }} - {{ addon_name }}',
        body_template=(
            '<p>Addon price changed for <strong>{{ addon_name }}</strong> ({{ reference_code }}): '
            '{{ old_base_price }} &rarr; {{ new_base_price }}. Reason: {{ reason }}.</p>'
        ),
        extra_builder=lambda obj: {
            'reference_code': obj.AddonPriceHistory_Id or '',
            'addon_name': _rel_attr(obj, 'Addon_Pricing', 'Addon_Name'),
            'old_base_price': float(obj.Old_Base_Price or 0),
            'new_base_price': float(obj.New_Base_Price or 0),
            'reason': obj.Reason or '',
        },
        actor_attr='Changed_By_id',
    ),
    EventSpec(
        model_cls=AddonDiscountCoupon,
        domain='addon',
        event_code=ADDON_COUPON_CREATED_EVENT,
        event_name='Addon Coupon/Discount Created',
        workflow_name='New Addon Coupon Notification',
        subject='Addon {{ kind }} Created: {{ reference_code }} - {{ name }}',
        body_template=(
            '<p>Addon {{ kind }} <strong>{{ name }}</strong> ({{ reference_code }}) was created for '
            '{{ applicability }}. Value: {{ discount_value }} ({{ discount_type }}).</p>'
        ),
        extra_builder=lambda obj: {
            'reference_code': obj.Coupon_Code or obj.AddonDiscountCoupon_Id or '',
            'name': obj.Name or '',
            'kind': obj.Kind or '',
            'applicability': obj.Applicability or '',
            'discount_type': obj.Discount_Type or '',
            'discount_value': float(obj.Discount_Value or 0),
            'is_active': bool(obj.Is_Active),
        },
    ),
)

# Backwards-compatible tuple (event_code, event_name, app_name, model_name, workflow_name, subject, body_tpl)
SA_NOTIFICATION_DEFAULTS = tuple(
    (
        spec.event_code,
        spec.event_name,
        'CRMSuperAdmin',
        spec.model_cls.__name__,
        spec.workflow_name,
        spec.subject,
        spec.body_template,
    )
    for spec in EVENT_SPECS
)
SA_NOTIFICATION_EVENTS = tuple(item[:4] for item in SA_NOTIFICATION_DEFAULTS)


def _select_specs_for_scope(scope='all'):
    """Filter EVENT_SPECS by domain ('all', 'purchase', 'product', 'addon')."""
    normalized = (scope or 'all').strip().lower()
    if normalized == 'all':
        return EVENT_SPECS
    return tuple(spec for spec in EVENT_SPECS if spec.domain == normalized)


def ensure_notification_events(with_workflows=False, assign_superadmins=False, queue_approval=False, scope='all'):
    """Idempotently register NotificationEvent rows (and optional starter workflows/templates) for requested scope."""
    from django.contrib.auth import get_user_model
    from django.db.models import Q

    specs = _select_specs_for_scope(scope)
    events = []
    seen_codes = set()
    superadmin_users = []
    if with_workflows and assign_superadmins:
        User = get_user_model()
        superadmin_users = list(
            User.objects.filter(is_active=True).filter(
                Q(is_superuser=True) | Q(is_staff=True) | Q(UserType__iexact='SuperAdmin')
            )
        )

    for spec in specs:
        if spec.event_code in seen_codes:
            continue
        seen_codes.add(spec.event_code)

        event_obj, _ = NotificationEvent.objects.get_or_create(
            event_code=spec.event_code,
            defaults={
                'event_name': spec.event_name,
                'app_name': 'CRMSuperAdmin',
                'model_name': spec.model_cls.__name__,
                'is_active': True,
            },
        )
        events.append(event_obj)

        if with_workflows:
            wf_type = 'APPROVAL' if (queue_approval and spec.event_code == ACTIVATION_QUEUE_CREATED_EVENT) else 'NOTIFICATION'
            wf_obj = (
                NotificationWorkflow.objects.filter(
                    event=event_obj,
                    workflow_name=spec.workflow_name,
                )
                .order_by('id')
                .first()
            )
            if wf_obj is None:
                wf_obj = NotificationWorkflow.objects.create(
                    event=event_obj,
                    workflow_name=spec.workflow_name,
                    workflow_type=wf_type,
                    priority=1,
                    stop_after_match=False,
                    is_active=True,
                )
            NotificationTemplate.objects.get_or_create(
                workflow=wf_obj,
                defaults={
                    'subject': spec.subject,
                    'body_template': spec.body_template,
                    'html_enabled': True,
                },
            )
            for user_obj in superadmin_users:
                NotificationRecipient.objects.get_or_create(
                    workflow=wf_obj,
                    user=user_obj,
                    step_number=1,
                    defaults={'recipient_type': 'TO', 'is_active': True},
                )
    return events


def ensure_purchase_notification_events(with_workflows=False, assign_superadmins=False, queue_approval=False):
    """Register Purchase, Activation, and Payment NotificationEvent catalog rows cleanly."""
    return ensure_notification_events(
        with_workflows=with_workflows,
        assign_superadmins=assign_superadmins,
        queue_approval=queue_approval,
        scope='purchase',
    )


def ensure_product_addon_notification_events(with_workflows=False, assign_superadmins=False):
    """Register Product Management and Addon Management NotificationEvent catalog rows cleanly."""
    product_events = ensure_notification_events(
        with_workflows=with_workflows,
        assign_superadmins=assign_superadmins,
        scope='product',
    )
    addon_events = ensure_notification_events(
        with_workflows=with_workflows,
        assign_superadmins=assign_superadmins,
        scope='addon',
    )
    return product_events + addon_events


def _actor_ref(instance, actor_attr='Created_By_id'):
    """Build a lightweight actor stub from FK id without extra DB queries."""
    uid = getattr(instance, actor_attr, None)
    return SimpleNamespace(pk=uid) if uid else None


def _publish_event(event_code, instance, extra_data, actor_attr='Created_By_id'):
    """Safely publish an event so notification setup issues never break domain saves."""
    if getattr(instance, 'Is_Deleted', False):
        return
    try:
        EventPublisher.publish(
            event_code,
            instance,
            user=_actor_ref(instance, actor_attr=actor_attr),
            extra_data=extra_data,
        )
    except Exception as exc:  # pragma: no cover - defensive guard around signal dispatch
        logger.warning("Failed to publish %s for %s#%s: %s", event_code, instance.__class__.__name__, instance.pk, exc)


def _build_post_save_receiver(spec: EventSpec):
    def _receiver(sender, instance, created, **kwargs):
        if getattr(instance, '_skip_sa_notifications', False):
            return
        if spec.trigger_on == 'created' and not created:
            return
        if spec.trigger_on == 'updated' and created:
            return
        if spec.guard and not spec.guard(instance):
            return
        _publish_event(
            spec.event_code,
            instance,
            spec.extra_builder(instance),
            actor_attr=spec.actor_attr,
        )

    _receiver.__name__ = f"notify_{spec.event_code.lower()}_{spec.trigger_on}"
    return _receiver


_REGISTERED_RECEIVERS = []
for _spec in EVENT_SPECS:
    _handler = _build_post_save_receiver(_spec)
    _REGISTERED_RECEIVERS.append(_handler)
    post_save.connect(_handler, sender=_spec.model_cls, weak=False)


@receiver(post_save, sender=Payments)
def notify_on_legacy_payment_created(sender, instance, created, **kwargs):
    """Emit PAYMENT_CREATED for legacy Payments when not already wrapped by PurchasePaymentTransaction."""
    if not created or not _legacy_payment_guard(instance):
        return
    product_name = _rel_attr(instance, 'Product_Id', 'Product_Name')
    _publish_event(
        PAYMENT_CREATED_EVENT,
        instance,
        {
            'reference_code': instance.Payment_Id or '',
            'customer_name': instance.Customer_Name or '',
            'product_name': product_name,
            'amount': float(instance.paid_amount or instance.NetAmount or 0),
            'currency': 'INR',
            'payment_method': instance.Payment_Mode or '',
            'payment_ref_no': instance.Transaction_No or '',
            'status': instance.status or '',
        },
    )


_PRODUCT_ADDON_APPROVAL_TARGETS = (
    ProductCategory,
    ProductMaster,
    ProductEdition,
    Plan,
    ProductFeature,
    PlanFeature,
    PlanLimit,
    ProductConfiguration,
    ProductPricing,
    TrialConfiguration,
    AddonCategory,
    AddonMaster,
    AddonProductCompatibility,
    AddonPriceTemplate,
    AddonPricing,
    AddonTieredPricing,
    AddonDiscountCoupon,
)


def _apply_common_approval_fields(obj, approved, actor):
    """Update status/active/audit fields uniformly for Product and Addon models on final approval decision."""
    update_fields = []
    if hasattr(obj, 'Is_Active'):
        obj.Is_Active = approved
        update_fields.append('Is_Active')
    if hasattr(obj, 'Is_Active_Flg'):
        obj.Is_Active_Flg = approved
        update_fields.append('Is_Active_Flg')
    if hasattr(obj, 'Configuration_Status'):
        obj.Configuration_Status = 'Published' if approved else 'Draft'
        update_fields.append('Configuration_Status')
    if hasattr(obj, 'Status'):
        obj.Status = 'Active' if approved else 'Rejected'
        update_fields.append('Status')
    if actor is not None and getattr(actor, 'pk', None) and hasattr(obj, 'Updated_By'):
        obj.Updated_By = actor
        update_fields.append('Updated_By')
    if hasattr(obj, 'Updated_Date'):
        obj.Updated_Date = timezone.now()
        update_fields.append('Updated_Date')
    if update_fields:
        obj._skip_sa_notifications = True
        try:
            obj.save(update_fields=update_fields)
        finally:
            obj._skip_sa_notifications = False


@receiver(approval_decision_recorded)
def sync_activation_queue_approval_decision(sender, approval_request, decision, actor, comments, content_object, **kwargs):
    """Update ActivationQueueRequest or Product/Addon approval state when an approval workflow completes."""
    if decision not in ('APPROVED', 'REJECTED') or content_object is None:
        return

    approved = decision == 'APPROVED'
    if isinstance(content_object, ActivationQueueRequest):
        if approved and content_object.Purchase_Id_id:
            from .purchase_billing import lock_funded_purchase, provision_approved_request
            purchase = lock_funded_purchase(content_object)
            content_object.refresh_from_db()
            if purchase.purchase_invoices.filter(Is_Deleted=False).exclude(Status__iexact='Cancelled').exists():
                if actor is not None and getattr(actor, 'pk', None):
                    content_object.Updated_By = actor
                provision_approved_request(content_object, timezone.now())
        now_dt = timezone.now()
        content_object.Status = 'Approved' if approved else 'Rejected'
        content_object.Approval_Status = 'Approved' if approved else 'Rejected'
        content_object.Is_Approved = approved
        content_object.Reviewed_At = content_object.Reviewed_At or now_dt
        content_object.Processed_At = now_dt
        if not approved and comments:
            content_object.Rejection_Reason = comments
        if actor is not None and getattr(actor, 'pk', None):
            content_object.Updated_By = actor
            if content_object.Assigned_Reviewer_id is None:
                content_object.Assigned_Reviewer = actor
        content_object.Activation_Process = content_object.build_default_process()
        content_object.save()
        return

    if isinstance(content_object, _PRODUCT_ADDON_APPROVAL_TARGETS):
        _apply_common_approval_fields(content_object, approved, actor)


@receiver(approval_decision_recorded)
def sync_knowledge_base_approval_decision(sender, approval_request, decision, actor, comments, content_object, **kwargs):
    if not isinstance(content_object, KnowledgeBaseApproval) or decision not in ("APPROVED", "REJECTED"):
        return

    from CRMSuperAdmin.views import kb_finish_approval, kb_settings

    approval = content_object
    version = approval.Version
    article = KnowledgeBaseArticle.objects.select_for_update().get(pk=version.Article_id)
    if (
        article.Is_Deleted or version.Is_Deleted or approval.Is_Deleted
        or article.Current_Version_id != version.pk or article.Status != "Pending Approval"
        or approval.Status != "Pending Approval" or version.Status != "Pending Approval"
    ):
        raise ValueError("This Knowledge Base approval no longer belongs to the pending current version.")
    kb_finish_approval(
        article, version, approval, actor, "approve" if decision == "APPROVED" else "reject",
        comments, kb_settings(),
    )
    article.Updated_By = actor
    article.save()
