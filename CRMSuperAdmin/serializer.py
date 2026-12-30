import json
from uuid import uuid4
from decimal import Decimal, ROUND_HALF_UP
import time
from pyexpat import model
from rest_framework import serializers
from django.db import transaction
from django.db.models import Q
from django.contrib.auth.models import Group, Permission
from .models import *
from CRMUserAdmin.models import *




class Addonserializer(serializers.ModelSerializer):
    Product_Compatibility_Type = serializers.ChoiceField(
        choices=('compatible', 'incompatible'), required=False, write_only=True,
    )

    @transaction.atomic
    def create(self, validated_data):
        rule_type = validated_data.pop('Product_Compatibility_Type', 'compatible')
        products = validated_data.get('Products', [])
        addon = super().create(validated_data)
        self.sync_product_rules(addon, products, set(), rule_type)
        return addon

    @transaction.atomic
    def update(self, instance, validated_data):
        addon = AddonMaster.objects.select_for_update().get(pk=instance.pk)
        products = validated_data.get('Products')
        previous_ids = set(addon.Products.values_list('pk', flat=True)) if products is not None else set()
        addon = super().update(addon, validated_data)
        if products is not None:
            self.sync_product_rules(addon, products, previous_ids, 'compatible')
        return addon

    def sync_product_rules(self, addon, products, previous_ids, rule_type):
        selected = {product.pk: product for product in products}
        if not (selected or previous_ids):
            return
        request = self.context.get('request')
        user = getattr(request, 'user', None)
        actor_id = user.pk if getattr(user, 'is_authenticated', False) else addon.Updated_By_id or addon.Created_By_id
        if not actor_id:
            raise serializers.ValidationError({'Products': 'A valid user is required to update compatibility rules.'})

        today = timezone.localdate()
        rules = {rule.Product_id: rule for rule in AddonProductCompatibility.objects.select_for_update().filter(
            Addon=addon, Product_id__in=selected.keys() | previous_ids,
        )}
        for product_id in previous_ids - selected.keys():
            rule = rules.get(product_id)
            if rule and not rule.Is_Deleted and rule.Compatibility_Type != 'incompatible' and rule.Is_Compatible:
                rule.Is_Deleted = True
                rule.Is_Active = False
                rule.Updated_By_id = actor_id
                rule.Updated_Date = today
                rule.save(update_fields=['Is_Deleted', 'Is_Active', 'Updated_By', 'Updated_Date'])

        for product_id, product in selected.items():
            rule = rules.get(product_id)
            if rule and rule_type == 'compatible' and rule.Is_Compatible and rule.Compatibility_Type != 'incompatible':
                if rule.Is_Active and not rule.Is_Deleted:
                    continue
                rule.Is_Active = True
                rule.Is_Deleted = False
                rule.Updated_By_id = actor_id
                rule.Updated_Date = today
                rule.save(update_fields=['Is_Active', 'Is_Deleted', 'Updated_By', 'Updated_Date'])
                continue

            fields = {
                'Addon_Name': addon.Addon_Name, 'Product_Name': product.Product_Name,
                'Compatibility_Type': rule_type, 'Is_Compatible': rule_type == 'compatible',
                'Is_Active': True, 'Is_Deleted': False, 'Updated_By_id': actor_id, 'Updated_Date': today,
            }
            if rule:
                for name, value in fields.items():
                    setattr(rule, name, value)
                rule.save(update_fields=fields.keys())
            else:
                AddonProductCompatibility.objects.create(
                    Addon=addon, Product=product, Created_By_id=actor_id, **fields,
                )

        if rule_type == 'incompatible':
            addon.Products.remove(*selected.keys())

    Started_Date = serializers.DateField(required=False, default=date.today)
    product_name = serializers.SerializerMethodField(read_only=True)
    product_code = serializers.SerializerMethodField(read_only=True)
    organization_details = serializers.SerializerMethodField(read_only=True)
    addon_category_details = serializers.SerializerMethodField(read_only=True)
    products_details = serializers.SerializerMethodField(read_only=True)
    plans_details = serializers.SerializerMethodField(read_only=True)
    subscription_details = serializers.SerializerMethodField()
    product_compatibilities = serializers.SerializerMethodField(read_only=True)
    pricing_details = serializers.SerializerMethodField(read_only=True)
    discount_coupons = serializers.SerializerMethodField(read_only=True)
    created_by_name = serializers.SerializerMethodField(read_only=True)
    updated_by_name = serializers.SerializerMethodField(read_only=True)
    created_by_details = serializers.SerializerMethodField(read_only=True)
    updated_by_details = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = AddonMaster
        fields = '__all__'

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if self.instance is not None and 'Product_Compatibility_Type' in attrs:
            raise serializers.ValidationError({'Product_Compatibility_Type': 'Edit existing rules in Product Compatibility.'})
        if 'Product_Compatibility_Type' in attrs:
            request = self.context.get('request')
            if request is None or not request.user.is_authenticated:
                raise serializers.ValidationError({'Product_Compatibility_Type': 'Sign in before creating rules.'})
        if any(product.Is_Deleted for product in attrs.get('Products', [])):
            raise serializers.ValidationError({'Products': 'Select available products.'})
        if self.instance is not None and 'Trial_Available' not in attrs and 'Trial_Days' not in attrs:
            return attrs

        available = attrs.get('Trial_Available', getattr(self.instance, 'Trial_Available', False))
        days = attrs.get('Trial_Days', getattr(self.instance, 'Trial_Days', 0))
        if available and days < 1:
            raise serializers.ValidationError({'Trial_Days': 'Enter at least one day for an enabled trial.'})
        if not available:
            attrs['Trial_Days'] = 0
        return attrs

    def to_internal_value(self, data):
        if hasattr(data, 'dict'):
            data = data.dict()
        elif hasattr(data, 'copy'):
            data = data.copy()

        # Backward compatibility: Addon_Id mapped to Addon_Code
        if 'Addon_Id' in data and not data.get('Addon_Code'):
            data['Addon_Code'] = data['Addon_Id']

        # Products resolution (can be list, single string, int ID, JSON string)
        prod_val = None
        if 'Products' in data:
            prod_val = data.pop('Products')
        elif 'products' in data:
            prod_val = data.pop('products')
        elif 'Product' in data:
            prod_val = data.pop('Product')
        elif 'product' in data:
            prod_val = data.pop('product')

        if prod_val is not None:
            if isinstance(prod_val, str):
                try:
                    prod_val = json.loads(prod_val)
                except Exception:
                    prod_val = [p.strip() for p in prod_val.split(',') if p.strip()]
            if not isinstance(prod_val, list):
                prod_val = [prod_val] if prod_val else []

            resolved_prod_ids = []
            for item in prod_val:
                if isinstance(item, int) or (isinstance(item, str) and item.isdigit()):
                    resolved_prod_ids.append(int(item))
                elif isinstance(item, str) and item:
                    prod = ProductMaster.objects.filter(
                        Q(Product_Code__iexact=item) | Q(Product_Name__iexact=item)
                    ).first()
                    if prod:
                        resolved_prod_ids.append(prod.id)
                elif hasattr(item, 'id'):
                    resolved_prod_ids.append(item.id)
            data['Products'] = resolved_prod_ids

        # Cloudflare_Public_Id resolution (supports list of IDs, JSON string, or single ID)
        if 'Cloudflare_Public_Id' in data:
            cf_val = data['Cloudflare_Public_Id']
            if isinstance(cf_val, str):
                try:
                    cf_val = json.loads(cf_val)
                except Exception:
                    cf_val = [c.strip() for c in cf_val.split(',') if c.strip()]
            if not isinstance(cf_val, list):
                cf_val = [cf_val] if cf_val else []
            data['Cloudflare_Public_Id'] = cf_val

        # Features resolution
        if 'Features' in data and isinstance(data['Features'], str):
            try:
                data['Features'] = json.loads(data['Features'])
            except Exception:
                data['Features'] = [f.strip() for f in data['Features'].split(',') if f.strip()]

        # Plans resolution (can be list, stringified JSON, or comma-separated string)
        if 'Plans' in data or 'plans' in data or 'Plan_Id' in data:
            plans_val = data.get('Plans') if 'Plans' in data else (data.get('plans') or data.get('Plan_Id'))
            if isinstance(plans_val, str):
                try:
                    plans_val = json.loads(plans_val)
                except Exception:
                    plans_val = [p.strip() for p in plans_val.split(',') if p.strip()]
            if not isinstance(plans_val, list):
                plans_val = [plans_val] if plans_val else []

            resolved_plan_ids = []
            for p in plans_val:
                if isinstance(p, int) or (isinstance(p, str) and p.isdigit()):
                    resolved_plan_ids.append(int(p))
                elif isinstance(p, str) and p:
                    plan_obj = Plan.objects.filter(Q(Plan_Id__iexact=p) | Q(Plan_Name__iexact=p)).first()
                    if plan_obj:
                        resolved_plan_ids.append(plan_obj.id)
            data['Plans'] = resolved_plan_ids

        # Default fallback for Organization_Id, Created_By, Updated_By if missing
        if not data.get('Organization_Id'):
            first_org = Userorganizationmaster.objects.first()
            if first_org:
                data['Organization_Id'] = first_org.id
        if not data.get('Created_By'):
            first_user = UserAdmin.objects.first()
            if first_user:
                data['Created_By'] = first_user.id
        if not data.get('Updated_By'):
            data['Updated_By'] = data.get('Created_By')

        return super().to_internal_value(data)

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        # Ensure backwards-compatibility for frontend / consumers
        ret['Addon_Id'] = instance.Addon_Code
        prods = list(instance.Products.all())
        if prods:
            ret['Product'] = ", ".join([p.Product_Name or p.Product_Code for p in prods if (p.Product_Name or p.Product_Code)])
            ret['Product_id'] = prods[0].id
        else:
            ret['Product'] = None
            ret['Product_id'] = None
        return ret

    def get_product_name(self, obj):
        try:
            prods = list(obj.Products.all())
            return ", ".join([p.Product_Name for p in prods if p.Product_Name]) if prods else None
        except Exception:
            return None

    def get_product_code(self, obj):
        try:
            prods = list(obj.Products.all())
            return ", ".join([p.Product_Code for p in prods if p.Product_Code]) if prods else None
        except Exception:
            return None

    def get_organization_details(self, obj):
        try:
            org = obj.Organization_Id
            if not org or getattr(org, 'Is_Deleted', False):
                return None
            return {
                "id": org.id,
                "Organization_Id": org.Organization_Id,
                "Organization_Name": org.Organization_Name,
                "Organization_Mail": org.Organization_Mail,
                "Organization_GST": org.Organization_GST,
                "Currencies": org.Currencies,
            }
        except Exception:
            return None

    def get_addon_category_details(self, obj):
        try:
            cat = obj.Addon_Category
            if not cat or getattr(cat, 'Is_Deleted', False):
                return None
            return {
                "id": cat.id,
                "AddonCategory_Id": cat.AddonCategory_Id,
                "Category_Code": cat.Category_Code,
                "Category_Name": cat.Category_Name,
                "Description": cat.Description,
                "Display_Order": cat.Display_Order,
                "Show_In_Marketplace": cat.Show_In_Marketplace,
                "Status": cat.Status,
                "Category_Icon": cat.Category_Icon,
            }
        except Exception:
            return None

    def get_products_details(self, obj):
        try:
            return [
                {
                    "id": p.id,
                    "Product_Id": p.Product_Id,
                    "Product_Code": p.Product_Code,
                    "Product_Name": p.Product_Name,
                    "Is_Active": p.Is_Active,
                }
                for p in obj.Products.all()
                if not getattr(p, 'Is_Deleted', False)
            ]
        except Exception:
            return []

    def get_plans_details(self, obj):
        plans = {p.pk: p for p in obj.Plans.all()}
        plans.update((p.pk, p) for p in obj.plan_set.all())
        return [
            {
                "id": p.id,
                "Plan_Id": p.Plan_Id,
                "Plan_Name": p.Plan_Name or p.Plan_Id,
                "Product_id": p.Product_id,
                "Product_Name": getattr(p.Product, 'Product_Name', None) if p.Product_id else None,
                "Product_Code": getattr(p.Product, 'Product_Code', None) if p.Product_id else None,
                "Plantype": p.Plantype,
                "billing_cycle": p.billing_cycle,
                "UnitPrice": p.UnitPrice,
                "TotalAmount": p.TotalAmount,
                "Currency_Type": p.Currency_Type,
                "ProductEdition_Name": p.ProductEdition_Name,
                "Is_Active_Flg": p.Is_Active_Flg,
            }
            for p in sorted(plans.values(), key=lambda plan: plan.pk, reverse=True)
            if not p.Is_Deleted
        ]

    @staticmethod
    def visible_subscriptions(request):
        user = getattr(request, 'user', None)
        if not getattr(user, 'is_authenticated', False):
            return Subscriptions.objects.none()
        subscriptions = Subscriptions.objects.filter(Is_Deleted=False).select_related('Plan_Id', 'Customer_Id')
        if user.is_superuser:
            return subscriptions
        return subscriptions.filter(
            Q(Organization_Id_id=user.Organization_Id)
            | Q(Organization_Id__isnull=True, Customer_Id__Organization_Id_id=user.Organization_Id)
        )

    def get_subscription_details(self, obj):
        subscriptions = getattr(obj, 'allocated_subscriptions', None)
        if subscriptions is None:
            subscriptions = self.visible_subscriptions(self.context.get('request')).filter(AllocatedAddons=obj)
        details = []
        for subscription in subscriptions:
            plan = subscription.Plan_Id
            customer = subscription.Customer_Id
            customer_name = subscription.Customer_Name
            if customer and not customer_name:
                customer_name = customer.Organization_Name or customer.Contact_Name or customer.Account_Owner
            details.append({
                'id': subscription.pk,
                'Subscription_Id': subscription.Subscription_Id,
                'plan_id': subscription.Plan_Id_id,
                'Plan_Id': plan.Plan_Id if plan else None,
                'Customer_Id': subscription.Customer_Id_id,
                'Account_Id': customer.Account_Id if customer else None,
                'Customer_Name': customer_name,
            })
        return details

    def get_product_compatibilities(self, obj):
        try:
            rules = obj.ProductCompatibilities.filter(Is_Deleted=False).select_related('Product').order_by('id')
            return [
                {
                    "id": rule.id,
                    "AddonProductCompatibility_Id": rule.AddonProductCompatibility_Id,
                    "Product": rule.Product_id,
                    "Product_Code": getattr(rule.Product, 'Product_Code', None) if rule.Product_id else None,
                    "Product_Name": rule.Product_Name or (getattr(rule.Product, 'Product_Name', None) if rule.Product_id else None),
                    "Is_Compatible": rule.Is_Compatible,
                    "Compatibility_Type": rule.Compatibility_Type,
                    "Dependencies": rule.Dependencies or [],
                    "Version_Constraint": rule.Version_Constraint,
                    "Minimum_Version": rule.Minimum_Version,
                    "Maximum_Version": rule.Maximum_Version,
                    "Rule_Description": rule.Rule_Description,
                    "Is_Active": rule.Is_Active,
                }
                for rule in rules
            ]
        except Exception:
            return []

    def get_pricing_details(self, obj):
        try:
            pricings = (
                obj.PricingDetails.filter(Is_Deleted=False)
                .select_related('Price_Template')
                .prefetch_related('Tiers')
                .order_by('-id')
            )
            results = []
            for pricing in pricings:
                tpl = pricing.Price_Template
                tiers = [
                    {
                        "id": tier.id,
                        "AddonTieredPricing_Id": tier.AddonTieredPricing_Id,
                        "Name": tier.Name,
                        "Min_Employees": tier.Min_Employees,
                        "Max_Employees": tier.Max_Employees,
                        "Tier_Price": float(tier.Tier_Price) if tier.Tier_Price is not None else None,
                        "Rate_Details": tier.Rate_Details or {},
                        "Is_Active": tier.Is_Active,
                    }
                    for tier in sorted(
                        (t for t in pricing.Tiers.all() if not getattr(t, 'Is_Deleted', False)),
                        key=lambda t: (t.Min_Employees, t.id),
                    )
                ]
                results.append({
                    "id": pricing.id,
                    "AddonPricing_Id": pricing.AddonPricing_Id,
                    "Price_Template": pricing.Price_Template_id,
                    "Price_Template_Name": pricing.Price_Template_Name or (getattr(tpl, 'Template_Name', None) if tpl else None),
                    "Template_Code": getattr(tpl, 'Template_Code', None) if tpl else None,
                    "Billing_Type": getattr(tpl, 'Billing_Type', None) if tpl else None,
                    "Billing_Cycle": getattr(tpl, 'Billing_Cycle', None) if tpl else None,
                    "Currency": getattr(tpl, 'Currency', None) if tpl else None,
                    "Base_Price": float(pricing.Base_Price) if pricing.Base_Price is not None else None,
                    "Pricing_Options": pricing.Pricing_Options or {},
                    "Tier_Schedule": pricing.Tier_Schedule or {},
                    "Effective_From": pricing.Effective_From,
                    "Effective_To": pricing.Effective_To,
                    "Is_Active": pricing.Is_Active,
                    "tiers": tiers,
                })
            return results
        except Exception:
            return []

    def get_discount_coupons(self, obj):
        try:
            coupons = obj.DiscountCoupons.filter(Is_Deleted=False).order_by('-id')
            return [
                {
                    "id": c.id,
                    "AddonDiscountCoupon_Id": c.AddonDiscountCoupon_Id,
                    "Name": c.Name,
                    "Kind": c.Kind,
                    "Coupon_Code": c.Coupon_Code,
                    "Discount_Type": c.Discount_Type,
                    "Discount_Value": float(c.Discount_Value) if c.Discount_Value is not None else None,
                    "Applicability": c.Applicability,
                    "Scope": c.Scope,
                    "Valid_From": c.Valid_From,
                    "Valid_To": c.Valid_To,
                    "Is_Active": c.Is_Active,
                }
                for c in coupons
            ]
        except Exception:
            return []

    @staticmethod
    def _user_display_name(user):
        if not user:
            return None
        first = getattr(user, 'first_name', '') or getattr(user, 'First_Name', '') or ''
        last = getattr(user, 'last_name', '') or getattr(user, 'Last_Name', '') or ''
        full = f"{first} {last}".strip()
        return full or getattr(user, 'username', None)

    @classmethod
    def _serialize_user_details(cls, user):
        if not user:
            return None
        return {
            "id": user.id,
            "UserId": getattr(user, 'UserId', None),
            "username": getattr(user, 'username', None),
            "first_name": getattr(user, 'first_name', None),
            "last_name": getattr(user, 'last_name', None),
            "full_name": cls._user_display_name(user),
            "email": getattr(user, 'email', None),
            "UserType": getattr(user, 'UserType', None),
            "Designation": getattr(user, 'Designation', None),
        }

    def get_created_by_name(self, obj):
        try:
            return self._user_display_name(obj.Created_By)
        except Exception:
            return None

    def get_updated_by_name(self, obj):
        try:
            return self._user_display_name(obj.Updated_By)
        except Exception:
            return None

    def get_created_by_details(self, obj):
        try:
            return self._serialize_user_details(obj.Created_By)
        except Exception:
            return None

    def get_updated_by_details(self, obj):
        try:
            return self._serialize_user_details(obj.Updated_By)
        except Exception:
            return None


class ProductCategorySerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField(read_only=True)
    updated_by_name = serializers.SerializerMethodField(read_only=True)
    organization_name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = ProductCategory
        fields = '__all__'

    def to_internal_value(self, data):
        if hasattr(data, 'dict'):
            data = data.dict()
        elif hasattr(data, 'copy'):
            data = data.copy()

        # Handle Category_Id / Category_Code mapping
        if 'Category_Id' in data and not data.get('Category_Code'):
            data['Category_Code'] = data['Category_Id']
        elif 'Category_Code' in data and not data.get('Category_Id'):
            data['Category_Id'] = data['Category_Code']

        # Default fallback for Organization_Id, Created_By, Updated_By if missing
        if not data.get('Organization_Id'):
            first_org = Userorganizationmaster.objects.first()
            if first_org:
                data['Organization_Id'] = first_org.id
        if not data.get('Created_By'):
            first_user = UserAdmin.objects.first()
            if first_user:
                data['Created_By'] = first_user.id
        if not data.get('Updated_By'):
            data['Updated_By'] = data.get('Created_By')

        return super().to_internal_value(data)

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        cat_id = getattr(instance, 'Category_Id', None) or getattr(instance, 'Category_Code', None)
        ret['Category_Id'] = cat_id
        if not ret.get('Category_Code'):
            ret['Category_Code'] = cat_id
        return ret

    def get_created_by_name(self, obj):
        try:
            if obj.Created_By:
                first = getattr(obj.Created_By, 'First_Name', '') or ''
                last = getattr(obj.Created_By, 'Last_Name', '') or ''
                full = f"{first} {last}".strip()
                return full or getattr(obj.Created_By, 'username', '')
        except Exception:
            pass
        return None

    def get_updated_by_name(self, obj):
        try:
            if obj.Updated_By:
                first = getattr(obj.Updated_By, 'First_Name', '') or ''
                last = getattr(obj.Updated_By, 'Last_Name', '') or ''
                full = f"{first} {last}".strip()
                return full or getattr(obj.Updated_By, 'username', '')
        except Exception:
            pass
        return None

    def get_organization_name(self, obj):
        try:
            if obj.Organization_Id:
                return getattr(obj.Organization_Id, 'Organization_Name', None) or str(obj.Organization_Id)
        except Exception:
            pass
        return None

    def get_product_name(self, obj):
        try:
            if obj.Product_Id:
                return getattr(obj.Product_Id, 'Product_Name', None)
        except Exception:
            pass
        return None

    def get_features(self, obj):
        try:
            qs = getattr(obj, 'active_catalog_features', None)
            if qs is None:
                qs = obj.owned_features.filter(Is_Deleted=False)
                if obj.Product_Id_id:
                    qs = qs.filter(Q(Product_Id_id=obj.Product_Id_id) | Q(Product_Id__isnull=True))
            return [
                {
                    'id': f.id,
                    'Feature_Id': f.Feature_Id,
                    'Feature_Code': f.Feature_Code,
                    'Feature_Name': f.Feature_Name,
                    'Description': f.Description,
                    'Is_Active': f.Is_Active,
                    'Product_Id': f.Product_Id_id,
                    'Module_Id': f.Module_Id_id,
                }
                for f in qs
            ]
        except Exception:
            return []


class ProductCategorySerializers(ProductCategorySerializer):
    class Meta(ProductCategorySerializer.Meta):
        fields = '__all__'
        depth = 1


class ProductFeatureSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField(read_only=True)
    updated_by_name = serializers.SerializerMethodField(read_only=True)
    organization_name = serializers.SerializerMethodField(read_only=True)
    product_name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = ProductFeature
        fields = '__all__'

    def to_internal_value(self, data):
        if hasattr(data, 'dict'):
            data = data.dict()
        elif hasattr(data, 'copy'):
            data = data.copy()

        # Handle Feature_Id / Feature_Code mapping
        if 'Feature_Id' in data and not data.get('Feature_Code'):
            data['Feature_Code'] = data['Feature_Id']
        elif 'Feature_Code' in data and not data.get('Feature_Id'):
            data['Feature_Id'] = data['Feature_Code']

        # Product resolution if string or dict
        if 'Product_Id' in data or 'Product' in data or 'product_id' in data:
            prod_val = data.get('Product_Id') or data.get('Product') or data.get('product_id')
            if isinstance(prod_val, str) and not prod_val.isdigit():
                prod = ProductMaster.objects.filter(Q(Product_Code__iexact=prod_val) | Q(Product_Name__iexact=prod_val)).first()
                if prod:
                    data['Product_Id'] = prod.id
            elif isinstance(prod_val, int) or (isinstance(prod_val, str) and prod_val.isdigit()):
                data['Product_Id'] = int(prod_val)
            elif hasattr(prod_val, 'id'):
                data['Product_Id'] = prod_val.id

        # Default fallback for Organization_Id, Created_By, Updated_By if missing
        if not data.get('Organization_Id'):
            first_org = Userorganizationmaster.objects.first()
            if first_org:
                data['Organization_Id'] = first_org.id
        if not data.get('Created_By'):
            first_user = UserAdmin.objects.first()
            if first_user:
                data['Created_By'] = first_user.id
        if not data.get('Updated_By'):
            data['Updated_By'] = data.get('Created_By')

        return super().to_internal_value(data)

    def validate(self, attrs):
        product = attrs.get('Product_Id', getattr(self.instance, 'Product_Id', None))
        module = attrs.get('Module_Id', getattr(self.instance, 'Module_Id', None))
        if self.instance and self.instance.Module_Id_id and module != self.instance.Module_Id:
            raise serializers.ValidationError({'Module_Id': 'A feature cannot be moved to another module.'})
        if module and not attrs.get('Is_Deleted'):
            if module.Is_Deleted or not module.Product_Id or module.Product_Id.Is_Deleted:
                raise serializers.ValidationError({'Module_Id': 'Select a saved module for an available product.'})
            if product and product.pk != module.Product_Id_id:
                raise serializers.ValidationError({'Product_Id': 'This module belongs to another product.'})
            product = attrs['Product_Id'] = module.Product_Id
        if not attrs.get('Is_Deleted'):
            if product and product.Is_Deleted:
                raise serializers.ValidationError({'Product_Id': 'Select an available product.'})
            if self.instance and self.instance.Product_Id_id and product != self.instance.Product_Id:
                raise serializers.ValidationError({'Product_Id': 'A feature cannot be moved to another product.'})
        if any(edition.Is_Deleted or edition.Product_Id_id != getattr(product, 'pk', None)
               for edition in attrs.get('Edition_Ids', [])):
            raise serializers.ValidationError({'Edition_Ids': 'Select editions belonging to this product.'})
        if not attrs.get('Is_Deleted') and not attrs.get('ProductCategory_id'):
            category = (
                getattr(self.instance, 'ProductCategory_id', None)
                or getattr(module, 'ProductCategory_id', None)
                or getattr(product, 'Category_id', None)
            )
            if category:
                attrs['ProductCategory_id'] = category
        return attrs

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        feat_id = getattr(instance, 'Feature_Id', None) or getattr(instance, 'Feature_Code', None)
        ret['Feature_Id'] = feat_id
        if not ret.get('Feature_Code'):
            ret['Feature_Code'] = feat_id
        if ret['ProductCategory_id'] is None:
            module = instance.Module_Id
            product = instance.Product_Id or getattr(module, 'Product_Id', None)
            ret['ProductCategory_id'] = (
                getattr(module, 'ProductCategory_id_id', None)
                or getattr(product, 'Category_id_id', None)
            )
        return ret

    def get_created_by_name(self, obj):
        try:
            if obj.Created_By:
                first = getattr(obj.Created_By, 'First_Name', '') or ''
                last = getattr(obj.Created_By, 'Last_Name', '') or ''
                full = f"{first} {last}".strip()
                return full or getattr(obj.Created_By, 'username', '')
        except Exception:
            pass
        return None

    def get_updated_by_name(self, obj):
        try:
            if obj.Updated_By:
                first = getattr(obj.Updated_By, 'First_Name', '') or ''
                last = getattr(obj.Updated_By, 'Last_Name', '') or ''
                full = f"{first} {last}".strip()
                return full or getattr(obj.Updated_By, 'username', '')
        except Exception:
            pass
        return None

    def get_organization_name(self, obj):
        try:
            if obj.Organization_Id:
                return getattr(obj.Organization_Id, 'Organization_Name', None) or str(obj.Organization_Id)
        except Exception:
            pass
        return None

    def get_product_name(self, obj):
        try:
            if obj.Product_Id:
                return getattr(obj.Product_Id, 'Product_Name', None)
        except Exception:
            pass
        return None

    def get_features(self, obj):
        try:
            qs = getattr(obj, 'active_catalog_features', None)
            if qs is None:
                qs = obj.owned_features.filter(Is_Deleted=False)
                if obj.Product_Id_id:
                    qs = qs.filter(Q(Product_Id_id=obj.Product_Id_id) | Q(Product_Id__isnull=True))
            return [
                {
                    'id': f.id,
                    'Feature_Id': f.Feature_Id,
                    'Feature_Code': f.Feature_Code,
                    'Feature_Name': f.Feature_Name,
                    'Description': f.Description,
                    'Is_Active': f.Is_Active,
                    'Product_Id': f.Product_Id_id,
                    'Module_Id': f.Module_Id_id,
                }
                for f in qs
            ]
        except Exception:
            return []

    def get_product_name(self, obj):
        try:
            if obj.Product_Id:
                return getattr(obj.Product_Id, 'Product_Name', None) or str(obj.Product_Id)
        except Exception:
            pass
        return None


class ProductFeatureSerializers(ProductFeatureSerializer):
    class Meta(ProductFeatureSerializer.Meta):
        fields = '__all__'
        depth = 1


class PlanFeatureSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField(read_only=True)
    updated_by_name = serializers.SerializerMethodField(read_only=True)
    organization_name = serializers.SerializerMethodField(read_only=True)
    plan_name = serializers.SerializerMethodField(read_only=True)
    feature_name = serializers.SerializerMethodField(read_only=True)
    feature_code = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = PlanFeature
        fields = '__all__'

    def to_internal_value(self, data):
        if hasattr(data, 'dict'):
            data = data.dict()
        elif hasattr(data, 'copy'):
            data = data.copy()

        # Resolve Plan_Id
        if 'Plan_Id' in data and isinstance(data['Plan_Id'], str) and not data['Plan_Id'].isdigit():
            p = Plan.objects.filter(Q(Plan_Id__iexact=data['Plan_Id']) | Q(Plan_Name__iexact=data['Plan_Id'])).first()
            if p:
                data['Plan_Id'] = p.id
        elif 'Plan' in data and 'Plan_Id' not in data:
            val = data.get('Plan')
            if isinstance(val, str) and not val.isdigit():
                p = Plan.objects.filter(Q(Plan_Id__iexact=val) | Q(Plan_Name__iexact=val)).first()
                if p:
                    data['Plan_Id'] = p.id
            elif isinstance(val, (int, str)) and str(val).isdigit():
                data['Plan_Id'] = int(val)

        # Resolve Feature_Id
        if 'Feature_Id' in data and isinstance(data['Feature_Id'], str) and not data['Feature_Id'].isdigit():
            f = ProductFeature.objects.filter(Q(Feature_Id__iexact=data['Feature_Id']) | Q(Feature_Code__iexact=data['Feature_Id']) | Q(Feature_Name__iexact=data['Feature_Id'])).first()
            if f:
                data['Feature_Id'] = f.id
        elif 'Feature' in data and 'Feature_Id' not in data:
            val = data.get('Feature')
            if isinstance(val, str) and not val.isdigit():
                f = ProductFeature.objects.filter(Q(Feature_Id__iexact=val) | Q(Feature_Code__iexact=val) | Q(Feature_Name__iexact=val)).first()
                if f:
                    data['Feature_Id'] = f.id
            elif isinstance(val, (int, str)) and str(val).isdigit():
                data['Feature_Id'] = int(val)

        # Default fallback for Organization_Id, Created_By, Updated_By if missing
        if not data.get('Organization_Id'):
            first_org = Userorganizationmaster.objects.first()
            if first_org:
                data['Organization_Id'] = first_org.id
        if not data.get('Created_By'):
            first_user = UserAdmin.objects.first()
            if first_user:
                data['Created_By'] = first_user.id
        if not data.get('Updated_By'):
            data['Updated_By'] = data.get('Created_By')

        return super().to_internal_value(data)

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        ret['PlanFeature_Id'] = getattr(instance, 'PlanFeature_Id', None)
        return ret

    def get_created_by_name(self, obj):
        try:
            if obj.Created_By:
                first = getattr(obj.Created_By, 'First_Name', '') or ''
                last = getattr(obj.Created_By, 'Last_Name', '') or ''
                full = f"{first} {last}".strip()
                return full or getattr(obj.Created_By, 'username', '')
        except Exception:
            pass
        return None

    def get_updated_by_name(self, obj):
        try:
            if obj.Updated_By:
                first = getattr(obj.Updated_By, 'First_Name', '') or ''
                last = getattr(obj.Updated_By, 'Last_Name', '') or ''
                full = f"{first} {last}".strip()
                return full or getattr(obj.Updated_By, 'username', '')
        except Exception:
            pass
        return None

    def get_organization_name(self, obj):
        try:
            if obj.Organization_Id:
                return getattr(obj.Organization_Id, 'Organization_Name', None) or str(obj.Organization_Id)
        except Exception:
            pass
        return None

    def get_product_name(self, obj):
        try:
            if obj.Product_Id:
                return getattr(obj.Product_Id, 'Product_Name', None)
        except Exception:
            pass
        return None

    def get_features(self, obj):
        try:
            qs = getattr(obj, 'active_catalog_features', None)
            if qs is None:
                qs = obj.owned_features.filter(Is_Deleted=False)
                if obj.Product_Id_id:
                    qs = qs.filter(Q(Product_Id_id=obj.Product_Id_id) | Q(Product_Id__isnull=True))
            return [
                {
                    'id': f.id,
                    'Feature_Id': f.Feature_Id,
                    'Feature_Code': f.Feature_Code,
                    'Feature_Name': f.Feature_Name,
                    'Description': f.Description,
                    'Is_Active': f.Is_Active,
                    'Product_Id': f.Product_Id_id,
                    'Module_Id': f.Module_Id_id,
                }
                for f in qs
            ]
        except Exception:
            return []

    def get_plan_name(self, obj):
        try:
            if obj.Plan_Id:
                return getattr(obj.Plan_Id, 'Plan_Name', None) or str(obj.Plan_Id)
        except Exception:
            pass
        return None

    def get_feature_name(self, obj):
        try:
            if obj.Feature_Id:
                return getattr(obj.Feature_Id, 'Feature_Name', None) or str(obj.Feature_Id)
        except Exception:
            pass
        return None

    def get_feature_code(self, obj):
        try:
            if obj.Feature_Id:
                return getattr(obj.Feature_Id, 'Feature_Code', None) or str(obj.Feature_Id)
        except Exception:
            pass
        return None


class PlanFeatureSerializers(PlanFeatureSerializer):
    class Meta(PlanFeatureSerializer.Meta):
        fields = '__all__'
        depth = 1


class PlanLimitSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField(read_only=True)
    updated_by_name = serializers.SerializerMethodField(read_only=True)
    organization_name = serializers.SerializerMethodField(read_only=True)
    plan_name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = PlanLimit
        fields = '__all__'

    def to_internal_value(self, data):
        if hasattr(data, 'dict'):
            data = data.dict()
        elif hasattr(data, 'copy'):
            data = data.copy()

        # Handle PlanLimit_Id / Limit_Code mapping
        if 'PlanLimit_Id' in data and not data.get('Limit_Code'):
            data['Limit_Code'] = data['PlanLimit_Id']

        # Resolve Plan_Id
        if 'Plan_Id' in data and isinstance(data['Plan_Id'], str) and not data['Plan_Id'].isdigit():
            p = Plan.objects.filter(Q(Plan_Id__iexact=data['Plan_Id']) | Q(Plan_Name__iexact=data['Plan_Id'])).first()
            if p:
                data['Plan_Id'] = p.id
        elif 'Plan' in data and 'Plan_Id' not in data:
            val = data.get('Plan')
            if isinstance(val, str) and not val.isdigit():
                p = Plan.objects.filter(Q(Plan_Id__iexact=val) | Q(Plan_Name__iexact=val)).first()
                if p:
                    data['Plan_Id'] = p.id
            elif isinstance(val, (int, str)) and str(val).isdigit():
                data['Plan_Id'] = int(val)

        # Default fallback for Organization_Id, Created_By, Updated_By if missing
        if not data.get('Organization_Id'):
            first_org = Userorganizationmaster.objects.first()
            if first_org:
                data['Organization_Id'] = first_org.id
        if not data.get('Created_By'):
            first_user = UserAdmin.objects.first()
            if first_user:
                data['Created_By'] = first_user.id
        if not data.get('Updated_By'):
            data['Updated_By'] = data.get('Created_By')

        return super().to_internal_value(data)

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        ret['PlanLimit_Id'] = getattr(instance, 'PlanLimit_Id', None)
        return ret

    def get_created_by_name(self, obj):
        try:
            if obj.Created_By:
                first = getattr(obj.Created_By, 'First_Name', '') or ''
                last = getattr(obj.Created_By, 'Last_Name', '') or ''
                full = f"{first} {last}".strip()
                return full or getattr(obj.Created_By, 'username', '')
        except Exception:
            pass
        return None

    def get_updated_by_name(self, obj):
        try:
            if obj.Updated_By:
                first = getattr(obj.Updated_By, 'First_Name', '') or ''
                last = getattr(obj.Updated_By, 'Last_Name', '') or ''
                full = f"{first} {last}".strip()
                return full or getattr(obj.Updated_By, 'username', '')
        except Exception:
            pass
        return None

    def get_organization_name(self, obj):
        try:
            if obj.Organization_Id:
                return getattr(obj.Organization_Id, 'Organization_Name', None) or str(obj.Organization_Id)
        except Exception:
            pass
        return None

    def get_product_name(self, obj):
        try:
            if obj.Product_Id:
                return getattr(obj.Product_Id, 'Product_Name', None)
        except Exception:
            pass
        return None

    def get_features(self, obj):
        try:
            qs = getattr(obj, 'active_catalog_features', None)
            if qs is None:
                qs = obj.owned_features.filter(Is_Deleted=False)
                if obj.Product_Id_id:
                    qs = qs.filter(Q(Product_Id_id=obj.Product_Id_id) | Q(Product_Id__isnull=True))
            return [
                {
                    'id': f.id,
                    'Feature_Id': f.Feature_Id,
                    'Feature_Code': f.Feature_Code,
                    'Feature_Name': f.Feature_Name,
                    'Description': f.Description,
                    'Is_Active': f.Is_Active,
                    'Product_Id': f.Product_Id_id,
                    'Module_Id': f.Module_Id_id,
                }
                for f in qs
            ]
        except Exception:
            return []

    def get_plan_name(self, obj):
        try:
            if obj.Plan_Id:
                return getattr(obj.Plan_Id, 'Plan_Name', None) or str(obj.Plan_Id)
        except Exception:
            pass
        return None


class PlanLimitSerializers(PlanLimitSerializer):
    class Meta(PlanLimitSerializer.Meta):
        fields = '__all__'
        depth = 1


class ProductConfigurationWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductConfiguration
        fields = (
            'General_Settings',
            'Module_Configuration',
            'Feature_Controls',
            'Integrations',
            'Branding',
            'Advanced_Settings',
            'Configuration_Status',
            'Is_Active',
        )


class ProductConfigurationSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField(read_only=True)
    updated_by_name = serializers.SerializerMethodField(read_only=True)
    organization_name = serializers.SerializerMethodField(read_only=True)
    product_name = serializers.SerializerMethodField(read_only=True)
    product_code = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = ProductConfiguration
        fields = '__all__'

    def to_internal_value(self, data):
        if hasattr(data, 'dict'):
            data = data.dict()
        elif hasattr(data, 'copy'):
            data = data.copy()

        # Product resolution if string or dict
        if 'Product_Id' in data or 'Product' in data or 'product_id' in data:
            prod_val = data.get('Product_Id') or data.get('Product') or data.get('product_id')
            if isinstance(prod_val, str) and not prod_val.isdigit():
                prod = ProductMaster.objects.filter(Q(Product_Code__iexact=prod_val) | Q(Product_Name__iexact=prod_val)).first()
                if prod:
                    data['Product_Id'] = prod.id
            elif isinstance(prod_val, int) or (isinstance(prod_val, str) and prod_val.isdigit()):
                data['Product_Id'] = int(prod_val)
            elif hasattr(prod_val, 'id'):
                data['Product_Id'] = prod_val.id

        # JSON field parsing if passed as string
        for json_field in ['General_Settings', 'Module_Configuration', 'Feature_Controls', 'Integrations', 'Branding', 'Advanced_Settings']:
            if json_field in data and isinstance(data[json_field], str):
                try:
                    data[json_field] = json.loads(data[json_field])
                except Exception:
                    data[json_field] = {}

        # Default fallback for Organization_Id, Created_By, Updated_By if missing
        if self.instance is None and not data.get('Organization_Id'):
            first_org = Userorganizationmaster.objects.first()
            if first_org:
                data['Organization_Id'] = first_org.id
        if self.instance is None and not data.get('Created_By'):
            first_user = UserAdmin.objects.first()
            if first_user:
                data['Created_By'] = first_user.id
        if self.instance is None and not data.get('Updated_By'):
            data['Updated_By'] = data.get('Created_By')

        return super().to_internal_value(data)

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        ret['Configuration_Id'] = getattr(instance, 'Configuration_Id', None)
        return ret

    def get_created_by_name(self, obj):
        try:
            if obj.Created_By:
                first = getattr(obj.Created_By, 'First_Name', '') or ''
                last = getattr(obj.Created_By, 'Last_Name', '') or ''
                full = f"{first} {last}".strip()
                return full or getattr(obj.Created_By, 'username', '')
        except Exception:
            pass
        return None

    def get_updated_by_name(self, obj):
        try:
            if obj.Updated_By:
                first = getattr(obj.Updated_By, 'First_Name', '') or ''
                last = getattr(obj.Updated_By, 'Last_Name', '') or ''
                full = f"{first} {last}".strip()
                return full or getattr(obj.Updated_By, 'username', '')
        except Exception:
            pass
        return None

    def get_organization_name(self, obj):
        try:
            if obj.Organization_Id:
                return getattr(obj.Organization_Id, 'Organization_Name', None) or str(obj.Organization_Id)
        except Exception:
            pass
        return None

    def get_product_name(self, obj):
        try:
            if obj.Product_Id:
                return getattr(obj.Product_Id, 'Product_Name', None)
        except Exception:
            pass
        return None

    def get_features(self, obj):
        try:
            qs = getattr(obj, 'active_catalog_features', None)
            if qs is None:
                qs = obj.owned_features.filter(Is_Deleted=False)
                if obj.Product_Id_id:
                    qs = qs.filter(Q(Product_Id_id=obj.Product_Id_id) | Q(Product_Id__isnull=True))
            return [
                {
                    'id': f.id,
                    'Feature_Id': f.Feature_Id,
                    'Feature_Code': f.Feature_Code,
                    'Feature_Name': f.Feature_Name,
                    'Description': f.Description,
                    'Is_Active': f.Is_Active,
                    'Product_Id': f.Product_Id_id,
                    'Module_Id': f.Module_Id_id,
                }
                for f in qs
            ]
        except Exception:
            return []

    def get_product_name(self, obj):
        try:
            if obj.Product_Id:
                return getattr(obj.Product_Id, 'Product_Name', None) or str(obj.Product_Id)
        except Exception:
            pass
        return None

    def get_product_code(self, obj):
        try:
            if obj.Product_Id:
                return getattr(obj.Product_Id, 'Product_Code', None) or str(obj.Product_Id)
        except Exception:
            pass
        return None


class ProductConfigurationSerializers(ProductConfigurationSerializer):
    class Meta(ProductConfigurationSerializer.Meta):
        fields = '__all__'
        depth = 1


class ProductEditionSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField(read_only=True)
    updated_by_name = serializers.SerializerMethodField(read_only=True)
    organization_name = serializers.SerializerMethodField(read_only=True)
    product_name = serializers.SerializerMethodField(read_only=True)
    product_code = serializers.SerializerMethodField(read_only=True)

    Category_id = serializers.IntegerField(source='Product_Id.Category_id_id', read_only=True, default=None)
    Category_Name = serializers.SerializerMethodField()

    def get_Category_Name(self, obj):
        product = obj.Product_Id
        if product.Category_id:
            return product.Category_id.Category_Name
        return product.Category

    class Meta:
        model = ProductEdition
        fields = '__all__'
        read_only_fields = ('Edition_Id',)

    def to_internal_value(self, data):
        if hasattr(data, 'dict'):
            data = data.dict()
        elif hasattr(data, 'copy'):
            data = data.copy()

        # Product resolution if string or dict
        if 'Product_Id' in data or 'Product' in data or 'product_id' in data:
            prod_val = data.get('Product_Id') or data.get('Product') or data.get('product_id')
            if isinstance(prod_val, str) and not prod_val.isdigit():
                prod = ProductMaster.objects.filter(Q(Product_Code__iexact=prod_val) | Q(Product_Name__iexact=prod_val)).first()
                if prod:
                    data['Product_Id'] = prod.id
            elif isinstance(prod_val, int) or (isinstance(prod_val, str) and prod_val.isdigit()):
                data['Product_Id'] = int(prod_val)
            elif hasattr(prod_val, 'id'):
                data['Product_Id'] = prod_val.id

        # Fallback to first ProductMaster if missing
        if self.instance is None and not data.get('Product_Id'):
            first_prod = ProductMaster.objects.first()
            if first_prod:
                data['Product_Id'] = first_prod.id

        # Default fallback for Organization_Id, Created_By, Updated_By if missing
        if self.instance is None and not data.get('Organization_Id'):
            first_org = Userorganizationmaster.objects.first()
            if first_org:
                data['Organization_Id'] = first_org.id
        if self.instance is None and not data.get('Created_By'):
            first_user = UserAdmin.objects.first()
            if first_user:
                data['Created_By'] = first_user.id
        if self.instance is None and not data.get('Updated_By'):
            data['Updated_By'] = data.get('Created_By')

        return super().to_internal_value(data)

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        ed_id = getattr(instance, 'Edition_Id', None) or getattr(instance, 'Edition_Code', None)
        ret['Edition_Id'] = ed_id
        if not ret.get('Edition_Code'):
            ret['Edition_Code'] = ed_id
        return ret

    def get_created_by_name(self, obj):
        try:
            if obj.Created_By:
                first = getattr(obj.Created_By, 'First_Name', '') or ''
                last = getattr(obj.Created_By, 'Last_Name', '') or ''
                full = f"{first} {last}".strip()
                return full or getattr(obj.Created_By, 'username', '')
        except Exception:
            pass
        return None

    def get_updated_by_name(self, obj):
        try:
            if obj.Updated_By:
                first = getattr(obj.Updated_By, 'First_Name', '') or ''
                last = getattr(obj.Updated_By, 'Last_Name', '') or ''
                full = f"{first} {last}".strip()
                return full or getattr(obj.Updated_By, 'username', '')
        except Exception:
            pass
        return None

    def get_organization_name(self, obj):
        try:
            if obj.Organization_Id:
                return getattr(obj.Organization_Id, 'Organization_Name', None) or str(obj.Organization_Id)
        except Exception:
            pass
        return None

    def get_product_name(self, obj):
        try:
            if obj.Product_Id:
                return getattr(obj.Product_Id, 'Product_Name', None)
        except Exception:
            pass
        return None

    def get_features(self, obj):
        try:
            qs = getattr(obj, 'active_catalog_features', None)
            if qs is None:
                qs = obj.owned_features.filter(Is_Deleted=False)
                if obj.Product_Id_id:
                    qs = qs.filter(Q(Product_Id_id=obj.Product_Id_id) | Q(Product_Id__isnull=True))
            return [
                {
                    'id': f.id,
                    'Feature_Id': f.Feature_Id,
                    'Feature_Code': f.Feature_Code,
                    'Feature_Name': f.Feature_Name,
                    'Description': f.Description,
                    'Is_Active': f.Is_Active,
                    'Product_Id': f.Product_Id_id,
                    'Module_Id': f.Module_Id_id,
                }
                for f in qs
            ]
        except Exception:
            return []

    def get_product_name(self, obj):
        try:
            if obj.Product_Id:
                return getattr(obj.Product_Id, 'Product_Name', None) or str(obj.Product_Id)
        except Exception:
            pass
        return None

    def get_product_code(self, obj):
        try:
            if obj.Product_Id:
                return getattr(obj.Product_Id, 'Product_Code', None) or str(obj.Product_Id)
        except Exception:
            pass
        return None




class ProductEditionSerializers(ProductEditionSerializer):
    class Meta(ProductEditionSerializer.Meta):
        fields = '__all__'
        depth = 1


class ProductMasterSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField(read_only=True)
    updated_by_name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = ProductMaster
        fields = '__all__'

    def to_internal_value(self, data):
        if hasattr(data, 'dict'):
            data = data.dict()
        elif hasattr(data, 'copy'):
            data = data.copy()

        # Cloudflare_Public_Id resolution (supports list, JSON string, or legacy Cloudinary_Public_Id)
        if 'Cloudflare_Public_Id' in data or 'Cloudinary_Public_Id' in data:
            cf_val = data.get('Cloudflare_Public_Id') or data.get('Cloudinary_Public_Id')
            if isinstance(cf_val, str):
                try:
                    cf_val = json.loads(cf_val)
                except Exception:
                    cf_val = [c.strip() for c in cf_val.split(',') if c.strip()]
            if not isinstance(cf_val, list):
                cf_val = [cf_val] if cf_val else []
            data['Cloudflare_Public_Id'] = cf_val

        # Features resolution
        if 'Features' in data and isinstance(data['Features'], str):
            try:
                data['Features'] = json.loads(data['Features'])
            except Exception:
                data['Features'] = [f.strip() for f in data['Features'].split(',') if f.strip()]

        # Clean legacy keys
        data.pop('Image', None)
        data.pop('Images', None)
        data.pop('Cloudinary_Public_Id', None)

        # Default fallback for Organization_Id, Created_By, Updated_By if missing
        if not data.get('Organization_Id'):
            first_org = Userorganizationmaster.objects.first()
            if first_org:
                data['Organization_Id'] = first_org.id
        if not data.get('Created_By'):
            first_user = UserAdmin.objects.first()
            if first_user:
                data['Created_By'] = first_user.id
        if not data.get('Updated_By'):
            data['Updated_By'] = data.get('Created_By')

        return super().to_internal_value(data)

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        ret['Product_Id'] = getattr(instance, 'Product_Id', None)
        return ret

    def get_created_by_name(self, obj):
        try:
            if obj.Created_By:
                first = getattr(obj.Created_By, 'First_Name', '') or ''
                last = getattr(obj.Created_By, 'Last_Name', '') or ''
                full = f"{first} {last}".strip()
                return full or getattr(obj.Created_By, 'username', '')
        except Exception:
            pass
        return None

    def get_updated_by_name(self, obj):
        try:
            if obj.Updated_By:
                first = getattr(obj.Updated_By, 'First_Name', '') or ''
                last = getattr(obj.Updated_By, 'Last_Name', '') or ''
                full = f"{first} {last}".strip()
                return full or getattr(obj.Updated_By, 'username', '')
        except Exception:
            pass
        return None


class ProductMasterSerializers(ProductMasterSerializer):
    class Meta(ProductMasterSerializer.Meta):
        fields = '__all__'
        depth = 1


def resolve_product_id(data):
    prod_val = None
    for key in ['Product_Id', 'Product_id', 'product_id', 'Product', 'product', 'product_type', 'Producttype']:
        if key in data and data[key] is not None and str(data[key]).strip() != '':
            prod_val = data[key]
            break
    if prod_val is not None:
        if isinstance(prod_val, str) and not str(prod_val).isdigit():
            prod = ProductMaster.objects.filter(
                Q(Product_Code__iexact=prod_val) | Q(Product_Name__iexact=prod_val)
            ).first()
            if prod:
                return prod.id
        elif isinstance(prod_val, int) or (isinstance(prod_val, str) and str(prod_val).isdigit()):
            return int(prod_val)
        elif hasattr(prod_val, 'id'):
            return prod_val.id
    return None


def enrich_product_representation(instance, ret):
    prod = getattr(instance, 'Product_Id', None)
    if not prod:
        # Check if model has 'Product' attribute as FK (like Plan)
        prod = getattr(instance, 'Product', None)
        if hasattr(prod, 'id') and not isinstance(prod, ProductMaster):
            # In case Product is something else
            pass
    if prod and hasattr(prod, 'id'):
        ret['Product_Id'] = prod.id
        ret['Product_id'] = prod.id
        ret['Product_name'] = getattr(prod, 'Product_Name', None)
        ret['Product_code'] = getattr(prod, 'Product_Code', None)
        ret['product_name'] = getattr(prod, 'Product_Name', None)
        ret['product_code'] = getattr(prod, 'Product_Code', None)
        ret['Product'] = getattr(prod, 'Product_Name', None) or getattr(prod, 'Product_Code', None)
    else:
        ret['Product_Id'] = None
        ret['Product_id'] = None
        ret['Product_name'] = None
        ret['Product_code'] = None
        ret['product_name'] = None
        ret['product_code'] = None
        ret['Product'] = None
    return ret


def normalize_tax_fields(data, instance=None, base_amount_keys=None, serializer_instance=None):
    if hasattr(data, 'dict'):
        data = data.dict()
    elif hasattr(data, 'copy'):
        data = data.copy()

    # Normalize Tax key
    if 'tax' in data and 'Tax' not in data:
        data['Tax'] = data['tax']

    # Normalize TaxPercentage key
    for k in ['tax_percentage', 'taxpercentage', 'tax_percent']:
        if k in data and 'TaxPercentage' not in data:
            data['TaxPercentage'] = data[k]
            break

    # Normalize TaxAmount key
    for k in ['tax_amount', 'taxamount']:
        if k in data and 'TaxAmount' not in data:
            data['TaxAmount'] = data[k]
            break

    # Normalize TotalAmount key
    for k in ['total_amount', 'totalamount']:
        if k in data and 'TotalAmount' not in data:
            data['TotalAmount'] = data[k]
            break

    # Auto-calculate TaxAmount and TotalAmount if base amount & TaxPercentage available
    try:
        tax_pct = None
        if 'TaxPercentage' in data and data['TaxPercentage'] is not None and str(data['TaxPercentage']).strip() != '':
            tax_pct = float(data['TaxPercentage'])
        elif instance and getattr(instance, 'TaxPercentage', None) is not None:
            tax_pct = float(instance.TaxPercentage)

        base_amount = None
        candidate_keys = base_amount_keys or [
            'UnitPrice', 'Price', 'Amount_Per_User', 'Total_Amount',
            'addonTotalAmount', 'addonPerAmount', 'UserTotalAmount', 'UserPerAmount',
            'storageTotalAmount', 'storagePerAmount', 'PlanNetAmount', 'PlangrossAmount'
        ]
        for bk in candidate_keys:
            if bk in data and data[bk] is not None and str(data[bk]).strip() != '':
                base_amount = float(data[bk])
                break
            elif instance and getattr(instance, bk, None) is not None:
                base_amount = float(getattr(instance, bk))
                break

        if base_amount is not None and tax_pct is not None:
            if 'TaxAmount' not in data or data['TaxAmount'] is None or str(data['TaxAmount']).strip() == '':
                data['TaxAmount'] = round(base_amount * tax_pct / 100.0, 2)
            else:
                data['TaxAmount'] = float(data['TaxAmount'])

            # Only set TotalAmount if model has TotalAmount field or it was provided
            model_cls = None
            if serializer_instance:
                model_cls = getattr(getattr(serializer_instance, 'Meta', None), 'model', None)
            has_total_field = False
            if model_cls:
                try:
                    model_cls._meta.get_field('TotalAmount')
                    has_total_field = True
                except Exception:
                    pass

            if has_total_field or 'TotalAmount' in data or (instance and hasattr(instance, 'TotalAmount')):
                if 'TotalAmount' not in data or data['TotalAmount'] is None or str(data['TotalAmount']).strip() == '':
                    data['TotalAmount'] = round(base_amount + float(data['TaxAmount']), 2)
                else:
                    data['TotalAmount'] = float(data['TotalAmount'])
    except (ValueError, TypeError):
        pass
    return data


def enrich_tax_representation(instance, ret):
    if hasattr(instance, 'Tax'):
        ret['Tax'] = instance.Tax
    if hasattr(instance, 'TaxPercentage'):
        ret['TaxPercentage'] = instance.TaxPercentage or 0
    if hasattr(instance, 'TaxAmount'):
        ret['TaxAmount'] = instance.TaxAmount or 0
    if hasattr(instance, 'TotalAmount'):
        ret['TotalAmount'] = instance.TotalAmount or 0
    return ret


class ProductMasterSerializerMixin:
    def to_internal_value(self, data):
        if hasattr(data, 'dict'):
            data = data.dict()
        elif hasattr(data, 'copy'):
            data = data.copy()
        prod_id = resolve_product_id(data)
        if prod_id is not None:
            data['Product_Id'] = prod_id
        data = normalize_tax_fields(data, getattr(self, 'instance', None), serializer_instance=self)
        return super().to_internal_value(data)

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        enrich_product_representation(instance, ret)
        enrich_tax_representation(instance, ret)
        return ret


def _enrich_plan_representation(instance, ret):
    """Attach normalized pricing, product, feature, and quota fields to serialized Plan data."""
    ret['PlanDetails'] = instance.Description or ""
    ret['Addstorage'] = 0
    ret['Billing_Cycle'] = instance.billing_cycle
    ret['billing_cycle'] = instance.billing_cycle
    ret['Tax'] = instance.Tax
    ret['TaxPercentage'] = instance.TaxPercentage or 0
    ret['TaxAmount'] = instance.TaxAmount or 0
    ret['TotalAmount'] = instance.TotalAmount or 0
    ret['is_limited'] = bool(instance.is_limited)
    ret['Plan_Code'] = instance.Plan_Id

    effective_unit = float(instance.UnitPrice or 0)
    effective_month = float(instance.Planmonth_price if instance.Planmonth_price is not None else effective_unit)
    is_free_type = str(instance.Plantype or '').strip().lower() == 'free'
    ret['is_free'] = is_free_type or (effective_unit == 0 and effective_month == 0)

    feature_names = []
    seen_features = set()
    if isinstance(instance.Plan_price, list):
        for item in instance.Plan_price:
            if isinstance(item, dict):
                fname = str(item.get('feature_name') or item.get('name') or '').strip()
            else:
                fname = str(item or '').strip()
            if fname and fname.lower() not in seen_features:
                seen_features.add(fname.lower())
                feature_names.append(fname)

    plan_feature_rows = []
    try:
        for pf in instance.plan_features.filter(Is_Deleted=False, Is_Active=True).select_related('Feature_Id'):
            fname = pf.Feature_Id.Feature_Name if pf.Feature_Id else None
            if fname and pf.Is_Included and fname.lower() not in seen_features:
                seen_features.add(fname.lower())
                feature_names.append(fname)
            plan_feature_rows.append({
                'id': pf.id,
                'PlanFeature_Id': pf.PlanFeature_Id,
                'Feature_Id': pf.Feature_Id_id,
                'Feature_Code': pf.Feature_Id.Feature_Code if pf.Feature_Id else None,
                'Feature_Name': fname,
                'Is_Included': pf.Is_Included,
                'Feature_Price': float(pf.Feature_Price or 0),
            })
    except Exception:
        pass

    limit_rows = []
    try:
        for lim in instance.plan_limits.filter(Is_Deleted=False, Is_Active=True):
            limit_rows.append({
                'id': lim.id,
                'PlanLimit_Id': lim.PlanLimit_Id,
                'Limit_Name': lim.Limit_Name,
                'Limit_Code': lim.Limit_Code,
                'Limit_Value': float(lim.Limit_Value) if lim.Limit_Value is not None else None,
                'Unit': lim.Unit,
                'Is_Unlimited': lim.Is_Unlimited,
            })
    except Exception:
        pass

    ret['features'] = feature_names
    ret['plan_features'] = plan_feature_rows
    ret['limits'] = limit_rows

    if instance.Product:
        ret['Product_id'] = instance.Product.id
        ret['Product_name'] = instance.Product.Product_Name
        ret['Product_code'] = instance.Product.Product_Code
        if isinstance(ret.get('Product'), dict):
            ret['Product_details'] = ret['Product']
        ret['Product'] = instance.Product.Product_Name or instance.Product.Product_Code
    else:
        ret['Product_id'] = None
        ret['Product_name'] = None
        ret['Product_code'] = None
        ret['Product'] = None
    return ret


def _enrich_plan_representation(instance, ret):
    """Attach normalized pricing, product, feature, and quota fields to serialized Plan data."""
    ret['PlanDetails'] = instance.Description or ""
    ret['Addstorage'] = 0
    ret['Billing_Cycle'] = instance.billing_cycle
    ret['billing_cycle'] = instance.billing_cycle
    ret['Tax'] = instance.Tax
    ret['TaxPercentage'] = instance.TaxPercentage or 0
    ret['TaxAmount'] = instance.TaxAmount or 0
    ret['TotalAmount'] = instance.TotalAmount or 0
    ret['is_limited'] = bool(instance.is_limited)
    ret['Plan_Code'] = instance.Plan_Id

    effective_unit = float(instance.UnitPrice or 0)
    effective_month = float(instance.Planmonth_price if instance.Planmonth_price is not None else effective_unit)
    is_free_type = str(instance.Plantype or '').strip().lower() == 'free'
    ret['is_free'] = is_free_type or (effective_unit == 0 and effective_month == 0)

    feature_names = []
    seen_features = set()
    if isinstance(instance.Plan_price, list):
        for item in instance.Plan_price:
            if isinstance(item, dict):
                fname = str(item.get('feature_name') or item.get('name') or '').strip()
            else:
                fname = str(item or '').strip()
            if fname and fname.lower() not in seen_features:
                seen_features.add(fname.lower())
                feature_names.append(fname)

    plan_feature_rows = []
    try:
        for pf in instance.plan_features.filter(Is_Deleted=False, Is_Active=True).select_related('Feature_Id'):
            fname = pf.Feature_Id.Feature_Name if pf.Feature_Id else None
            if fname and pf.Is_Included and fname.lower() not in seen_features:
                seen_features.add(fname.lower())
                feature_names.append(fname)
            plan_feature_rows.append({
                'id': pf.id,
                'PlanFeature_Id': pf.PlanFeature_Id,
                'Feature_Id': pf.Feature_Id_id,
                'Feature_Code': pf.Feature_Id.Feature_Code if pf.Feature_Id else None,
                'Feature_Name': fname,
                'Is_Included': pf.Is_Included,
                'Feature_Price': float(pf.Feature_Price or 0),
            })
    except Exception:
        pass

    limit_rows = []
    try:
        for lim in instance.plan_limits.filter(Is_Deleted=False, Is_Active=True):
            limit_rows.append({
                'id': lim.id,
                'PlanLimit_Id': lim.PlanLimit_Id,
                'Limit_Name': lim.Limit_Name,
                'Limit_Code': lim.Limit_Code,
                'Limit_Value': float(lim.Limit_Value) if lim.Limit_Value is not None else None,
                'Unit': lim.Unit,
                'Is_Unlimited': lim.Is_Unlimited,
            })
    except Exception:
        pass

    ret['features'] = feature_names
    ret['plan_features'] = plan_feature_rows
    ret['limits'] = limit_rows

    if instance.Product:
        ret['Product_id'] = instance.Product.id
        ret['Product_name'] = instance.Product.Product_Name
        ret['Product_code'] = instance.Product.Product_Code
        if isinstance(ret.get('Product'), dict):
            ret['Product_details'] = ret['Product']
        ret['Product'] = instance.Product.Product_Name or instance.Product.Product_Code
    else:
        ret['Product_id'] = None
        ret['Product_name'] = None
        ret['Product_code'] = None
        ret['Product'] = None
    return ret


class Planserializer(serializers.ModelSerializer):
    product_name = serializers.SerializerMethodField(read_only=True)
    product_code = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Plan
        exclude = ['Product_Feature']
        extra_kwargs = {
            'Plan_Id': {'required': False},
            'ProductEdition_id': {'required': False, 'allow_null': True},
        }

    def to_internal_value(self, data):
        if hasattr(data, 'dict'):
            data = data.dict()
        elif hasattr(data, 'copy'):
            data = data.copy()

        # Backward compatibility for PlanDetails -> Description
        if 'PlanDetails' in data and not data.get('Description'):
            data['Description'] = data['PlanDetails']
        data.pop('PlanDetails', None)
        data.pop('Addstorage', None)

        # Normalize UI price aliases if sent
        if 'Monthly_Price' in data and 'Planmonth_price' not in data:
            data['Planmonth_price'] = data.pop('Monthly_Price')
        if 'Yearly_Price' in data and 'Planyear_price' not in data:
            data['Planyear_price'] = data.pop('Yearly_Price')
        if 'Price' in data and 'UnitPrice' not in data:
            data['UnitPrice'] = data.pop('Price')

        # Empty-string cleanup for nullable foreign keys & numeric fields
        for nullable_key in [
            'ProductEdition_id', 'Product', 'Planmonth_price', 'Planyear_price',
            'UnitPrice', 'Setupfees', 'No_Of_Users', 'AllocatedStorage',
            'Noofcontacts', 'Noofmonths', 'Trialperiod', 'Max_Leads', 'Max_account',
            'TaxPercentage', 'TaxAmount', 'TotalAmount',
        ]:
            if nullable_key in data and data[nullable_key] == '':
                data[nullable_key] = None

        # Normalize billing_cycle from either 'billing_cycle' or 'Billing_Cycle'
        bc = data.get('billing_cycle') if 'billing_cycle' in data else data.get('Billing_Cycle')
        if bc is not None:
            normalized_bc = str(bc).strip().lower().replace(' ', '_').replace('-', '_')
            valid_bc = {'monthly', 'quarterly', 'half_yearly', 'yearly', 'one_time'}
            if normalized_bc in valid_bc:
                data['billing_cycle'] = normalized_bc
            else:
                label_map = {
                    'halfyearly': 'half_yearly',
                    'semi_annual': 'half_yearly',
                    'semi_annually': 'half_yearly',
                    'annual': 'yearly',
                    'annually': 'yearly',
                    'year': 'yearly',
                    'month': 'monthly',
                    'onetime': 'one_time',
                    'lifetime': 'one_time',
                }
                data['billing_cycle'] = label_map.get(normalized_bc, 'monthly')

        # Normalize is_limited
        if 'is_limited' in data or 'Is_Limited' in data or 'islimited' in data:
            raw_lim = data.get('is_limited') if 'is_limited' in data else (data.get('Is_Limited') if 'Is_Limited' in data else data.get('islimited'))
            if isinstance(raw_lim, str):
                data['is_limited'] = raw_lim.strip().lower() in ('true', '1', 'yes')
            else:
                data['is_limited'] = bool(raw_lim)

        # Normalize Tax / TaxPercentage / TaxAmount / TotalAmount keys
        if 'tax' in data and 'Tax' not in data:
            data['Tax'] = data['tax']
        if 'tax_percentage' in data and 'TaxPercentage' not in data:
            data['TaxPercentage'] = data['tax_percentage']
        elif 'taxpercentage' in data and 'TaxPercentage' not in data:
            data['TaxPercentage'] = data['taxpercentage']
        if 'tax_amount' in data and 'TaxAmount' not in data:
            data['TaxAmount'] = data['tax_amount']
        elif 'taxamount' in data and 'TaxAmount' not in data:
            data['TaxAmount'] = data['taxamount']
        if 'total_amount' in data and 'TotalAmount' not in data:
            data['TotalAmount'] = data['total_amount']
        elif 'totalamount' in data and 'TotalAmount' not in data:
            data['TotalAmount'] = data['totalamount']

        # Auto-calculate TaxAmount and TotalAmount if not provided
        try:
            unit_price = None
            if 'UnitPrice' in data and data['UnitPrice'] is not None and str(data['UnitPrice']).strip() != '':
                unit_price = float(data['UnitPrice'])
            elif self.instance and self.instance.UnitPrice is not None:
                unit_price = float(self.instance.UnitPrice)

            tax_pct = None
            if 'TaxPercentage' in data and data['TaxPercentage'] is not None and str(data['TaxPercentage']).strip() != '':
                tax_pct = float(data['TaxPercentage'])
            elif self.instance and self.instance.TaxPercentage is not None:
                tax_pct = float(self.instance.TaxPercentage)

            if unit_price is not None and tax_pct is not None:
                if 'TaxAmount' not in data or data['TaxAmount'] is None or str(data['TaxAmount']).strip() == '':
                    data['TaxAmount'] = round(unit_price * tax_pct / 100.0, 2)
                else:
                    data['TaxAmount'] = float(data['TaxAmount'])

                if 'TotalAmount' not in data or data['TotalAmount'] is None or str(data['TotalAmount']).strip() == '':
                    data['TotalAmount'] = round(unit_price + float(data['TaxAmount']), 2)
                else:
                    data['TotalAmount'] = float(data['TotalAmount'])
        except (ValueError, TypeError):
            pass

        # Resolve Product (prefer explicit Product_id PK, or resolve string code/name)
        if 'Product_id' in data and data['Product_id'] is not None and 'Product' not in data:
            data['Product'] = data.pop('Product_id')
        if 'Product' in data and data['Product']:
            val = data['Product']
            if isinstance(val, str) and not val.isdigit():
                prod = (
                    ProductMaster.objects.filter(Is_Deleted=False)
                    .filter(Q(Product_Code__iexact=val) | Q(Product_Name__iexact=val))
                    .order_by('-id')
                    .first()
                )
                if not prod:
                    prod = ProductMaster.objects.filter(
                        Q(Product_Code__iexact=val) | Q(Product_Name__iexact=val)
                    ).order_by('-id').first()
                if prod:
                    data['Product'] = prod.id
            elif isinstance(val, int) or (isinstance(val, str) and val.isdigit()):
                data['Product'] = int(val)
            elif hasattr(val, 'id'):
                data['Product'] = val.id

        return super().to_internal_value(data)

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        return _enrich_plan_representation(instance, ret)

    def get_product_name(self, obj):
        return obj.Product.Product_Name if obj.Product else None

    def get_product_code(self, obj):
        return obj.Product.Product_Code if obj.Product else None


from rest_framework import serializers
from authapp.models import Menu
from .models import Plan


class Planserializers(serializers.ModelSerializer):
    menu_tree = serializers.SerializerMethodField()
    product_name = serializers.SerializerMethodField(read_only=True)
    product_code = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Plan
        exclude = ['Product_Feature']
        depth = 1

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        return _enrich_plan_representation(instance, ret)

    def get_product_name(self, obj):
        return obj.Product.Product_Name if obj.Product else None

    def get_product_code(self, obj):
        return obj.Product.Product_Code if obj.Product else None

    def get_menu_tree(self, obj):
        selected_menu_ids = obj.menu.values_list("id", flat=True)

        root_menus = Menu.objects.filter(
            id__in=selected_menu_ids,
            parent__isnull=True,
            Is_Deleted=False,
            is_active=True
        ).order_by("display_order")

        return self.build_tree(root_menus, selected_menu_ids)

    def build_tree(self, menus, selected_menu_ids):
        tree = []

        for menu in menus:
            children = Menu.objects.filter(
                parent=menu,
                Is_Deleted=False,
                is_active=True
            ).order_by("display_order")

            tree.append({
                "id": menu.id,
                "name": menu.name,
                "code": menu.code,
                "menu_type": menu.menu_type,
                "icon": menu.icon,
                "route": menu.route,
                "selected": menu.id in selected_menu_ids,
                "children": self.build_tree(children, selected_menu_ids)
            })

        return tree

#     def get_role_details(self, obj):
#         if not obj.role:
#             return None

#         from authapp.serializers import RoleSerializer, MenuSerializer
#         from authapp.models import Menu

#         role_data = RoleSerializer(obj.role).data
#         try:
#             permissions = obj.role.permissions
#             permission_codes = permissions.permission_codes
#             role_data['permissions'] = permission_codes

#             # Fetch all active menus matching the permission codes
#             all_permitted = Menu.objects.filter(code__in=permission_codes, is_active=True)

#             # Find menus that act as roots (either no parent, or parent is not in permissions)
#             root_menus = [
#                 m for m in all_permitted
#                 if not m.parent or m.parent.code not in permission_codes
#             ]
#             role_data['menus'] = MenuSerializer(root_menus, many=True, context={'permission_codes': permission_codes}).data
#         except Exception:
#             role_data['permissions'] = []
#             role_data['menus'] = []

#         return role_data

class CustomerRelationMixin:
    """Exclude credentials from DRF's automatically generated nested fields."""

    def get_fields(self):
        fields = super().get_fields()
        self._remove_credentials(fields)
        return fields

    @classmethod
    def _remove_credentials(cls, fields):
        for field in fields.values():
            nested = getattr(field, 'child', field)
            if isinstance(nested, serializers.ModelSerializer):
                for name in list(nested.fields):
                    if any(key in name.lower() for key in ('password', 'secret', 'token')):
                        nested.fields.pop(name)
                cls._remove_credentials(nested.fields)


class Subscriptionserializer(ProductMasterSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = Subscriptions
        fields = '__all__'

class Subscriptionserializers(CustomerRelationMixin, ProductMasterSerializerMixin, serializers.ModelSerializer):
    effective_status = serializers.SerializerMethodField()
    licensed_seats = serializers.SerializerMethodField()

    def get_effective_status(self, obj):
        from django.utils import timezone
        from .services.customer_overview_service import subscription_state
        return subscription_state(obj, timezone.localdate())

    def get_licensed_seats(self, obj):
        from .services.customer_overview_service import subscription_seats
        return subscription_seats(obj)

    class Meta:
        model = Subscriptions
        fields = '__all__'
        depth = 1

class Storagemasterserializer(ProductMasterSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = Storagemaster
        fields = '__all__'


class InvoiceLineItemSerializer(ProductMasterSerializerMixin, serializers.ModelSerializer):
    Product_Name = serializers.SerializerMethodField(read_only=True)
    Product_Code = serializers.SerializerMethodField(read_only=True)
    Plan_Name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = InvoiceLineItem
        fields = '__all__'

    def get_Product_Name(self, obj):
        try:
            return obj.Product_Id.Product_Name if obj.Product_Id else ""
        except Exception:
            return ""

    def get_Product_Code(self, obj):
        try:
            return obj.Product_Id.Product_Code if obj.Product_Id else ""
        except Exception:
            return ""

    def get_Plan_Name(self, obj):
        try:
            return obj.Plan_Id.Plan_Name if obj.Plan_Id else ""
        except Exception:
            return ""


class Invoiceserializer(ProductMasterSerializerMixin, serializers.ModelSerializer):
    Customer_Name = serializers.SerializerMethodField()
    items = InvoiceLineItemSerializer(many=True, read_only=True)
    InvoiceAmount = serializers.FloatField(required=False, default=0.0)
    TaxAmount = serializers.FloatField(required=False, default=0.0)
    NetAmount = serializers.FloatField(required=False, default=0.0)

    class Meta:
        model = Invoice
        fields = '__all__'

    def get_Customer_Name(self, obj):
        try:
            if obj.Customer_Id:
                return (
                    obj.Customer_Id.Contact_Name or
                    obj.Customer_Id.Account_Owner or
                    obj.Customer_Id.Organization_Name or
                    ""
                )
        except Exception:
            pass
        return ""

    def to_internal_value(self, data):
        if hasattr(data, 'dict'):
            data = data.dict()
        elif hasattr(data, 'copy'):
            data = data.copy()

        items = data.get('items', [])
        if items and isinstance(items, list):
            calc_inv_amt = 0.0
            calc_tax_amt = 0.0
            for item in items:
                qty = float(item.get('Quantity', 1) or 1)
                unit_price = float(item.get('UnitPrice', 0) or 0)
                line_base = qty * unit_price
                tax_pct = float(item.get('TaxPercentage', 0) or 0)
                line_tax = round(line_base * (tax_pct / 100.0), 2)
                calc_inv_amt += line_base
                calc_tax_amt += line_tax

            if 'InvoiceAmount' not in data or data.get('InvoiceAmount') is None or data.get('InvoiceAmount') == '':
                data['InvoiceAmount'] = round(calc_inv_amt, 2)
            if 'TaxAmount' not in data or data.get('TaxAmount') is None or data.get('TaxAmount') == '':
                data['TaxAmount'] = round(calc_tax_amt, 2)
            if 'NetAmount' not in data or data.get('NetAmount') is None or data.get('NetAmount') == '':
                data['NetAmount'] = round(float(data['InvoiceAmount']) + float(data['TaxAmount']), 2)
            if len(items) > 1:
                data['Is_Combined'] = True

        return super().to_internal_value(data)

    @transaction.atomic
    def create(self, validated_data):
        items_data = self.initial_data.get('items', [])

        # If items are provided in raw request data, calculate totals if not given
        if items_data and isinstance(items_data, list):
            calc_inv_amt = 0.0
            calc_tax_amt = 0.0
            for item in items_data:
                qty = float(item.get('Quantity', 1) or 1)
                unit_price = float(item.get('UnitPrice', 0) or 0)
                line_base = qty * unit_price
                tax_pct = float(item.get('TaxPercentage', 0) or 0)
                line_tax = round(line_base * (tax_pct / 100.0), 2)
                calc_inv_amt += line_base
                calc_tax_amt += line_tax

            if 'InvoiceAmount' not in validated_data or not validated_data.get('InvoiceAmount'):
                validated_data['InvoiceAmount'] = round(calc_inv_amt, 2)
            if 'TaxAmount' not in validated_data or not validated_data.get('TaxAmount'):
                validated_data['TaxAmount'] = round(calc_tax_amt, 2)
            if 'NetAmount' not in validated_data or not validated_data.get('NetAmount'):
                validated_data['NetAmount'] = round(validated_data['InvoiceAmount'] + validated_data['TaxAmount'], 2)
            if len(items_data) > 1:
                validated_data['Is_Combined'] = True

        invoice = super().create(validated_data)

        # Create line items
        if items_data and isinstance(items_data, list):
            for item in items_data:
                prod_id = item.get('Product_Id') or item.get('product_id')
                if isinstance(prod_id, dict):
                    prod_id = prod_id.get('id')

                sub_id = item.get('Subscription_Id') or item.get('subscription_id')
                if isinstance(sub_id, dict):
                    sub_id = sub_id.get('id')

                plan_id = item.get('Plan_Id') or item.get('plan_id')
                if isinstance(plan_id, dict):
                    plan_id = plan_id.get('id')

                qty = int(item.get('Quantity', 1) or 1)
                unit_price = float(item.get('UnitPrice', 0) or 0)
                line_base = qty * unit_price
                tax_pct = float(item.get('TaxPercentage', 0) or 0)
                tax_amt = float(item.get('TaxAmount', 0) or round(line_base * (tax_pct / 100.0), 2))
                tot_amt = float(item.get('TotalAmount', 0) or round(line_base + tax_amt, 2))

                try:
                    product_obj = ProductMaster.objects.get(id=prod_id) if prod_id else None
                except Exception:
                    product_obj = None

                try:
                    sub_obj = Subscriptions.objects.get(id=sub_id) if sub_id else None
                except Exception:
                    sub_obj = None

                try:
                    plan_obj = Plan.objects.get(id=plan_id) if plan_id else None
                except Exception:
                    plan_obj = None

                if product_obj:
                    InvoiceLineItem.objects.create(
                        Invoice_Id=invoice,
                        Product_Id=product_obj,
                        Subscription_Id=sub_obj,
                        Plan_Id=plan_obj,
                        Item_Type=item.get('Item_Type', 'plan'),
                        Description=item.get('Description', ''),
                        Quantity=qty,
                        UnitPrice=unit_price,
                        Tax=item.get('Tax', ''),
                        TaxPercentage=tax_pct,
                        TaxAmount=tax_amt,
                        TotalAmount=tot_amt
                    )
                    invoice.Products.add(product_obj)

                if sub_obj:
                    invoice.Subscriptions.add(sub_obj)

        from .views import apply_invoice
        apply_invoice(invoice, items_data)
        return invoice

    def update(self, instance, validated_data):
        locked = ('InvoiceAmount', 'TaxAmount', 'NetAmount', 'Invoice_Date', 'Customer_Id',
                  'Subscription_Id', 'Product_Id', 'InvoiceFor', 'Organization_Id')
        if instance.tax_details.exists() and any(
                key in validated_data and validated_data[key] != getattr(instance, key) for key in locked):
            raise serializers.ValidationError('Issued invoice tax details are locked.')
        return super().update(instance, validated_data)


class Invoiceserializerdepth(ProductMasterSerializerMixin, serializers.ModelSerializer):
    Customer_Name = serializers.SerializerMethodField()
    items = InvoiceLineItemSerializer(many=True, read_only=True)

    class Meta:
        model = Invoice
        fields = '__all__'
        depth = 1

    def get_Customer_Name(self, obj):
        try:
            if obj.Customer_Id:
                return (
                    obj.Customer_Id.Contact_Name or
                    obj.Customer_Id.Account_Owner or
                    obj.Customer_Id.Organization_Name or
                    ""
                )
        except Exception:
            pass
        return ""


class Invoiceserializers(CustomerRelationMixin, ProductMasterSerializerMixin, serializers.ModelSerializer):
    items = InvoiceLineItemSerializer(many=True, read_only=True)

    class Meta:
        model = Invoice
        fields = '__all__'
        depth = 2


class SubscriptionRequestMixin:
    def get_fields(self):
        fields = super().get_fields()
        fields['Plan_Id'].required = False
        return fields

    def validate(self, attrs):
        attrs = super().validate(attrs)
        sub = attrs.get('Subscription_Id')
        if sub is not None:
            if sub.Is_Deleted or sub.Is_Archived or not sub.Plan_Id_id:
                raise serializers.ValidationError({'Subscription_Id': 'Select a current subscription with a plan.'})
            attrs.update(Plan_Id=sub.Plan_Id, Customer_Id=sub.Customer_Id, Product_Id=sub.Product_Id)
        return attrs


class AddsubscriptionrequestSerializer(SubscriptionRequestMixin, ProductMasterSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = Addsubscriptionrequest
        fields = '__all__'


class AddsubscriptionrequestSerializers(CustomerRelationMixin, ProductMasterSerializerMixin, serializers.ModelSerializer):
    Addonsubscriptionname = serializers.CharField(source='addonMasterid.Addon_Name', default='')
    UnitPrice = serializers.IntegerField(source='addonPerAmount', read_only=True)
    TotalAmount = serializers.IntegerField(source='addonTotalAmount', read_only=True)
    class Meta:
        model = Addsubscriptionrequest
        fields = '__all__'
        depth = 2


class Paymentsserializer(ProductMasterSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = Payments
        fields = '__all__'

class Paymentsserializers(ProductMasterSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = Payments
        fields = '__all__'
        depth = 2

class Additionalstoragerequestserializer(ProductMasterSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = Additionalstoragerequest
        fields = '__all__'


class Additionalstoragerequestserializers(ProductMasterSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = Additionalstoragerequest
        fields = '__all__'
        depth = 1

class Renewalserializer(ProductMasterSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = Renewal
        fields = '__all__'

class Renewalserializers(CustomerRelationMixin, ProductMasterSerializerMixin, serializers.ModelSerializer):
    RenewalDate = serializers.SerializerMethodField()
    Plan_Name = serializers.SerializerMethodField()
    RenewalAmount = serializers.SerializerMethodField()

    class Meta:
        model = Renewal
        fields = '__all__'
        depth = 1

    def get_RenewalDate(self, obj):
        sub = obj.new_Subscription_id or obj.old_Subscription_id
        if sub:
            due = sub.Next_Renewal_Date or sub.Renewal_Date or sub.end_date
            if due:
                return due.isoformat()
        return obj.Customer_Id.Next_Renewal if obj.Customer_Id else None

    def get_Plan_Name(self, obj):
        if obj.RequestedPlan_Id:
            return getattr(obj.RequestedPlan_Id, 'Plan_Name', '') or ''
        if obj.Customer_Id and getattr(obj.Customer_Id, 'Subscribed_Plan', None):
            return obj.Customer_Id.Subscribed_Plan
        return ''

    def get_RenewalAmount(self, obj):
        return obj.PlanNetAmount or obj.PlangrossAmount or 0

class CancelplansSerializer(ProductMasterSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = Cancelplans
        fields = '__all__'


class CancelplansSerializers(ProductMasterSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = Cancelplans
        fields = '__all__'
        depth = 2

class WebsiteVistorsserializer(serializers.ModelSerializer):
    class Meta:
        model = WebsiteVistors
        fields = '__all__'
class WebsiteVistorsserializers(serializers.ModelSerializer):
    class Meta:
        model = WebsiteVistors
        fields = '__all__'
        depth = 1




class AdditionallicenserequestSerializer(SubscriptionRequestMixin, ProductMasterSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = Additionallicenserequest
        fields = '__all__'


class AdditionallicenserequestSerializers(CustomerRelationMixin, ProductMasterSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = Additionallicenserequest
        fields = '__all__'
        depth = 1


# for documentmaster
class DocumentMasterSerializer(serializers.ModelSerializer):
    File = serializers.FileField(required=False, allow_null=True)

    class Meta:
        model = DocumentMaster
        fields = '__all__'


class DocumentMasterSerializers(CustomerRelationMixin, serializers.ModelSerializer):
    class Meta:
        model = DocumentMaster
        fields = '__all__'
        depth = 1


class AccountSerializer(ProductMasterSerializerMixin, serializers.ModelSerializer):
    Account_Id = serializers.CharField(required=False, allow_blank=True, max_length=20)
    Document_Id = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Account
        fields = '__all__'

    def get_Document_Id(self, obj):
        return [doc.Document_Id for doc in obj.documents.all() if doc.Is_Deleted is False]


class AccountSerializers(CustomerRelationMixin, ProductMasterSerializerMixin, serializers.ModelSerializer):
    documents = serializers.SerializerMethodField()
    Document_Id = serializers.SerializerMethodField()

    class Meta:
        model = Account
        fields = '__all__'
        depth = 1

    def get_Document_Id(self, obj):
        return list(obj.documents.filter(Is_Deleted=False).values_list('Document_Id', flat=True))

    def get_documents(self, obj):
        docs = obj.documents.filter(Is_Deleted=False).order_by('-id')
        return DocumentMasterSerializers(docs, many=True).data


##done by 26.03.2026
class AccountMailMasterSerializer(serializers.ModelSerializer):

    class Meta:
        model =AccountMailMaster
        fields = '__all__'

class AccountMailMasterSerializers(CustomerRelationMixin, serializers.ModelSerializer):

    class Meta:
        model =AccountMailMaster
        fields = '__all__'
        depth = 1

class AccountAddressSerializer(serializers.ModelSerializer):

    class Meta:
        model =AccountAddress
        fields = '__all__'

class AccountAddressSerializers(serializers.ModelSerializer):

    class Meta:
        model =AccountAddress
        fields = '__all__'
        depth = 1

class AccountCommunicationSerializer(serializers.ModelSerializer):

    class Meta:
        model =AccountCommunication
        fields = '__all__'

class AccountCommunicationSerializers(serializers.ModelSerializer):

    class Meta:
        model =AccountCommunication
        fields = '__all__'
        depth = 1

class AccountCallsSerializer(serializers.ModelSerializer):

    class Meta:
        model =AccountCalls
        fields = '__all__'

class AccountCallsSerializers(serializers.ModelSerializer):

    class Meta:
        model =AccountCalls
        fields = '__all__'
        depth = 1



class AccountMeetingSerializer(serializers.ModelSerializer):

    class Meta:
        model =AccountMeeting
        fields = '__all__'

class AccountMeetingSerializers(CustomerRelationMixin, serializers.ModelSerializer):

    class Meta:
        model =AccountMeeting
        fields = '__all__'
        depth = 1

class AccountMeetingSerializerss(CustomerRelationMixin, serializers.ModelSerializer):

    class Meta:
        model =AccountMeeting
        fields = '__all__'
        depth = 2


class AccountNotesSerializer(serializers.ModelSerializer):

    class Meta:
        model =AccountNotes
        fields = '__all__'

class AccountNotesSerializers(CustomerRelationMixin, serializers.ModelSerializer):

    class Meta:
        model =AccountNotes
        fields = '__all__'
        depth = 1


class UserMailConfigurationSerializer(serializers.ModelSerializer):

    class Meta:
        model =UserMailConfiguration
        fields = '__all__'

class UserMailConfigurationSerializers(serializers.ModelSerializer):

    class Meta:
        model =UserMailConfiguration
        fields = '__all__'
        depth = 1

class UserRemainderSerializer(serializers.ModelSerializer):
    class Meta:
        model =UserRemainder
        fields = '__all__'

class UserRemainderSerializers(serializers.ModelSerializer):

    class Meta:
        model =UserRemainder
        fields = '__all__'
        depth = 1

class UserFilesandUrlsSerializer(serializers.ModelSerializer):
    class Meta:
        model =UserFilesandUrls
        fields = '__all__'

class UserFilesandUrlsSerializers(serializers.ModelSerializer):
    class Meta:
        model =UserFilesandUrls
        fields = '__all__'
        depth = 1

class ModuleMasterSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField(read_only=True)
    updated_by_name = serializers.SerializerMethodField(read_only=True)
    organization_name = serializers.SerializerMethodField(read_only=True)
    product_name = serializers.SerializerMethodField(read_only=True)
    features = serializers.SerializerMethodField(read_only=True)
    submodules = serializers.SerializerMethodField(read_only=True)

    feature_count = serializers.SerializerMethodField()
    edition_count = serializers.IntegerField(read_only=True, default=0)

    def get_feature_count(self, obj):
        if hasattr(obj, 'catalog_feature_count'):
            return obj.catalog_feature_count
        return obj.owned_features.filter(Is_Deleted=False, Product_Id_id=obj.Product_Id_id).count()

    class Meta:
        model = ModuleMaster
        fields = '__all__'

    def to_internal_value(self, data):
        if hasattr(data, 'dict'):
            data = data.dict()
        elif hasattr(data, 'copy'):
            data = data.copy()

        # Handle Module_Code / Module_key / ModuleMasterId mapping
        if 'Module_Code' in data and not data.get('Module_key'):
            data['Module_key'] = data['Module_Code']
        elif 'Module_key' in data and not data.get('Module_Code'):
            data['Module_Code'] = data['Module_key']

        # Handle Module_Name / Module_name mapping
        if 'Module_Name' in data and not data.get('Module_name'):
            data['Module_name'] = data['Module_Name']
        elif 'Module_name' in data and not data.get('Module_Name'):
            data['Module_Name'] = data['Module_name']

        # Handle Status / Is_active mapping
        if 'Status' in data and data.get('Status'):
            st = str(data['Status']).strip().lower()
            if st == 'active':
                data['Is_active'] = True
            elif st in ['inactive', 'disabled']:
                data['Is_active'] = False
        elif 'Is_active' in data and data.get('Is_active') is not None:
            data['Status'] = 'Active' if data['Is_active'] else 'Inactive'

        # Default Product if missing
        if not data.get('Product'):
            data['Product'] = 'it'

        # Default fallback for Organization_Id, Created_By, Updated_By if missing
        if not data.get('Organization_Id'):
            first_org = Userorganizationmaster.objects.first()
            if first_org:
                data['Organization_Id'] = first_org.id
        if not data.get('Created_By'):
            first_user = UserAdmin.objects.first()
            if first_user:
                data['Created_By'] = first_user.id
        if not data.get('Updated_By'):
            data['Updated_By'] = data.get('Created_By')

        return super().to_internal_value(data)

    def validate(self, attrs):
        product = attrs.get('Product_Id', getattr(self.instance, 'Product_Id', None))
        if 'Product_Id' in attrs:
            if not product or product.Is_Deleted:
                raise serializers.ValidationError({'Product_Id': 'Select an available product.'})
            if self.instance and self.instance.Product_Id_id not in (None, product.pk):
                raise serializers.ValidationError({'Product_Id': 'A module cannot be moved to another product.'})
        if not attrs.get('Is_Deleted'):
            category = (
                attrs.get('ProductCategory_id')
                or getattr(self.instance, 'ProductCategory_id', None)
                or getattr(product, 'Category_id', None)
            )
            if category:
                attrs['ProductCategory_id'] = category
        if any(edition.Is_Deleted or edition.Product_Id_id != getattr(product, 'pk', None)
               for edition in attrs.get('Product_Edition_id', [])):
            raise serializers.ValidationError({'Product_Edition_id': 'Select editions belonging to this product.'})
        return attrs

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        editions = {
            edition.pk for edition in instance.Product_Edition_id.all()
            if instance.Product_Id_id is None
            or (not edition.Is_Deleted and edition.Product_Id_id == instance.Product_Id_id)
        }
        if instance.Product_Id_id is not None:
            features = getattr(instance, 'active_catalog_features', None)
            if features is None:
                features = instance.owned_features.filter(
                    Is_Deleted=False, Product_Id_id=instance.Product_Id_id,
                ).prefetch_related('Edition_Ids')
            editions.update(
                edition.pk
                for feature in features if feature.Product_Id_id == instance.Product_Id_id
                for edition in feature.Edition_Ids.all()
                if not edition.Is_Deleted and edition.Product_Id_id == instance.Product_Id_id
            )
        if not getattr(self.Meta, 'depth', 0):
            ret['Product_Edition_id'] = sorted(editions)
        ret['edition_count'] = len(editions)
        mod_id = getattr(instance, 'ModuleMasterId', None)
        ret['ModuleMasterId'] = mod_id
        if not ret.get('Module_Code'):
            ret['Module_Code'] = getattr(instance, 'Module_key', None) or mod_id
        if not ret.get('Module_Name'):
            ret['Module_Name'] = getattr(instance, 'Module_name', None) or ''
        if not ret.get('Status'):
            ret['Status'] = 'Active' if getattr(instance, 'Is_active', True) else 'Inactive'
        if ret['ProductCategory_id'] is None or not ret.get('ProductCategory'):
            category = instance.ProductCategory_id or getattr(instance.Product_Id, 'Category_id', None)
            if category:
                if ret['ProductCategory_id'] is None:
                    ret['ProductCategory_id'] = category.pk
                ret['ProductCategory'] = ret.get('ProductCategory') or category.Category_Name
        return ret

    def get_created_by_name(self, obj):
        try:
            if obj.Created_By:
                first = getattr(obj.Created_By, 'First_Name', '') or ''
                last = getattr(obj.Created_By, 'Last_Name', '') or ''
                full = f"{first} {last}".strip()
                return full or getattr(obj.Created_By, 'username', '')
        except Exception:
            pass
        return None

    def get_updated_by_name(self, obj):
        try:
            if obj.Updated_By:
                first = getattr(obj.Updated_By, 'First_Name', '') or ''
                last = getattr(obj.Updated_By, 'Last_Name', '') or ''
                full = f"{first} {last}".strip()
                return full or getattr(obj.Updated_By, 'username', '')
        except Exception:
            pass
        return None

    def get_organization_name(self, obj):
        try:
            if obj.Organization_Id:
                return getattr(obj.Organization_Id, 'Organization_Name', None) or str(obj.Organization_Id)
        except Exception:
            pass
        return None

    def get_product_name(self, obj):
        try:
            if obj.Product_Id:
                return getattr(obj.Product_Id, 'Product_Name', None)
        except Exception:
            pass
        return None

    def get_features(self, obj):
        try:
            qs = getattr(obj, 'active_catalog_features', None)
            if qs is None:
                qs = obj.owned_features.filter(Is_Deleted=False)
                if obj.Product_Id_id:
                    qs = qs.filter(Q(Product_Id_id=obj.Product_Id_id) | Q(Product_Id__isnull=True))
            return [
                {
                    'id': f.id,
                    'Feature_Id': f.Feature_Id,
                    'Feature_Code': f.Feature_Code,
                    'Feature_Name': f.Feature_Name,
                    'Description': f.Description,
                    'Is_Active': f.Is_Active,
                    'Product_Id': f.Product_Id_id,
                    'Module_Id': f.Module_Id_id,
                }
                for f in qs
            ]
        except Exception:
            return []

    def get_submodules(self, obj):
        try:
            if hasattr(obj, 'active_catalog_submodules'):
                return ModuleMasterSerializer(obj.active_catalog_submodules, many=True).data
            if hasattr(obj, 'submodules'):
                children = obj.submodules.filter(Is_Deleted=False, Is_active=True).order_by('id')
                return ModuleMasterSerializer(children, many=True).data
        except Exception:
            pass
        return []


class ModuleMasterSerializers(ModuleMasterSerializer):
    class Meta(ModuleMasterSerializer.Meta):
        fields = '__all__'
        depth = 1


class ModuleMasterserializer(ModuleMasterSerializer):
    pass


class ModuleMasterserializers(ModuleMasterSerializers):
    pass

class AdditionalUserMasterSerializer(ProductMasterSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model =AdditionalUserMaster
        fields = '__all__'

class AdditionalUserMasterSerializers(ProductMasterSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model =AdditionalUserMaster
        fields = '__all__'
        depth = 1


class UserActivitySerializer(serializers.ModelSerializer):
    class Meta:
        model =UserActivity
        fields = '__all__'

class UserActivitySerializers(serializers.ModelSerializer):
    class Meta:
        model =UserActivity
        fields = '__all__'
        depth = 1

class UserNotificationSerializer(serializers.ModelSerializer):

    class Meta:
        model = UserNotification
        fields = '__all__'

class UserNotificationSerializers(serializers.ModelSerializer):

    class Meta:
        model = UserNotification
        fields = '__all__'
        depth = 1

class AccountActivitiesSerializer(serializers.ModelSerializer):
    class Meta:
        model = AccountActivities
        fields = '__all__'

class AccountActivitiesSerializers(CustomerRelationMixin, serializers.ModelSerializer):
    class Meta:
        model = AccountActivities
        fields = '__all__'
        depth = 1

class AccountHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = AccountHistory
        fields = '__all__'

class AccountHistorySerializers(CustomerRelationMixin, serializers.ModelSerializer):
    class Meta:
        model = AccountHistory
        fields = '__all__'
        depth = 1

class InboxEmailSerializer(serializers.ModelSerializer):

    class Meta:

        model = InboxEmail
        fields = '__all__'

class InboxEmailSerializers(serializers.ModelSerializer):

    class Meta:

        model = InboxEmail
        fields = '__all__'
        depth = 1

class Nonproject_TaskManagementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Nonproject_TaskManagement
        fields ='__all__'

class  Nonproject_TaskManagementSerializers(serializers.ModelSerializer):
    class Meta:
        model = Nonproject_TaskManagement
        fields = '__all__'
        depth = 1


class TicketManagementSerializer(serializers.ModelSerializer):
    class Meta:
        model = TicketManagement
        fields = '__all__'

# class TicketManagementSerializers(serializers.ModelSerializer):

#     class Meta:
#         model = TicketManagement
#         fields = '__all__'
#         depth = 1

class ProformaInvoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProformaInvoice
        fields = '__all__'

class ProformaInvoiceSerializers(serializers.ModelSerializer):

    class Meta:
        model = ProformaInvoice
        fields = '__all__'
        depth = 1


# AuditHistory Serializers
def _clean_audit_snapshot(value):
    if isinstance(value, dict):
        return {
            name: _clean_audit_snapshot(item) for name, item in value.items()
            if not any(key in name.lower() for key in ('password', 'secret', 'token'))
        }
    if isinstance(value, list):
        return [_clean_audit_snapshot(item) for item in value]
    return value


class AuditHistorySerializer(serializers.ModelSerializer):
    def to_representation(self, instance):
        data = super().to_representation(instance)
        for field in ('Old_Data', 'New_Data'):
            data[field] = _clean_audit_snapshot(data.get(field))
        return data

    class Meta:
        model = AuditHistory
        fields = '__all__'


class AuditHistorySerializers(CustomerRelationMixin, AuditHistorySerializer):
    class Meta:
        model = AuditHistory
        fields = '__all__'
        depth = 1




# add -ons serialize

class AddonCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = AddonCategory
        fields = '__all__'

class AddonCategorySerializers(serializers.ModelSerializer):

    class Meta:
        model = AddonCategory
        fields = '__all__'
        depth = 1


class AddonProductCompatibilitySerializer(serializers.ModelSerializer):
    Dependencies = serializers.ListField(child=serializers.IntegerField(min_value=1), required=False)

    class Meta:
        model = AddonProductCompatibility
        fields = '__all__'
        read_only_fields = ('AddonProductCompatibility_Id', 'Addon_Name', 'Product_Name', 'Is_Deleted',
                            'Created_By', 'Updated_By', 'Created_Date', 'Updated_Date')
        validators = []

    def validate(self, attrs):
        def value(name, default=None):
            return attrs.get(name, getattr(self.instance, name, default))

        addon, product = value('Addon'), value('Product')
        if addon is None or addon.Is_Deleted:
            raise serializers.ValidationError({'Addon': 'Select an available add-on.'})
        if product is None or product.Is_Deleted:
            raise serializers.ValidationError({'Product': 'Select an available product.'})

        dependencies = list(dict.fromkeys(value('Dependencies', [])))
        if 'Dependencies' in attrs:
            if addon.pk in dependencies or AddonMaster.objects.filter(pk__in=dependencies, Is_Deleted=False).count() != len(dependencies):
                raise serializers.ValidationError({'Dependencies': 'Select other available add-ons.'})
            attrs['Dependencies'] = dependencies

        if attrs.get('Compatibility_Type'):
            attrs['Is_Compatible'] = attrs['Compatibility_Type'] != 'incompatible'
        elif 'Is_Compatible' in attrs:
            attrs['Compatibility_Type'] = 'compatible' if attrs['Is_Compatible'] else 'incompatible'
        if value('Compatibility_Type') == 'dependency' and not dependencies:
            raise serializers.ValidationError({'Dependencies': 'Select at least one required add-on.'})
        if value('Version_Constraint') and not (value('Minimum_Version') or value('Maximum_Version')):
            raise serializers.ValidationError({'Version_Constraint': 'Enter a minimum or maximum version.'})
        attrs.update(Addon_Name=addon.Addon_Name, Product_Name=product.Product_Name)
        return attrs


class AddonProductCompatibilitySerializers(serializers.ModelSerializer):

    class Meta:
        model = AddonProductCompatibility
        fields = '__all__'
        depth = 1



class TemplateTierSerializer(serializers.Serializer):
    Name = serializers.CharField(max_length=100)
    Min_Employees = serializers.IntegerField(min_value=0, max_value=2147483647)
    Max_Employees = serializers.IntegerField(min_value=0, max_value=2147483647)
    Tier_Price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('0'))

    Storage = serializers.CharField(max_length=100, allow_blank=True, required=False)
    Features = serializers.CharField(max_length=500, allow_blank=True, required=False)
    Unit_Price = serializers.DecimalField(max_digits=14, decimal_places=4, min_value=Decimal('0'), required=False, allow_null=True)
    Discount = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=Decimal('0'), max_value=Decimal('100'), required=False, allow_null=True)

    def validate(self, attrs):
        if attrs['Min_Employees'] > attrs['Max_Employees']:
            raise serializers.ValidationError('Maximum employees must be at least the minimum.')
        return attrs


def validate_tier_ranges(tiers):
    ordered = sorted(tiers, key=lambda tier: tier['Min_Employees'])
    if any(left['Max_Employees'] >= right['Min_Employees'] for left, right in zip(ordered, ordered[1:])):
        raise serializers.ValidationError('Employee ranges must not overlap.')
    return ordered


class AddonPriceTemplateSerializer(serializers.ModelSerializer):
    Tiers = TemplateTierSerializer(many=True, required=False)
    Discount_Percentage = serializers.DecimalField(
        max_digits=5, decimal_places=2, min_value=Decimal('0'),
        max_value=Decimal('100'), required=False, allow_null=True,
    )
    Applied_Addons = serializers.SerializerMethodField()

    def get_fields(self):
        fields = super().get_fields()
        if self.context.get('exclude_tiers'):
            fields.pop('Tiers')
        return fields

    def get_Applied_Addons(self, instance):
        return list(instance.AddonPrices.filter(Is_Deleted=False, Addon__Is_Deleted=False)
                    .order_by('Addon_id').values_list('Addon_id', flat=True).distinct())

    def validate_Tiers(self, tiers):
        return [
            {key: str(value) if isinstance(value, Decimal) else value for key, value in tier.items()}
            for tier in validate_tier_ranges(tiers)
        ]

    class Meta:
        model = AddonPriceTemplate
        fields = '__all__'

class AddonPriceTemplateSerializers(serializers.ModelSerializer):

    class Meta:
        model = AddonPriceTemplate
        fields = '__all__'
        depth = 1



class EditionRateSerializer(serializers.Serializer):
    Plan = serializers.IntegerField(min_value=1)
    Rate = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('0'))
    Trial_Days = serializers.IntegerField(min_value=0, max_value=2147483647)
    Active = serializers.BooleanField()


class PricingOptionsSerializer(serializers.Serializer):
    Billing_Cycle = serializers.ChoiceField(choices=['Monthly', 'Annual'], required=False)
    Allow_Annual_Billing = serializers.BooleanField(required=False)
    Require_Approval = serializers.BooleanField(required=False)
    Model = serializers.ChoiceField(choices=['Fixed', 'Per Tenant', 'Per User', 'Per Usage', 'Tiered'], required=False)
    Marketplace_Visible = serializers.BooleanField(required=False)
    Allow_Trial = serializers.BooleanField(required=False)
    Annual_Discount = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=Decimal('0'), max_value=Decimal('100'), allow_null=True, required=False)
    Edition_Rates = EditionRateSerializer(many=True, required=False)


class TierScheduleDetailsSerializer(serializers.Serializer):
    Code = serializers.CharField(max_length=50)
    Name = serializers.CharField(max_length=150)
    Billing_Cycle = serializers.ChoiceField(choices=['Monthly', 'Annual'])
    Method = serializers.ChoiceField(choices=['Volume Based', 'Graduated (Tiered)'])
    Usage_Metric = serializers.CharField(max_length=80)


def replace_pricing_tiers(pricing, tiers, active, user):
    # Caller holds the pricing row lock for the duration of the transaction.
    existing = list(pricing.Tiers.filter(Is_Deleted=False).order_by('Min_Employees', 'pk'))
    for index, tier in enumerate(tiers):
        fields = {
            'Name': tier['Name'],
            'Rate_Details': {
                key: str(tier[key]) if tier[key] is not None else None
                for key in ('Storage', 'Features', 'Unit_Price', 'Discount') if key in tier
            },
            'Min_Employees': tier['Min_Employees'],
            'Max_Employees': tier['Max_Employees'],
            'Tier_Price': tier['Tier_Price'],
            'Is_Active': active,
            'Updated_By': user,
            'Updated_Date': timezone.now(),
        }
        if index < len(existing):
            pricing.Tiers.filter(pk=existing[index].pk).update(**fields)
        else:
            pricing.Tiers.create(Created_By=user, Created_Date=timezone.now(), **fields)
    pricing.Tiers.filter(pk__in=[tier.pk for tier in existing[len(tiers):]]).update(Is_Deleted=True)


class AddonPricingSerializer(serializers.ModelSerializer):
    Pricing_Options = PricingOptionsSerializer(required=False)
    Tier_Schedule = serializers.JSONField(read_only=True)
    Tiers = TemplateTierSerializer(many=True, required=False, write_only=True)

    def validate_Tiers(self, tiers):
        return validate_tier_ranges(tiers)

    def validate_Pricing_Options(self, value):
        return PricingOptionsSerializer(value).data

    Base_Price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('0'))

    def validate(self, attrs):
        addon = attrs.get('Addon', getattr(self.instance, 'Addon', None))
        template = attrs.get('Price_Template', getattr(self.instance, 'Price_Template', None))
        rates = attrs.get('Pricing_Options', {}).get('Edition_Rates', [])
        plans = [row['Plan'] for row in rates]
        if plans and (not addon or len(set(plans)) != len(plans) or set(plans) - set(addon.Plans.values_list('pk', flat=True))):
            raise serializers.ValidationError({'Pricing_Options': 'Edition rates must reference distinct plans linked to the add-on.'})
        if addon and addon.Is_Deleted:
            raise serializers.ValidationError({'Addon': 'Select an available add-on.'})
        if template and template.Is_Deleted and (self.instance is None or self.instance.Price_Template_id != template.pk):
            raise serializers.ValidationError({'Price_Template': 'Select an available template.'})
        start = attrs.get('Effective_From', getattr(self.instance, 'Effective_From', None))
        end = attrs.get('Effective_To', getattr(self.instance, 'Effective_To', None))
        if start and end and start > end:
            raise serializers.ValidationError({'Effective_To': 'End date cannot precede the start date.'})
        return attrs

    @transaction.atomic
    def save(self, **kwargs):
        addon = self.validated_data.get('Addon', getattr(self.instance, 'Addon', None))
        template = self.validated_data.get('Price_Template', getattr(self.instance, 'Price_Template', None))
        template = AddonPriceTemplate.objects.select_for_update().get(pk=template.pk)
        if template.Is_Deleted and (self.instance is None or self.instance.Price_Template_id != template.pk):
            raise serializers.ValidationError({'Price_Template': 'Select an available template.'})
        addon = AddonMaster.objects.select_for_update().get(pk=addon.pk)
        if addon.Is_Deleted:
            raise serializers.ValidationError({'Addon': 'Select an available add-on.'})
        base_price = self.validated_data.get('Base_Price')
        update_master = base_price is not None and (
            self.instance is None
            or base_price != self.instance.Base_Price
            or addon.pk != self.instance.Addon_id
            or template.Currency != self.instance.Price_Template.Currency
        )
        tiers = self.validated_data.pop('Tiers', None)
        if self.instance is not None:
            self.instance = AddonPricing.objects.select_for_update().get(pk=self.instance.pk)
        record = super().save(
            Addon=addon, Addon_Name=addon.Addon_Name,
            Price_Template=template, Price_Template_Name=template.Template_Name, **kwargs,
        )
        if update_master:
            tax_rate = Decimal(str(addon.TaxPercentage or 0))
            tax = (record.Base_Price * tax_rate / 100).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            addon.Price = record.Base_Price
            addon.Currency_code = template.Currency.partition(' ')[0] or addon.Currency_code
            addon.TaxAmount = tax
            addon.TotalAmount = record.Base_Price + tax
            addon.Updated_By = record.Updated_By
            addon.Updated_Date = timezone.now()
            addon.save(update_fields=['Price', 'Currency_code', 'TaxAmount', 'TotalAmount', 'Updated_By', 'Updated_Date'])
        if tiers is not None:
            current_tiers = record.Tiers.filter(Is_Deleted=False)
            active = current_tiers.filter(Is_Active=True).exists() if current_tiers.exists() else record.Is_Active
            replace_pricing_tiers(record, tiers, active, record.Updated_By)
            record.Tier_Schedule = {**(record.Tier_Schedule or {}), 'Customized': True}
            record.save(update_fields=['Tier_Schedule'])
        return record

    class Meta:
        model = AddonPricing
        fields = '__all__'

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        tiers = sorted(
            (tier for tier in instance.Tiers.all() if tier.Is_Deleted is False),
            key=lambda tier: (tier.Min_Employees, tier.pk),
        )
        ret['Tiers'] = [
            {
                **TemplateTierSerializer({
                    **(tier.Rate_Details or {}),
                    'Name': tier.Name,
                    'Min_Employees': tier.Min_Employees,
                    'Max_Employees': tier.Max_Employees,
                    'Tier_Price': tier.Tier_Price,
                }).data,
                'id': tier.pk,
                'Is_Active': tier.Is_Active,
            }
            for tier in tiers
        ]
        try:
            if instance.Addon:
                ret['Category'] = getattr(instance.Addon, 'Category', '') or ''
                ret['Addon_Code'] = instance.Addon.Addon_Code or instance.Addon.AddonMaster_Id
                ret['License_Model'] = getattr(instance.Addon, 'License_Model', '') or 'Per Tenant'
            if instance.Price_Template:
                ret['Pricing_Model'] = (instance.Pricing_Options or {}).get('Model') or instance.Addon.License_Model or ''
                ret['Billing_Cycle'] = (instance.Pricing_Options or {}).get('Billing_Cycle') or instance.Price_Template.Billing_Cycle
                ret['Currency'] = getattr(instance.Price_Template, 'Currency', '') or 'INR'
                ret['Template_Code'] = getattr(instance.Price_Template, 'Template_Code', '') or ''
                ret['Price_Template_Name'] = getattr(instance.Price_Template, 'Template_Name', '') or ret.get('Price_Template_Name') or ''
        except Exception:
            pass
        return ret

class AddonPricingSerializers(serializers.ModelSerializer):

    class Meta:
        model = AddonPricing
        fields = '__all__'
        depth = 1



class AddonTieredPricingSerializer(serializers.ModelSerializer):
    class Meta:
        model = AddonTieredPricing
        fields = '__all__'

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        try:
            if instance.Addon_Pricing:
                ret['Addon_Name'] = instance.Addon_Pricing.Addon_Name or ''
                ret['Pricing_Id'] = instance.Addon_Pricing.id
                ret['Addon_Code'] = getattr(instance.Addon_Pricing.Addon, 'AddonMaster_Id', '') if instance.Addon_Pricing.Addon else ''
                ret['Category'] = getattr(instance.Addon_Pricing.Addon, 'Category', '') if instance.Addon_Pricing.Addon else ''
                if instance.Addon_Pricing.Price_Template:
                    ret['Billing_Cycle'] = instance.Addon_Pricing.Price_Template.Billing_Cycle or 'Monthly'
                    ret['Currency'] = instance.Addon_Pricing.Price_Template.Currency or 'INR'
                    ret['Template_Code'] = instance.Addon_Pricing.Price_Template.Template_Code or ''
            ret['Tier_Price_Display'] = f"â‚¹{float(instance.Tier_Price):,.2f}" if instance.Tier_Price else 'â‚¹0.00'
            ret['Status'] = 'Active' if instance.Is_Active else 'Inactive'
        except Exception:
            pass
        return ret

class AddonTieredPricingSerializers(serializers.ModelSerializer):

    class Meta:
        model = AddonTieredPricing
        fields = '__all__'
        depth = 1



class AddonDiscountCouponSerializer(serializers.ModelSerializer):
    Coupon_Code = serializers.CharField(max_length=50, required=False)
    Status = serializers.SerializerMethodField()

    class Meta:
        model = AddonDiscountCoupon
        fields = '__all__'
        read_only_fields = ('AddonDiscountCoupon_Id', 'Created_By', 'Updated_By', 'Created_Date', 'Updated_Date', 'Is_Deleted')

    def validate(self, attrs):
        def field(name, default=None):
            return attrs.get(name, getattr(self.instance, name, default))

        errors = {}
        kind = field('Kind', 'Coupon')
        if kind == 'Discount' and not field('Name'):
            errors['Name'] = 'Enter a discount name.'
        if self.instance and kind != self.instance.Kind:
            errors['Kind'] = 'The offer type cannot be changed.'
        if kind == 'Coupon':
            code = field('Coupon_Code')
            if 'Coupon_Code' in attrs:
                attrs['Coupon_Code'] = code.upper()
            if not code:
                errors['Coupon_Code'] = 'Enter a coupon code.'
            elif AddonDiscountCoupon.objects.filter(Coupon_Code__iexact=code).exclude(pk=getattr(self.instance, 'pk', None)).exists():
                errors['Coupon_Code'] = 'This coupon code already exists.'
        if kind == 'Discount':
            attrs.pop('Coupon_Code', None)
        value = field('Discount_Value')
        discount_type = field('Discount_Type')
        if discount_type not in ('Percentage', 'Flat Amount') and ('Discount_Type' in attrs or not self.instance):
            errors['Discount_Type'] = 'Choose Percentage or Flat Amount.'
        if value is not None and (value <= 0 or (discount_type == 'Percentage' and value > 100)):
            errors['Discount_Value'] = 'Enter a positive value. A percentage cannot exceed 100.'
        start, end = field('Valid_From'), field('Valid_To')
        if start and end and start > end:
            errors['Valid_To'] = 'Validity end must be on or after the start.'
        for key in ('Usage_Limit', 'Per_Customer_Limit'):
            if field(key) is not None and field(key) < 1:
                errors[key] = 'Enter a limit greater than zero.'
        applicability = field('Applicability', 'Add-on')
        if applicability == 'Subscription' and attrs.get('Applicable_Addons'):
            errors['Applicable_Addons'] = 'Select add-ons only for Add-on or All.'
        if applicability == 'Add-on' and attrs.get('Applicable_Products'):
            errors['Applicable_Products'] = 'Select products only for Subscription or All.'
        for key in ('Applicable_Products', 'Applicable_Addons', 'Applicable_Plans'):
            existing_ids = set(getattr(self.instance, key).values_list('pk', flat=True)) if self.instance else set()
            if any(item.Is_Deleted and item.pk not in existing_ids for item in attrs.get(key, [])):
                errors[key] = 'Select records that are available.'
        products = {item.pk for item in field('Applicable_Products', [])} if 'Applicable_Products' in attrs else (
            set(self.instance.Applicable_Products.values_list('pk', flat=True)) if self.instance else set()
        )
        if products and any(plan.Product_id not in products for plan in attrs.get('Applicable_Plans', [])):
            errors['Applicable_Plans'] = 'Select plans from the chosen products.'
        if errors:
            raise serializers.ValidationError(errors)
        return attrs

    def create(self, validated_data):
        if validated_data.get('Kind') == 'Discount':
            validated_data['Coupon_Code'] = f'DIS-{uuid4().hex}'
        validated_data['AddonDiscountCoupon_Id'] = f'ADC{uuid4().int:039d}'
        return super().create(validated_data)

    def get_Status(self, instance):
        now = timezone.now()
        if not instance.Is_Active:
            return 'Draft'
        if instance.Valid_From > now:
            return 'Scheduled'
        if instance.Valid_To < now:
            return 'Expired'
        return 'Active'

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        try:
            val_num = float(instance.Discount_Value) if instance.Discount_Value else 0
            if instance.Discount_Type == 'Percentage' or '%' in str(instance.Discount_Type or ''):
                ret['Formatted_Value'] = f"{int(val_num) if val_num.is_integer() else val_num}%"
            else:
                ret['Formatted_Value'] = f"â‚¹{int(val_num) if val_num.is_integer() else val_num:,.2f}"
            ret['Applicable_Addon_Names'] = [a.Addon_Name for a in instance.Applicable_Addons.all()]
            ret['Addon_Count'] = instance.Applicable_Addons.count()
        except Exception:
            pass
        return ret

class AddonDiscountCouponSerializers(serializers.ModelSerializer):

    class Meta:
        model = AddonDiscountCoupon
        fields = '__all__'
        depth = 1




class AddonPriceHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = AddonPriceHistory
        fields = '__all__'

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        try:
            pricing = getattr(instance, 'Addon_Pricing', None)
            addon = getattr(pricing, 'Addon', None) if pricing else None

            addon_name = (
                getattr(pricing, 'Addon_Name', None)
                or (getattr(addon, 'Addon_Name', None) if addon else None)
                or 'Add-on'
            )
            ret['Addon_Name'] = addon_name
            ret['Pricing_Id'] = pricing.id if pricing else None

            product_name = 'Pegatto CRM'
            if addon and hasattr(addon, 'Products'):
                prod = addon.Products.first()
                if prod and getattr(prod, 'Product_Name', None):
                    product_name = prod.Product_Name
            ret['Product'] = product_name

            category_name = 'Communication'
            if addon and getattr(addon, 'Category', None):
                category_name = addon.Category
            elif pricing and getattr(pricing, 'Category', None):
                category_name = pricing.Category
            ret['Category'] = category_name

            old_price = float(instance.Old_Base_Price) if instance.Old_Base_Price is not None else 0.0
            new_price = float(instance.New_Base_Price) if instance.New_Base_Price is not None else 0.0
            change_amount = round(new_price - old_price, 2)
            change_pct = round(((new_price - old_price) / old_price * 100), 2) if old_price > 0 else 0.0

            ret['Previous_Price'] = old_price
            ret['New_Price'] = new_price
            ret['Change_Amount'] = change_amount
            ret['Change_Percentage'] = change_pct
            ret['Reason'] = getattr(instance, 'Reason', None) or 'Regular price adjustment'
            ret['Changed_By_Name'] = instance.Changed_By.username if instance.Changed_By else 'SA (Super Admin)'
            ret['Effective_Date'] = instance.Change_Date.strftime('%d %b %Y') if instance.Change_Date else ''
        except Exception:
            pass
        return ret

class AddonPriceHistorySerializers(serializers.ModelSerializer):

    class Meta:
        model = AddonPriceHistory
        fields = '__all__'
        depth = 1


class LeadsSerializer(serializers.ModelSerializer):
    def validate_EmailId(self, value):
        if value:
            serializers.EmailField().run_validation(value)
        return value

    def validate(self, attrs):
        company = attrs.get("CompanyName", getattr(self.instance, "CompanyName", None))
        first_name = attrs.get("LeadFirstName", getattr(self.instance, "LeadFirstName", None))
        if not (company or first_name):
            raise serializers.ValidationError("Company or first name is required.")
        return attrs

    class Meta:
        model = Leads
        fields = '__all__'

class LeadsSerializers(serializers.ModelSerializer):

    class Meta:
        model = Leads
        fields = '__all__'
        depth = 1


class SafeDateField(serializers.DateField):
    """
    Safely handles both string, date, and datetime instances without raising:
    "Expected a `date`, but got a `datetime`. Refusing to coerce..."
    """
    def to_internal_value(self, value):
        if not value:
            return None
        if isinstance(value, str):
            value = value.split('T')[0].split(' ')[0]
        return super().to_internal_value(value)

    def to_representation(self, value):
        if not value:
            return None
        if hasattr(value, 'date'):
            value = value.date()
        return super().to_representation(value)


class DealSerializer(serializers.ModelSerializer):
    Won_Deal_Date = SafeDateField(required=False, allow_null=True)
    Created_Date = SafeDateField(required=False, allow_null=True)
    Updated_Date = SafeDateField(required=False, allow_null=True)
    Products = serializers.CharField(source='Product_Name', required=False, allow_null=True, allow_blank=True)

    def validate(self, attrs):
        stage = attrs.get("Deal_Stage", self.instance.Deal_Stage if self.instance else None)
        was_won = bool(self.instance and (self.instance.Deal_Stage or "").strip().casefold() == "won")
        is_won = (stage or "").strip().casefold() == "won"
        if is_won and not was_won and not attrs.get("Won_Deal_Date"):
            from django.utils import timezone

            attrs["Won_Deal_Date"] = timezone.localdate()
        elif not is_won and (was_won or "Won_Deal_Date" in attrs):
            attrs["Won_Deal_Date"] = None
        if "Deal_Owner_Id" in attrs:
            owner = attrs["Deal_Owner_Id"]
            if owner is not None:
                if not owner.is_active:
                    raise serializers.ValidationError({"Deal_Owner_Id": "Choose an active owner."})
                name = owner.get_full_name().strip() or owner.get_username()
                if len(name) > Deal._meta.get_field("Deal_Owner").max_length:
                    raise serializers.ValidationError({"Deal_Owner_Id": "This user's name is too long for the owner field."})
                attrs["Deal_Owner"] = name
            elif "Deal_Owner" not in attrs:
                attrs["Deal_Owner"] = None
        elif self.instance and "Deal_Owner" in attrs and attrs["Deal_Owner"] != self.instance.Deal_Owner:
            attrs["Deal_Owner_Id"] = None
        return attrs

    class Meta:
        model = Deal
        fields = '__all__'

class DealSerializers(serializers.ModelSerializer):
    Won_Deal_Date = SafeDateField(required=False, allow_null=True)
    Created_Date = SafeDateField(required=False, allow_null=True)
    Updated_Date = SafeDateField(required=False, allow_null=True)
    Products = serializers.CharField(source='Product_Name', required=False, allow_null=True, allow_blank=True)

    class Meta:
        model = Deal
        fields = '__all__'
        depth = 1


class AccountSerializerpartner(serializers.ModelSerializer):
    Created_Date = SafeDateField(required=False, allow_null=True)
    Updated_Date = SafeDateField(required=False, allow_null=True)
    Date_Of_Birth = SafeDateField(required=False, allow_null=True)

    class Meta:
        model = Account
        fields = '__all__'

    def to_internal_value(self, data):
        data = data.copy() if hasattr(data, 'copy') else dict(data)
        for f in ['Created_Date', 'Updated_Date', 'Date_Of_Birth']:
            if data.get(f):
                val = str(data[f])
                if 'T' in val:
                    data[f] = val.split('T')[0]
                elif ' ' in val:
                    data[f] = val.split(' ')[0]
        return super().to_internal_value(data)

    def to_representation(self, instance):
        from datetime import datetime
        if hasattr(instance, 'Created_Date') and isinstance(instance.Created_Date, datetime):
            instance.Created_Date = instance.Created_Date.date()
        if hasattr(instance, 'Updated_Date') and isinstance(instance.Updated_Date, datetime):
            instance.Updated_Date = instance.Updated_Date.date()
        if hasattr(instance, 'Date_Of_Birth') and isinstance(instance.Date_Of_Birth, datetime):
            instance.Date_Of_Birth = instance.Date_Of_Birth.date()
        return super().to_representation(instance)


class AccountSerializerpartners(CustomerRelationMixin, serializers.ModelSerializer):
    Created_Date = SafeDateField(required=False, allow_null=True)
    Updated_Date = SafeDateField(required=False, allow_null=True)
    Date_Of_Birth = SafeDateField(required=False, allow_null=True)

    class Meta:
        model = Account
        fields = '__all__'
        depth = 1

    def to_representation(self, instance):
        from datetime import datetime
        if hasattr(instance, 'Created_Date') and isinstance(instance.Created_Date, datetime):
            instance.Created_Date = instance.Created_Date.date()
        if hasattr(instance, 'Updated_Date') and isinstance(instance.Updated_Date, datetime):
            instance.Updated_Date = instance.Updated_Date.date()
        if hasattr(instance, 'Date_Of_Birth') and isinstance(instance.Date_Of_Birth, datetime):
            instance.Date_Of_Birth = instance.Date_Of_Birth.date()
        return super().to_representation(instance)


class ProductPricingSerializer(serializers.ModelSerializer):
    Product_Name = serializers.SerializerMethodField(read_only=True)
    Product_Code = serializers.SerializerMethodField(read_only=True)
    Edition_Name = serializers.SerializerMethodField(read_only=True)
    Plan_Name = serializers.SerializerMethodField(read_only=True)
    Effective_From = SafeDateField(required=False, allow_null=True)
    Effective_To = SafeDateField(required=False, allow_null=True)

    class Meta:
        model = ProductPricing
        fields = '__all__'
        extra_kwargs = {
            'Pricing_Id': {'required': False},
        }

    def to_internal_value(self, data):
        if hasattr(data, 'dict'):
            data = data.dict()
        elif hasattr(data, 'copy'):
            data = data.copy()

        # Support UI aliases cleanly
        if 'Product' in data and 'Product_Id' not in data:
            data['Product_Id'] = data.pop('Product')
        if 'Edition' in data and 'Edition_Id' not in data:
            data['Edition_Id'] = data.pop('Edition')
        if 'Plan' in data and 'Plan_Id' not in data:
            data['Plan_Id'] = data.pop('Plan')
        if 'Unit_Price' in data and 'Price' not in data:
            data['Price'] = data.pop('Unit_Price')

        for k in ('Edition_Id', 'Plan_Id', 'Category_Id', 'Organization_Id', 'Effective_From', 'Effective_To', 'Tax_Rate'):
            if k in data and data[k] == '':
                data[k] = None

        prod_val = data.get('Product_Id')
        if isinstance(prod_val, str) and not prod_val.isdigit():
            p = ProductMaster.objects.filter(
                Q(Product_Name__iexact=prod_val) | Q(Product_Code__iexact=prod_val),
                Is_Deleted=False,
            ).order_by('-id').first()
            if p:
                data['Product_Id'] = p.id

        plan_val = data.get('Plan_Id')
        if isinstance(plan_val, str) and not plan_val.isdigit():
            pl = Plan.objects.filter(
                Q(Plan_Name__iexact=plan_val) | Q(Plan_Id__iexact=plan_val),
                Is_Deleted=False,
            ).order_by('-id').first()
            if pl:
                data['Plan_Id'] = pl.id
            else:
                data['Plan_Id'] = None

        ed_val = data.get('Edition_Id')
        if isinstance(ed_val, str) and not ed_val.isdigit():
            ed = ProductEdition.objects.filter(
                Q(Edition_Name__iexact=ed_val) | Q(Edition_Code__iexact=ed_val),
                Is_Deleted=False,
            ).order_by('-id').first()
            data['Edition_Id'] = ed.id if ed else None

        return super().to_internal_value(data)

    def get_Product_Name(self, obj):
        prods = list(obj.Products.all())
        if prods:
            return ", ".join(p.Product_Name for p in prods if p.Product_Name)
        return obj.Product_Id.Product_Name if obj.Product_Id else None

    def get_Product_Ids(self, obj):
        prods = list(obj.Products.all())
        if prods:
            return [p.id for p in prods]
        return [obj.Product_Id_id] if obj.Product_Id_id else []

    def get_Supported_Products(self, obj):
        prods = list(obj.Products.all())
        if not prods and obj.Product_Id:
            prods = [obj.Product_Id]
        return [
            {
                "id": p.id,
                "Product_Name": p.Product_Name,
                "Product_Code": p.Product_Code,
            }
            for p in prods
        ]

    def get_Product_Code(self, obj):
        return obj.Product_Id.Product_Code if obj.Product_Id else None

    def get_Edition_Name(self, obj):
        if obj.Edition_Id:
            return getattr(obj.Edition_Id, 'Edition_Name', None)
        app = obj.Applicability if isinstance(obj.Applicability, dict) else {}
        return app.get('edition_label')

    def get_Plan_Name(self, obj):
        if obj.Plan_Id:
            return obj.Plan_Id.Plan_Name
        app = obj.Applicability if isinstance(obj.Applicability, dict) else {}
        return app.get('plan_label')


class ProductPriceHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductPriceHistory
        fields = '__all__'


# ==========================================
# License & Entitlement Management Serializers
# ==========================================

class _LicenseAuditSerializerMixin(serializers.ModelSerializer):
    """Shared display helpers, FK string resolution via icontains, and audit defaults."""

    created_by_name = serializers.SerializerMethodField(read_only=True)
    updated_by_name = serializers.SerializerMethodField(read_only=True)
    organization_name = serializers.SerializerMethodField(read_only=True)

    @staticmethod
    def _normalize_data(data):
        if hasattr(data, 'dict'):
            return data.dict()
        if hasattr(data, 'copy'):
            return data.copy()
        return dict(data)

    @staticmethod
    def _sync_code_pair(data, primary_field, alias_field):
        """Strip blank code fields so model defaults auto-generate IDs cleanly, or mirror non-empty values."""
        primary_val = data.get(primary_field)
        alias_val = data.get(alias_field)
        if primary_val in (None, ''):
            data.pop(primary_field, None)
        if alias_val in (None, ''):
            data.pop(alias_field, None)
        if primary_field in data and alias_field not in data:
            data[alias_field] = data[primary_field]
        elif alias_field in data and primary_field not in data:
            data[primary_field] = data[alias_field]

    @staticmethod
    def _inject_audit_defaults(data, is_partial=False):
        if is_partial:
            return
        if not data.get('Organization_Id'):
            first_org = Userorganizationmaster.objects.first()
            if first_org:
                data['Organization_Id'] = first_org.id
        if not data.get('Created_By'):
            first_user = UserAdmin.objects.first()
            if first_user:
                data['Created_By'] = first_user.id
        if not data.get('Updated_By'):
            data['Updated_By'] = data.get('Created_By')

    @staticmethod
    def _resolve_fk_pk(model_cls, raw_val, *search_fields):
        if raw_val in (None, ''):
            return None
        if hasattr(raw_val, 'id'):
            return raw_val.id
        if isinstance(raw_val, dict):
            raw_val = raw_val.get('id') or raw_val.get('value')
        if isinstance(raw_val, int):
            return raw_val
        text = str(raw_val).strip()
        if text.isdigit():
            return int(text)
        if not text or not search_fields:
            return raw_val
        query = Q()
        for field_name in search_fields:
            query |= Q(**{f"{field_name}__icontains": text})
        obj = model_cls.objects.filter(query).order_by('id').first()
        return obj.id if obj else raw_val

    @staticmethod
    def _format_user_display(user_obj):
        if not user_obj:
            return None
        first = getattr(user_obj, 'First_Name', '') or ''
        last = getattr(user_obj, 'Last_Name', '') or ''
        full = f"{first} {last}".strip()
        return full or getattr(user_obj, 'username', None)

    def get_created_by_name(self, obj):
        return self._format_user_display(getattr(obj, 'Created_By', None))

    def get_updated_by_name(self, obj):
        return self._format_user_display(getattr(obj, 'Updated_By', None))

    def get_organization_name(self, obj):
        org = getattr(obj, 'Organization_Id', None)
        return (getattr(org, 'Organization_Name', None) or str(org)) if org else None


class LicenseEntitlementSerializer(_LicenseAuditSerializerMixin):
    license_key = serializers.SerializerMethodField(read_only=True)
    feature_name = serializers.SerializerMethodField(read_only=True)
    addon_name = serializers.SerializerMethodField(read_only=True)
    module_name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = LicenseEntitlement
        fields = '__all__'

    def to_internal_value(self, data):
        data = self._normalize_data(data)
        if 'license_id' in data and 'License_Id' not in data:
            data['License_Id'] = data.pop('license_id')
        if 'License_Id' in data:
            data['License_Id'] = self._resolve_fk_pk(
                LicenseMaster, data.get('License_Id'), 'License_Id', 'License_Key'
            )
        if 'Feature_Id' in data:
            data['Feature_Id'] = self._resolve_fk_pk(
                ProductFeature, data.get('Feature_Id'), 'Feature_Id', 'Feature_Code', 'Feature_Name'
            )
        if 'Addon_Id' in data:
            data['Addon_Id'] = self._resolve_fk_pk(
                AddonMaster, data.get('Addon_Id'), 'Addon_Code', 'Addon_Name'
            )
        if 'Module_Id' in data:
            data['Module_Id'] = self._resolve_fk_pk(
                ModuleMaster, data.get('Module_Id'), 'ModuleMasterId', 'Module_Code', 'Module_name'
            )
        self._inject_audit_defaults(data, is_partial=self.partial)
        return super().to_internal_value(data)

    def get_license_key(self, obj):
        lic = getattr(obj, 'License_Id', None)
        return getattr(lic, 'License_Key', None) if lic else None

    def get_feature_name(self, obj):
        feat = getattr(obj, 'Feature_Id', None)
        return getattr(feat, 'Feature_Name', None) if feat else None

    def get_addon_name(self, obj):
        addon = getattr(obj, 'Addon_Id', None)
        return getattr(addon, 'Addon_Name', None) if addon else None

    def get_module_name(self, obj):
        mod = getattr(obj, 'Module_Id', None)
        return getattr(mod, 'Module_name', None) if mod else None


class LicenseAssignmentSerializer(_LicenseAuditSerializerMixin):
    license_key = serializers.SerializerMethodField(read_only=True)
    customer_name = serializers.SerializerMethodField(read_only=True)
    assigned_user_name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = LicenseAssignment
        fields = '__all__'

    def to_internal_value(self, data):
        data = self._normalize_data(data)
        if 'License_Id' in data:
            data['License_Id'] = self._resolve_fk_pk(
                LicenseMaster, data.get('License_Id'), 'License_Id', 'License_Key'
            )
        if 'Customer_Id' in data:
            data['Customer_Id'] = self._resolve_fk_pk(
                Account, data.get('Customer_Id'), 'Account_Id', 'Organization_Name', 'Contact_Name'
            )
        self._inject_audit_defaults(data, is_partial=self.partial)
        return super().to_internal_value(data)

    def get_license_key(self, obj):
        lic = getattr(obj, 'License_Id', None)
        return getattr(lic, 'License_Key', None) if lic else None

    def get_customer_name(self, obj):
        cust = getattr(obj, 'Customer_Id', None)
        if cust:
            return getattr(cust, 'Organization_Name', None) or getattr(cust, 'Contact_Name', None)
        lic = getattr(obj, 'License_Id', None)
        return getattr(lic, 'Customer_Name', None) if lic else None

    def get_assigned_user_name(self, obj):
        return self._format_user_display(getattr(obj, 'Assigned_User_Id', None)) or obj.Assignee_Name


class LicenseRenewalSerializer(_LicenseAuditSerializerMixin):
    license_key = serializers.SerializerMethodField(read_only=True)
    customer_name = serializers.SerializerMethodField(read_only=True)
    product_name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = LicenseRenewal
        fields = '__all__'

    def to_internal_value(self, data):
        data = self._normalize_data(data)
        if 'License_Id' in data:
            data['License_Id'] = self._resolve_fk_pk(
                LicenseMaster, data.get('License_Id'), 'License_Id', 'License_Key'
            )
        self._inject_audit_defaults(data, is_partial=self.partial)
        return super().to_internal_value(data)

    def get_license_key(self, obj):
        lic = getattr(obj, 'License_Id', None)
        return getattr(lic, 'License_Key', None) if lic else None

    def get_customer_name(self, obj):
        lic = getattr(obj, 'License_Id', None)
        if not lic:
            return None
        return lic.Customer_Name or (getattr(lic.Customer_Id, 'Organization_Name', None) if lic.Customer_Id else None)

    def get_product_name(self, obj):
        lic = getattr(obj, 'License_Id', None)
        if not lic:
            return None
        return lic.Product_Name or (getattr(lic.Product_Id, 'Product_Name', None) if lic.Product_Id else None)


class LicenseMasterSerializer(_LicenseAuditSerializerMixin):
    Valid_From = SafeDateField(required=False, allow_null=True)
    Valid_To = SafeDateField(required=False, allow_null=True)
    Activated_On = SafeDateField(required=False, allow_null=True)
    customer_name = serializers.SerializerMethodField(read_only=True)
    product_name = serializers.SerializerMethodField(read_only=True)
    product_code = serializers.SerializerMethodField(read_only=True)
    plan_name = serializers.SerializerMethodField(read_only=True)
    edition_name = serializers.SerializerMethodField(read_only=True)
    plan_edition_display = serializers.SerializerMethodField(read_only=True)
    subscription_code = serializers.SerializerMethodField(read_only=True)
    entitlements_count = serializers.SerializerMethodField(read_only=True)
    entitlements = serializers.SerializerMethodField(read_only=True)
    assignments_count = serializers.SerializerMethodField(read_only=True)
    assignments = serializers.SerializerMethodField(read_only=True)
    is_expiring_soon = serializers.SerializerMethodField(read_only=True)
    days_to_expiry = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = LicenseMaster
        fields = '__all__'

    def to_internal_value(self, data):
        data = self._normalize_data(data)
        raw_entitlements = data.pop('entitlements', data.pop('license_entitlements', None))
        if isinstance(raw_entitlements, str) and raw_entitlements.strip():
            try:
                raw_entitlements = json.loads(raw_entitlements)
            except (TypeError, ValueError):
                pass
        self._initial_entitlements = raw_entitlements

        raw_assignments = data.pop('assignments', data.pop('license_assignments', data.pop('seat_assignments', None)))
        if isinstance(raw_assignments, str) and raw_assignments.strip():
            try:
                raw_assignments = json.loads(raw_assignments)
            except (TypeError, ValueError):
                pass
        self._initial_assignments = raw_assignments
        self._allow_seat_override = str(data.pop('allow_seat_override', False)).strip().lower() in ('true', '1', 'yes')

        alias_map = {
            'customer_id': 'Customer_Id',
            'tenant_id': 'Customer_Id',
            'product_id': 'Product_Id',
            'plan_id': 'Plan_Id',
            'edition_id': 'ProductEdition_id',
            'product_edition_id': 'ProductEdition_id',
            'subscription_id': 'Subscription_Id',
            'users': 'Entitled_Users',
            'entitled_users': 'Entitled_Users',
            'valid_from': 'Valid_From',
            'valid_to': 'Valid_To',
            'status': 'Status',
            'license_type': 'License_Type',
        }
        for src_key, dst_key in alias_map.items():
            if src_key in data and dst_key not in data:
                data[dst_key] = data.pop(src_key)

        if 'Customer_Id' in data:
            data['Customer_Id'] = self._resolve_fk_pk(
                Account, data.get('Customer_Id'), 'Account_Id', 'Organization_Name', 'Contact_Name'
            )
        if 'Product_Id' in data:
            data['Product_Id'] = self._resolve_fk_pk(
                ProductMaster, data.get('Product_Id'), 'Product_Code', 'Product_Name'
            )
        if 'Plan_Id' in data:
            data['Plan_Id'] = self._resolve_fk_pk(
                Plan, data.get('Plan_Id'), 'Plan_Id', 'Plan_Name'
            )
        if 'ProductEdition_id' in data:
            data['ProductEdition_id'] = self._resolve_fk_pk(
                ProductEdition, data.get('ProductEdition_id'), 'Edition_Id', 'Edition_Code', 'Edition_Name'
            )
        if 'Subscription_Id' in data:
            data['Subscription_Id'] = self._resolve_fk_pk(
                Subscriptions, data.get('Subscription_Id'), 'Subscription_Id', 'Subscription_Name'
            )

        self._inject_audit_defaults(data, is_partial=self.partial)
        return super().to_internal_value(data)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        valid_from = attrs.get('Valid_From', getattr(self.instance, 'Valid_From', None))
        valid_to = attrs.get('Valid_To', getattr(self.instance, 'Valid_To', None))
        if valid_from and valid_to and valid_to < valid_from:
            raise serializers.ValidationError({'Valid_To': 'Valid_To must be on or after Valid_From.'})

        if self._initial_entitlements is not None:
            if not isinstance(self._initial_entitlements, list) or any(
                not isinstance(item, dict) for item in self._initial_entitlements
            ):
                raise serializers.ValidationError({'entitlements': 'Provide a list of entitlement objects.'})

        if self._initial_assignments is not None:
            if not isinstance(self._initial_assignments, list) or any(
                not isinstance(item, dict) for item in self._initial_assignments
            ):
                raise serializers.ValidationError({'assignments': 'Provide a list of assignment objects.'})
            entitled = int(attrs.get('Entitled_Users', getattr(self.instance, 'Entitled_Users', 0)) or 0)
            if entitled > 0 and not self._allow_seat_override:
                requested_seats = 0
                for item in self._initial_assignments:
                    item_status = str(item.get('Status') or 'Active').strip().lower()
                    is_active = item.get('Is_Active', True)
                    if is_active and item_status not in ('inactive', 'revoked', 'suspended'):
                        requested_seats += int(item.get('Seats_Allocated') or 1)
                if requested_seats > entitled:
                    raise serializers.ValidationError({
                        'assignments': f'Requested seats ({requested_seats}) exceed Entitled_Users ({entitled}).'
                    })
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        license_obj = super().create(validated_data)
        self._sync_initial_entitlements(license_obj)
        self._sync_initial_assignments(license_obj)
        return license_obj

    def _sync_initial_entitlements(self, license_obj):
        items = getattr(self, '_initial_entitlements', None)
        if not isinstance(items, list):
            return
        for item in items:
            payload = dict(item)
            payload['License_Id'] = license_obj.id
            if not payload.get('Organization_Id') and license_obj.Organization_Id_id:
                payload['Organization_Id'] = license_obj.Organization_Id_id
            if not payload.get('Created_By') and license_obj.Created_By_id:
                payload['Created_By'] = license_obj.Created_By_id
            ent_ser = LicenseEntitlementSerializer(data=payload)
            if ent_ser.is_valid(raise_exception=True):
                ent_ser.save()

    def _sync_initial_assignments(self, license_obj):
        items = getattr(self, '_initial_assignments', None)
        if not isinstance(items, list) or not items:
            return
        total_active_seats = 0
        for item in items:
            payload = dict(item)
            payload['License_Id'] = license_obj.id
            if not payload.get('Customer_Id') and license_obj.Customer_Id_id:
                payload['Customer_Id'] = license_obj.Customer_Id_id
            if not payload.get('Organization_Id') and license_obj.Organization_Id_id:
                payload['Organization_Id'] = license_obj.Organization_Id_id
            if not payload.get('Created_By') and license_obj.Created_By_id:
                payload['Created_By'] = license_obj.Created_By_id
            assign_ser = LicenseAssignmentSerializer(data=payload)
            if assign_ser.is_valid(raise_exception=True):
                assign_obj = assign_ser.save()
                if assign_obj.Is_Active or 'active' in str(assign_obj.Status or '').lower():
                    total_active_seats += int(assign_obj.Seats_Allocated or 1)
        license_obj.Assigned_Users = total_active_seats
        license_obj.save(update_fields=['Assigned_Users', 'Updated_Date'])

    def get_customer_name(self, obj):
        if obj.Customer_Id:
            return getattr(obj.Customer_Id, 'Organization_Name', None) or getattr(obj.Customer_Id, 'Contact_Name', None)
        return obj.Customer_Name

    def get_product_name(self, obj):
        if obj.Product_Id:
            return getattr(obj.Product_Id, 'Product_Name', None)
        return obj.Product_Name

    def get_product_code(self, obj):
        if obj.Product_Id:
            return getattr(obj.Product_Id, 'Product_Code', None)
        return None

    def get_plan_name(self, obj):
        return getattr(obj.Plan_Id, 'Plan_Name', None) if obj.Plan_Id else None

    def get_edition_name(self, obj):
        return getattr(obj.ProductEdition_id, 'Edition_Name', None) if obj.ProductEdition_id else None

    def get_plan_edition_display(self, obj):
        return (
            obj.Plan_Edition_Name
            or self.get_edition_name(obj)
            or self.get_plan_name(obj)
            or ''
        )

    def get_subscription_code(self, obj):
        return getattr(obj.Subscription_Id, 'Subscription_Id', None) if obj.Subscription_Id else None

    def get_entitlements_count(self, obj):
        return obj.entitlements.filter(Is_Deleted=False).count()

    def get_entitlements(self, obj):
        qs = obj.entitlements.filter(Is_Deleted=False).order_by('id')
        return LicenseEntitlementSerializer(qs, many=True).data

    def get_assignments_count(self, obj):
        return obj.assignments.filter(Is_Deleted=False).count()

    def get_assignments(self, obj):
        qs = obj.assignments.filter(Is_Deleted=False).order_by('id')
        return LicenseAssignmentSerializer(qs, many=True).data

    def get_days_to_expiry(self, obj):
        if not obj.Valid_To:
            return None
        return (obj.Valid_To - timezone.localdate()).days

    def get_is_expiring_soon(self, obj):
        days = self.get_days_to_expiry(obj)
        if days is None:
            return False
        status_lower = (obj.Status or '').lower()
        return status_lower == 'expiring' or (0 <= days <= 30 and status_lower in ('active', 'expiring'))


# ==========================================
# Trial Configuration Serializer (Single Table)
# ==========================================

class TrialConfigurationSerializer(_LicenseAuditSerializerMixin):
    product_name = serializers.SerializerMethodField(read_only=True)
    product_code = serializers.SerializerMethodField(read_only=True)
    edition_name = serializers.SerializerMethodField(read_only=True)
    plan_name = serializers.SerializerMethodField(read_only=True)
    category_name = serializers.SerializerMethodField(read_only=True)
    default_converted_plan_name = serializers.SerializerMethodField(read_only=True)
    enabled_features_details = serializers.SerializerMethodField(read_only=True)
    enabled_features_count = serializers.SerializerMethodField(read_only=True)
    duration_label = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = TrialConfiguration
        fields = '__all__'

    def _resolve_features_list(self, raw_features):
        if raw_features in (None, ''):
            return []
        if isinstance(raw_features, str):
            raw_txt = raw_features.strip()
            if raw_txt.startswith('['):
                try:
                    raw_features = json.loads(raw_txt)
                except Exception:
                    raw_features = [x.strip() for x in raw_txt.split(',') if x.strip()]
            else:
                raw_features = [x.strip() for x in raw_txt.split(',') if x.strip()]
        if not isinstance(raw_features, list):
            raw_features = [raw_features]

        resolved_ids = []
        for item in raw_features:
            pk = self._resolve_fk_pk(ProductFeature, item, 'Feature_Id', 'Feature_Code', 'Feature_Name')
            if isinstance(pk, int) and pk not in resolved_ids:
                resolved_ids.append(pk)
        return resolved_ids

    def to_internal_value(self, data):
        data = self._normalize_data(data)

        if 'Trial_Id' in data and not data.get('Trial_Code'):
            data['Trial_Code'] = data['Trial_Id']
        elif 'Trial_Code' in data and not data.get('Trial_Id'):
            data['Trial_Id'] = data['Trial_Code']

        alias_map = {
            'trial_plan_name': 'Trial_Plan_Name',
            'plan_name': 'Trial_Plan_Name',
            'product_id': 'Product_Id',
            'product': 'Product_Id',
            'edition_id': 'Edition_Id',
            'edition': 'Edition_Id',
            'plan_id': 'Plan_Id',
            'category_id': 'Category_Id',
            'trial_duration_days': 'Trial_Duration_Days',
            'trial_duration': 'Trial_Duration_Days',
            'duration': 'Trial_Duration_Days',
            'feature_scope': 'Feature_Scope',
            'features_summary': 'Features_Summary',
            'enabled_features': 'Enabled_Features',
            'allow_conversion_to_paid': 'Allow_Conversion_To_Paid',
            'default_converted_plan_id': 'Default_Converted_Plan_Id',
            'retain_trial_data': 'Retain_Trial_Data',
            'auto_expire_trial': 'Auto_Expire_Trial',
            'user_limit': 'User_Limit',
            'storage_limit_gb': 'Storage_Limit_GB',
            'storage_limit': 'Storage_Limit_GB',
            'trial_rules': 'Trial_Rules',
            'conversion_settings': 'Conversion_Settings',
            'email_notifications': 'Email_Notifications',
            'description': 'Description',
            'status': 'Status',
        }
        for src_key, dst_key in alias_map.items():
            if src_key in data and dst_key not in data:
                data[dst_key] = data.pop(src_key)

        if data.pop('save_as_draft', False):
            data['Status'] = 'Draft'
            data['Is_Active'] = False

        if 'Product_Id' in data:
            data['Product_Id'] = self._resolve_fk_pk(
                ProductMaster, data.get('Product_Id'), 'Product_Code', 'Product_Name'
            )
        if 'Edition_Id' in data:
            data['Edition_Id'] = self._resolve_fk_pk(
                ProductEdition, data.get('Edition_Id'), 'Edition_Id', 'Edition_Code', 'Edition_Name'
            )
        if 'Plan_Id' in data:
            data['Plan_Id'] = self._resolve_fk_pk(
                Plan, data.get('Plan_Id'), 'Plan_Id', 'Plan_Name'
            )
        if 'Default_Converted_Plan_Id' in data:
            data['Default_Converted_Plan_Id'] = self._resolve_fk_pk(
                Plan, data.get('Default_Converted_Plan_Id'), 'Plan_Id', 'Plan_Name'
            )
        if 'Category_Id' in data:
            data['Category_Id'] = self._resolve_fk_pk(
                ProductCategory, data.get('Category_Id'), 'Category_Id', 'Category_Code', 'Category_Name'
            )
        if 'Enabled_Features' in data:
            data['Enabled_Features'] = self._resolve_features_list(data.get('Enabled_Features'))

        if not self.partial and not data.get('Product_Id'):
            first_prod = ProductMaster.objects.first()
            if first_prod:
                data['Product_Id'] = first_prod.id

        self._inject_audit_defaults(data, is_partial=self.partial)
        return super().to_internal_value(data)

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        t_id = getattr(instance, 'Trial_Id', None) or getattr(instance, 'Trial_Code', None)
        ret['Trial_Id'] = t_id
        if not ret.get('Trial_Code'):
            ret['Trial_Code'] = t_id
        return ret

    def get_product_name(self, obj):
        return getattr(obj.Product_Id, 'Product_Name', None) if obj.Product_Id else None

    def get_product_code(self, obj):
        return getattr(obj.Product_Id, 'Product_Code', None) if obj.Product_Id else None

    def get_edition_name(self, obj):
        return getattr(obj.Edition_Id, 'Edition_Name', None) if obj.Edition_Id else None

    def get_plan_name(self, obj):
        return getattr(obj.Plan_Id, 'Plan_Name', None) if obj.Plan_Id else None

    def get_category_name(self, obj):
        return getattr(obj.Category_Id, 'Category_Name', None) if obj.Category_Id else None

    def get_default_converted_plan_name(self, obj):
        return getattr(obj.Default_Converted_Plan_Id, 'Plan_Name', None) if obj.Default_Converted_Plan_Id else None

    def get_enabled_features_details(self, obj):
        return [
            {
                'id': feat.id,
                'Feature_Id': feat.Feature_Id,
                'Feature_Code': feat.Feature_Code,
                'Feature_Name': feat.Feature_Name,
            }
            for feat in obj.Enabled_Features.filter(Is_Deleted=False).order_by('id')
        ]

    def get_enabled_features_count(self, obj):
        return obj.Enabled_Features.filter(Is_Deleted=False).count()

    def get_duration_label(self, obj):
        days = getattr(obj, 'Trial_Duration_Days', None)
        return f"{days} Days" if days is not None else None


class ProductMasterdropdownlistSerializer(ProductMasterSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model =ProductMaster
        fields = '__all__'


# ==========================================
# Purchase & Activation Serializer
# ==========================================

def _format_inr_amount(value, symbol='â‚¹'):
    """Format decimal/numeric value using Indian comma grouping (e.g. â‚¹4,86,400)."""
    try:
        num = Decimal(str(value or 0))
    except Exception:
        return f"{symbol}0"
    neg = num < 0
    num = abs(num)
    if num == num.to_integral():
        int_part = str(int(num))
        dec_part = ''
    else:
        int_str, dec_part = f"{num:.2f}".split('.')
        int_part = int_str
        dec_part = '' if dec_part == '00' else f".{dec_part}"
    if len(int_part) > 3:
        last3 = int_part[-3:]
        rest = int_part[:-3]
        groups = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        grouped = ','.join(reversed(groups)) + ',' + last3
    else:
        grouped = int_part
    prefix = f"-{symbol}" if neg else symbol
    return f"{prefix}{grouped}{dec_part}"


def _latest_active_related(obj, attr_name):
    """Return latest non-deleted object from a reverse relation, using prefetch cache when present."""
    if not getattr(obj, 'pk', None):
        return None
    manager = getattr(obj, attr_name, None)
    if manager is None:
        return None
    items = [item for item in manager.all() if not getattr(item, 'Is_Deleted', False)]
    return max(items, key=lambda item: item.id or 0) if items else None


class PurchaseActivationSerializer(_LicenseAuditSerializerMixin):
    Purchase_Date = SafeDateField(required=False, allow_null=True)
    License_Valid_From = SafeDateField(required=False, allow_null=True)
    License_Valid_To = SafeDateField(required=False, allow_null=True)

    customer_name = serializers.SerializerMethodField(read_only=True)
    product_name = serializers.SerializerMethodField(read_only=True)
    product_code = serializers.SerializerMethodField(read_only=True)
    plan_name = serializers.SerializerMethodField(read_only=True)
    edition_name = serializers.SerializerMethodField(read_only=True)
    plan_edition_display = serializers.SerializerMethodField(read_only=True)
    partner_name = serializers.SerializerMethodField(read_only=True)
    license_key = serializers.SerializerMethodField(read_only=True)
    subscription_code = serializers.SerializerMethodField(read_only=True)
    payment_code = serializers.SerializerMethodField(read_only=True)
    invoice_code = serializers.SerializerMethodField(read_only=True)
    amount_formatted = serializers.SerializerMethodField(read_only=True)
    license_validity_label = serializers.SerializerMethodField(read_only=True)
    allocated_addons_details = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = PurchaseActivation
        fields = '__all__'

    def _resolve_addons_list(self, raw_addons):
        if raw_addons in (None, ''):
            return []
        if isinstance(raw_addons, str):
            raw_txt = raw_addons.strip()
            if raw_txt.startswith('['):
                try:
                    raw_addons = json.loads(raw_txt)
                except Exception:
                    raw_addons = [x.strip() for x in raw_txt.split(',') if x.strip()]
            else:
                raw_addons = [x.strip() for x in raw_txt.split(',') if x.strip()]
        if not isinstance(raw_addons, list):
            raw_addons = [raw_addons]
        resolved = []
        for item in raw_addons:
            pk = self._resolve_fk_pk(AddonMaster, item, 'Addon_Code', 'Addon_Name')
            if isinstance(pk, int) and pk not in resolved:
                resolved.append(pk)
        return resolved

    def to_internal_value(self, data):
        data = self._normalize_data(data)
        self._sync_code_pair(data, 'Purchase_Id', 'Purchase_Code')

        alias_map = {
            'customer_id': 'Customer_Id',
            'tenant_id': 'Customer_Id',
            'product_id': 'Product_Id',
            'product': 'Product_Id',
            'plan_id': 'Plan_Id',
            'edition_id': 'Edition_Id',
            'product_edition_id': 'Edition_Id',
            'plan_edition_name': 'Plan_Edition_Name',
            'purchase_channel': 'Purchase_Channel',
            'channel': 'Purchase_Channel',
            'partner_id': 'Partner_Id',
            'purchase_date': 'Purchase_Date',
            'amount': 'Amount',
            'payment_status': 'Payment_Status',
            'activation_status': 'Activation_Status',
            'activation_date': 'Activation_Date',
            'license_id': 'License_Id',
            'subscription_id': 'Subscription_Id',
            'license_valid_from': 'License_Valid_From',
            'license_valid_to': 'License_Valid_To',
            'valid_from': 'License_Valid_From',
            'valid_to': 'License_Valid_To',
            'entitled_users': 'Entitled_Users',
            'users': 'Entitled_Users',
            'assigned_users': 'Assigned_Users',
            'allocated_addons': 'Allocated_Addons',
            'addons': 'Allocated_Addons',
            'activation_timeline': 'Activation_Timeline',
            'failure_reason': 'Failure_Reason',
            'notes': 'Notes',
        }
        for src_key, dst_key in alias_map.items():
            if src_key in data and dst_key not in data:
                data[dst_key] = data.pop(src_key)

        if 'Customer_Id' in data:
            data['Customer_Id'] = self._resolve_fk_pk(
                Account, data.get('Customer_Id'), 'Account_Id', 'Organization_Name', 'Contact_Name'
            )
        if 'Product_Id' in data:
            data['Product_Id'] = self._resolve_fk_pk(
                ProductMaster, data.get('Product_Id'), 'Product_Code', 'Product_Name'
            )
        if 'Plan_Id' in data:
            data['Plan_Id'] = self._resolve_fk_pk(
                Plan, data.get('Plan_Id'), 'Plan_Id', 'Plan_Name'
            )
        if 'Edition_Id' in data:
            data['Edition_Id'] = self._resolve_fk_pk(
                ProductEdition, data.get('Edition_Id'), 'Edition_Id', 'Edition_Code', 'Edition_Name'
            )
        if 'License_Id' in data:
            data['License_Id'] = self._resolve_fk_pk(
                LicenseMaster, data.get('License_Id'), 'License_Id', 'License_Key'
            )
        if 'Subscription_Id' in data:
            data['Subscription_Id'] = self._resolve_fk_pk(
                Subscriptions, data.get('Subscription_Id'), 'Subscription_Id', 'Subscription_Name'
            )
        if 'Allocated_Addons' in data:
            data['Allocated_Addons'] = self._resolve_addons_list(data.get('Allocated_Addons'))

        self._inject_audit_defaults(data, is_partial=self.partial)
        return super().to_internal_value(data)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        valid_from = attrs.get('License_Valid_From', getattr(self.instance, 'License_Valid_From', None))
        valid_to = attrs.get('License_Valid_To', getattr(self.instance, 'License_Valid_To', None))
        if valid_from and valid_to and valid_to < valid_from:
            raise serializers.ValidationError({'License_Valid_To': 'License_Valid_To must be on or after License_Valid_From.'})
        return attrs

    def create(self, validated_data):
        instance = super().create(validated_data)
        addons_count = instance.Allocated_Addons.count()
        if addons_count and not instance.Addons_Count:
            instance.Addons_Count = addons_count
            instance.Activation_Timeline = instance.build_default_timeline()
            instance.save(update_fields=['Addons_Count', 'Activation_Timeline'])
        return instance

    @transaction.atomic
    def update(self, instance, validated_data):
        if validated_data.keys() == {'Purchase_Channel'}:
            instance.Purchase_Channel = validated_data['Purchase_Channel']
            instance.save(update_fields=['Purchase_Channel', 'Updated_Date'])
            instance.refresh_from_db()
            return instance
        if self.partial and validated_data.keys() & {
            'Customer_Id', 'Subscription_Id', 'Product_Id', 'Plan_Id', 'Edition_Id', 'Amount',
        }:
            instance = PurchaseActivation.objects.select_for_update().get(pk=instance.pk)
            if (
                instance.Is_Deleted
                or (instance.Payment_Status or '').lower() not in ('unpaid', 'pending')
                or (instance.Activation_Status or '').lower() != 'pending'
                or instance.purchase_invoices.filter(Is_Deleted=False).exists()
                or instance.payment_transactions.filter(Is_Deleted=False).exists()
            ):
                raise serializers.ValidationError('Customer and subscription are locked once billing or activation starts.')
            subscription = validated_data.get('Subscription_Id', instance.Subscription_Id)
            customer = validated_data.get('Customer_Id', instance.Customer_Id)
            if not subscription or not customer or subscription.Customer_Id_id != customer.pk:
                raise serializers.ValidationError('Select a subscription belonging to this customer.')
            if subscription.Is_Deleted or subscription.Is_Archived:
                raise serializers.ValidationError('This subscription is no longer available.')
        instance = super().update(instance, validated_data)
        addons_count = instance.Allocated_Addons.count()
        if addons_count != (instance.Addons_Count or 0) and 'Allocated_Addons' in validated_data:
            instance.Addons_Count = addons_count
            instance.save(update_fields=['Addons_Count'])
        return instance

    def get_customer_name(self, obj):
        if obj.Customer_Id:
            return getattr(obj.Customer_Id, 'Organization_Name', None) or getattr(obj.Customer_Id, 'Contact_Name', None)
        return obj.Customer_Name

    def get_product_name(self, obj):
        if obj.Product_Id:
            return getattr(obj.Product_Id, 'Product_Name', None)
        return obj.Product_Name

    def get_product_code(self, obj):
        return getattr(obj.Product_Id, 'Product_Code', None) if obj.Product_Id else None

    def get_plan_name(self, obj):
        return getattr(obj.Plan_Id, 'Plan_Name', None) if obj.Plan_Id else None

    def get_edition_name(self, obj):
        return getattr(obj.Edition_Id, 'Edition_Name', None) if obj.Edition_Id else None

    def get_plan_edition_display(self, obj):
        return obj.Plan_Edition_Name or self.get_edition_name(obj) or self.get_plan_name(obj) or ''

    def get_partner_name(self, obj):
        if not obj.Partner_Id:
            return None
        return getattr(obj.Partner_Id, 'Company_Name', None) or getattr(obj.Partner_Id, 'Name', None) or str(obj.Partner_Id)

    def get_license_key(self, obj):
        return getattr(obj.License_Id, 'License_Key', None) if obj.License_Id else None

    def get_subscription_code(self, obj):
        return getattr(obj.Subscription_Id, 'Subscription_Id', None) if obj.Subscription_Id else None

    def get_payment_code(self, obj):
        txn = _latest_active_related(obj, 'payment_transactions')
        return getattr(txn, 'Transaction_Id', None) if txn else None

    def get_invoice_code(self, obj):
        inv = _latest_active_related(obj, 'purchase_invoices')
        if not inv:
            return None
        return getattr(inv, 'Invoice_Code', None) or getattr(inv, 'Invoice_No', None)

    def get_amount_formatted(self, obj):
        return _format_inr_amount(obj.Amount, obj.Currency_Symbol or 'â‚¹')

    def get_license_validity_label(self, obj):
        if obj.License_Valid_From and obj.License_Valid_To:
            return f"{obj.License_Valid_From.strftime('%d %b %Y')} - {obj.License_Valid_To.strftime('%d %b %Y')}"
        return None

    def get_allocated_addons_details(self, obj):
        return [
            {
                'id': addon.id,
                'Addon_Code': addon.Addon_Code,
                'Addon_Name': addon.Addon_Name,
            }
            for addon in obj.Allocated_Addons.filter(Is_Deleted=False).order_by('id')
        ]


# ==========================================
# Activations & Activation Queue Serializers
# ==========================================

class ActivationRecordSerializer(_LicenseAuditSerializerMixin):
    Valid_From = SafeDateField(required=False, allow_null=True)
    Valid_To = SafeDateField(required=False, allow_null=True)

    customer_name = serializers.SerializerMethodField(read_only=True)
    product_name = serializers.SerializerMethodField(read_only=True)
    product_code = serializers.SerializerMethodField(read_only=True)
    plan_name = serializers.SerializerMethodField(read_only=True)
    edition_name = serializers.SerializerMethodField(read_only=True)
    plan_edition_display = serializers.SerializerMethodField(read_only=True)
    purchase_code = serializers.SerializerMethodField(read_only=True)
    license_key_display = serializers.SerializerMethodField(read_only=True)
    validity_label = serializers.SerializerMethodField(read_only=True)
    entitlements_active = serializers.SerializerMethodField(read_only=True)
    allocated_addons_details = serializers.SerializerMethodField(read_only=True)
    is_expiring_soon = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = ActivationRecord
        fields = '__all__'

    def _resolve_addons_list(self, raw_addons):
        if raw_addons in (None, ''):
            return []
        if isinstance(raw_addons, str):
            raw_txt = raw_addons.strip()
            if raw_txt.startswith('['):
                try:
                    raw_addons = json.loads(raw_txt)
                except Exception:
                    raw_addons = [x.strip() for x in raw_txt.split(',') if x.strip()]
            else:
                raw_addons = [x.strip() for x in raw_txt.split(',') if x.strip()]
        if not isinstance(raw_addons, list):
            raw_addons = [raw_addons]
        resolved = []
        for item in raw_addons:
            pk = self._resolve_fk_pk(AddonMaster, item, 'Addon_Code', 'Addon_Name')
            if isinstance(pk, int) and pk not in resolved:
                resolved.append(pk)
        return resolved

    def to_internal_value(self, data):
        data = self._normalize_data(data)
        self._sync_code_pair(data, 'Activation_Id', 'Activation_Code')

        alias_map = {
            'purchase_id': 'Purchase_Id',
            'customer_id': 'Customer_Id',
            'tenant_id': 'Customer_Id',
            'product_id': 'Product_Id',
            'product': 'Product_Id',
            'plan_id': 'Plan_Id',
            'edition_id': 'Edition_Id',
            'product_edition_id': 'Edition_Id',
            'license_id': 'License_Id',
            'license_key': 'License_Key',
            'subscription_id': 'Subscription_Id',
            'activated_on': 'Activated_On',
            'valid_from': 'Valid_From',
            'valid_to': 'Valid_To',
            'entitled_users': 'Entitled_Users',
            'assigned_users': 'Assigned_Users',
            'storage_limit_gb': 'Storage_Limit_GB',
            'core_modules': 'Core_Modules',
            'addons': 'Allocated_Addons',
            'allocated_addons': 'Allocated_Addons',
            'status': 'Status',
        }
        for src_key, dst_key in alias_map.items():
            if src_key in data and dst_key not in data:
                data[dst_key] = data.pop(src_key)

        if 'Purchase_Id' in data:
            data['Purchase_Id'] = self._resolve_fk_pk(
                PurchaseActivation, data.get('Purchase_Id'), 'Purchase_Id', 'Purchase_Code'
            )
        if 'Customer_Id' in data:
            data['Customer_Id'] = self._resolve_fk_pk(
                Account, data.get('Customer_Id'), 'Account_Id', 'Organization_Name', 'Contact_Name'
            )
        if 'Product_Id' in data:
            data['Product_Id'] = self._resolve_fk_pk(
                ProductMaster, data.get('Product_Id'), 'Product_Code', 'Product_Name'
            )
        if 'Plan_Id' in data:
            data['Plan_Id'] = self._resolve_fk_pk(Plan, data.get('Plan_Id'), 'Plan_Id', 'Plan_Name')
        if 'Edition_Id' in data:
            data['Edition_Id'] = self._resolve_fk_pk(
                ProductEdition, data.get('Edition_Id'), 'Edition_Id', 'Edition_Code', 'Edition_Name'
            )
        if 'License_Id' in data:
            data['License_Id'] = self._resolve_fk_pk(
                LicenseMaster, data.get('License_Id'), 'License_Id', 'License_Key'
            )
        if 'Subscription_Id' in data:
            data['Subscription_Id'] = self._resolve_fk_pk(
                Subscriptions, data.get('Subscription_Id'), 'Subscription_Id', 'Subscription_Name'
            )
        if 'Allocated_Addons' in data:
            data['Allocated_Addons'] = self._resolve_addons_list(data.get('Allocated_Addons'))

        self._inject_audit_defaults(data, is_partial=self.partial)
        return super().to_internal_value(data)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        valid_from = attrs.get('Valid_From', getattr(self.instance, 'Valid_From', None))
        valid_to = attrs.get('Valid_To', getattr(self.instance, 'Valid_To', None))
        if valid_from and valid_to and valid_to < valid_from:
            raise serializers.ValidationError({'Valid_To': 'Valid_To must be on or after Valid_From.'})
        return attrs

    def create(self, validated_data):
        instance = super().create(validated_data)
        addons = list(instance.Allocated_Addons.filter(Is_Deleted=False))
        if addons:
            instance.Addons_Count = len(addons)
            if not instance.Addons_Names:
                instance.Addons_Names = ', '.join(a.Addon_Name for a in addons if a.Addon_Name)
            instance.Activation_Timeline = instance.build_default_timeline()
            instance.save(update_fields=['Addons_Count', 'Addons_Names', 'Activation_Timeline'])
        return instance

    @transaction.atomic
    def update(self, instance, validated_data):
        if self.partial and validated_data and validated_data.keys() <= {'Assigned_Users', 'Core_Modules', 'Notes'}:
            record = ActivationRecord.objects.select_for_update().get(pk=instance.pk, Is_Deleted=False)
            assigned = validated_data.get('Assigned_Users')
            if assigned is not None and (assigned < 0 or (record.Entitled_Users is not None and assigned > record.Entitled_Users)):
                raise serializers.ValidationError({'Assigned_Users': 'Assigned users must be within the entitlement.'})
            ActivationRecord.objects.filter(pk=instance.pk, Is_Deleted=False).update(
                **validated_data, Updated_Date=timezone.now(),
            )
            instance.refresh_from_db()
            return instance
        return super().update(instance, validated_data)

    def get_customer_name(self, obj):
        if obj.Customer_Id:
            return getattr(obj.Customer_Id, 'Organization_Name', None) or getattr(obj.Customer_Id, 'Contact_Name', None)
        return obj.Customer_Name

    def get_product_name(self, obj):
        return getattr(obj.Product_Id, 'Product_Name', None) if obj.Product_Id else obj.Product_Name

    def get_product_code(self, obj):
        return getattr(obj.Product_Id, 'Product_Code', None) if obj.Product_Id else None

    def get_plan_name(self, obj):
        return getattr(obj.Plan_Id, 'Plan_Name', None) if obj.Plan_Id else None

    def get_edition_name(self, obj):
        return getattr(obj.Edition_Id, 'Edition_Name', None) if obj.Edition_Id else None

    def get_plan_edition_display(self, obj):
        return obj.Plan_Edition_Name or self.get_edition_name(obj) or self.get_plan_name(obj) or ''

    def get_purchase_code(self, obj):
        return getattr(obj.Purchase_Id, 'Purchase_Id', None) if obj.Purchase_Id else None

    def get_license_key_display(self, obj):
        return obj.License_Key or (getattr(obj.License_Id, 'License_Key', None) if obj.License_Id else None)

    def get_validity_label(self, obj):
        if obj.Valid_From and obj.Valid_To:
            return f"{obj.Valid_From.strftime('%d %b %Y')} - {obj.Valid_To.strftime('%d %b %Y')}"
        return None

    def get_entitlements_active(self, obj):
        if obj.Entitlements_Summary:
            return obj.Entitlements_Summary
        storage_val = float(obj.Storage_Limit_GB) if obj.Storage_Limit_GB is not None else 0
        storage_str = f"{int(storage_val) if storage_val.is_integer() else storage_val} GB" if storage_val else "0 GB"
        return {
            'users': f"{obj.Assigned_Users or 0} / {obj.Entitled_Users or 0}",
            'assigned_users': obj.Assigned_Users or 0,
            'entitled_users': obj.Entitled_Users or 0,
            'storage': storage_str,
            'core_modules': obj.Core_Modules or '',
            'addons': obj.Addons_Names or ', '.join(a.Addon_Name for a in obj.Allocated_Addons.filter(Is_Deleted=False) if a.Addon_Name),
        }

    def get_allocated_addons_details(self, obj):
        return [
            {'id': a.id, 'Addon_Code': a.Addon_Code, 'Addon_Name': a.Addon_Name}
            for a in obj.Allocated_Addons.filter(Is_Deleted=False).order_by('id')
        ]

    def get_is_expiring_soon(self, obj):
        if not obj.Valid_To:
            return False
        days = (obj.Valid_To - timezone.localdate()).days
        return 0 <= days <= 30 and (obj.Status or '').lower() == 'active'


class ActivationQueueRequestSerializer(_LicenseAuditSerializerMixin):
    customer_name = serializers.SerializerMethodField(read_only=True)
    product_name = serializers.SerializerMethodField(read_only=True)
    product_code = serializers.SerializerMethodField(read_only=True)
    plan_name = serializers.SerializerMethodField(read_only=True)
    edition_name = serializers.SerializerMethodField(read_only=True)
    plan_edition_display = serializers.SerializerMethodField(read_only=True)
    purchase_code = serializers.SerializerMethodField(read_only=True)
    activation_code = serializers.SerializerMethodField(read_only=True)
    license_key = serializers.SerializerMethodField(read_only=True)
    reviewer_name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = ActivationQueueRequest
        fields = '__all__'

    def to_internal_value(self, data):
        data = self._normalize_data(data)
        self._sync_code_pair(data, 'Request_Id', 'Request_Code')
        if 'Requested_On' in data and data.get('Requested_On') in (None, ''):
            data.pop('Requested_On', None)
        for dt_key in ('Reviewed_At', 'Processed_At'):
            if dt_key in data and data.get(dt_key) == '':
                data[dt_key] = None

        alias_map = {
            'purchase_id': 'Purchase_Id',
            'activation_id': 'Activation_Id',
            'customer_id': 'Customer_Id',
            'tenant_id': 'Customer_Id',
            'product_id': 'Product_Id',
            'product': 'Product_Id',
            'plan_id': 'Plan_Id',
            'edition_id': 'Edition_Id',
            'product_edition_id': 'Edition_Id',
            'license_id': 'License_Id',
            'request_type': 'Request_Type',
            'requested_on': 'Requested_On',
            'requested_by': 'Requested_By',
            'priority': 'Priority',
            'status': 'Status',
            'approval_status': 'Approval_Status',
            'is_approved': 'Is_Approved',
            'approved': 'Is_Approved',
            'rejection_reason': 'Rejection_Reason',
            'notes': 'Notes',
        }
        for src_key, dst_key in alias_map.items():
            if src_key in data and dst_key not in data:
                data[dst_key] = data.pop(src_key)

        if 'Purchase_Id' in data:
            data['Purchase_Id'] = self._resolve_fk_pk(
                PurchaseActivation, data.get('Purchase_Id'), 'Purchase_Id', 'Purchase_Code'
            )
        if 'Activation_Id' in data:
            data['Activation_Id'] = self._resolve_fk_pk(
                ActivationRecord, data.get('Activation_Id'), 'Activation_Id', 'Activation_Code'
            )
        if 'Customer_Id' in data:
            data['Customer_Id'] = self._resolve_fk_pk(
                Account, data.get('Customer_Id'), 'Account_Id', 'Organization_Name', 'Contact_Name'
            )
        if 'Product_Id' in data:
            data['Product_Id'] = self._resolve_fk_pk(
                ProductMaster, data.get('Product_Id'), 'Product_Code', 'Product_Name'
            )
        if 'Plan_Id' in data:
            data['Plan_Id'] = self._resolve_fk_pk(Plan, data.get('Plan_Id'), 'Plan_Id', 'Plan_Name')
        if 'Edition_Id' in data:
            data['Edition_Id'] = self._resolve_fk_pk(
                ProductEdition, data.get('Edition_Id'), 'Edition_Id', 'Edition_Code', 'Edition_Name'
            )
        if 'License_Id' in data:
            data['License_Id'] = self._resolve_fk_pk(
                LicenseMaster, data.get('License_Id'), 'License_Id', 'License_Key'
            )
        if 'Assigned_Reviewer' in data:
            data['Assigned_Reviewer'] = self._resolve_fk_pk(
                UserAdmin, data.get('Assigned_Reviewer'), 'username', 'email'
            )

        self._inject_audit_defaults(data, is_partial=self.partial)
        return super().to_internal_value(data)

    @transaction.atomic
    def update(self, instance, validated_data):
        if self.partial and validated_data and validated_data.keys() <= {'Priority', 'Notes'}:
            ActivationQueueRequest.objects.filter(pk=instance.pk, Is_Deleted=False).update(
                **validated_data, Updated_Date=timezone.now(),
            )
            instance.refresh_from_db()
            return instance
        return super().update(instance, validated_data)

    def get_customer_name(self, obj):
        if obj.Customer_Id:
            return getattr(obj.Customer_Id, 'Organization_Name', None) or getattr(obj.Customer_Id, 'Contact_Name', None)
        return obj.Customer_Name

    def get_product_name(self, obj):
        return getattr(obj.Product_Id, 'Product_Name', None) if obj.Product_Id else obj.Product_Name

    def get_product_code(self, obj):
        return getattr(obj.Product_Id, 'Product_Code', None) if obj.Product_Id else None

    def get_plan_name(self, obj):
        return getattr(obj.Plan_Id, 'Plan_Name', None) if obj.Plan_Id else None

    def get_edition_name(self, obj):
        return getattr(obj.Edition_Id, 'Edition_Name', None) if obj.Edition_Id else None

    def get_plan_edition_display(self, obj):
        return obj.Plan_Edition_Name or self.get_edition_name(obj) or self.get_plan_name(obj) or ''

    def get_purchase_code(self, obj):
        return getattr(obj.Purchase_Id, 'Purchase_Id', None) if obj.Purchase_Id else None

    def get_activation_code(self, obj):
        return getattr(obj.Activation_Id, 'Activation_Id', None) if obj.Activation_Id else None

    def get_license_key(self, obj):
        return getattr(obj.License_Id, 'License_Key', None) if obj.License_Id else None

    def get_reviewer_name(self, obj):
        return self._format_user_display(getattr(obj, 'Assigned_Reviewer', None))


# ==========================================
# Purchase Payment Transactions & Invoices Serializers
# ==========================================

class PurchasePaymentTransactionSerializer(_LicenseAuditSerializerMixin):
    Request_Key = serializers.UUIDField(required=False, write_only=True)
    customer_name = serializers.SerializerMethodField(read_only=True)
    product_name = serializers.SerializerMethodField(read_only=True)
    product_code = serializers.SerializerMethodField(read_only=True)
    plan_name = serializers.SerializerMethodField(read_only=True)
    edition_name = serializers.SerializerMethodField(read_only=True)
    plan_edition_display = serializers.SerializerMethodField(read_only=True)
    product_plan_display = serializers.SerializerMethodField(read_only=True)
    purchase_code = serializers.SerializerMethodField(read_only=True)
    invoice_no = serializers.SerializerMethodField(read_only=True)
    amount_formatted = serializers.SerializerMethodField(read_only=True)
    refunded_amount_formatted = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = PurchasePaymentTransaction
        fields = '__all__'

    def to_internal_value(self, data):
        data = self._normalize_data(data)
        self._sync_code_pair(data, 'Transaction_Id', 'Transaction_Code')

        alias_map = {
            'order_id': 'Order_Id',
            'purchase_id': 'Purchase_Id',
            'customer_id': 'Customer_Id',
            'tenant_id': 'Customer_Id',
            'product_id': 'Product_Id',
            'product': 'Product_Id',
            'plan_id': 'Plan_Id',
            'edition_id': 'Edition_Id',
            'transaction_type': 'Transaction_Type',
            'payment_method': 'Payment_Method',
            'payment_ref_no': 'Payment_Ref_No',
            'amount': 'Amount',
            'refunded_amount': 'Refunded_Amount',
            'transaction_date': 'Transaction_Date',
            'status': 'Status',
            'failure_reason': 'Failure_Reason',
            'notes': 'Notes',
        }
        for src_key, dst_key in alias_map.items():
            if src_key in data and dst_key not in data:
                data[dst_key] = data.pop(src_key)

        if 'Purchase_Id' in data:
            data['Purchase_Id'] = self._resolve_fk_pk(
                PurchaseActivation, data.get('Purchase_Id'), 'Purchase_Id', 'Purchase_Code'
            )
        if 'Customer_Id' in data:
            data['Customer_Id'] = self._resolve_fk_pk(
                Account, data.get('Customer_Id'), 'Account_Id', 'Organization_Name', 'Contact_Name'
            )
        if 'Product_Id' in data:
            data['Product_Id'] = self._resolve_fk_pk(
                ProductMaster, data.get('Product_Id'), 'Product_Code', 'Product_Name'
            )
        if 'Plan_Id' in data:
            data['Plan_Id'] = self._resolve_fk_pk(Plan, data.get('Plan_Id'), 'Plan_Id', 'Plan_Name')
        if 'Edition_Id' in data:
            data['Edition_Id'] = self._resolve_fk_pk(
                ProductEdition, data.get('Edition_Id'), 'Edition_Id', 'Edition_Code', 'Edition_Name'
            )

        self._inject_audit_defaults(data, is_partial=self.partial)
        return super().to_internal_value(data)

    def validate(self, attrs):
        if self.instance and self.partial and attrs.keys() == {'Notes'}:
            return attrs
        if attrs.get('Payment_Method') == 'Razorpay Invoice Checkout' or (
            self.instance and self.instance.Payment_Method == 'Razorpay Invoice Checkout'
        ):
            raise serializers.ValidationError('Online checkout payments are managed by Razorpay.')
        if self.instance and self.instance.Invoice_Id_id:
            for key in ('Invoice_Id', 'Purchase_Id', 'Customer_Id', 'Amount', 'Currency', 'Request_Key', 'Refunded_Amount'):
                if key in attrs and attrs[key] != getattr(self.instance, key):
                    raise serializers.ValidationError({key: 'This field cannot be changed after recording a payment.'})
            if 'Status' in attrs and attrs['Status'] != self.instance.Status:
                raise serializers.ValidationError({'Status': 'Use a payment action to change status.'})
        elif not self.instance and attrs.get('Purchase_Id') and not attrs.get('Invoice_Id'):
            if attrs['Purchase_Id'].purchase_invoices.filter(Is_Deleted=False).exclude(Status__iexact='Cancelled').exists():
                raise serializers.ValidationError({'Invoice_Id': 'Select an invoice for this purchase.'})
        return attrs

    def update(self, instance, validated_data):
        if self.partial and validated_data.keys() == {'Notes'}:
            PurchasePaymentTransaction.objects.filter(pk=instance.pk, Is_Deleted=False).update(
                Notes=validated_data['Notes'], Updated_Date=timezone.now(),
            )
            instance.refresh_from_db()
            return instance
        return super().update(instance, validated_data)

    def get_customer_name(self, obj):
        if obj.Customer_Id:
            return getattr(obj.Customer_Id, 'Organization_Name', None) or getattr(obj.Customer_Id, 'Contact_Name', None)
        return obj.Customer_Name

    def get_product_name(self, obj):
        return getattr(obj.Product_Id, 'Product_Name', None) if obj.Product_Id else obj.Product_Name

    def get_product_code(self, obj):
        return getattr(obj.Product_Id, 'Product_Code', None) if obj.Product_Id else None

    def get_plan_name(self, obj):
        return getattr(obj.Plan_Id, 'Plan_Name', None) if obj.Plan_Id else None

    def get_edition_name(self, obj):
        return getattr(obj.Edition_Id, 'Edition_Name', None) if obj.Edition_Id else None

    def get_plan_edition_display(self, obj):
        return obj.Plan_Edition_Name or self.get_edition_name(obj) or self.get_plan_name(obj) or ''

    def get_product_plan_display(self, obj):
        prod = self.get_product_name(obj) or ''
        pe = self.get_plan_edition_display(obj)
        return f"{prod} â€“ {pe}" if prod and pe else (prod or pe)

    def get_purchase_code(self, obj):
        return getattr(obj.Purchase_Id, 'Purchase_Id', None) if obj.Purchase_Id else None

    def get_invoice_no(self, obj):
        if obj.Invoice_Id_id:
            return obj.Invoice_Id.Invoice_No
        pur_inv = _latest_active_related(obj.Purchase_Id, 'purchase_invoices') if obj.Purchase_Id else None
        return pur_inv.Invoice_No if pur_inv else None

    def get_amount_formatted(self, obj):
        return _format_inr_amount(obj.Amount, obj.Currency_Symbol or 'â‚¹')

    def get_refunded_amount_formatted(self, obj):
        return _format_inr_amount(obj.Refunded_Amount, obj.Currency_Symbol or 'â‚¹')


class PurchaseInvoiceSerializer(_LicenseAuditSerializerMixin):
    Invoice_Date = SafeDateField(required=False, allow_null=True)
    Due_Date = SafeDateField(required=False, allow_null=True)

    Billing_Block_Reason = serializers.SerializerMethodField()
    Paid_Amount = serializers.SerializerMethodField()
    Outstanding_Amount = serializers.SerializerMethodField()
    customer_name = serializers.SerializerMethodField(read_only=True)
    product_name = serializers.SerializerMethodField(read_only=True)
    product_code = serializers.SerializerMethodField(read_only=True)
    plan_name = serializers.SerializerMethodField(read_only=True)
    edition_name = serializers.SerializerMethodField(read_only=True)
    plan_edition_display = serializers.SerializerMethodField(read_only=True)
    product_plan_display = serializers.SerializerMethodField(read_only=True)
    purchase_code = serializers.SerializerMethodField(read_only=True)
    transaction_code = serializers.SerializerMethodField(read_only=True)
    transaction_ref_no = serializers.SerializerMethodField(read_only=True)
    amount_excl_tax_formatted = serializers.SerializerMethodField(read_only=True)
    tax_amount_formatted = serializers.SerializerMethodField(read_only=True)
    total_amount_formatted = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = PurchaseInvoice
        fields = '__all__'

    def to_internal_value(self, data):
        data = self._normalize_data(data)
        self._sync_code_pair(data, 'Invoice_No', 'Invoice_Code')

        alias_map = {
            'invoice_no': 'Invoice_No',
            'purchase_id': 'Purchase_Id',
            'customer_id': 'Customer_Id',
            'tenant_id': 'Customer_Id',
            'product_id': 'Product_Id',
            'product': 'Product_Id',
            'plan_id': 'Plan_Id',
            'edition_id': 'Edition_Id',
            'invoice_date': 'Invoice_Date',
            'due_date': 'Due_Date',
            'amount_excl_tax': 'Amount_Excl_Tax',
            'tax_percentage': 'Tax_Percentage',
            'tax_amount': 'Tax_Amount',
            'total_amount': 'Total_Amount',
            'amount': 'Total_Amount',
            'status': 'Status',
            'payment_method': 'Payment_Method',
            'payment_date': 'Payment_Date',
            'payment_ref_no': 'Payment_Ref_No',
            'sent_to_email': 'Sent_To_Email',
            'notes': 'Notes',
        }
        for src_key, dst_key in alias_map.items():
            if src_key in data and dst_key not in data:
                data[dst_key] = data.pop(src_key)

        if 'Purchase_Id' in data:
            data['Purchase_Id'] = self._resolve_fk_pk(
                PurchaseActivation, data.get('Purchase_Id'), 'Purchase_Id', 'Purchase_Code'
            )
        if 'Customer_Id' in data:
            data['Customer_Id'] = self._resolve_fk_pk(
                Account, data.get('Customer_Id'), 'Account_Id', 'Organization_Name', 'Contact_Name'
            )
        if 'Product_Id' in data:
            data['Product_Id'] = self._resolve_fk_pk(
                ProductMaster, data.get('Product_Id'), 'Product_Code', 'Product_Name'
            )
        if 'Plan_Id' in data:
            data['Plan_Id'] = self._resolve_fk_pk(Plan, data.get('Plan_Id'), 'Plan_Id', 'Plan_Name')
        if 'Edition_Id' in data:
            data['Edition_Id'] = self._resolve_fk_pk(
                ProductEdition, data.get('Edition_Id'), 'Edition_Id', 'Edition_Code', 'Edition_Name'
            )

        self._inject_audit_defaults(data, is_partial=self.partial)
        return super().to_internal_value(data)

    def _paid_amount(self, obj):
        from .purchase_billing import invoice_paid_amount
        if (obj.Status or '').lower() == 'paid':
            return obj.Total_Amount or Decimal('0.00')
        return invoice_paid_amount(obj)

    def get_Billing_Block_Reason(self, obj):
        from .purchase_billing import invoice_billing_block_reason
        if (obj.Status or '').lower() in ('paid', 'cancelled', 'draft'):
            return None
        return invoice_billing_block_reason(obj)

    def get_Paid_Amount(self, obj):
        return str(self._paid_amount(obj))

    def get_Outstanding_Amount(self, obj):
        return str(max(Decimal('0.00'), (obj.Total_Amount or Decimal('0.00')) - self._paid_amount(obj)))

    @transaction.atomic
    def create(self, validated_data):
        purchase = validated_data.get('Purchase_Id')
        from .views import apply_purchase, snapshot
        if not purchase:
            result = apply_purchase(validated_data, None)
            invoice = super().create(validated_data)
            snapshot(invoice, result, purchase=True)
            return invoice
        purchase = PurchaseActivation.objects.select_for_update().get(pk=purchase.pk)
        if purchase.Is_Deleted or (purchase.Activation_Status or '').lower() == 'cancelled':
            raise serializers.ValidationError('This purchase cannot be invoiced.')
        existing = purchase.purchase_invoices.filter(Is_Deleted=False).exclude(Status__iexact='Cancelled').first()
        if existing:
            return existing
        if validated_data.get('Customer_Id') not in (None, purchase.Customer_Id):
            raise serializers.ValidationError('The purchase belongs to a different customer.')
        if (validated_data.get('Status') or 'Pending') not in ('Draft', 'Pending'):
            raise serializers.ValidationError('Record a payment to mark an invoice as paid.')
        result = apply_purchase(validated_data, purchase)
        from .views import check_preview
        check_preview(self.initial_data, validated_data)
        for field in ('Organization_Id', 'Customer_Id', 'Customer_Name', 'Product_Id', 'Product_Name',
                      'Plan_Id', 'Edition_Id', 'Plan_Edition_Name', 'Currency', 'Currency_Symbol'):
            validated_data[field] = getattr(purchase, field)
        invoice = super().create(validated_data)
        snapshot(invoice, result, purchase=True)
        from .purchase_billing import settle_zero_invoice
        settle_zero_invoice(invoice, purchase)
        return invoice

    @transaction.atomic
    def update(self, instance, validated_data):
        from .purchase_billing import lock_invoice
        original_purchase_id = instance.Purchase_Id_id
        target_purchase = validated_data.get('Purchase_Id', instance.Purchase_Id)
        target_id = target_purchase.pk if target_purchase else None
        changing_purchase = original_purchase_id != target_id
        if changing_purchase and target_id:
            purchase_ids = {pk for pk in (original_purchase_id, target_id) if pk is not None}
            locked = PurchaseActivation.objects.select_for_update().filter(pk__in=purchase_ids).order_by('pk')
            target_purchase = {item.pk: item for item in locked}.get(target_id)
        instance, purchase = lock_invoice(instance.pk, instance._state.db)
        if instance.Purchase_Id_id != original_purchase_id:
            raise serializers.ValidationError('The invoice changed. Reload it before saving.')
        if changing_purchase:
            if (
                instance.Status != 'Draft' or instance.Sent_At or not target_purchase
                or instance.payment_transactions.filter(Is_Deleted=False).exists()
                or target_purchase.Is_Deleted
                or (target_purchase.Activation_Status or '').lower() == 'cancelled'
            ):
                raise serializers.ValidationError('Only an unsent draft can be moved to another purchase.')
            if target_purchase.purchase_invoices.filter(Is_Deleted=False).exclude(Status__iexact='Cancelled').exists():
                raise serializers.ValidationError('The selected purchase already has an invoice.')
            if validated_data.get('Customer_Id') != target_purchase.Customer_Id:
                raise serializers.ValidationError('The selected purchase belongs to another customer.')
            validated_data.setdefault('Invoice_Date', instance.Invoice_Date)
            from .views import apply_purchase
            result = apply_purchase(validated_data, target_purchase)
            for field in ('Organization_Id', 'Customer_Id', 'Customer_Name', 'Product_Id', 'Product_Name',
                          'Plan_Id', 'Edition_Id', 'Plan_Edition_Name', 'Currency', 'Currency_Symbol'):
                validated_data[field] = getattr(target_purchase, field)
            purchase = target_purchase
        has_payments = instance.payment_transactions.filter(Is_Deleted=False).exists()
        if purchase or has_payments:
            if not changing_purchase and any(key in validated_data and validated_data[key] != getattr(instance, key)
                   for key in ('Customer_Id', 'Product_Id', 'Plan_Id', 'Edition_Id', 'Currency', 'Total_Amount')):
                raise serializers.ValidationError('Invoice billing details must match the purchase.')
            requested_status = validated_data.get('Status', instance.Status)
            if requested_status != instance.Status and (instance.Status, requested_status) != ('Draft', 'Pending'):
                raise serializers.ValidationError('Use invoice actions or record a payment to change invoice status.')
            if validated_data.get('Is_Deleted') and (has_payments or (instance.Status or '').lower() == 'paid'):
                raise serializers.ValidationError('Invoices with payment history cannot be deleted.')
        if self.partial and (instance.Status or '').lower() in ('paid', 'partially paid', 'cancelled'):
            if any(
                key in validated_data and validated_data[key] != getattr(instance, key)
                for key in ('Invoice_Date', 'Due_Date', 'Payment_Method', 'Payment_Ref_No')
            ):
                raise serializers.ValidationError('Invoice dates and payment details are locked after settlement or cancellation.')
        reprice = changing_purchase or (purchase and instance.Status == 'Draft' and not has_payments and (
            validated_data.get('Status') == 'Pending' or 'Invoice_Date' in validated_data))
        if reprice and not changing_purchase:
            from .views import apply_purchase
            validated_data.setdefault('Invoice_Date', instance.Invoice_Date)
            validated_data.setdefault('Total_Amount', instance.Total_Amount)
            result = apply_purchase(validated_data, purchase)
            if not result and instance.tax_details.exists():
                raise serializers.ValidationError('The draft tax mapping is no longer applicable. Review billing.')
        if reprice:
            from .views import check_preview
            validated_data.setdefault('Tax_Amount', instance.Tax_Amount)
            check_preview(self.initial_data, validated_data)
        if not reprice and instance.tax_details.exists():
            locked_fields = ('Tax_Amount', 'Tax_Percentage', 'Amount_Excl_Tax', 'Total_Amount', 'Invoice_Date',
                             'Customer_Id', 'Plan_Id', 'Product_Id', 'Currency')
            if any(k in validated_data and validated_data[k] != getattr(instance, k) for k in locked_fields):
                raise serializers.ValidationError('Issued invoice tax details are locked.')
        invoice = super().update(instance, validated_data)
        if reprice:
            from .views import snapshot
            if changing_purchase and not result:
                # Only an unsent, unpaid draft can change purchase.
                invoice.tax_details.all().delete()
            snapshot(invoice, result, purchase=True)
        from .purchase_billing import settle_zero_invoice
        if not invoice.Is_Deleted:
            settle_zero_invoice(invoice, purchase)
        return invoice

    def get_customer_name(self, obj):
        if obj.Customer_Id:
            return getattr(obj.Customer_Id, 'Organization_Name', None) or getattr(obj.Customer_Id, 'Contact_Name', None)
        return obj.Customer_Name

    def get_product_name(self, obj):
        return getattr(obj.Product_Id, 'Product_Name', None) if obj.Product_Id else obj.Product_Name

    def get_product_code(self, obj):
        return getattr(obj.Product_Id, 'Product_Code', None) if obj.Product_Id else None

    def get_plan_name(self, obj):
        return getattr(obj.Plan_Id, 'Plan_Name', None) if obj.Plan_Id else None

    def get_edition_name(self, obj):
        return getattr(obj.Edition_Id, 'Edition_Name', None) if obj.Edition_Id else None

    def get_plan_edition_display(self, obj):
        return obj.Plan_Edition_Name or self.get_edition_name(obj) or self.get_plan_name(obj) or ''

    def get_product_plan_display(self, obj):
        prod = self.get_product_name(obj) or ''
        pe = self.get_plan_edition_display(obj)
        return f"{prod} â€“ {pe}" if prod and pe else (prod or pe)

    def get_purchase_code(self, obj):
        return getattr(obj.Purchase_Id, 'Purchase_Id', None) if obj.Purchase_Id else None

    def _get_latest_purchase_txn(self, obj):
        direct = obj.payment_transactions.filter(Is_Deleted=False).order_by('-id').first()
        if direct or not obj.Purchase_Id_id:
            return direct
        return obj.Purchase_Id.payment_transactions.filter(Invoice_Id__isnull=True, Is_Deleted=False).order_by('-id').first()

    def get_transaction_code(self, obj):
        txn = self._get_latest_purchase_txn(obj)
        return getattr(txn, 'Transaction_Id', None) if txn else None

    def get_transaction_ref_no(self, obj):
        if obj.Payment_Ref_No:
            return obj.Payment_Ref_No
        txn = self._get_latest_purchase_txn(obj)
        return getattr(txn, 'Payment_Ref_No', None) if txn else None

    def get_amount_excl_tax_formatted(self, obj):
        return _format_inr_amount(obj.Amount_Excl_Tax, obj.Currency_Symbol or 'â‚¹')

    def get_tax_amount_formatted(self, obj):
        return _format_inr_amount(obj.Tax_Amount, obj.Currency_Symbol or 'â‚¹')

    def get_total_amount_formatted(self, obj):
        return _format_inr_amount(obj.Total_Amount, obj.Currency_Symbol or 'â‚¹')






class SubscriptionCouponSerializer(serializers.ModelSerializer):
    Redemptions_Count = serializers.SerializerMethodField()

    class Meta:
        model = SubscriptionCoupon
        fields = '__all__'

    def get_Redemptions_Count(self, obj):
        return SubscriptionCouponRedemption.objects.filter(
            Coupon_Id=obj, Is_Deleted=False
        ).count()

    def validate(self, attrs):
        instance = getattr(self, 'instance', None)
        is_partial = getattr(self, 'partial', False)

        # Skip full business validation on soft-delete patches
        if is_partial and set(attrs.keys()).issubset({'Is_Deleted', 'Status'}):
            return attrs

        code = attrs.get('Coupon_Code', instance.Coupon_Code if instance else '')
        code = str(code or '').strip().upper()
        if not code:
            raise serializers.ValidationError({'Coupon_Code': 'Coupon Code is required.'})
        attrs['Coupon_Code'] = code

        dup_qs = SubscriptionCoupon.objects.filter(Coupon_Code__iexact=code, Is_Deleted=False)
        if instance is not None:
            dup_qs = dup_qs.exclude(pk=instance.pk)
        if dup_qs.exists():
            raise serializers.ValidationError({'Coupon_Code': f"Coupon code '{code}' already exists."})

        name = attrs.get('Coupon_Name', instance.Coupon_Name if instance else '')
        if not str(name or '').strip():
            raise serializers.ValidationError({'Coupon_Name': 'Coupon Name is required.'})
        attrs['Coupon_Name'] = str(name).strip()

        dtype = str(attrs.get('Discount_Type', instance.Discount_Type if instance else 'Percentage') or 'Percentage').strip()
        dval = attrs.get('Discount_Value', instance.Discount_Value if instance else 0)
        try:
            dval_num = float(dval)
        except (TypeError, ValueError):
            raise serializers.ValidationError({'Discount_Value': 'Discount Value must be a valid number.'})

        if dval_num <= 0:
            raise serializers.ValidationError({'Discount_Value': 'Discount Value must be greater than 0.'})
        if 'percent' in dtype.lower() or dtype == '%':
            if dval_num > 100:
                raise serializers.ValidationError({'Discount_Value': 'Percentage discount cannot exceed 100%.'})

        valid_from = attrs.get('Valid_From', instance.Valid_From if instance else None)
        valid_to = attrs.get('Valid_To', instance.Valid_To if instance else None)
        if not valid_from or not valid_to:
            raise serializers.ValidationError({'Valid_From': 'Both Valid From and Valid To dates are required.'})
        if valid_to < valid_from:
            raise serializers.ValidationError({'Valid_To': 'Valid To date cannot be earlier than Valid From date.'})

        per_tenant = attrs.get('Redemptions_Per_Tenant', instance.Redemptions_Per_Tenant if instance else 1)
        if per_tenant is None or int(per_tenant) < 1:
            raise serializers.ValidationError({'Redemptions_Per_Tenant': 'Redemptions per Tenant must be at least 1.'})

        max_red = attrs.get('Maximum_Redemptions', instance.Maximum_Redemptions if instance else None)
        if max_red is not None:
            if int(max_red) < 1:
                raise serializers.ValidationError({'Maximum_Redemptions': 'Maximum Redemptions must be at least 1.'})
            if int(max_red) < int(per_tenant):
                raise serializers.ValidationError({
                    'Maximum_Redemptions': 'Maximum Redemptions cannot be less than Redemptions per Tenant.'
                })

        return attrs

class SubscriptionCouponSerializers(serializers.ModelSerializer):

    class Meta:
        model =SubscriptionCoupon
        fields = '__all__'
        depth = 1



class SubscriptionCouponRedemptionSerializer(serializers.ModelSerializer):

    class Meta:
        model = SubscriptionCouponRedemption
        fields = '__all__'

class SubscriptionCouponRedemptionSerializers(serializers.ModelSerializer):

    class Meta:
        model = SubscriptionCouponRedemption
        fields = '__all__'
        depth = 1


class SubscriptionHistorySerializer(serializers.ModelSerializer):

    class Meta:
        model =SubscriptionHistory
        fields = '__all__'

class SubscriptionHistorySerializers(serializers.ModelSerializer):

    class Meta:
        model =SubscriptionHistory
        fields = '__all__'
        depth = 1


from rest_framework import serializers
from .models import (
    CustomAsset, BrandingSetting, AuthenticationSetting,
    JobQueueConfig, BackgroundWorkerConfig,
    PermissionSet, DataAccessRestriction, AccessProfile,
    FeatureConfiguration, FeatureBusinessRule,
    SecurityEventAlert,
)


class CustomAssetSerializer(serializers.ModelSerializer):

    class Meta:
        model = CustomAsset
        fields = '__all__'

class CustomAssetSerializers(serializers.ModelSerializer):

    class Meta:
        model = CustomAsset
        fields = '__all__'
        depth = 1


class BrandingSettingSerializer(serializers.ModelSerializer):

    class Meta:
        model = BrandingSetting
        fields = '__all__'

class BrandingSettingSerializers(serializers.ModelSerializer):

    class Meta:
        model = BrandingSetting
        fields = '__all__'
        depth = 1


class AuthenticationSettingSerializer(serializers.ModelSerializer):

    class Meta:
        model = AuthenticationSetting
        fields = '__all__'

class AuthenticationSettingSerializers(serializers.ModelSerializer):

    class Meta:
        model = AuthenticationSetting
        fields = '__all__'
        depth = 1


class JobQueueConfigSerializer(serializers.ModelSerializer):

    class Meta:
        model = JobQueueConfig
        fields = '__all__'


class JobQueueConfigSerializers(serializers.ModelSerializer):

    class Meta:
        model = JobQueueConfig
        fields = '__all__'
        depth = 1


class BackgroundWorkerConfigSerializer(serializers.ModelSerializer):

    class Meta:
        model = BackgroundWorkerConfig
        fields = '__all__'


class BackgroundWorkerConfigSerializers(serializers.ModelSerializer):

    class Meta:
        model = BackgroundWorkerConfig
        fields = '__all__'
        depth = 1


class PermissionSetSerializer(serializers.ModelSerializer):

    class Meta:
        model = PermissionSet
        fields = '__all__'


class DataAccessRestrictionSerializer(serializers.ModelSerializer):

    class Meta:
        model = DataAccessRestriction
        fields = '__all__'


class AccessProfileSerializer(serializers.ModelSerializer):

    class Meta:
        model = AccessProfile
        fields = '__all__'


class AccessProfileSerializers(serializers.ModelSerializer):
    Users_Count = serializers.SerializerMethodField()

    class Meta:
        model = AccessProfile
        fields = '__all__'
        depth = 1

    def get_Users_Count(self, obj):
        return obj.Assigned_Users.count()


class FeatureBusinessRuleSerializer(serializers.ModelSerializer):

    class Meta:
        model = FeatureBusinessRule
        fields = '__all__'


class FeatureConfigurationSerializer(serializers.ModelSerializer):

    class Meta:
        model = FeatureConfiguration
        fields = '__all__'


class FeatureConfigurationSerializers(serializers.ModelSerializer):
    Business_Rules = serializers.SerializerMethodField()

    class Meta:
        model = FeatureConfiguration
        fields = '__all__'
        depth = 1

    def get_Business_Rules(self, obj):
        rules = obj.business_rules.filter(Is_Deleted=False)
        return FeatureBusinessRuleSerializer(rules, many=True).data


class SecurityEventAlertSerializer(serializers.ModelSerializer):

    class Meta:
        model = SecurityEventAlert
        fields = '__all__'


class GeneralSettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = GeneralSetting
        fields = '__all__'


class GeneralSecuritySettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = GeneralSecuritySetting
        fields = '__all__'


class SessionAccessSettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = SessionAccessSetting
        fields = '__all__'


class DataProtectionSettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = DataProtectionSetting
        fields = '__all__'


class ComplianceSettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = ComplianceSetting
        fields = '__all__'


class SystemParameterSettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = SystemParameterSetting
        fields = '__all__'


class ScheduledJobSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScheduledJob
        fields = '__all__'


class JobExecutionHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = JobExecutionHistory
        fields = '__all__'


class JobAlertSerializer(serializers.ModelSerializer):
    class Meta:
        model = JobAlert
        fields = '__all__'




_EXTENSION_MEDIA_URL_CACHE = {}
_EXTENSION_MEDIA_URL_TTL = 1800
_EXTENSION_MIME_TO_EXT = {
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "image/gif": "gif",
    "image/svg+xml": "svg",
    "video/mp4": "mp4",
    "video/webm": "webm",
    "video/quicktime": "mov",
    "video/x-m4v": "m4v",
    "video/ogg": "ogg",
}


def _save_base64_extension_media(value, media_role="media"):
    """If value is a base64 data URL, decode and upload to Cloudflare R2 and return its object key."""
    if not value or not isinstance(value, str):
        return value
    s = value.strip()
    if not s:
        return s
    if s.startswith("data:") and ";base64," in s:
        import base64
        import uuid
        from django.core.files.base import ContentFile
        from django.core.files.storage import storages

        header, b64_data = s.split(";base64,", 1)
        mime = header[5:].split(";", 1)[0].strip().lower()
        ext = _EXTENSION_MIME_TO_EXT.get(mime)
        if not ext:
            raise serializers.ValidationError(f"Unsupported media format: {mime}")
        if media_role in ("icon", "screenshot") and mime.startswith("video/"):
            raise serializers.ValidationError(f"{media_role.capitalize()} only supports image files")
        raw_bytes = base64.b64decode(b64_data)
        if len(raw_bytes) > 100 * 1024 * 1024:
            raise serializers.ValidationError("Maximum media file size is 100 MB")
        key = f"extension-media/{media_role}/{uuid.uuid4().hex}.{ext}"
        storage = storages["academy_videos"]
        return storage.save(key, ContentFile(raw_bytes, name=f"{uuid.uuid4().hex}.{ext}"))
    return s


def _normalize_extension_media_key(value, media_role="media"):
    """Decode base64 data URLs to R2, or extract `extension-media/...` key from a signed R2 URL."""
    if not value or not isinstance(value, str):
        return value
    s = value.strip()
    if not s:
        return s
    if s.startswith("data:") and ";base64," in s:
        return _save_base64_extension_media(s, media_role=media_role)
    if s.startswith("extension-media/"):
        return s
    idx = s.find("extension-media/")
    if idx != -1 and (s.startswith("http://") or s.startswith("https://")):
        return s[idx:].split("?", 1)[0]
    return s


def _resolve_extension_media_url(value):
    """Resolve an R2 `extension-media/...` key to a cached signed URL; pass through external URLs."""
    if not value or not isinstance(value, str):
        return value
    s = value.strip()
    if not s.startswith("extension-media/"):
        return s
    import time
    now = time.monotonic()
    cached = _EXTENSION_MEDIA_URL_CACHE.get(s)
    if cached and cached[1] > now:
        return cached[0]
    try:
        from django.core.files.storage import storages
        url = storages["academy_videos"].url(s)
        if len(_EXTENSION_MEDIA_URL_CACHE) > 2000:
            _EXTENSION_MEDIA_URL_CACHE.clear()
        _EXTENSION_MEDIA_URL_CACHE[s] = (url, now + _EXTENSION_MEDIA_URL_TTL)
        return url
    except Exception:
        return s


class ProjectExtensionComponentSerializer(serializers.ModelSerializer):
    Product_Name = serializers.SerializerMethodField()
    Product_Ids = serializers.SerializerMethodField()
    Supported_Products = serializers.SerializerMethodField()
    Pricing_Summary = serializers.SerializerMethodField()
    Average_Rating = serializers.SerializerMethodField()
    Total_Reviews = serializers.SerializerMethodField()

    class Meta:
        model = ProjectExtensionComponent
        fields = '__all__'
        validators = []

    def to_internal_value(self, data):
        mutable = data.copy() if hasattr(data, "copy") else dict(data)
        if "Icon_Url" in mutable:
            mutable["Icon_Url"] = _normalize_extension_media_key(mutable.get("Icon_Url"), media_role="icon")
        if "Hero_Banner_Url" in mutable:
            mutable["Hero_Banner_Url"] = _normalize_extension_media_key(mutable.get("Hero_Banner_Url"), media_role="banner")
        if "Screenshots" in mutable and isinstance(mutable.get("Screenshots"), list):
            normalized_shots = []
            for item in mutable["Screenshots"]:
                if isinstance(item, dict):
                    copy_item = dict(item)
                    if "image_url" in copy_item:
                        copy_item["image_url"] = _normalize_extension_media_key(copy_item.get("image_url"), media_role="screenshot")
                    normalized_shots.append(copy_item)
                else:
                    normalized_shots.append(_normalize_extension_media_key(item, media_role="screenshot"))
            mutable["Screenshots"] = normalized_shots
        return super().to_internal_value(mutable)

    def to_representation(self, instance):
        rep = super().to_representation(instance)
        if rep.get("Icon_Url"):
            rep["Icon_Key"] = rep["Icon_Url"] if str(rep["Icon_Url"]).startswith("extension-media/") else None
            rep["Icon_Url"] = _resolve_extension_media_url(rep["Icon_Url"])
        if rep.get("Hero_Banner_Url"):
            rep["Hero_Banner_Key"] = rep["Hero_Banner_Url"] if str(rep["Hero_Banner_Url"]).startswith("extension-media/") else None
            rep["Hero_Banner_Url"] = _resolve_extension_media_url(rep["Hero_Banner_Url"])
        if isinstance(rep.get("Screenshots"), list):
            resolved_shots = []
            for item in rep["Screenshots"]:
                if isinstance(item, dict):
                    copy_item = dict(item)
                    raw_url = copy_item.get("image_url")
                    if raw_url:
                        if str(raw_url).startswith("extension-media/"):
                            copy_item["media_key"] = raw_url
                        copy_item["image_url"] = _resolve_extension_media_url(raw_url)
                    resolved_shots.append(copy_item)
                else:
                    resolved_shots.append(_resolve_extension_media_url(item))
            rep["Screenshots"] = resolved_shots
        return rep

    def get_Product_Name(self, obj):
        prods = list(obj.Products.all())
        if prods:
            return ", ".join(p.Product_Name for p in prods if p.Product_Name)
        return obj.Product_Id.Product_Name if obj.Product_Id else None

    def get_Product_Ids(self, obj):
        prods = list(obj.Products.all())
        if prods:
            return [p.id for p in prods]
        return [obj.Product_Id_id] if obj.Product_Id_id else []

    def get_Supported_Products(self, obj):
        prods = list(obj.Products.all())
        if not prods and obj.Product_Id:
            prods = [obj.Product_Id]
        return [
            {
                "id": p.id,
                "Product_Name": p.Product_Name,
                "Product_Code": p.Product_Code,
            }
            for p in prods
        ]

    def get_Pricing_Summary(self, obj):
        return obj.get_pricing_summary()

    def _active_reviews(self, obj):
        return [r for r in obj.extension_reviews.all() if not r.Is_Deleted and r.Is_Active]

    def get_Average_Rating(self, obj):
        reviews = self._active_reviews(obj)
        count = len(reviews)
        if not count:
            return 0.0
        total = sum(int(r.Rating or 0) for r in reviews)
        return round(total / count, 1)

    def get_Total_Reviews(self, obj):
        return len(self._active_reviews(obj))


class ExtensionReviewSerializer(serializers.ModelSerializer):
    Component_Name = serializers.SerializerMethodField()

    class Meta:
        model = ExtensionReview
        fields = '__all__'
        validators = []

    def get_Component_Name(self, obj):
        return obj.Component_Id.Component_Name if obj.Component_Id else obj.Component_Key


class ExtensionPurchaseRequestItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExtensionPurchaseRequestItem
        fields = '__all__'
        validators = []


class ExtensionInvoiceSerializer(serializers.ModelSerializer):
    Items = serializers.SerializerMethodField()

    class Meta:
        model = ExtensionInvoice
        fields = '__all__'
        validators = []

    def get_Items(self, obj):
        if not obj.Purchase_Request_Id:
            return []
        qs = obj.Purchase_Request_Id.items.filter(Is_Deleted=False)
        return ExtensionPurchaseRequestItemSerializer(qs, many=True).data


class ExtensionPaymentTransactionSerializer(serializers.ModelSerializer):
    Invoice_No = serializers.SerializerMethodField()

    class Meta:
        model = ExtensionPaymentTransaction
        fields = '__all__'
        validators = []

    def get_Invoice_No(self, obj):
        return obj.Invoice_Id.Invoice_No if obj.Invoice_Id else None


class ExtensionActivationSerializer(serializers.ModelSerializer):
    Invoice_No = serializers.SerializerMethodField()
    Transaction_Id = serializers.SerializerMethodField()

    class Meta:
        model = ExtensionActivation
        fields = '__all__'
        validators = []

    def get_Invoice_No(self, obj):
        return obj.Invoice_Id.Invoice_No if obj.Invoice_Id else None

    def get_Transaction_Id(self, obj):
        return obj.Payment_Id.Transaction_Id if obj.Payment_Id else None


class ExtensionPurchaseRequestSerializer(serializers.ModelSerializer):
    Extension_Id = serializers.SerializerMethodField()
    Items = serializers.SerializerMethodField()
    Invoice_Details = serializers.SerializerMethodField()
    Payment_Details = serializers.SerializerMethodField()
    Activation_Details = serializers.SerializerMethodField()
    Activations_List = serializers.SerializerMethodField()

    class Meta:
        model = ExtensionPurchaseRequest
        fields = '__all__'
        validators = []

    def get_Extension_Id(self, obj):
        return obj.Component_Id.Extension_Id if obj.Component_Id else None

    def get_Items(self, obj):
        qs = obj.items.filter(Is_Deleted=False)
        return ExtensionPurchaseRequestItemSerializer(qs, many=True).data

    def get_Invoice_Details(self, obj):
        inv = obj.extension_invoices.filter(Is_Deleted=False).order_by('-id').first()
        return ExtensionInvoiceSerializer(inv).data if inv else None

    def get_Payment_Details(self, obj):
        pay = obj.extension_payments.filter(Is_Deleted=False).order_by('-id').first()
        return ExtensionPaymentTransactionSerializer(pay).data if pay else None

    def get_Activation_Details(self, obj):
        act = obj.extension_activations.filter(Is_Deleted=False).order_by('-id').first()
        return ExtensionActivationSerializer(act).data if act else None

    def get_Activations_List(self, obj):
        acts = obj.extension_activations.filter(Is_Deleted=False).order_by('-id')
        return ExtensionActivationSerializer(acts, many=True).data




class KnowledgeBaseSettingsSerializer(serializers.ModelSerializer):

    class Meta:
        model =KnowledgeBaseSettings
        fields = '__all__'

class KnowledgeBaseSettingsSerializers(serializers.ModelSerializer):

    class Meta:
        model =KnowledgeBaseSettings
        fields = '__all__'
        depth = 1


class KnowledgeBaseCategorySerializer(serializers.ModelSerializer):

    class Meta:
        model =KnowledgeBaseCategory
        fields = '__all__'

class KnowledgeBaseCategorySerializers(serializers.ModelSerializer):

    class Meta:
        model =KnowledgeBaseCategory
        fields = '__all__'
        depth = 1



class KnowledgeBaseContentTypeSerializer(serializers.ModelSerializer):

    class Meta:
        model =KnowledgeBaseContentType
        fields = '__all__'

class KnowledgeBaseContentTypeSerializers(serializers.ModelSerializer):

    class Meta:
        model =KnowledgeBaseContentType
        fields = '__all__'
        depth = 1



class KnowledgeBaseArticleSerializer(serializers.ModelSerializer):
    Current_Version_Status = serializers.SerializerMethodField()
    Current_Version_Number = serializers.SerializerMethodField()
    Published_Version_Number = serializers.SerializerMethodField()

    def get_Current_Version_Status(self, obj):
        return obj.Current_Version.Status if obj.Current_Version_id and obj.Current_Version else obj.Status

    def get_Current_Version_Number(self, obj):
        return obj.Current_Version.Version_Number if obj.Current_Version_id and obj.Current_Version else obj.Version

    def get_Published_Version_Number(self, obj):
        return obj.Published_Version.Version_Number if obj.Published_Version_id and obj.Published_Version else None

    class Meta:
        model = KnowledgeBaseArticle
        fields = '__all__'

class KnowledgeBaseArticleSerializers(serializers.ModelSerializer):

    class Meta:
        model =KnowledgeBaseArticle
        fields = '__all__'
        depth = 1



class KnowledgeBaseVersionSerializer(serializers.ModelSerializer):
    Article_Code = serializers.CharField(source='Article.Article_Id', read_only=True)
    Content_Kind = serializers.CharField(source='Article.Content_Kind', read_only=True)
    Category_Name = serializers.SerializerMethodField()
    Content_Type_Name = serializers.SerializerMethodField()
    Created_By_Name = serializers.SerializerMethodField()
    Is_Published_Version = serializers.SerializerMethodField()

    def get_Category_Name(self, obj):
        cat = getattr(obj.Article, 'Category', None)
        return cat.Category_Name if cat else None

    def get_Content_Type_Name(self, obj):
        ct = getattr(obj.Article, 'Content_Type', None)
        return ct.ContentType_Name if ct else None

    def get_Created_By_Name(self, obj):
        u = obj.Created_By
        if not u:
            return None
        full = f"{getattr(u, 'first_name', '') or ''} {getattr(u, 'last_name', '') or ''}".strip()
        return full or getattr(u, 'username', None) or getattr(u, 'email', None)

    def get_Is_Published_Version(self, obj):
        return obj.Article.Published_Version_id == obj.pk

    class Meta:
        model = KnowledgeBaseVersion
        fields = '__all__'

class KnowledgeBaseVersionSerializers(serializers.ModelSerializer):

    class Meta:
        model =KnowledgeBaseVersion
        fields = '__all__'
        depth = 1



class KnowledgeBaseApprovalSerializer(serializers.ModelSerializer):

    class Meta:
        model =KnowledgeBaseApproval
        fields = '__all__'

class KnowledgeBaseApprovalSerializers(serializers.ModelSerializer):

    class Meta:
        model =KnowledgeBaseApproval
        fields = '__all__'
        depth = 1

    
class DemoRequestSerializer(serializers.ModelSerializer):

    class Meta:
        model = DemoRequest
        fields = '__all__'

class DemoRequestSerializers(serializers.ModelSerializer):

    class Meta:
        model = DemoRequest
        fields = '__all__'
        depth = 1


class CampaignStatusMixin:
    def validate(self, attrs):
        from CRMUserAdmin.growth_lookups import campaign_status_options

        attrs = super().validate(attrs)
        if self.instance is not None and attrs.get('Status', self.instance.Status) == self.instance.Status:
            return attrs  # Allow unrelated edits after a lookup option is retired.
        options, default = campaign_status_options(self.status_group)
        value = attrs.get('Status', default)
        if value not in options:
            raise serializers.ValidationError({'Status': 'Select a status configured in User Lookup Master.'})
        attrs['Status'] = value
        return attrs


class CampaignSerializer(CampaignStatusMixin, serializers.ModelSerializer):
    status_group = 'campaign_statuses'

    class Meta:
        model = Campaign
        fields = '__all__'
        read_only_fields = ('Channel_Templates',)

class CampaignSerializers(serializers.ModelSerializer):

    class Meta:
        model = Campaign
        fields = '__all__'
        depth = 1


class PartnerRecruitmentCampaignSerializer(CampaignStatusMixin, serializers.ModelSerializer):
    status_group = 'recruitment_statuses'

    def validate_Channels(self, value):
        if not isinstance(value, list) or any(not isinstance(ch, str) or not ch.strip() for ch in value):
            raise serializers.ValidationError('Select channels as a list of names.')
        return value

    def validate(self, attrs):
        attrs = super().validate(attrs)
        start = attrs.get('Start_Date', getattr(self.instance, 'Start_Date', None))
        end = attrs.get('End_Date', getattr(self.instance, 'End_Date', None))
        if start and end and end < start:
            raise serializers.ValidationError({'End_Date': 'Must be on or after Start_Date.'})
        mode = attrs.get('Tracking_Mode', getattr(self.instance, 'Tracking_Mode', 'Live'))
        if self.instance and mode != self.instance.Tracking_Mode:
            raise serializers.ValidationError({'Tracking_Mode': 'Tracking mode cannot change after creation.'})
        metrics = ('Signups', 'Qualified', 'Onboarded', 'Certified')
        if mode == 'Live' and any(key in attrs for key in metrics):
            raise serializers.ValidationError({'Tracking_Mode': 'Live campaign counts come from applications.'})
        counts = [attrs.get(key, getattr(self.instance, key, 0)) for key in metrics]
        reach = attrs.get('Reach', getattr(self.instance, 'Reach', 0))
        if counts != sorted(counts, reverse=True) or (reach and counts[0] > reach):
            raise serializers.ValidationError('Counts must decrease or stay equal through the recruitment funnel.')
        return attrs

    class Meta:
        model = PartnerRecruitmentCampaign
        fields = '__all__'
        read_only_fields = ('Channel_Templates', 'Recruitment_Campaign_ID', 'Organization_Id', 'Created_By', 'Updated_By', 'Created_Date', 'Updated_Date', 'Is_Active', 'Is_Deleted')


class PartnerRecruitmentCampaignSerializers(serializers.ModelSerializer):
    def to_representation(self, instance):
        data = super().to_representation(instance)
        for key in ('Signups', 'Qualified', 'Onboarded', 'Certified'):
            if instance.Tracking_Mode == 'Live':
                data[key] = getattr(instance, 'live_' + key, 0)
        data['Conversion'] = round(data['Onboarded'] * 100 / data['Signups'], 1) if data['Signups'] else 0.0
        return data

    class Meta:
        model = PartnerRecruitmentCampaign
        fields = '__all__'
        depth = 1


class PartnerRecruitmentCampaignFilterSerializer(serializers.Serializer):
    page = serializers.IntegerField(default=1, min_value=1, max_value=2147483647)
    page_size = serializers.IntegerField(default=10, min_value=1, max_value=100)
    start_date = serializers.DateField(required=False)
    end_date = serializers.DateField(required=False)
    status = serializers.CharField(required=False, allow_blank=True, max_length=30)
    region = serializers.CharField(required=False, allow_blank=True, max_length=250)
    search = serializers.CharField(required=False, allow_blank=True, max_length=250)
    q = serializers.CharField(required=False, allow_blank=True, max_length=250)

    def validate(self, attrs):
        if attrs.get('start_date') and attrs.get('end_date') and attrs['start_date'] > attrs['end_date']:
            raise serializers.ValidationError({'end_date': 'Must be on or after start_date.'})
        return attrs


REFERRER_LINKS = {
    "Partner": "referrer_partner",
    "Customer": "referrer_customer",
    "Employee": "referrer_employee",
}


def referral_choices(source, organization):
    """Use the same eligible records for option lists and submitted IDs."""
    from django.contrib.auth import get_user_model
    from partner.models import Partner

    if source == "Employee":
        return get_user_model().objects.filter(
            Organization_Id=organization, is_active=True, Partner_Id__isnull=True,
            UserType__in=("SuperAdmin", "Admin", "User"),
        ).only("id", "first_name", "last_name", "username")
    if source == "Product":
        return ProductMaster.objects.filter(
            Q(Organization_Id_id=organization) | Q(Organization_Id__isnull=True),
            Q(Status__iexact="Active") | Q(Status__isnull=True) | Q(Status=""),
            Is_Deleted=False, Is_Active=True,
        ).only("id", "Product_Name")
    if source == "Partner":
        return Partner.objects.filter(
            Q(Organization_Id_id=organization) | Q(Organization_Id__isnull=True), Is_Deleted=False
        ).only("id", "Trade_Name", "Legal_Name")
    if source == "Customer":
        return Account.objects.filter(
            Q(Organization_Id_id=organization) | Q(Organization_Id__isnull=True), Is_Deleted=False
        ).only("id", "Organization_Name", "Contact_Name")
    raise serializers.ValidationError({"source": "Invalid referral source."})


def referral_label(source, row):
    if source == "Employee":
        name = row.get_full_name() or row.username
    elif source == "Partner":
        name = row.Trade_Name or row.Legal_Name
    elif source == "Customer":
        name = row.Organization_Name or row.Contact_Name
    else:
        name = row.Product_Name
    return (name or "").strip()


def referral_list_options(source, user):
    """Return the minimal unpaginated lookup using the same scope as referral writes."""
    from rest_framework.exceptions import PermissionDenied

    if not user.is_authenticated or not user.is_active or not user.Organization_Id:
        raise PermissionDenied()
    records = referral_choices(source, user.Organization_Id).order_by("pk")
    options = [{"id": item.pk, "label": referral_label(source, item)} for item in records]
    return sorted((o for o in options if o["label"]), key=lambda o: o["label"].casefold())


class ReferralTrackingSerializer(serializers.ModelSerializer):

    Referrer_Id = serializers.IntegerField(write_only=True, required=False, allow_null=True, min_value=1)

    def validate(self, attrs):
        # PATCH must validate the resulting record, including unchanged fields.
        def value(field):
            return attrs.get(field, getattr(self.instance, field, None))

        organization = self.context["request"].user.Organization_Id
        source = value("Referrer_Type")
        link = REFERRER_LINKS.get(source)
        master_id = attrs.pop("Referrer_Id", None)
        changed = not self.instance or source != self.instance.Referrer_Type
        if changed or master_id is not None:
            for field in REFERRER_LINKS.values():
                attrs[field] = None
            if link:
                row = referral_choices(source, organization).filter(pk=master_id).first()
                if not row or not referral_label(source, row):
                    raise serializers.ValidationError({"Referrer_Id": "Select a valid referrer for this source."})
                attrs[link] = row
                attrs["Referrer_Name"] = referral_label(source, row)
            elif not attrs.get("Referrer_Name", "").strip():
                raise serializers.ValidationError({"Referrer_Name": "Enter the referrer name."})
        elif link and value("Referrer_Name") != self.instance.Referrer_Name:
            raise serializers.ValidationError({"Referrer_Id": "Select a referrer from the list."})

        if "Product_Id" in attrs:
            product = referral_choices("Product", organization).filter(pk=attrs["Product_Id"].pk).first()
            if not product or not referral_label("Product", product):
                raise serializers.ValidationError({"Product_Id": "Select an active product."})
            attrs["Product"] = product.Product_Name

        errors = {}
        for field in self.Meta.extra_kwargs:
            current = value(field)
            if current is None or (isinstance(current, str) and not current.strip()):
                errors[field] = "This field is required."
        if errors:
            raise serializers.ValidationError(errors)

        payout_date = attrs.get("Payout_Date", getattr(self.instance, "Payout_Date", None))
        if payout_date:
            status_value = attrs.get("Status", getattr(self.instance, "Status", "Submitted"))
            reward = attrs.get("Reward_Amount", getattr(self.instance, "Reward_Amount", None))
            if status_value != "Converted" or not reward or reward <= 0:
                raise serializers.ValidationError({"Payout_Date": "A payout requires a converted referral and a positive reward amount."})
        return attrs

    class Meta:
        model = ReferralTracking
        fields = '__all__'
        read_only_fields = ("Referral_ID", "Organization_Id", "Created_By", "Updated_By", "Created_Date",
                            "Updated_Date", "Is_Deleted", "Is_Active", "Product", *REFERRER_LINKS.values())
        extra_kwargs = {
            field: {"required": True, "allow_null": False, "allow_blank": False}
            for field in ("Referred_Company", "Referred_Name", "Referred_Email", "Referred_Phone",
                          "Referrer_Type", "Status")
        }
        extra_kwargs.update({
            "Referrer_Name": {"required": False, "allow_blank": False, "allow_null": False},
            "Product_Id": {"required": True, "allow_null": False},
            "Referred_Date": {"required": True, "allow_null": False},
        })

class ReferralTrackingSerializers(serializers.ModelSerializer):

    Referrer_Id = serializers.SerializerMethodField()

    def get_Referrer_Id(self, obj):
        link = REFERRER_LINKS.get(obj.Referrer_Type)
        return getattr(obj, link + "_id") if link else None

    class Meta:
        model = ReferralTracking
        exclude = tuple(REFERRER_LINKS.values())


# ==========================================
# Country & Currency Serializers
# ==========================================

class CountrySerializer(serializers.ModelSerializer):

    class Meta:
        model = Country
        fields = '__all__'


class CountrySerializers(serializers.ModelSerializer):

    class Meta:
        model = Country
        fields = '__all__'
        depth = 1


class CurrencySerializer(serializers.ModelSerializer):

    class Meta:
        model = Currency
        fields = '__all__'


class CurrencySerializers(serializers.ModelSerializer):

    class Meta:
        model = Currency
        fields = '__all__'
        depth = 1


class ExchangeRateSerializer(serializers.ModelSerializer):

    class Meta:
        model = ExchangeRate
        fields = '__all__'


class ExchangeRateSerializers(serializers.ModelSerializer):

    class Meta:
        model = ExchangeRate
        fields = '__all__'
        depth = 1


class CountryCurrencyMappingSerializer(serializers.ModelSerializer):

    class Meta:
        model = CountryCurrencyMapping
        fields = '__all__'


class CountryCurrencyMappingSerializers(serializers.ModelSerializer):

    class Meta:
        model = CountryCurrencyMapping
        fields = '__all__'
        depth = 1


class CountryCurrencySettingsSerializer(serializers.ModelSerializer):

    class Meta:
        model = CountryCurrencySettings
        fields = '__all__'


class CountryCurrencySettingsSerializers(serializers.ModelSerializer):

    class Meta:
        model = CountryCurrencySettings
        fields = '__all__'
        depth = 1



# Incident Management :-


class IncidentConfigurationSerializer(serializers.ModelSerializer):

    class Meta:
        model = IncidentConfiguration
        fields = '__all__'
        read_only_fields = ('Created_By', 'Created_Date', 'Updated_By', 'Updated_Date', 'Is_Deleted')

class IncidentConfigurationSerializers(serializers.ModelSerializer):

    class Meta:
        model = IncidentConfiguration
        fields = '__all__'
        depth = 1


class IncidentSLAPolicySerializer(serializers.ModelSerializer):

    class Meta:
        model = IncidentSLAPolicy
        fields = '__all__'
        read_only_fields = ('Created_By', 'Created_Date', 'Updated_By', 'Updated_Date', 'Is_Deleted')

class IncidentSLAPolicySerializers(serializers.ModelSerializer):

    class Meta:
        model = IncidentSLAPolicy
        fields = '__all__'
        depth = 1



class IncidentMasterSerializer(serializers.ModelSerializer):

    class Meta:
        model = IncidentMaster
        fields = '__all__'
        read_only_fields = (
            'Incident_Id', 'Created_By', 'Created_Date', 'Updated_By', 'Updated_Date', 'Is_Deleted',
            'Assigned_Team', 'Assigned_By', 'Assigned_Date', 'Allocated_To', 'Allocated_By',
            'Allocated_Date', 'SLA_Policy_Id', 'Response_Due_Date', 'Resolution_Due_Date',
            'Acknowledged_Date', 'RCA_Required', 'Post_Incident_Required', 'Status',
            'Incident_Start_Date', 'Investigation_Start_Date', 'Is_Escalated', 'Resolution_Notes',
            'Resolved_By', 'Resolved_Date', 'Closure_Notes', 'Closed_By', 'Closed_Date',
        )

    def validate(self, attrs):
        protected = set(self.Meta.read_only_fields) - {
            'Incident_Id', 'Created_By', 'Created_Date', 'Updated_By', 'Updated_Date', 'Is_Deleted',
        }
        supplied = protected.intersection(self.initial_data)
        if supplied:
            raise serializers.ValidationError({
                field: 'Use the incident workflow API for this field.' for field in sorted(supplied)
            })
        return attrs

class IncidentMasterSerializers(serializers.ModelSerializer):

    class Meta:
        model = IncidentMaster
        fields = '__all__'
        depth = 1


class IncidentHistorySerializer(serializers.ModelSerializer):

    class Meta:
        model = IncidentHistory
        fields = '__all__'

class IncidentHistorySerializers(serializers.ModelSerializer):

    class Meta:
        model = IncidentHistory
        fields = '__all__'
        depth = 1


class IncidentReviewSerializer(serializers.ModelSerializer):

    class Meta:
        model = IncidentReview
        fields = '__all__'
        read_only_fields = (
            'Status', 'Completed_By', 'Completed_Date', 'Created_By', 'Created_Date',
            'Updated_By', 'Updated_Date', 'Is_Deleted',
        )
        extra_kwargs = {'Review_Type': {'required': True, 'allow_null': False, 'allow_blank': False}}

    def validate_Action_Status(self, value):
        if value in (None, ''):
            return None
        return serializers.ChoiceField(choices=('Pending', 'In Progress', 'Completed')).run_validation(value.title())

class IncidentReviewSerializers(serializers.ModelSerializer):

    class Meta:
        model = IncidentReview
        fields = '__all__'
        depth = 1




class IntegrationCategorySerializer(serializers.ModelSerializer):
    Provider_Count = serializers.SerializerMethodField()

    def get_Provider_Count(self, obj):
        return obj.providers.filter(Is_Deleted=False, Organization_Id_id=obj.Organization_Id_id).count()

    class Meta:
        model = IntegrationCategory
        fields = '__all__'


class IntegrationCategorySerializers(serializers.ModelSerializer):

    class Meta:
        model = IntegrationCategory
        fields = '__all__'
        depth = 1


class IntegrationProviderSerializer(serializers.ModelSerializer):
    def to_representation(self, instance):
        data = super().to_representation(instance)
        if instance.Category_Id_id and (not instance.Organization_Id_id or
                                       instance.Category_Id.Organization_Id_id != instance.Organization_Id_id):
            data.update(Category_Id=None, Category_Name=None)
        return data

    Category_Name = serializers.CharField(source='Category_Id.Category_Name', read_only=True)

    class Meta:
        model = IntegrationProvider
        fields = '__all__'


class IntegrationProviderSerializers(serializers.ModelSerializer):

    class Meta:
        model = IntegrationProvider
        fields = '__all__'
        depth = 1


class IntegrationCredentialSerializer(serializers.ModelSerializer):
    SECRET_FIELDS = ('Access_Token', 'Verify_Token', 'Api_Key', 'Api_Secret')
    EXTRA_SECRET_KEYS = ('password', 'secret', 'token', 'bot_token', 'client_secret', 'app_secret')

    class Meta:
        model = IntegrationCredential
        fields = '__all__'

    def to_representation(self, instance):
        data = super().to_representation(instance)
        for field in self.SECRET_FIELDS:
            if data.get(field):
                data[field] = mask_integration_secret(data[field])
        if isinstance(data.get('Extra_Config'), dict):
            masked_extra = dict(data['Extra_Config'])
            for k, v in masked_extra.items():
                if v and any(s in str(k).lower() for s in self.EXTRA_SECRET_KEYS):
                    masked_extra[k] = mask_integration_secret(v)
            data['Extra_Config'] = masked_extra
        return data

    def update(self, instance, validated_data):
        for field in self.SECRET_FIELDS:
            if field in validated_data and (not validated_data[field] or str(validated_data[field]).startswith('*')):
                validated_data.pop(field)
        if isinstance(validated_data.get('Extra_Config'), dict):
            existing_extra = instance.Extra_Config if isinstance(instance.Extra_Config, dict) else {}
            merged_extra = {**existing_extra, **validated_data['Extra_Config']}
            for k, v in merged_extra.items():
                if k in existing_extra and (str(v or '').startswith('*') or (not v and any(s in k.lower() for s in self.EXTRA_SECRET_KEYS))):
                    merged_extra[k] = existing_extra[k]
            validated_data['Extra_Config'] = merged_extra
        return super().update(instance, validated_data)


class IntegrationCredentialSerializers(IntegrationCredentialSerializer):

    class Meta:
        model = IntegrationCredential
        fields = '__all__'
        depth = 1


class IntegrationLogSerializer(serializers.ModelSerializer):

    class Meta:
        model = IntegrationLog
        fields = '__all__'


class IntegrationLogSerializers(serializers.ModelSerializer):

    class Meta:
        model = IntegrationLog
        fields = '__all__'
        depth = 1


class CommunicationTemplateSerializer(serializers.ModelSerializer):
    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['Status'] = instance.effective_status
        return data

    def validate(self, attrs):
        from .campaign_templates import email_files
        module = attrs.get('Module', getattr(self.instance, 'Module', 'communication'))
        if self.instance and module != self.instance.Module:
            raise serializers.ValidationError({'Module': 'Cannot move templates between modules.'})
        status = attrs.get('Status', getattr(self.instance, 'effective_status', 'Active'))
        if module == 'communication':
            if status == 'Draft':
                raise serializers.ValidationError({'Status': 'Draft is only available for campaign templates.'})
            return attrs
        metadata = attrs.get('Channel_Metadata', getattr(self.instance, 'Channel_Metadata', {}))
        if isinstance(metadata, dict) and metadata.get('email_draft') == 'true':
            if status == 'Inactive' and 'Channel_Metadata' in attrs:
                status = 'Draft'
            attrs['Channel_Metadata'] = {k: v for k, v in metadata.items() if k != 'email_draft'}
        if self.instance and self.instance.effective_status == 'Draft' and status == 'Active' and 'Body_Template' not in attrs:
            raise serializers.ValidationError({'Status': 'Open the draft and save the completed template to activate it.'})
        attrs['Status'] = status
        attrs['Is_Active'] = status == 'Active'
        if not attrs.get('Is_Deleted') and status != 'Draft' and attrs.get('Channel', getattr(self.instance, 'Channel', 'Email')) == 'Email':
            if not attrs.get('Subject', getattr(self.instance, 'Subject', None)):
                raise serializers.ValidationError({'Subject': 'Email subject is required.'})
        try:
            email_files(attrs.get('Media_Attachments', []), attrs.get('Organization_Id', getattr(self.instance, 'Organization_Id_id', None)))
        except ValueError as exc:
            raise serializers.ValidationError({'Media_Attachments': str(exc)})
        return attrs

    class Meta:
        model = CommunicationTemplate
        fields = '__all__'


class CommunicationTemplateSerializers(serializers.ModelSerializer):

    class Meta:
        model = CommunicationTemplate
        fields = '__all__'
        depth = 1


class CommunicationMessageSerializer(serializers.ModelSerializer):

    class Meta:
        model = CommunicationMessage
        fields = '__all__'


class CommunicationMessageSerializers(serializers.ModelSerializer):

    class Meta:
        model = CommunicationMessage
        fields = '__all__'
        depth = 1


class CommunicationCampaignSerializer(serializers.ModelSerializer):

    class Meta:
        model = CommunicationCampaign
        fields = '__all__'


class CommunicationCampaignSerializers(serializers.ModelSerializer):

    class Meta:
        model = CommunicationCampaign
        fields = '__all__'
        depth = 1


class PaymentGatewayConfigurationSerializer(serializers.ModelSerializer):
    SECRET_FIELDS = ('Test_Key_Secret', 'Live_Key_Secret', 'Webhook_Secret')

    class Meta:
        model = PaymentGatewayConfiguration
        fields = '__all__'

    def to_representation(self, instance):
        data = super().to_representation(instance)
        for field in self.SECRET_FIELDS:
            if data.get(field):
                data[field] = mask_integration_secret(data[field])
        return data

    def validate(self, attrs):
        instance = getattr(self, 'instance', None)
        mode = attrs.get('Mode', instance.Mode if instance else 'Test')
        wants_enable = any(
            bool(attrs.get(k, getattr(instance, k, False) if instance else False))
            for k in ('Is_Enabled', 'Enable_Subscriptions', 'Enable_Addons', 'Enable_Invoices')
        )
        if wants_enable:
            if mode == 'Live':
                key_id = attrs.get('Live_Key_Id', instance.Live_Key_Id if instance else '')
                key_sec = attrs.get('Live_Key_Secret', instance.Live_Key_Secret if instance else '')
            else:
                key_id = attrs.get('Test_Key_Id', instance.Test_Key_Id if instance else '')
                key_sec = attrs.get('Test_Key_Secret', instance.Test_Key_Secret if instance else '')
            if not (key_id and key_sec):
                raise serializers.ValidationError(
                    f'Valid {mode} Key ID and Key Secret are required before enabling gateway or transaction types.'
                )
        return attrs

    def update(self, instance, validated_data):
        for field in self.SECRET_FIELDS:
            if field in validated_data and (not validated_data[field] or str(validated_data[field]).startswith('*')):
                validated_data.pop(field)
        return super().update(instance, validated_data)


class PaymentGatewayConfigurationSerializers(PaymentGatewayConfigurationSerializer):

    class Meta:
        model = PaymentGatewayConfiguration
        fields = '__all__'
        depth = 1


class ThirdPartyConnectorSerializer(serializers.ModelSerializer):
    SECRET_FIELDS = ('Client_Secret', 'OAuth_Access_Token', 'OAuth_Refresh_Token')

    class Meta:
        model = ThirdPartyConnector
        fields = '__all__'

    def to_representation(self, instance):
        data = super().to_representation(instance)
        for field in self.SECRET_FIELDS:
            if data.get(field):
                data[field] = mask_integration_secret(data[field])
        return data

    def update(self, instance, validated_data):
        for field in self.SECRET_FIELDS:
            if field in validated_data and (not validated_data[field] or str(validated_data[field]).startswith('*')):
                validated_data.pop(field)
        return super().update(instance, validated_data)


class ThirdPartyConnectorSerializers(ThirdPartyConnectorSerializer):

    class Meta:
        model = ThirdPartyConnector
        fields = '__all__'
        depth = 1


class ConnectorSyncJobSerializer(serializers.ModelSerializer):

    class Meta:
        model = ConnectorSyncJob
        fields = '__all__'


class ConnectorSyncJobSerializers(serializers.ModelSerializer):

    class Meta:
        model = ConnectorSyncJob
        fields = '__all__'
        depth = 1


class APIKeySerializer(serializers.ModelSerializer):

    class Meta:
        model = APIKey
        exclude = ('Key_Hash',)


class APIKeySerializers(serializers.ModelSerializer):

    class Meta:
        model = APIKey
        exclude = ('Key_Hash',)
        depth = 1


class WebhookEndpointSerializer(serializers.ModelSerializer):

    class Meta:
        model = WebhookEndpoint
        fields = '__all__'

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if data.get('Signing_Secret'):
            data['Signing_Secret'] = mask_integration_secret(data['Signing_Secret'])
        return data

    def validate_Endpoint_URL(self, value):
        if value:
            from urllib.parse import urlparse
            import ipaddress

            parsed = urlparse(str(value).strip())
            if parsed.scheme.lower() != 'https' or not parsed.hostname:
                raise serializers.ValidationError('Endpoint_URL must use HTTPS with a valid hostname.')
            host = parsed.hostname.lower()
            if host in ('localhost', '0.0.0.0') or host.endswith('.local'):
                raise serializers.ValidationError('Internal or loopback webhook destinations are not permitted.')
            try:
                ip = ipaddress.ip_address(host)
                if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                    raise serializers.ValidationError('Private or reserved IP webhook destinations are not permitted.')
            except ValueError:
                pass
        return value

    def update(self, instance, validated_data):
        if 'Signing_Secret' in validated_data and str(validated_data['Signing_Secret'] or '').startswith('***'):
            validated_data.pop('Signing_Secret')
        return super().update(instance, validated_data)


class WebhookEndpointSerializers(WebhookEndpointSerializer):

    class Meta:
        model = WebhookEndpoint
        fields = '__all__'
        depth = 1


class WebhookDeliverySerializer(serializers.ModelSerializer):

    class Meta:
        model = WebhookDelivery
        fields = '__all__'


class WebhookDeliverySerializers(serializers.ModelSerializer):

    class Meta:
        model = WebhookDelivery
        fields = '__all__'
        depth = 1


class TaxMasterSerializer(serializers.ModelSerializer):

    class Meta:
        model = TaxMaster
        fields = '__all__'


class TaxMasterSerializers(serializers.ModelSerializer):

    class Meta:
        model = TaxMaster
        fields = '__all__'
        depth = 1


class TaxRateSerializer(serializers.ModelSerializer):

    class Meta:
        model = TaxRate
        fields = '__all__'


class TaxRateSerializers(serializers.ModelSerializer):

    class Meta:
        model = TaxRate
        fields = '__all__'
        depth = 1


class TaxRuleSerializer(serializers.ModelSerializer):

    class Meta:
        model = TaxRule
        fields = '__all__'


class TaxRuleSerializers(serializers.ModelSerializer):

    class Meta:
        model = TaxRule
        fields = '__all__'
        depth = 1


class TaxMappingSerializer(serializers.ModelSerializer):

    class Meta:
        model = TaxMapping
        fields = '__all__'


class TaxMappingSerializers(serializers.ModelSerializer):

    class Meta:
        model = TaxMapping
        fields = '__all__'
        depth = 1


class TaxExemptionSerializer(serializers.ModelSerializer):

    class Meta:
        model = TaxExemption
        fields = '__all__'


class TaxExemptionSerializers(serializers.ModelSerializer):

    class Meta:
        model = TaxExemption
        fields = '__all__'
        depth = 1


class InvoiceTaxDetailSerializer(serializers.ModelSerializer):

    class Meta:
        model = InvoiceTaxDetail
        fields = '__all__'


class InvoiceTaxDetailSerializers(serializers.ModelSerializer):

    class Meta:
        model = InvoiceTaxDetail
        fields = '__all__'
        depth = 1


# Knowledge base :-






class ProductAdminAccessSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductAdminAccess
        fields = '__all__'
        extra_kwargs = {
            'Assigned_Tenants': {'required': False},
            'Modules': {'required': False},
            'Permissions': {'required': False},
        }

    def validate(self, attrs):
        from django.utils import timezone
        instance = self.instance
        org = attrs.get('Organization_Id', getattr(instance, 'Organization_Id', None))
        user = attrs.get('User_Id', getattr(instance, 'User_Id', None))
        product = attrs.get('Product_Id', getattr(instance, 'Product_Id', None))
        role = attrs.get('Role_Id', getattr(instance, 'Role_Id', None))
        scope = attrs.get('Access_Scope', getattr(instance, 'Access_Scope', 'All Tenants')) or 'All Tenants'
        effective_from = attrs.get('Effective_From', getattr(instance, 'Effective_From', None))
        effective_to = attrs.get('Effective_To', getattr(instance, 'Effective_To', None))
        is_active = attrs.get('is_active', getattr(instance, 'is_active', True))
        status_val = attrs.get('Status', getattr(instance, 'Status', None))

        if org is None:
            raise serializers.ValidationError({'Organization_Id': 'Organization is required.'})
        if user is None:
            raise serializers.ValidationError({'User_Id': 'Internal User is required.'})
        if product is None:
            raise serializers.ValidationError({'Product_Id': 'Product is required.'})
        if role is None:
            raise serializers.ValidationError({'Role_Id': 'Admin Role is required.'})

        if not user.is_active:
            raise serializers.ValidationError({'User_Id': 'Inactive internal users cannot be assigned.'})
        user_org = getattr(user, 'Organization_Id', None)
        if user_org and user_org != org.id:
            raise serializers.ValidationError({'User_Id': 'Selected user belongs to a different organization.'})

        if getattr(role, 'Is_Deleted', False):
            raise serializers.ValidationError({'Role_Id': 'Inactive or deleted roles cannot be assigned.'})
        if getattr(product, 'Is_Deleted', False) or getattr(product, 'Is_Active', True) is False:
            raise serializers.ValidationError({'Product_Id': 'Inactive or deleted products cannot be assigned.'})

        if scope not in ('All Tenants', 'Selected Tenants'):
            raise serializers.ValidationError({'Access_Scope': 'Access Scope must be "All Tenants" or "Selected Tenants".'})
        attrs['Access_Scope'] = scope

        if effective_from is None and instance is None:
            effective_from = timezone.localdate()
            attrs['Effective_From'] = effective_from

        if effective_from and effective_to and effective_to < effective_from:
            raise serializers.ValidationError({'Effective_To': 'Effective To cannot be earlier than Effective From.'})

        if instance is None and is_active and str(status_val or 'Active') != 'Revoked':
            dup_qs = ProductAdminAccess.objects.filter(
                Organization_Id=org,
                User_Id=user,
                Product_Id=product,
                Is_Deleted=False,
                is_active=True,
            ).exclude(Status='Revoked')
            if dup_qs.exists():
                raise serializers.ValidationError({
                    'User_Id': f'An active Product Admin assignment already exists for this user on {product.Product_Name}. Edit the existing assignment instead.'
                })

        assigned_tenants = attrs.get('Assigned_Tenants')
        if scope == 'Selected Tenants':
            if assigned_tenants is not None and len(assigned_tenants) == 0:
                raise serializers.ValidationError({'Assigned_Tenants': 'At least one tenant must be selected when Access Scope is "Selected Tenants".'})
            if assigned_tenants is None and (instance is None or instance.Assigned_Tenants.count() == 0):
                raise serializers.ValidationError({'Assigned_Tenants': 'At least one tenant must be selected when Access Scope is "Selected Tenants".'})

        if assigned_tenants:
            prod_name_lower = (product.Product_Name or '').strip().lower()
            for tenant in assigned_tenants:
                t_prod_id = getattr(tenant, 'product_id', None)
                t_prod_name = (getattr(tenant, 'product_name', '') or '').strip().lower()
                if t_prod_id is not None and int(t_prod_id) != product.id:
                    raise serializers.ValidationError({
                        'Assigned_Tenants': f'Tenant "{getattr(tenant, "tenant_name", tenant.id)}" does not belong to {product.Product_Name}.'
                    })
                if t_prod_id is None and t_prod_name and t_prod_name != prod_name_lower:
                    raise serializers.ValidationError({
                        'Assigned_Tenants': f'Tenant "{getattr(tenant, "tenant_name", tenant.id)}" does not belong to {product.Product_Name}.'
                    })

        modules = attrs.get('Modules')
        if modules:
            for mod in modules:
                m_prod_id = getattr(mod, 'Product_Id_id', None)
                if m_prod_id and m_prod_id != product.id:
                    raise serializers.ValidationError({
                        'Modules': f'Module "{mod.Module_name}" does not belong to {product.Product_Name}.'
                    })

        perms = attrs.get('Permissions')
        if perms:
            role_perm_ids = set(role.permissions.values_list('id', flat=True))
            invalid_perms = [p.codename for p in perms if p.id not in role_perm_ids]
            if invalid_perms:
                raise serializers.ValidationError({
                    'Permissions': f'Cannot grant permissions exceeding the assigned role: {", ".join(invalid_perms[:5])}'
                })

        if is_active and status_val != 'Revoked':
            dup_qs = ProductAdminAccess.objects.filter(
                Organization_Id=org,
                User_Id=user,
                Product_Id=product,
                Role_Id=role,
                Is_Deleted=False,
                is_active=True,
            ).exclude(Status='Revoked')
            if instance is not None:
                dup_qs = dup_qs.exclude(id=instance.id)
            if dup_qs.exists():
                raise serializers.ValidationError({
                    'User_Id': 'An active assignment already exists for this user, product, and role.'
                })

        if 'Status' not in attrs and status_val != 'Revoked':
            attrs['Status'] = 'Active' if is_active else 'Inactive'

        return attrs

    def to_representation(self, instance):
        from django.utils import timezone
        data = super().to_representation(instance)

        user = instance.User_Id
        role = instance.Role_Id
        prod = instance.Product_Id
        today = timezone.localdate()

        is_effective = (
            not instance.Is_Deleted
            and instance.is_active
            and instance.Status != 'Revoked'
            and getattr(user, 'is_active', False)
            and not getattr(role, 'Is_Deleted', False)
            and not getattr(prod, 'Is_Deleted', False)
            and (instance.Effective_From is None or instance.Effective_From <= today)
            and (instance.Effective_To is None or instance.Effective_To >= today)
        )

        role_perm_ids = list(role.permissions.values_list('id', flat=True)) if role else []
        assigned_perm_ids = list(instance.Permissions.values_list('id', flat=True))
        if assigned_perm_ids:
            role_perm_set = set(role_perm_ids)
            effective_perm_ids = [pid for pid in assigned_perm_ids if pid in role_perm_set]
        else:
            effective_perm_ids = role_perm_ids

        data['User_Details'] = {
            'id': user.id,
            'Name': (user.get_full_name().strip() or user.get_username()),
            'Email': user.email,
            'is_active': user.is_active,
        } if user else None

        data['Role_Details'] = {
            'id': role.id,
            'Role_Name': getattr(role, 'Role_Name', None) or role.name,
            'Permission_Ids': role_perm_ids,
        } if role else None

        data['Product_Details'] = {
            'id': prod.id,
            'Product_Name': prod.Product_Name,
            'Product_Code': getattr(prod, 'Product_Code', None),
        } if prod else None

        data['Assigned_Tenants_Details'] = [
            {
                'id': t.id,
                'tenant_name': getattr(t, 'tenant_name', None) or getattr(t, 'account_name', None) or f'Tenant #{t.id}',
                'tenant_code': getattr(t, 'tenant_code', None),
            }
            for t in instance.Assigned_Tenants.all().order_by('id')
        ]

        data['Modules_Details'] = [
            {
                'id': m.id,
                'Module_Name': getattr(m, 'Module_name', None) or f'Module #{m.id}',
            }
            for m in instance.Modules.all().order_by('id')
        ]

        data['Effective_Permissions'] = effective_perm_ids
        data['Is_Currently_Effective'] = is_effective
        data['Tenant_Count'] = (
            'All' if instance.Access_Scope == 'All Tenants' else len(data['Assigned_Tenants_Details'])
        )
        data['Created_By_Name'] = (
            (instance.Created_By.get_full_name().strip() or instance.Created_By.get_username())
            if instance.Created_By else None
        )
        data['Updated_By_Name'] = (
            (instance.Updated_By.get_full_name().strip() or instance.Updated_By.get_username())
            if instance.Updated_By else None
        )
        return data

class ProductAdminAccessSerializers(serializers.ModelSerializer):

    class Meta:
        model = ProductAdminAccess
        fields = '__all__'
        depth = 1




class PartnerAdminAccessSerializer(serializers.ModelSerializer):

    class Meta:
        model = PartnerAdminAccess
        fields = '__all__'
        extra_kwargs = {
            'Organization_Id': {'required': False},
            'Products': {'required': False},
            'Assigned_Tenants': {'required': False},
            'Permissions': {'required': False},
            'Portal_Privileges': {'required': False},
        }

    def validate(self, attrs):
        from django.utils import timezone
        instance = getattr(self, 'instance', None)
        partner = attrs.get('Partner_Id') or (instance.Partner_Id if instance else None)
        user = attrs.get('User_Id') or (instance.User_Id if instance else None)
        role = attrs.get('Role_Id') or (instance.Role_Id if instance else None)
        is_active = attrs.get('is_active', instance.is_active if instance else True)
        status_val = attrs.get('Status', instance.Status if instance else ('Active' if is_active else 'Inactive'))
        product_scope = attrs.get(
            'Product_Access_Scope',
            instance.Product_Access_Scope if instance else 'All Assigned Products',
        )
        customer_scope = attrs.get(
            'Customer_Access_Scope',
            instance.Customer_Access_Scope if instance else 'All Assigned Customers',
        )
        eff_from = attrs.get('Effective_From', instance.Effective_From if instance else None)
        eff_to = attrs.get('Effective_To', instance.Effective_To if instance else None)

        if eff_from and eff_to and eff_to < eff_from:
            raise serializers.ValidationError({'Effective_To': ['Effective To cannot be earlier than Effective From.']})

        if partner and getattr(partner, 'Is_Deleted', False):
            raise serializers.ValidationError({'Partner_Id': ['Deleted partner cannot be assigned.']})

        if partner and is_active and status_val == 'Active' and str(getattr(partner, 'Status', 'Active') or 'Active').lower() != 'active':
            raise serializers.ValidationError({'Partner_Id': ['Partner must be Active before granting user access.']})

        if user and is_active and status_val == 'Active' and not getattr(user, 'is_active', True):
            raise serializers.ValidationError({'User_Id': ['Inactive users cannot be assigned active partner access.']})

        if role and getattr(role, 'Is_Deleted', False):
            raise serializers.ValidationError({'Role_Id': ['Deleted roles cannot be assigned.']})

        # Validate partner-level product scope
        partner_product_ids = set()
        for item in (getattr(partner, 'Products', None) or []):
            if isinstance(item, dict) and item.get('id') is not None:
                partner_product_ids.add(int(item['id']))
            elif isinstance(item, (int, str)) and str(item).isdigit():
                partner_product_ids.add(int(item))

        products = attrs.get('Products')
        if products is not None:
            if product_scope == 'Selected Products' and len(products) == 0:
                raise serializers.ValidationError({'Products': ['At least one product must be selected when Product Access Scope is "Selected Products".']})
            if partner_product_ids:
                invalid_prods = [p.Product_Name for p in products if p.id not in partner_product_ids]
                if invalid_prods:
                    raise serializers.ValidationError({'Products': [f'Products not assigned to this partner: {", ".join(invalid_prods)}']})

        # Validate partner-level customer/tenant scope
        partner_tenant_ids = set()
        for item in (getattr(partner, 'Assigned_Tenants', None) or []):
            if isinstance(item, dict) and item.get('Tenant_Id') is not None:
                partner_tenant_ids.add(int(item['Tenant_Id']))
            elif isinstance(item, (int, str)) and str(item).isdigit():
                partner_tenant_ids.add(int(item))

        tenants = attrs.get('Assigned_Tenants')
        if tenants is not None:
            if customer_scope == 'Selected Customers' and len(tenants) == 0:
                raise serializers.ValidationError({'Assigned_Tenants': ['At least one customer must be selected when Customer Access Scope is "Selected Customers".']})
            if partner_tenant_ids:
                invalid_tenants = [t.tenant_name for t in tenants if t.id not in partner_tenant_ids]
                if invalid_tenants:
                    raise serializers.ValidationError({'Assigned_Tenants': [f'Customers not assigned to this partner: {", ".join(invalid_tenants)}']})

        # Prevent privilege escalation beyond role permissions
        perms = attrs.get('Permissions')
        if perms is not None and role is not None:
            role_perm_ids = set(role.permissions.values_list('id', flat=True))
            disallowed = [p.codename for p in perms if p.id not in role_perm_ids]
            if disallowed:
                raise serializers.ValidationError({'Permissions': [f'Cannot grant permissions exceeding the assigned role: {", ".join(disallowed[:5])}']})

        # Prevent duplicate active assignment for same partner, user, role
        if partner and user and role and is_active and status_val != 'Revoked':
            dup_qs = PartnerAdminAccess.objects.filter(
                Partner_Id=partner,
                User_Id=user,
                Role_Id=role,
                Is_Deleted=False,
                is_active=True,
            ).exclude(Status='Revoked')
            if instance:
                dup_qs = dup_qs.exclude(id=instance.id)
            if dup_qs.exists():
                raise serializers.ValidationError({'User_Id': ['An active assignment already exists for this user, partner, and role.']})

        return attrs

    def to_representation(self, instance):
        from django.utils import timezone
        data = super().to_representation(instance)

        user = getattr(instance, 'User_Id', None)
        if user:
            full_name = f"{getattr(user, 'first_name', '') or ''} {getattr(user, 'last_name', '') or ''}".strip() or getattr(user, 'username', '')
            data['User_Details'] = {
                'id': user.id,
                'Name': full_name or user.email,
                'Email': user.email,
                'Phone': getattr(user, 'PhoneNo', None) or getattr(user, 'mobile_number', None),
                'Designation': getattr(user, 'Designation', None),
                'is_active': user.is_active,
                'last_login': user.last_login.isoformat() if getattr(user, 'last_login', None) else None,
            }
        else:
            data['User_Details'] = None

        role = getattr(instance, 'Role_Id', None)
        role_perm_ids = list(role.permissions.values_list('id', flat=True)) if role else []
        if role:
            data['Role_Details'] = {
                'id': role.id,
                'Role_Name': getattr(role, 'Role_Name', None) or role.name,
                'Permission_Ids': role_perm_ids,
            }
        else:
            data['Role_Details'] = None

        partner = getattr(instance, 'Partner_Id', None)
        if partner:
            data['Partner_Details'] = {
                'id': partner.id,
                'Partner_Code': getattr(partner, 'Partner_Code', None) or getattr(partner, 'Partner_Id', None),
                'Partner_Name': getattr(partner, 'Legal_Name', None) or getattr(partner, 'Trade_Name', None) or f'Partner #{partner.id}',
                'Partner_Type': getattr(partner, 'Partner_Type', None),
                'Status': getattr(partner, 'Status', None),
            }
        else:
            data['Partner_Details'] = None

        data['Products_Details'] = [
            {
                'id': p.id,
                'Product_Name': p.Product_Name,
                'Product_Code': getattr(p, 'Product_Code', None),
                'Status': getattr(p, 'Status', None),
            }
            for p in instance.Products.filter(Is_Deleted=False)
        ]

        data['Assigned_Tenants_Details'] = [
            {
                'id': t.id,
                'tenant_name': getattr(t, 'tenant_name', str(t.id)),
                'tenant_code': getattr(t, 'tenant_code', None),
                'product_id': getattr(t, 'product_id', None),
            }
            for t in instance.Assigned_Tenants.all()
        ]

        assigned_perm_ids = list(instance.Permissions.values_list('id', flat=True))
        if assigned_perm_ids:
            effective_perms = [pid for pid in assigned_perm_ids if pid in set(role_perm_ids)]
        else:
            effective_perms = role_perm_ids
        data['Effective_Permissions'] = effective_perms

        today = timezone.now().date()
        date_ok = True
        if instance.Effective_From and instance.Effective_From > today:
            date_ok = False
        if instance.Effective_To and instance.Effective_To < today:
            date_ok = False
        partner_ok = partner is not None and not getattr(partner, 'Is_Deleted', False) and str(getattr(partner, 'Status', 'Active') or 'Active').lower() == 'active'
        user_ok = user is not None and getattr(user, 'is_active', False)
        data['Is_Currently_Effective'] = bool(
            instance.is_active
            and not instance.Is_Deleted
            and instance.Status != 'Revoked'
            and partner_ok
            and user_ok
            and date_ok
        )

        created_by = getattr(instance, 'Created_By', None)
        updated_by = getattr(instance, 'Updated_By', None)
        data['Created_By_Name'] = (
            f"{getattr(created_by, 'first_name', '') or ''} {getattr(created_by, 'last_name', '') or ''}".strip() or getattr(created_by, 'username', None)
        ) if created_by else None
        data['Updated_By_Name'] = (
            f"{getattr(updated_by, 'first_name', '') or ''} {getattr(updated_by, 'last_name', '') or ''}".strip() or getattr(updated_by, 'username', None)
        ) if updated_by else None

        return data

class PartnerAdminAccessSerializers(serializers.ModelSerializer):

    class Meta:
        model = PartnerAdminAccess
        fields = '__all__'
        depth = 1



class AccessGroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = AccessGroup
        fields = '__all__'
        extra_kwargs = {
            'Users': {'required': False},
            'Roles': {'required': False},
            'SuperAdmin_Roles': {'required': False},
            'Products': {'required': False},
            'Permissions': {'required': False},
        }

    def validate(self, attrs):
        instance = self.instance
        org = attrs.get('Organization_Id', getattr(instance, 'Organization_Id', None))
        group_name = attrs.get('Group_Name', getattr(instance, 'Group_Name', None))

        if not group_name or not str(group_name).strip():
            raise serializers.ValidationError({
                'Group_Name': 'Group Name is required.'
            })
        group_name = str(group_name).strip()
        attrs['Group_Name'] = group_name

        if org is None:
            raise serializers.ValidationError({
                'Organization_Id': 'Organization is required.'
            })

        dup_qs = AccessGroup.objects.filter(
            Organization_Id=org,
            Group_Name__iexact=group_name,
            Is_Deleted=False,
        )
        if instance is not None:
            dup_qs = dup_qs.exclude(id=instance.id)
        if dup_qs.exists():
            raise serializers.ValidationError({
                'Group_Name': f'An active Access Group named "{group_name}" already exists in this organization.'
            })

        users = attrs.get('Users')
        if users is not None:
            for u in users:
                if not u.is_active:
                    raise serializers.ValidationError({
                        'Users': f'User "{u.get_full_name().strip() or u.username}" is inactive.'
                    })
                u_org_val = getattr(u, 'Organization_Id', None)
                u_org_id = getattr(u_org_val, 'id', u_org_val)
                if u_org_id and int(u_org_id) != org.id:
                    raise serializers.ValidationError({
                        'Users': f'User "{u.get_full_name().strip() or u.username}" belongs to a different organization.'
                    })

        access_type = attrs.get('Access_Type', getattr(instance, 'Access_Type', 'Existing')) or 'Existing'
        if access_type not in ('Existing', 'Role_Based', 'Custom'):
            raise serializers.ValidationError({'Access_Type': 'Invalid Access Type. Must be Existing, Role_Based, or Custom.'})
        attrs['Access_Type'] = access_type

        roles = attrs.get('Roles')
        sa_roles = attrs.get('SuperAdmin_Roles')
        effective_roles = roles if roles is not None else (list(instance.Roles.all()) if instance else [])
        effective_sa_roles = sa_roles if sa_roles is not None else (list(instance.SuperAdmin_Roles.all()) if instance else [])
        if access_type == 'Existing':
            attrs['Roles'] = []
            attrs['SuperAdmin_Roles'] = []
            attrs['Permissions'] = []
        elif access_type == 'Role_Based':
            if len(effective_roles) == 0 and len(effective_sa_roles) == 0:
                raise serializers.ValidationError({'Roles': 'At least one role must be selected for Role-Based Access.'})
            attrs['Permissions'] = []
        elif access_type == 'Custom':
            attrs['Roles'] = []
            attrs['SuperAdmin_Roles'] = []

        products = attrs.get('Products')
        if products is not None:
            for prod in products:
                if getattr(prod, 'Is_Deleted', False):
                    raise serializers.ValidationError({
                        'Products': f'Product "{prod.Product_Name}" is deleted.'
                    })

        is_active = attrs.get('is_active', getattr(instance, 'is_active', True))
        if 'Status' not in attrs:
            attrs['Status'] = 'Active' if is_active else 'Inactive'

        return attrs

    def to_representation(self, instance):
        data = super().to_representation(instance)

        users_qs = instance.Users.all().order_by('id')
        roles_qs = instance.Roles.prefetch_related('permissions').all().order_by('id')
        products_qs = instance.Products.all().order_by('id')
        perms_qs = instance.Permissions.select_related('content_type').all().order_by('id')

        inherited_perm_ids = set()
        roles_details = []
        for r in roles_qs:
            r_perm_ids = [p.id for p in r.permissions.all()]
            inherited_perm_ids.update(r_perm_ids)
            roles_details.append({
                'id': r.id,
                'name': r.name,
                'Permission_Ids': r_perm_ids,
            })

        users_details = [
            {
                'id': u.id,
                'Name': (u.get_full_name().strip() or u.get_username()),
                'Email': u.email,
                'Role_Name': getattr(getattr(u, 'Role_Id', None), 'name', None) or getattr(u, 'Designation', None),
                'is_active': u.is_active,
            }
            for u in users_qs
        ]

        products_details = [
            {
                'id': p.id,
                'Product_Name': p.Product_Name,
                'Product_Code': getattr(p, 'Product_Code', None),
                'Status': getattr(p, 'Status', None),
                'is_active': getattr(p, 'is_active', True),
            }
            for p in products_qs
        ]

        permissions_details = [
            {
                'id': perm.id,
                'codename': perm.codename,
                'name': perm.name,
                'app_label': perm.content_type.app_label if perm.content_type else None,
                'model': perm.content_type.model if perm.content_type else None,
            }
            for perm in perms_qs
        ]

        data['User_Count'] = len(users_details)
        data['Role_Count'] = len(roles_details)
        data['Product_Count'] = len(products_details)
        data['Permission_Count'] = len(permissions_details)
        data['Users_Details'] = users_details
        data['Roles_Details'] = roles_details
        data['SuperAdmin_Roles_Details'] = [
            {
                'id': sr.id,
                'name': sr.name,
                'code': sr.code,
                'permission_codes': getattr(getattr(sr, 'permissions', None), 'permission_codes', []),
            }
            for sr in instance.SuperAdmin_Roles.select_related('permissions').all().order_by('id')
        ]
        data['Products_Details'] = products_details
        data['Permissions_Details'] = permissions_details
        data['Inherited_Permission_Ids'] = sorted(inherited_perm_ids)
        if instance.Access_Type == 'Role_Based':
            data['Effective_Group_Permission_Ids'] = sorted(inherited_perm_ids)
        elif instance.Access_Type == 'Custom':
            data['Effective_Group_Permission_Ids'] = sorted(p.id for p in perms_qs)
        else:
            data['Effective_Group_Permission_Ids'] = []
        return data

class AccessGroupSerializers(serializers.ModelSerializer):

    class Meta:
        model = AccessGroup
        fields = '__all__'
        depth = 1


class TicketPartnerSerializer(serializers.ModelSerializer):

    class Meta:
        model = Partner

        fields = [
            'id',
            'Partner_Id',
            'Partner_Code',
            'Legal_Name',
            'Trade_Name'
        ]


class TicketOrganizationSerializer(serializers.ModelSerializer):

    class Meta:
        model = Userorganizationmaster

        fields = [
            'id',
            'Organization_Id',
            'Organization_Name'
        ]


class TicketUserSerializer(serializers.ModelSerializer):

    class Meta:
        model = User

        fields = [
            'id',
            'first_name',
            'last_name'
        ]


# class TicketManagementSerializers(serializers.ModelSerializer):

#     Partner_Id = TicketPartnerSerializer(
#         read_only=True
#     )

#     Organization_Id = TicketOrganizationSerializer(
#         read_only=True
#     )

#     Assigned_To = TicketUserSerializer(
#         read_only=True
#     )

#     Created_By = TicketUserSerializer(
#         read_only=True
#     )

#     Updated_By = TicketUserSerializer(
#         read_only=True
#     )

#     Backup_Assigned_To = TicketUserSerializer(
#         read_only=True
#     )

#     PartnerTeamMember_Id = serializers.PrimaryKeyRelatedField(
#         read_only=True
#     )

#     Attachment = serializers.PrimaryKeyRelatedField(
#         many=True,
#         read_only=True
#     )

#     class Meta:
#         model = TicketManagement
#         fields = '__all__'


class TicketTenantSerializer(serializers.ModelSerializer):
    account_name = serializers.SerializerMethodField()
    account_code = serializers.SerializerMethodField()

    def get_account_name(self, obj):
        if getattr(obj, 'account', None):
            return obj.account.Organization_Name or obj.account.Contact_Name
        return None

    def get_account_code(self, obj):
        if getattr(obj, 'account', None):
            return obj.account.Account_Id
        return None

    class Meta:
        model = TenantLifecycleProfile
        fields = [
            'id',
            'tenant_code',
            'tenant_name',
            'subdomain',
            'product_name',
            'account_name',
            'account_code',
        ]

class TicketProductSerializer(serializers.ModelSerializer):

    class Meta:
        model = ProductMaster
        fields = [
            'id',
            'Product_Id',
            'Product_Code',
            'Product_Name'
        ]

class TicketPartnerMemberSerializer(serializers.ModelSerializer):

    class Meta:
        model = PartnerTeamMember
        fields = [
            'id',
            'First_Name',
            'Last_Name',
            'Email',
            'Role',
            'Designation'
        ]

class TicketAttachmentSerializer(serializers.ModelSerializer):

    class Meta:
        model = UserFilesandUrls
        fields = [
            'id',
            'FileID',
            'FileName',
            'File',
            'Urls',
            'Description'
        ]

class TicketManagementSerializer(serializers.ModelSerializer):

    class Meta:
        model = TicketManagement
        fields = '__all__'

        read_only_fields = [
            'Created_By',
            'Created_Date',
            'Updated_By',
            'Updated_Date'
        ]

    def validate(self, attrs):

        instance = self.instance

        def get_value(field):

            if field in attrs:
                return attrs[field]

            return getattr(instance, field, None)

        ticket_type = str(
            get_value('Type_Name') or ''
        ).strip().title()

        tenant = get_value('Tenant_Id')
        product = get_value('Product_Id')
        partner = get_value('Partner_Id')
        partner_member = get_value('PartnerTeamMember_Id')
        organization = get_value('Organization_Id')
        attachments = get_value('Attachment') or []

        # Ticket Type Validation
        if ticket_type not in [
            'Customer',
            'Partner',
            'Internal'
        ]:
            raise serializers.ValidationError({
                'Type_Name': 'Invalid ticket type'
            })

        type_name_in_input = 'Type_Name' in attrs
        attrs['Type_Name'] = ticket_type

        is_legacy_partial = instance is not None and self.partial

        # Customer Ticket Validation
        if ticket_type == 'Customer':

            requester_name = get_value('Name')
            if not tenant and not product and not requester_name and not (
                is_legacy_partial
                and 'Tenant_Id' not in attrs
                and not type_name_in_input
                and getattr(instance, 'Tenant_Id_id', None) is None
            ):
                raise serializers.ValidationError({
                    'Tenant_Id': 'Customer or Tenant is required'
                })

            if partner or partner_member:
                raise serializers.ValidationError({
                    'Partner_Id': (
                        'Partner is not applicable '
                        'for customer tickets'
                    )
                })

            assigned_to = get_value('Assigned_To')
            next_status = str(get_value('Ticket_Status') or 'New').strip()
            restricted_statuses = {'In Progress', 'Testing', 'Fixed'}
            if instance is None:
                if not assigned_to and next_status in restricted_statuses:
                    raise serializers.ValidationError({
                        'Ticket_Status': (
                            'Newly created unassigned customer tickets must remain New '
                            'and cannot start as In Progress, Testing, or Fixed.'
                        )
                    })
                if not assigned_to and 'Ticket_Status' not in attrs:
                    attrs['Ticket_Status'] = 'New'
            else:
                if 'Ticket_Status' in attrs and next_status in restricted_statuses and not assigned_to:
                    raise serializers.ValidationError({
                        'Ticket_Status': (
                            'Cannot move an unassigned ticket to In Progress, Testing, or Fixed. '
                            'Assign the ticket first.'
                        )
                    })

        # Partner Ticket Validation
        elif ticket_type == 'Partner':

            if not partner:
                raise serializers.ValidationError({
                    'Partner_Id': 'Partner is required'
                })

            if partner.Is_Deleted:
                raise serializers.ValidationError({
                    'Partner_Id': 'Invalid partner'
                })

            if partner.Organization_Id_id is not None and partner.Organization_Id_id != organization.pk:
                raise serializers.ValidationError({
                    'Partner_Id': 'Invalid partner organization'
                })

            if partner_member:

                if partner_member.Partner_Id_id != partner.pk:
                    raise serializers.ValidationError({
                        'PartnerTeamMember_Id': (
                            'Member does not belong '
                            'to the selected partner'
                        )
                    })

                if (
                    partner_member.Is_Deleted or
                    not partner_member.Is_Active
                ):
                    raise serializers.ValidationError({
                        'PartnerTeamMember_Id': (
                            'Partner member is inactive'
                        )
                    })

        elif partner or partner_member:

            raise serializers.ValidationError({
                'Partner_Id': (
                    'Partner is not applicable '
                    'for internal tickets'
                )
            })

        # Automatically Identify Product from Tenant
        if tenant and tenant.product_id:

            if product and product.pk != tenant.product_id:
                raise serializers.ValidationError({
                    'Product_Id': (
                        'Product does not match '
                        'the selected tenant'
                    )
                })

            product = tenant.product

            attrs['Product_Id'] = product

        if ticket_type in ['Customer', 'Partner']:

            if not product and not (
                is_legacy_partial
                and 'Product_Id' not in attrs
                and 'Tenant_Id' not in attrs
                and not type_name_in_input
                and getattr(instance, 'Product_Id_id', None) is None
            ):
                raise serializers.ValidationError({
                    'Product_Id': 'Product is required'
                })

        if product and product.Is_Deleted:

            raise serializers.ValidationError({
                'Product_Id': 'Invalid product'
            })

        # Multiple Attachment Validation
        if 'Attachment' in attrs:

            for attachment in attachments:

                if attachment.Is_Deleted:
                    raise serializers.ValidationError({
                        'Attachment': 'Invalid attachment'
                    })

                if attachment.Organization_Id_id != organization.pk:
                    raise serializers.ValidationError({
                        'Attachment': (
                            'Attachment does not belong '
                            'to the selected organization'
                        )
                    })

        return attrs


class TicketManagementSerializers(serializers.ModelSerializer):

    Organization_Id = TicketOrganizationSerializer(
        read_only=True
    )

    Tenant_Id = TicketTenantSerializer(
        read_only=True
    )

    Product_Id = TicketProductSerializer(
        read_only=True
    )

    Partner_Id = TicketPartnerSerializer(
        read_only=True
    )

    PartnerTeamMember_Id = TicketPartnerMemberSerializer(
        read_only=True
    )

    Assigned_To = TicketUserSerializer(
        read_only=True
    )

    Backup_Assigned_To = TicketUserSerializer(
        read_only=True
    )

    Created_By = TicketUserSerializer(
        read_only=True
    )

    Updated_By = TicketUserSerializer(
        read_only=True
    )

    Attachment = TicketAttachmentSerializer(
        many=True,
        read_only=True
    )

    Customer_Name = serializers.SerializerMethodField()

    Product_Name = serializers.SerializerMethodField()

    Partner_Name = serializers.SerializerMethodField()

    def get_Customer_Name(self, obj):

        if obj.Tenant_Id:
            if getattr(obj.Tenant_Id, 'account', None):
                return (
                    obj.Tenant_Id.account.Organization_Name
                    or obj.Tenant_Id.account.Contact_Name
                    or obj.Tenant_Id.tenant_name
                )
            return obj.Tenant_Id.tenant_name

        return obj.Name or None

    def get_Product_Name(self, obj):

        if obj.Product_Id:
            return obj.Product_Id.Product_Name

        return None

    def get_Partner_Name(self, obj):

        if obj.Partner_Id:

            return (
                obj.Partner_Id.Trade_Name or
                obj.Partner_Id.Legal_Name
            )

        return None

    class Meta:
        model = TicketManagement
        fields = '__all__'


class LoginPolicySerializer(serializers.ModelSerializer):

    class Meta:
        model = LoginPolicy
        fields = '__all__'

class LoginPolicySerializers(serializers.ModelSerializer):

    class Meta:
        model = LoginPolicy
        fields = '__all__'
        depth = 1


class SecuritySettingsSerializer(serializers.ModelSerializer):

    class Meta:
        model = SecuritySettings
        fields = '__all__'

class SecuritySettingsSerializers(serializers.ModelSerializer):

    class Meta:
        model = SecuritySettings
        fields = '__all__'
        depth = 1



class LoginActivitySerializer(serializers.ModelSerializer):
    User_Name = serializers.SerializerMethodField()
    User_Email = serializers.SerializerMethodField()
    User_Initials = serializers.SerializerMethodField()

    class Meta:
        model = LoginActivity
        fields = '__all__'

    def get_User_Name(self, obj):
        user = getattr(obj, 'User_Id', None)
        if not user:
            return obj.Login_Identifier or 'Unknown'
        full = f"{getattr(user, 'first_name', '') or ''} {getattr(user, 'last_name', '') or ''}".strip()
        return full or getattr(user, 'username', None) or getattr(user, 'email', None) or obj.Login_Identifier or 'Unknown'

    def get_User_Email(self, obj):
        user = getattr(obj, 'User_Id', None)
        return getattr(user, 'email', None) if user else obj.Login_Identifier

    def get_User_Initials(self, obj):
        name = self.get_User_Name(obj) or 'U'
        parts = [p for p in str(name).split() if p]
        if len(parts) >= 2:
            return f"{parts[0][0]}{parts[1][0]}".upper()
        return str(name)[:2].upper()

class LoginActivitySerializers(serializers.ModelSerializer):

    class Meta:
        model = LoginActivity
        fields = '__all__'
        depth = 1



class MFASettingsSerializer(serializers.ModelSerializer):

    class Meta:
        model = MFASettings
        fields = '__all__'

class MFASettingsSerializers(serializers.ModelSerializer):

    class Meta:
        model = MFASettings
        fields = '__all__'
        depth = 1



class SSOProviderSerializer(serializers.ModelSerializer):

    class Meta:
        model = SSOProvider
        fields = '__all__'

class SSOProviderSerializers(serializers.ModelSerializer):

    class Meta:
        model = SSOProvider
        fields = '__all__'
        depth = 1



class AccessReviewSerializer(serializers.ModelSerializer):
    Reviewer_Name = serializers.CharField(source='Reviewer.username', read_only=True)
    Users_Count = serializers.SerializerMethodField()

    class Meta:
        model = AccessReview
        fields = '__all__'

    def get_Users_Count(self, obj):
        return obj.review_details.count()

class AccessReviewSerializers(serializers.ModelSerializer):

    class Meta:
        model = AccessReview
        fields = '__all__'
        depth = 1


class AccessReviewDetailSerializer(serializers.ModelSerializer):

    User_Name = serializers.CharField(
        source='User_Id.username',
        read_only=True
    )
    User_Full_Name = serializers.SerializerMethodField()
    User_Email = serializers.CharField(source='User_Id.email', read_only=True)
    User_Designation = serializers.CharField(source='User_Id.Designation', read_only=True)
    User_Initials = serializers.SerializerMethodField()

    Reviewer_Name = serializers.CharField(
        source='Reviewer.username',
        read_only=True
    )
    Reviewer_Initials = serializers.SerializerMethodField()

    Review_Name = serializers.CharField(
        source='AccessReview_Id.Review_Name',
        read_only=True
    )

    class Meta:
        model = AccessReviewDetail
        fields = '__all__'
        read_only_fields = (
            'AccessReview_Id',
            'User_Id',
            'Reviewer',
            'Current_Access',
            'Updated_Access',
            'Review_Status',
            'Remarks',
            'Reviewed_Date',
            'Created_Date',
            'Updated_Date'
        )

    def get_User_Full_Name(self, obj):
        u = getattr(obj, 'User_Id', None)
        if not u:
            return 'Unknown'
        full = f"{getattr(u, 'first_name', '') or ''} {getattr(u, 'last_name', '') or ''}".strip()
        return full or getattr(u, 'username', None) or getattr(u, 'email', None) or 'Unknown'

    def get_User_Initials(self, obj):
        name = self.get_User_Full_Name(obj)
        parts = [p for p in str(name).split() if p]
        if len(parts) >= 2:
            return f"{parts[0][0]}{parts[1][0]}".upper()
        return str(name)[:2].upper()

    def get_Reviewer_Initials(self, obj):
        r = getattr(obj, 'Reviewer', None)
        if not r:
            return 'SA'
        full = f"{getattr(r, 'first_name', '') or ''} {getattr(r, 'last_name', '') or ''}".strip() or getattr(r, 'username', 'SA')
        parts = [p for p in str(full).split() if p]
        if len(parts) >= 2:
            return f"{parts[0][0]}{parts[1][0]}".upper()
        return str(full)[:2].upper()


class AdminActivityLogSerializer(serializers.ModelSerializer):

    class Meta:
        model = AdminActivityLog
        fields = '__all__'
        read_only_fields = (
            'Organization_Id',
            'User_Id',
            'User_Name',
            'Activity',
            'Module',
            'Details',
            'Record_Id',
            'Old_Data',
            'New_Data',
            'IP_Address',
            'Status',
            'Is_Critical',
            'Created_Date'
        )


class AdminActivityLogListSerializer(serializers.ModelSerializer):

    class Meta:
        model = AdminActivityLog
        fields = (
            'id',
            'User_Id',
            'User_Name',
            'Activity',
            'Module',
            'Details',
            'IP_Address',
            'Status',
            'Is_Critical',
            'Created_Date'
        )


class SupportTeamSerializer(serializers.ModelSerializer):
    Team_Name = serializers.CharField(required=False, allow_blank=True, allow_null=True, default='')

    class Meta:
        model = SupportTeam
        fields = '__all__'
        validators = []
        extra_kwargs = {
            'Team_Members': {'required': False},
        }

    def validate(self, attrs):
        instance = self.instance
        org = attrs.get('Organization_Id', getattr(instance, 'Organization_Id', None))
        access_group = attrs.get('AccessGroup_Id', getattr(instance, 'AccessGroup_Id', None))
        product = attrs.get('Product_Id', getattr(instance, 'Product_Id', None))
        team_lead = attrs.get('Team_Lead', getattr(instance, 'Team_Lead', None))
        ticket_level = attrs.get('Ticket_Level', getattr(instance, 'Ticket_Level', None))
        is_active = attrs.get('is_active', getattr(instance, 'is_active', True))

        if instance is None and not access_group:
            raise serializers.ValidationError({
                'AccessGroup_Id': 'Access Group is required for new support group configurations.'
            })

        if access_group is not None:
            if access_group.Is_Deleted or not access_group.is_active:
                raise serializers.ValidationError({
                    'AccessGroup_Id': 'Selected Access Group is inactive or deleted.'
                })

            if org and access_group.Organization_Id_id != org.id:
                raise serializers.ValidationError({
                    'AccessGroup_Id': 'Selected Access Group does not belong to the authorized organization.'
                })

            if product and not access_group.Products.filter(id=product.id).exists():
                raise serializers.ValidationError({
                    'Product_Id': 'Selected Product is not associated with the selected Access Group.'
                })

            if team_lead:
                if not team_lead.is_active:
                    raise serializers.ValidationError({
                        'Team_Lead': 'Selected Team Lead user account is inactive.'
                    })
                if not access_group.Users.filter(id=team_lead.id, is_active=True).exists():
                    raise serializers.ValidationError({
                        'Team_Lead': 'Selected Team Lead must be an active member of the selected Access Group.'
                    })

            # Sync legacy Team_Name from Access Group
            attrs['Team_Name'] = access_group.Group_Name

            if is_active and org and product and ticket_level:
                dup_qs = SupportTeam.objects.filter(
                    Organization_Id=org,
                    Product_Id=product,
                    AccessGroup_Id=access_group,
                    Ticket_Level=ticket_level,
                    is_active=True,
                    Is_Deleted=False,
                )
                if instance is not None:
                    dup_qs = dup_qs.exclude(id=instance.id)
                if dup_qs.exists():
                    raise serializers.ValidationError({
                        'AccessGroup_Id': 'An active support group configuration already exists for this Organization, Product, Access Group, and Support Level.'
                    })

        return attrs

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['Team_Name'] = instance.resolved_team_name

        ag = instance.AccessGroup_Id
        data['AccessGroup_Details'] = (
            {
                'id': ag.id,
                'Group_Name': ag.Group_Name,
                'Description': ag.Description,
                'Status': ag.Status,
                'is_active': ag.is_active,
            }
            if ag
            else None
        )

        prod = instance.Product_Id
        data['Product_Details'] = (
            {
                'id': prod.id,
                'Product_Name': prod.Product_Name,
                'Product_Code': getattr(prod, 'Product_Code', None),
            }
            if prod
            else None
        )

        lead = instance.Team_Lead
        data['Team_Lead_Details'] = (
            {
                'id': lead.id,
                'Name': (lead.get_full_name().strip() or lead.get_username()),
                'Email': lead.email,
                'is_active': lead.is_active,
            }
            if lead
            else None
        )

        eligible_qs = instance.eligible_members_qs().order_by('id')
        eligible_members = [
            {
                'id': u.id,
                'Name': (u.get_full_name().strip() or u.get_username()),
                'Email': u.email,
                'is_active': u.is_active,
            }
            for u in eligible_qs
        ]
        data['Eligible_Members'] = eligible_members
        data['Eligible_Members_Count'] = len(eligible_members)
        return data

class SupportTeamSerializers(serializers.ModelSerializer):

    class Meta:
        model = SupportTeam
        fields = '__all__'
        depth = 1


class TicketAssignmentWorkflowSerializer(serializers.ModelSerializer):

    class Meta:
        model = TicketAssignmentWorkflow
        fields = '__all__'

class TicketAssignmentWorkflowSerializers(serializers.ModelSerializer):

    class Meta:
        model = TicketAssignmentWorkflow
        fields = '__all__'
        depth = 1


class TicketAssignmentWorkflowStepSerializer(serializers.ModelSerializer):

    class Meta:
        model = TicketAssignmentWorkflowStep
        fields = '__all__'

class TicketAssignmentWorkflowStepSerializers(serializers.ModelSerializer):

    class Meta:
        model = TicketAssignmentWorkflowStep
        fields = '__all__'
        depth = 1


class TicketAssignmentRuleSerializer(serializers.ModelSerializer):

    class Meta:
        model = TicketAssignmentRule
        fields = '__all__'

class TicketAssignmentRuleSerializers(serializers.ModelSerializer):

    class Meta:
        model = TicketAssignmentRule
        fields = '__all__'
        depth = 1




class TicketEscalationRuleSerializer(serializers.ModelSerializer):

    class Meta:
        model = TicketEscalationRule
        fields = '__all__'

class TicketEscalationRuleSerializers(serializers.ModelSerializer):

    class Meta:
        model = TicketEscalationRule
        fields = '__all__'
        depth = 1


class TicketAssignmentRulePreviewSerializer(serializers.Serializer):

    Ticket_Id = serializers.IntegerField(min_value=1)


class TicketAssignSerializer(serializers.Serializer):

    Ticket_Id = serializers.IntegerField(min_value=1)

    WorkflowStep_Id = serializers.IntegerField(min_value=1)

    Remarks = serializers.CharField(
        required=False,
        allow_blank=True,
        default=''
    )


class TicketAllocateSerializer(serializers.Serializer):

    Ticket_Id = serializers.IntegerField(min_value=1)

    Assigned_To = serializers.IntegerField(min_value=1)

    Remarks = serializers.CharField(
        required=False,
        allow_blank=True,
        default=''
    )


class TicketEscalateSerializer(serializers.Serializer):

    Ticket_Id = serializers.IntegerField(
        min_value=1
    )

    EscalationRule_Id = serializers.IntegerField(
        min_value=1
    )

    Remarks = serializers.CharField(
        required=True,
        allow_blank=False,
        max_length=2000,
        trim_whitespace=True
    )


# ===============================================================
# Global Feature Flags Serializers
# ===============================================================
def _normalize_flag_type(raw):
    val = str(raw or "boolean").strip().lower()
    if "release" in val or "version" in val:
        return "release"
    if "config" in val or "value" in val:
        return "configuration"
    return "boolean"


def _normalize_rollout_strategy(raw):
    val = str(raw or "all_tenants").strip().lower()
    if "percent" in val:
        return "percentage"
    if "selected" in val or "group" in val:
        return "selected_tenants"
    if "plan" in val:
        return "by_plan"
    return "all_tenants"


def _resolve_m2m_items(raw_items, model_cls, lookup_fields):
    """Resolve list of integer PKs or string codes/names into (pk_list, display_names)."""
    if raw_items is None:
        return None, None
    if isinstance(raw_items, str):
        raw_items = [x.strip() for x in raw_items.split(",") if x.strip()]
    if not isinstance(raw_items, list):
        return [], []
    pks = []
    names = []
    for item in raw_items:
        if isinstance(item, dict):
            item_id = item.get("id")
            item_name = item.get("name") or item.get("label") or item.get("code")
            if item_id and str(item_id).isdigit():
                pks.append(int(item_id))
            if item_name:
                names.append(str(item_name))
            continue
        txt = str(item).strip()
        if not txt:
            continue
        if txt.isdigit():
            pks.append(int(txt))
            continue
        names.append(txt)
        q_filter = Q()
        for f in lookup_fields:
            q_filter |= Q(**{f"{f}__iexact": txt})
        match = model_cls.objects.filter(q_filter, Is_Deleted=False).first()
        if match:
            pks.append(match.pk)
    return list(dict.fromkeys(pks)), list(dict.fromkeys(names))


class GlobalFeatureFlagTenantOverrideSerializer(serializers.ModelSerializer):
    Flag_Key = serializers.CharField(source='Feature_Flag.Flag_Key', read_only=True)
    Flag_Name = serializers.CharField(source='Feature_Flag.Flag_Name', read_only=True)

    class Meta:
        model = GlobalFeatureFlagTenantOverride
        fields = '__all__'


class GlobalFeatureFlagAuditLogSerializer(serializers.ModelSerializer):
    Changed_By_Name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = GlobalFeatureFlagAuditLog
        fields = '__all__'

    def get_Changed_By_Name(self, obj):
        if obj.Changed_By:
            return getattr(obj.Changed_By, 'username', None) or getattr(obj.Changed_By, 'email', None) or str(obj.Changed_By_id)
        return 'System'


class GlobalFeatureFlagSerializer(serializers.ModelSerializer):
    Product_Details = serializers.SerializerMethodField(read_only=True)
    Module_Details = serializers.SerializerMethodField(read_only=True)
    Target_Plan_Details = serializers.SerializerMethodField(read_only=True)
    Dependency_Details = serializers.SerializerMethodField(read_only=True)
    Tenant_Override_Count = serializers.SerializerMethodField(read_only=True)
    Scope = serializers.SerializerMethodField(read_only=True)
    Created_By_Name = serializers.SerializerMethodField(read_only=True)
    Updated_By_Name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = GlobalFeatureFlag
        fields = '__all__'

    def to_internal_value(self, data):
        if hasattr(data, 'dict'):
            data = data.dict()
        elif hasattr(data, 'copy'):
            data = data.copy()

        # Key/Code aliases from UI
        if not data.get('Flag_Key'):
            for alias in ('Key_Code', 'Key', 'Code', 'flag_key', 'key'):
                if data.get(alias):
                    data['Flag_Key'] = data.get(alias)
                    break

        if 'Flag_Type' in data:
            data['Flag_Type'] = _normalize_flag_type(data.get('Flag_Type'))
        if 'Rollout_Strategy' in data:
            data['Rollout_Strategy'] = _normalize_rollout_strategy(data.get('Rollout_Strategy'))
            if data['Rollout_Strategy'] == 'all_tenants' and 'Rollout_Percentage' not in data:
                data['Rollout_Percentage'] = 100

        # Resolve Products (IDs or names/codes)
        raw_products = data.get('Products') if 'Products' in data else data.get('Product_Ids')
        if raw_products is not None:
            pks, names = _resolve_m2m_items(raw_products, ProductMaster, ('Product_Name', 'Product_Code', 'Product_Id'))
            data['Products'] = pks
            if names and not data.get('Product_Names'):
                data['Product_Names'] = names

        # Resolve Modules (IDs or names/codes)
        raw_modules = data.get('Modules') if 'Modules' in data else data.get('Module_Ids')
        if raw_modules is not None:
            pks, names = _resolve_m2m_items(raw_modules, ModuleMaster, ('Module_name', 'Module_Code', 'Module_key'))
            data['Modules'] = pks
            if names and not data.get('Module_Names'):
                data['Module_Names'] = names

        # Resolve Target Plans
        raw_plans = data.get('Target_Plans') if 'Target_Plans' in data else data.get('Plan_Ids')
        if raw_plans is not None:
            pks, names = _resolve_m2m_items(raw_plans, Plan, ('Plan_Name', 'Plan_Id'))
            data['Target_Plans'] = pks
            if names and not data.get('Target_Plan_Names'):
                data['Target_Plan_Names'] = names

        # Resolve Dependencies
        raw_deps = data.get('Dependent_Flags') if 'Dependent_Flags' in data else data.get('Dependency_Ids')
        if raw_deps is not None:
            pks, _ = _resolve_m2m_items(raw_deps, GlobalFeatureFlag, ('Flag_Key', 'Flag_Name', 'Flag_Id'))
            data['Dependent_Flags'] = pks

        return super().to_internal_value(data)

    def validate(self, attrs):
        is_time_bound = attrs.get('Is_Time_Bound', getattr(self.instance, 'Is_Time_Bound', False))
        start_dt = attrs.get('Start_Date', getattr(self.instance, 'Start_Date', None))
        end_dt = attrs.get('End_Date', getattr(self.instance, 'End_Date', None))
        if is_time_bound and start_dt and end_dt and end_dt < start_dt:
            raise serializers.ValidationError({'End_Date': 'End_Date must be after Start_Date for time-bound flags.'})

        flag_key = attrs.get('Flag_Key', getattr(self.instance, 'Flag_Key', None))
        tenant_id = attrs.get('Tenant_Id', getattr(self.instance, 'Tenant_Id', None))
        if flag_key:
            dup_qs = GlobalFeatureFlag.objects.filter(
                Flag_Key__iexact=str(flag_key).strip(),
                Is_Deleted=False,
            )
            if tenant_id is None:
                dup_qs = dup_qs.filter(Tenant_Id__isnull=True)
            else:
                dup_qs = dup_qs.filter(Tenant_Id=tenant_id)
            if self.instance and self.instance.pk:
                dup_qs = dup_qs.exclude(pk=self.instance.pk)
            if dup_qs.exists():
                raise serializers.ValidationError({'Flag_Key': f"Feature flag key '{flag_key}' already exists in this scope."})
        return attrs

    def get_Product_Details(self, obj):
        items = [{'id': p.id, 'Product_Name': p.Product_Name, 'Product_Code': p.Product_Code} for p in obj.Products.filter(Is_Deleted=False)]
        if items:
            return items
        return [{'id': None, 'Product_Name': n, 'Product_Code': n} for n in (obj.Product_Names or [])]

    def get_Module_Details(self, obj):
        items = [{'id': m.id, 'Module_Name': m.Module_name, 'Module_Code': m.Module_Code} for m in obj.Modules.filter(Is_Deleted=False)]
        if items:
            return items
        return [{'id': None, 'Module_Name': n, 'Module_Code': n} for n in (obj.Module_Names or [])]

    def get_Target_Plan_Details(self, obj):
        items = [{'id': p.id, 'Plan_Name': p.Plan_Name, 'Plan_Id': p.Plan_Id} for p in obj.Target_Plans.filter(Is_Deleted=False)]
        if items:
            return items
        return [{'id': None, 'Plan_Name': n, 'Plan_Id': None} for n in (obj.Target_Plan_Names or [])]

    def get_Dependency_Details(self, obj):
        return [
            {'id': d.id, 'Flag_Id': d.Flag_Id, 'Flag_Key': d.Flag_Key, 'Display_Name': d.Display_Name}
            for d in obj.Dependent_Flags.filter(Is_Deleted=False)
        ]

    def get_Tenant_Override_Count(self, obj):
        return obj.tenant_overrides.filter(Is_Deleted=False).count()

    def get_Scope(self, obj):
        return 'Tenant' if obj.Tenant_Id is not None else 'Global'

    def get_Created_By_Name(self, obj):
        if obj.Created_By:
            return getattr(obj.Created_By, 'username', None) or getattr(obj.Created_By, 'email', None)
        return None

    def get_Updated_By_Name(self, obj):
        if obj.Updated_By:
            return getattr(obj.Updated_By, 'username', None) or getattr(obj.Updated_By, 'email', None)
        return None


class GlobalFeatureFlagSerializers(GlobalFeatureFlagSerializer):
    Tenant_Overrides = serializers.SerializerMethodField(read_only=True)
    Audit_Logs = serializers.SerializerMethodField(read_only=True)

    class Meta(GlobalFeatureFlagSerializer.Meta):
        fields = '__all__'
        depth = 1

    def get_Tenant_Overrides(self, obj):
        return GlobalFeatureFlagTenantOverrideSerializer(
            obj.tenant_overrides.filter(Is_Deleted=False),
            many=True,
        ).data

    def get_Audit_Logs(self, obj):
        return GlobalFeatureFlagAuditLogSerializer(
            obj.audit_logs.all()[:20],
            many=True,
        ).data


# ===============================================================
# Data Retention Policy Serializers
# ===============================================================
POST_ACTION_LABELS = {
    'delete_permanently': 'Delete Permanently',
    'archive_read_only': 'Archive (Read-Only)',
    'anonymize_pii': 'Anonymize (Mask PII)',
    'export_and_delete': 'Export & Then Delete',
}


def _normalize_retention_unit(raw):
    val = str(raw or 'Years').strip().lower()
    if val.startswith('day'):
        return 'Days'
    if val.startswith('month'):
        return 'Months'
    return 'Years'


def _normalize_post_action(raw):
    val = str(raw or 'archive_read_only').strip().lower()
    if 'anonymize' in val or 'mask' in val or 'pii' in val:
        return 'anonymize_pii'
    if 'export' in val:
        return 'export_and_delete'
    if 'archive' in val or 'read' in val:
        return 'archive_read_only'
    if 'delete' in val or 'permanent' in val:
        return 'delete_permanently'
    return 'archive_read_only'


def build_policy_lifecycle(policy):
    """Build the 3-step Policy Lifecycle preview shown in the Data Retention editor."""
    period = int(getattr(policy, 'Retention_Period', 3) or 3)
    unit = getattr(policy, 'Retention_Unit', 'Years') or 'Years'
    keep_backup = bool(getattr(policy, 'Keep_Backup_After_Deletion', False))
    backup_days = int(getattr(policy, 'Backup_Period_Days', 0) or 0)
    post_action = getattr(policy, 'Post_Action', 'archive_read_only') or 'archive_read_only'

    stages = [
        {'step': 'active', 'label': f'Active (0-{period} {unit})', 'status': 'active'},
    ]
    if post_action == 'archive_read_only':
        if keep_backup and backup_days > 0:
            stages.append({'step': 'archive', 'label': f'Archive ({backup_days} Days)', 'status': 'archive'})
        else:
            stages.append({'step': 'archive', 'label': 'Archive (Read-Only)', 'status': 'archive'})
        stages.append({'step': 'final', 'label': 'Delete (Permanent)', 'status': 'final'})
    elif post_action == 'anonymize_pii':
        if keep_backup and backup_days > 0:
            stages.append({'step': 'backup', 'label': f'Backup ({backup_days} Days)', 'status': 'archive'})
        stages.append({'step': 'final', 'label': 'Anonymize (Mask PII)', 'status': 'final'})
    elif post_action == 'export_and_delete':
        if keep_backup and backup_days > 0:
            stages.append({'step': 'export', 'label': f'Export & Backup ({backup_days} Days)', 'status': 'archive'})
        else:
            stages.append({'step': 'export', 'label': 'Export Snapshot', 'status': 'archive'})
        stages.append({'step': 'final', 'label': 'Delete (Permanent)', 'status': 'final'})
    else:
        if keep_backup and backup_days > 0:
            stages.append({'step': 'backup', 'label': f'Short-Term Backup ({backup_days} Days)', 'status': 'archive'})
        stages.append({'step': 'final', 'label': 'Delete (Permanent)', 'status': 'final'})
    return stages


class DataRetentionPolicyAuditLogSerializer(serializers.ModelSerializer):
    Changed_By_Name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = DataRetentionPolicyAuditLog
        fields = '__all__'

    def get_Changed_By_Name(self, obj):
        if obj.Changed_By:
            return getattr(obj.Changed_By, 'username', None) or getattr(obj.Changed_By, 'email', None) or str(obj.Changed_By_id)
        return 'System'


class DataRetentionPolicySerializer(serializers.ModelSerializer):
    Retention_Display = serializers.SerializerMethodField(read_only=True)
    Module_Data_Type = serializers.SerializerMethodField(read_only=True)
    Post_Action_Label = serializers.SerializerMethodField(read_only=True)
    Policy_Lifecycle = serializers.SerializerMethodField(read_only=True)
    Scope = serializers.SerializerMethodField(read_only=True)
    Is_Override = serializers.SerializerMethodField(read_only=True)
    Created_By_Name = serializers.SerializerMethodField(read_only=True)
    Updated_By_Name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = DataRetentionPolicy
        fields = '__all__'

    def to_internal_value(self, data):
        if hasattr(data, 'dict'):
            data = data.dict()
        elif hasattr(data, 'copy'):
            data = data.copy()

        if 'Module' in data and not data.get('Module_Name'):
            data['Module_Name'] = data.get('Module')
        if 'Scope' in data and 'Scope_Items' not in data:
            raw_scope = data.get('Scope')
            if isinstance(raw_scope, list):
                data['Scope_Items'] = raw_scope
        if 'Retention_Unit' in data:
            data['Retention_Unit'] = _normalize_retention_unit(data.get('Retention_Unit'))
        if 'Post_Action' in data:
            data['Post_Action'] = _normalize_post_action(data.get('Post_Action'))

        return super().to_internal_value(data)

    def validate(self, attrs):
        policy_name = attrs.get('Policy_Name', getattr(self.instance, 'Policy_Name', None))
        tenant_id = attrs.get('Tenant_Id', getattr(self.instance, 'Tenant_Id', None))
        if policy_name:
            dup_qs = DataRetentionPolicy.objects.filter(
                Policy_Name__iexact=str(policy_name).strip(),
                Is_Deleted=False,
            )
            if tenant_id is None:
                dup_qs = dup_qs.filter(Tenant_Id__isnull=True)
            else:
                dup_qs = dup_qs.filter(Tenant_Id=tenant_id)
            if self.instance and self.instance.pk:
                dup_qs = dup_qs.exclude(pk=self.instance.pk)
            if dup_qs.exists():
                raise serializers.ValidationError({'Policy_Name': f"Retention policy '{policy_name}' already exists in this scope."})
        return attrs

    def get_Retention_Display(self, obj):
        return f"{obj.Retention_Period} {obj.Retention_Unit}"

    def get_Module_Data_Type(self, obj):
        return f"{obj.Module_Name} / {obj.Data_Type}"

    def get_Post_Action_Label(self, obj):
        return POST_ACTION_LABELS.get(obj.Post_Action, obj.Post_Action)

    def get_Policy_Lifecycle(self, obj):
        return build_policy_lifecycle(obj)

    def get_Scope(self, obj):
        return 'Tenant' if obj.Tenant_Id is not None else 'Global'

    def get_Is_Override(self, obj):
        return bool(obj.Parent_Policy_id)

    def get_Created_By_Name(self, obj):
        if obj.Created_By:
            return getattr(obj.Created_By, 'username', None) or getattr(obj.Created_By, 'email', None)
        return None

    def get_Updated_By_Name(self, obj):
        if obj.Updated_By:
            return getattr(obj.Updated_By, 'username', None) or getattr(obj.Updated_By, 'email', None)
        return None


class DataRetentionPolicySerializers(DataRetentionPolicySerializer):
    Audit_Logs = serializers.SerializerMethodField(read_only=True)

    class Meta(DataRetentionPolicySerializer.Meta):
        fields = '__all__'
        depth = 1

    def get_Audit_Logs(self, obj):
        return DataRetentionPolicyAuditLogSerializer(
            obj.audit_logs.all()[:20],
            many=True,
        ).data




class SuperAdminMenuSerializer(serializers.ModelSerializer):
    parent_name = serializers.SerializerMethodField()

    class Meta:
        model = SuperAdminMenu
        fields = [
            'id', 'name', 'code', 'parent', 'parent_name', 'menu_type',
            'icon', 'route', 'display_order', 'description', 'is_active',
            'created_at', 'updated_at',
        ]
        extra_kwargs = {
            'code': {'required': False, 'allow_blank': True},
        }

    def get_parent_name(self, obj):
        return obj.parent.name if obj.parent else None

    def validate(self, attrs):
        instance = getattr(self, 'instance', None)
        menu_type = attrs.get('menu_type', getattr(instance, 'menu_type', None))
        parent = attrs.get('parent', getattr(instance, 'parent', None))

        if menu_type == 'module' and parent is not None:
            raise serializers.ValidationError({'parent': 'Top-level Module cannot have a parent menu.'})
        if menu_type == 'submodule':
            if parent is None:
                raise serializers.ValidationError({'parent': 'Sub Module must have a parent Module.'})
            if parent.menu_type != 'module':
                raise serializers.ValidationError({'parent': 'Sub Module parent must be a Module.'})
        if menu_type == 'form':
            if parent is None:
                raise serializers.ValidationError({'parent': 'Form must have a parent Module or Sub Module.'})
            if parent.menu_type not in ('module', 'submodule'):
                raise serializers.ValidationError({'parent': 'Form parent must be a Module or Sub Module.'})
        if instance and parent and parent.id == instance.id:
            raise serializers.ValidationError({'parent': 'A menu node cannot be its own parent.'})
        return attrs


class SuperAdminRoleSerializer(serializers.ModelSerializer):
    permission_codes = serializers.SerializerMethodField()

    class Meta:
        model = SuperAdminRole
        fields = [
            'id', 'name', 'code', 'description', 'is_active',
            'permission_codes', 'created_at', 'updated_at',
        ]
        extra_kwargs = {
            'code': {'required': False, 'allow_blank': True},
        }

    def get_permission_codes(self, obj):
        rp = getattr(obj, 'permissions', None)
        return rp.permission_codes if rp else []


class SuperAdminRolePermissionSerializer(serializers.ModelSerializer):
    role_name = serializers.SerializerMethodField()
    role_code = serializers.SerializerMethodField()

    class Meta:
        model = SuperAdminRolePermission
        fields = ['id', 'role', 'role_name', 'role_code', 'permission_codes', 'created_at', 'updated_at']

    def get_role_name(self, obj):
        return obj.role.name if obj.role else None

    def get_role_code(self, obj):
        return obj.role.code if obj.role else None





