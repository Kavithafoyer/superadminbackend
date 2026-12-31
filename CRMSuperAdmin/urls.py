from CRMSuperAdmin.purchase_invoice_delivery import (
    confirm_local_invoice_test_payment, purchase_invoice_checkout,
    purchase_invoice_payment_webhook, start_purchase_invoice_checkout,
)
from CRMSuperAdmin.extension_invoice_delivery import (
    confirm_local_extension_test_payment, extension_invoice_checkout,
    extension_invoice_payment_webhook, start_extension_invoice_checkout,
)

from django.urls import path
from CRMSuperAdmin.quick_email import CustomerQuickEmail, SetupQuickEmailTemplates
from CRMSuperAdmin.views import *
from .customer_tickets import ProductPurchasedCustomersAPI, TicketActions, TicketTenants
from .request_billing import RequestPaymentUpdateAPI, RequestRazorpayFeeMailAPI
from partner.views import PartnerMailConfigurationCRUD

from .revenue_reports import RevenueReportsDashboardAPI, RevenueReportsBreakdownAPI

from .revenue_export import RevenueReportsExportAPI

from .revenue_filters import RevenueReportsFiltersAPI

urlpatterns=[
    path('TicketTenants/', TicketTenants.as_view()),
    path('TicketProductCustomers/', ProductPurchasedCustomersAPI.as_view(), name='ticket-product-customers'),
    path('CustomerTickets/', TicketActions.as_view()),
    path('RevenueReportsFiltersAPI/', RevenueReportsFiltersAPI.as_view(), name='revenue-reports-filters'),
    path('RevenueReportsExportAPI/', RevenueReportsExportAPI.as_view(), name='revenue-reports-export'),
    path('RevenueReportsDashboardAPI/', RevenueReportsDashboardAPI.as_view(), name='revenue-reports-dashboard'),
    path('RevenueReportsBreakdownAPI/', RevenueReportsBreakdownAPI.as_view(), name='revenue-reports-breakdown'),

path('CancelPlanPost/',CancelPlanPost.as_view()),

path('CancelPlanCRUD/',CancelPlanCRUD.as_view()),


path('CancelPlanlist/',CancelPlanlist.as_view()),

path('CancelPlanfilter/',CancelPlanfilter.as_view()),

path('CancelPlansesearch/',CancelPlansesearch.as_view()),

# Websit Visitors

path('WebsiteVistorsCRUD/',WebsiteVistorsCRUD.as_view()),

path('WebsiteVistorlist/',WebsiteVistorlist.as_view()),


path('Additionalstoragerequest/',AdditionalstoragerequestCRUD.as_view()),

path('Additionalstoragerequestlist/',Additionalstoragerequestlist.as_view()),

path('Additionalstoragerequestfilter/',Additionalstoragerequestfilter.as_view()),

path('Additionalstoragerequestsearch/',Additionalstoragerequestsearch.as_view()),

path('Paymentdetails/', PaymentdetailsCRUD.as_view()),

path('PaymentsAdditional/', PaymentsAdditional.as_view()),

path('Addsubscriptionrequest/',AddsubscriptionrequestCRUD.as_view()),

path('Addsubscriptionrequestlist/',Addsubscriptionrequestlist.as_view()),

path('Addsubscriptionrequestfilter/',Addsubscriptionrequestfilter.as_view()),

path('Addsubscriptionrequestsearch/',Addsubscriptionrequestsearch.as_view()),

path('Invoice/', InvoiceCRUD.as_view()),

path('Invoicemylist/', Invoicemylist.as_view()),


path('InvoiceDetailsAdditional/', InvoiceDetailsAdditional.as_view()),

path('storagemaster/', storagemasterCRUD.as_view()),

path('storagemastermylist/', storagemastermylist.as_view()),


path('storagemasterlist/', storagemasterlist.as_view()),

path('Storagemasterfilter/', Storagemasterfilter.as_view()),

path('Storagemastersearch/', Storagemastersearch.as_view()),


path('subscription/', subscriptionCRUD.as_view()),

path('subscriptionlist/', subscriptionlist.as_view()),

path('subscriptionmylist/', subscriptionmylist.as_view()),


path('subscriptionarchive/', subscriptionarchive.as_view()),

path('subscriptionfilter/', subscriptionfilter.as_view()),

path('subscriptionsearch/', subscriptionsearch.as_view()),


    path('planmylist/', planmylist.as_view()),

    path('planfilter/', planfilter.as_view()),

path('Paymentmylist/', Paymentmylist.as_view()),

path('InvoiceFullList/', InvoiceFullList.as_view()),

path('AddonsFullList/', AddonsFullList.as_view()),

path('planlist/', planlist.as_view()),

path('planarchive/', planarchive.as_view()),


path('plansearch/', plansearch.as_view()),

path('AddonLookups/', AddonLookupsAPIView.as_view()),

path('Addon/', AddonCRUD.as_view()),

path('AddonCRUDPost/', AddonCRUDPost.as_view()),

path('AddonAdditional/', AddonAdditional.as_view()),

path('Addonsmylist/', Addonsmylist.as_view()),

path('SubscriptionsFullList/', SubscriptionsFullList.as_view()),

path('StorageFullList/', StorageFullList.as_view()),

path('PaymentsFullList/', PaymentsFullList.as_view()),

path('Additionallicenserequest/',AdditionallicenserequestCRUD.as_view()),

path('Additionallicenserequestlist/',Additionallicenserequestlist.as_view()),

path('Additionallicenserequestfilter/',Additionallicenserequestfilter.as_view()),

path('Additionallicenserequestsearch/',Additionallicenserequestsearch.as_view()),

path('AdditionalstoragerequestCRUDPost/',AdditionalstoragerequestCRUDPost.as_view()),

path('AdditionallicenserequestPOST/',AdditionallicenserequestPOST.as_view()),

path('renewalCRUDPost/',renewalCRUDPost.as_view()),

path('renewalCRUD/',renewalCRUD.as_view()),

path('renewallistwithoutpagination/',renewallistwithoutpagination.as_view()),

path('AddsubscriptionrequestCRUDPost/',AddsubscriptionrequestCRUDPost.as_view()),

path('renewallist/',renewallist.as_view()),

path('renewalfilter/',renewalfilter.as_view()),

path('renewalsearch/',renewalsearch.as_view()),

#Created by Kavitha on 25.03.2026
path('AccountCRUD/',AccountCRUD.as_view()),

path('AccountAdditional/',AccountAdditional.as_view()),

path('AccountFullList/',AccountFullList.as_view()),

path('AccountGeoLocation/',AccountGeoLocation.as_view()),

path('AccountLocationByValue/',AccountLocationByValue.as_view()),

path('AccountMyAdditional/',AccountMyAdditional.as_view()),

path('AccountSearch/',AccountSearch.as_view()),

path('AccountFilter/',AccountFilter.as_view()),

# Account CSV Export API (supports filtering by product, status, search, and selected IDs)
path('AccountExportAPI/', AccountExportAPI.as_view()),

# Customer KPI & Metrics Analytics API (calculates live total, active, expiring, overdue, ARR & product adoption)
path('CustomerKpiAnalyticsAPI/', CustomerKpiAnalyticsAPI.as_view()),
path('AccountLookups/', AccountLookupsAPI.as_view(), name='account-lookups'),

##Dashboard API
path('RevenueDashboardAPI/',RevenueDashboardAPI.as_view()),

path('SubscriptionAnalyticsAPI/',SubscriptionAnalyticsAPI.as_view()),

path('SubscriptionInsightsAPI/',SubscriptionInsightsAPI.as_view()),

path('InstanceAnalyticsAPI/',InstanceAnalyticsAPI.as_view()),

path('UsageAnalyticsAPI/',UsageAnalyticsAPI.as_view()),

path('TrackEventAPI/',TrackEventAPI.as_view()),

path('AccountNotesCRUD/',AccountNotesCRUD.as_view()),

path('AccountNotesAdditional/',AccountNotesAdditional.as_view()),

path('AccountNotesSearch/',AccountNotesSearch.as_view()),

path('AccountNotesFilter/',AccountNotesFilter.as_view()),

path('CustomerQuickEmail/templates/', SetupQuickEmailTemplates.as_view(), name='setup-quick-email-templates'),
path('CustomerQuickEmail/', CustomerQuickEmail.as_view(), name='customer-quick-email'),
path('AccountMailMasterCRUD/',AccountMailMasterCRUD.as_view()),

path('UserMailConfigurationCRUD/',UserMailConfigurationCRUD.as_view()),

path('AccountMailMasterListAdditional/',AccountMailMasterListAdditional.as_view()),

path('UserMailConfigurationCRUD/',UserMailConfigurationCRUD.as_view()),

path('AccountMeetingCRUD/',AccountMeetingCRUD.as_view()),

path('AccountMeetingAdditional/',AccountMeetingAdditional.as_view()),

path('AccountMeetingSearch/',AccountMeetingSearch.as_view()),

path('AccountMeetingFilter/',AccountMeetingFilter.as_view()),

path('AccountMeetingFullList/',AccountMeetingFullList.as_view()),

path('HistoryAccountMeetingFilter/',HistoryAccountMeetingFilter.as_view()),

path('HistoryAccountNotesFilter/',HistoryAccountNotesFilter.as_view()),

path('HistoryAccountMailFilter/',HistoryAccountMailFilter.as_view()),

path('AddonMailSending/',AddonMailSending.as_view()),

path('UserFilesandUrlsCRUD/',UserFilesandUrlsCRUD.as_view()),

##plan UI endpoints

path('AddonListAPI/',AddonListAPI.as_view()),

path('ProductDropdownAPI/',ProductDropdownAPI.as_view()),
path('ActiveProducts/',ProductDropdownAPI.as_view()),

path('planCRUD/',planCRUD.as_view()),
path('PlanFilter/', PlanMasterFilterAPI.as_view()),
path('PlanComparisonMatrix/', PlanComparisonMatrixAPI.as_view()),
path('PlanComparisonExport/', PlanComparisonExportAPI.as_view()),
path('PlanPublish/', PlanPublishAPI.as_view()),

path('PlanFeatures/',PlanFeatures.as_view()),

# path('ModuleMasterCRUD/',ModuleMasterCRUD.as_view()), # Registered below under Module Master with name='module-master-crud'

path('MenuFeatures/',MenuFeatures.as_view()),

path('QuotationMailSending/',QuotationMailSending.as_view()),

path('AdditionalUserMasterCRUD/',AdditionalUserMasterCRUD.as_view()),

path('AdditionalUserMasterList/',AdditionalUserMasterList.as_view()),

path('AdditionalUserMasterSearch/',AdditionalUserMasterSearch.as_view()),

path('AdditionalUserMasterFilter/',AdditionalUserMasterFilter.as_view()),

path('AdditionalUserupdate/',AdditionalUserupdate.as_view()),

path('AdditionalStorageUpdate/',AdditionalStorageUpdate.as_view()),

path('AdditionalAddonUpdate/',AdditionalAddonUpdate.as_view()),

##new path for payment (razor pay)
path('CRMRazorpayFeeMail/',CRMRazorpayFeeMail.as_view()),

path('RazorpayWebhookCRM/',RazorpayWebhookCRM.as_view()),
path('RenewalPaymentUpdate/',RenewalPaymentUpdateAPI.as_view()),
path('RequestRazorpayFeeMail/', RequestRazorpayFeeMailAPI.as_view(), name='request-razorpay-fee-mail'),
path('RequestPaymentUpdate/', RequestPaymentUpdateAPI.as_view(), name='request-payment-update'),

path('UserActivityCRUD/',UserActivityCRUD.as_view()),

##renewal automation
path('ScheduleSubscriptionRenewal/',ScheduleSubscriptionRenewal.as_view()),
##Notification
path('UserNotificationSearch/',UserNotificationSearch.as_view()),

path('UserNotificationAdditional/',UserNotificationAdditional.as_view()),

path('UserNotificationwithoutpagination/',UserNotificationwithoutpagination.as_view()),

path('UserNotificationCRUD/',UserNotificationCRUD.as_view()),

path('UserNotificationFilter/',UserNotificationFilter.as_view()),
##account overview
path('AccountActivitiesClosed/',AccountActivitiesClosed.as_view()),

path('AccountActivitiesFilter/',AccountActivitiesFilter.as_view()),

path('AccountActivitiesSearch/',AccountActivitiesSearch.as_view()),

path('AccountActivitiesMyAdditional/',AccountActivitiesMyAdditional.as_view()),

path('AccountActivitiesmyList/',AccountActivitiesmyList.as_view()),

path('AccountClosedActivitiesSearch/',AccountClosedActivitiesSearch.as_view()),

path('AccountActivitiesCRUD/',AccountActivitiesCRUD.as_view()),

path('AccountHistorycrud/',AccountHistorycrud.as_view()),

path('AccountHistorylist/',AccountHistorylist.as_view()),

path('AccountHistoryfilter/',AccountHistoryfilter.as_view()),

path('InboxEmailCRUD/',InboxEmailCRUD.as_view()),

path('InboxEmailAccountList/',InboxEmailAccountList.as_view()),

path('RequestOTP/',RequestOTP.as_view()),

path('VerifyOTP/',VerifyOTP.as_view()),

##Analytics Dashboard endpoint

path('PaymentDashboardAnalytics/',PaymentDashboardAnalytics.as_view()),

path('RenewalDashboardAnalytics/',RenewalDashboardAnalytics.as_view()),

path('RenewalFunnelAnalytics/',RenewalFunnelAnalytics.as_view()),

path('CancellationOverviewAnalytics/',CancellationOverviewAnalytics.as_view()),

path('PlanAdoptionDashboardAnalytics/',PlanAdoptionDashboardAnalytics.as_view()),

path('TopPlansDistributionAnalytics/',TopPlansDistributionAnalytics.as_view()),

path('RevenueForecastDashboard/',RevenueForecastDashboard.as_view()),

path('RequestOperationsDashboard/',RequestOperationsDashboard.as_view()),

##ticket and task management
path('Nonproject_TaskManagementCRUD/', Nonproject_TaskManagementCRUD.as_view()),

path('Nonproject_TaskManagementAssignedToList/', Nonproject_TaskManagementAssignedToList.as_view()),

path('Nonproject_TaskManagementCreatedByList/', Nonproject_TaskManagementCreatedByList.as_view()),

path('Nonproject_TaskManagement_AssignedToSearch/', Nonproject_TaskManagement_AssignedToSearch.as_view()),

path('Nonproject_TaskManagement_CreatedBySearch/', Nonproject_TaskManagement_CreatedBySearch.as_view()),

path('Nonproject_TaskManagement_FilterAssignedTo/', Nonproject_TaskManagement_FilterAssignedTo.as_view()),

path('Nonproject_TaskManagement_FilterCreatedBy/', Nonproject_TaskManagement_FilterCreatedBy.as_view()),

path('Nonproject_TaskManagementAdditional/', Nonproject_TaskManagementAdditional.as_view()),

path('TicketManagementCRUD/', TicketManagementCRUD.as_view()),

path('TicketManagementAssignedToList/', TicketManagementAssignedToList.as_view()),

path('TicketManagementCreatedByList/', TicketManagementCreatedByList.as_view()),

path('TicketManagementCreatedBySearch/', TicketManagementCreatedBySearch.as_view()),

path('TicketManagementAssignedToSearch/', TicketManagementAssignedToSearch.as_view()),

path('TicketManagementCreatedByFilter/', TicketManagementCreatedByFilter.as_view()),

path('TicketManagementAssignedToFilter/', TicketManagementAssignedToFilter.as_view()),

#CEO Dashboard (Ticket Management)

path('CEO_DashboardCards_TKM/', CEO_DashboardCards_TKM.as_view()),

path('CEO_BugTrend_TKM/', CEO_BugTrend_TKM.as_view()),

path('CEO_BugsByPriority_TKM/', CEO_BugsByPriority_TKM.as_view()),

path('CEO_BugsByModule_TKM/', CEO_BugsByModule_TKM.as_view()),

path('CEO_TopAssignees_TKM/', CEO_TopAssignees_TKM.as_view()),

path('CEO_SLATrend_TKM/', CEO_SLATrend_TKM.as_view()),

path('CEO_RecentCriticalBugs_TKM/', CEO_RecentCriticalBugs_TKM.as_view()),

path('CEO_TicketSourceCount_TKM/', CEO_TicketSourceCount_TKM.as_view()),

# Support Performance
path('SupportPerformanceDashboardAPI/', SupportPerformanceDashboardAPI.as_view(), name='support-performance-dashboard'),
path('SupportPerformanceFiltersAPI/', SupportPerformanceFiltersAPI.as_view(), name='support-performance-filters'),
path('SupportPerformanceExportAPI/', SupportPerformanceExportAPI.as_view(), name='support-performance-export'),

# Customer Support Dashboard
path('CustomerSupportDashboard/', CustomerSupportDashboard.as_view(), name='customer-support-dashboard'),
path('CustomerSupportTicketList/', CustomerSupportTicketList.as_view(), name='customer-support-ticket-list'),

# Partner Support Dashboard
path('PartnerSupportDashboard/', PartnerSupportDashboard.as_view(), name='partner-support-dashboard'),
path('PartnerSupportTicketList/', PartnerSupportTicketList.as_view(), name='partner-support-ticket-list'),

path('Developer_DashboardCards_TKM/', Developer_DashboardCards_TKM.as_view()),

path('Developer_TicketsByStatus_TKM/', Developer_TicketsByStatus_TKM.as_view()),

path('Developer_FixRateVsIncomingTickets_TKM/', Developer_FixRateVsIncomingTickets_TKM.as_view()),

path('Developer_ResolutionTrend_TKM/', Developer_ResolutionTrend_TKM.as_view()),

path('Developer_CriticalVsHighTrend_TKM/', Developer_CriticalVsHighTrend_TKM.as_view()),

path('Developer_PriorityAvgResolutionTrend_TKM/', Developer_PriorityAvgResolutionTrend_TKM.as_view()),

path('Developer_TodaysTickets_TKM/', Developer_TodaysTickets_TKM.as_view()),

path('Developer_TimeSpentByPriority_TKM/', Developer_TimeSpentByPriority_TKM.as_view()),

path('Developer_EstimationVsActualByTickets_TKM/', Developer_EstimationVsActualByTickets_TKM.as_view()),

path('Creator_MonthlyTicketInsights_TKM/', Creator_MonthlyTicketInsights_TKM.as_view()),

path('Creator_HighWaitingTickets_TKM/', Creator_HighWaitingTickets_TKM.as_view()),

##Useradmin related endpoints

path('GeneratePerformanceInvoice/',GeneratePerformanceInvoice.as_view()),

path('PerformanceInvoiceDetails/',PerformanceInvoiceDetails.as_view()),

path('RenewalStatusAPI/',RenewalStatusAPI.as_view()),


path('AdditionalStorageRequestlistCusWise',AdditionalStorageRequestlistCusWise.as_view()),
path('AdditionalLicenseRequestlistCusWise',AdditionalLicenseRequestlistCusWise.as_view()),
path('AdditionalSubscriptionRequestlistCusWise',AdditionalSubscriptionRequestlistCusWise.as_view()),
path('RenewalRequestlistCusWise',RenewalRequestlistCusWise.as_view()),
path('GeneratePaymentBill/',GeneratePaymentBill.as_view()),
path('PlanModuleFeatures/',PlanModuleFeatures.as_view()),

path('PlanMenuTreeAPIView/',PlanMenuTreeAPIView.as_view()),
path('CreatePegattoSubdomainAPIView/',CreatePegattoSubdomainAPIView.as_view()),

# Product Master
path('ProductMasterCRUD/', ProductMasterCRUD.as_view()),
path('ProductMasterListWithoutPagination/', ProductMasterListWithoutPagination.as_view()),
path('ProductMasterList/', ProductMasterListAPI.as_view()),
path('ProductMasterLookups/', ProductMasterLookupsAPIView.as_view()),
path('StatusLookup/', StatusLookupAPIView.as_view(), name='status-lookup'),
path('ModuleMasterLookups/', ModuleMasterLookupsAPIView.as_view(), name='module-master-lookups'),
path('ProductEditionLookups/', ProductEditionLookupsAPIView.as_view(), name='product-edition-lookups'),
path('PlanLookups/', PlanLookupsAPIView.as_view(), name='plan-lookups'),
path('ProductPlanEditionListWithoutPagination/', ProductPlanEditionListWithoutPagination.as_view(), name='product-plan-edition-list-without-pagination'),
path('CustomerProductListWithoutPagination/', CustomerProductListWithoutPagination.as_view(), name='customer-product-list-without-pagination'),
path('PlanAddonsModulesFeaturesWithoutPagination/', PlanAddonsModulesFeaturesWithoutPagination.as_view(), name='plan-addons-modules-features-without-pagination'),
path('ProductMasterFilter/', ProductMasterFilterAPI.as_view()),
path('ProductMasterExport/', ProductMasterExportAPI.as_view()),

# Document Master
path('DocumentMasterCRUD/', DocumentMasterCRUD.as_view()),
path('DocumentMasterList/', DocumentMasterList.as_view()),
path('DocumentMasterFilter/', DocumentMasterFilter.as_view()),
path('DocumentMasterWithoutPagination/', DocumentMasterWithoutPagination.as_view()),

# Audit History
path('AuditHistoryList/', AuditHistoryList.as_view()),
path('AuditHistoryFilter/', AuditHistoryFilter.as_view()),
path('AuditHistoryDetails/', AuditHistoryDetails.as_view()),

# Customer Overview Analytics & KPIs
path('CustomerOverviewAnalytics/', CustomerOverviewAnalyticsAPI.as_view()),
path('CustomerUsageHealthAnalytics/', CustomerUsageHealthAnalyticsAPI.as_view(), name='customer-usage-health-analytics'),

# SuperAdmin Dashboard APIs (Business Overview, System Health & Product-wise Performance)
path('BusinessOverviewDashboardAPI/', BusinessOverviewDashboardAPI.as_view(), name='business-overview-dashboard'),
path('SystemHealthAPI/', SystemHealthAPI.as_view(), name='system-health-api'),
path('ProductPerformanceDashboardAPI/', ProductPerformanceDashboardAPI.as_view(), name='product-performance-dashboard'),
path('CustomerKpiDashboardAPI/', CustomerKpiDashboardAPI.as_view(), name='customer-kpi-dashboard'),
path('PartnerKpiDashboardAPI/', PartnerKpiDashboardAPI.as_view(), name='partner-kpi-dashboard'),
path('RevenueSubscriptionAnalyticsDashboardAPI/', RevenueSubscriptionAnalyticsDashboardAPI.as_view(), name='revenue-subscription-analytics-dashboard'),
path('SystemHealthAlertsDashboardAPI/', SystemHealthAlertsDashboardAPI.as_view(), name='system-health-alerts-dashboard'),




# Add ons :-

path('AddonCategoryCRUD/',AddonCategoryCRUD.as_view()),
path('AddonCategoryListwithPagination/',AddonCategoryListwithPagination.as_view()),
path('AddonCategorySearch/',AddonCategorySearch.as_view()),
path('AddonCategorylistwithoutpaginaton/',AddonCategorylistwithoutpaginaton.as_view()),
path('AddonCategoryFilter/',AddonCategoryFilter.as_view()),

path('AddonCategoryCards/',AddonCategoryCards.as_view()),
path('AddonMasterCards/',AddonMasterCards.as_view()),


path('AddonProductCompatibilityCRUD/',AddonProductCompatibilityCRUD.as_view()),
path('AddonProductCompatibilityListwithPagination/',AddonProductCompatibilityListwithPagination.as_view()),
path('AddonProductCompatibilitySearch/',AddonProductCompatibilitySearch.as_view()),
path('AddonProductCompatibilitylistwithoutpaginaton/',AddonProductCompatibilitylistwithoutpaginaton.as_view()),
path('AddonProductCompatibilityFilter/',AddonProductCompatibilityFilter.as_view()),


path('AddonPriceTemplateCRUD/',AddonPriceTemplateCRUD.as_view()),
path('AddonPriceTemplateListwithPagination/',AddonPriceTemplateListwithPagination.as_view()),
path('AddonPriceTemplateSearch/',AddonPriceTemplateSearch.as_view()),
path('AddonPriceTemplatelistwithoutpaginaton/',AddonPriceTemplatelistwithoutpaginaton.as_view()),
path('AddonPriceTemplateFilter/',AddonPriceTemplateFilter.as_view()),
path('AddonPriceTemplateKPI/',AddonPriceTemplateKPIAPI.as_view()),
path('AddonPriceTemplateExport/',AddonPriceTemplateExportAPI.as_view()),
path('AddonPriceTemplateExportAPI/',AddonPriceTemplateExportAPI.as_view()),


path('AddonPricingCRUD/',AddonPricingCRUD.as_view()),
path('AddonPricingListwithPagination/',AddonPricingListwithPagination.as_view()),
path('AddonPricingSearch/',AddonPricingSearch.as_view()),
path('AddonPricinglistwithoutpaginaton/',AddonPricinglistwithoutpaginaton.as_view()),
path('AddonPricingFilter/',AddonPricingFilter.as_view()),
path('AddonPricingKPI/',AddonPricingKPIAPI.as_view()),
path('AddonPricingExport/',AddonPricingExportAPI.as_view()),
path('AddonPricingExportAPI/',AddonPricingExportAPI.as_view()),


path('AddonTieredPricingCRUD/',AddonTieredPricingCRUD.as_view()),
path('AddonTieredPricingListwithPagination/',AddonTieredPricingListwithPagination.as_view()),
path('AddonTieredPricinglistwithoutpaginaton/',AddonTieredPricinglistwithoutpaginaton.as_view()),
path('AddonTieredPricingFilter/',AddonTieredPricingFilter.as_view()),
path('AddonTieredPricingSearch/',AddonTieredPricingSearch.as_view()),
path('AddonTieredPricingKPI/',AddonTieredPricingKPIAPI.as_view()),
path('AddonTieredPricingExport/',AddonTieredPricingExportAPI.as_view()),


path('AddonDiscountCouponOptions/', AddonDiscountCouponOptions.as_view()),
path('AddonDiscountCouponCRUD/',AddonDiscountCouponCRUD.as_view()),
path('AddonDiscountCouponListwithPagination/',AddonDiscountCouponListwithPagination.as_view()),
path('AddonDiscountCouponlistwithoutpaginaton/',AddonDiscountCouponlistwithoutpaginaton.as_view()),
path('AddonDiscountCouponFilter/',AddonDiscountCouponFilter.as_view()),
path('AddonDiscountCouponSearch/',AddonDiscountCouponSearch.as_view()),
path('AddonDiscountCouponKPI/',AddonDiscountCouponKPIAPI.as_view()),
path('AddonDiscountCouponExport/',AddonDiscountCouponExportAPI.as_view()),


path('AddonPriceHistoryCRUD/',AddonPriceHistoryCRUD.as_view()),
path('AddonPriceHistoryListwithPagination/',AddonPriceHistoryListwithPagination.as_view()),
path('AddonPriceHistorylistwithoutpaginaton/',AddonPriceHistorylistwithoutpaginaton.as_view()),
path('AddonPriceHistoryFilter/',AddonPriceHistoryFilter.as_view()),
path('AddonPriceHistorySearch/',AddonPriceHistorySearch.as_view()),
path('AddonPriceHistoryKPI/',AddonPriceHistoryKPIAPI.as_view()),
path('AddonPriceHistoryExport/',AddonPriceHistoryExportAPI.as_view()),










path('LeadsCRUD/', LeadsCRUD.as_view(), name='LeadsCRUD'),
path('Leads/<int:lead_id>/ScheduleDemo/', LeadScheduleDemoAPI.as_view(), name='lead-schedule-demo'),
path('Leads/<int:lead_id>/ConvertDeal/', LeadConvertDealAPI.as_view(), name='lead-convert-deal'),
path('LeadsListwithPagination/', LeadsListwithPagination.as_view(), name='LeadsListwithPagination'),
path('LeadsSearch/', LeadsSearch.as_view(), name='LeadsSearch'),
path('LeadsListWithoutPagination/', LeadsListWithoutPagination.as_view(), name='LeadsListWithoutPagination'),

path('PartnerLeadsListwithPagination/',PartnerLeadsListwithPagination.as_view(), name='PartnerLeadsListwithPagination'),
path('SuperAdminLeadsListwithPagination/',SuperAdminLeadsListwithPagination.as_view(), name='SuperAdminLeadsListwithPagination'),
path('LeadsFilter/', LeadsFilter.as_view(), name='leads-filter'),
path('LeadsKPI/', LeadsKPIAPI.as_view(), name='leads-kpi'),
path('LeadsCharts/', LeadsChartsAPI.as_view(), name='leads-charts'),
path('LeadsLookups/', LeadsLookupsAPI.as_view(), name='leads-lookups'),
path('LeadsExport/', LeadsExportAPI.as_view(), name='leads-export'),


path('DealCRUD/', DealCRUD.as_view(), name='DealCRUD'),
path('DealListWithoutPagination/', DealListWithoutPagination.as_view(), name='DealListWithoutPagination'),
path('DealListWithPagination/', DealListWithPagination.as_view(), name='DealListWithPagination'),
path('DealSearch/', DealSearch.as_view(), name='DealSearch'),
path('DealFilter/', DealFilter.as_view(), name='deal-filter'),
path('DealKPI/', DealKPIAPI.as_view(), name='deal-kpi'),
path('DealPipeline/', DealPipelineAPI.as_view(), name='deal-pipeline'),
path('DealExport/', DealExportAPI.as_view(), name='deal-export'),
path('GrowthBulkAssign/<str:resource>/', GrowthBulkAssignAPI.as_view(), name='growth-bulk-assign'),
path('PartnerDealListWithPagination/',PartnerDealListWithPagination.as_view()),


path('CustomerAccountCRUD/', CustomerAccountCRUD.as_view(), name='CustomerAccountCRUD'),
path('CustomerAccountListWithoutPagination/', CustomerAccountListWithoutPagination.as_view(), name='CustomerAccountListWithoutPagination'),
path('CustomerAccountListWithPagination/', CustomerAccountListWithPagination.as_view(), name='CustomerAccountListWithPagination'),
path('CustomerAccountSearch/', CustomerAccountSearch.as_view(), name='CustomerAccountSearch'),
path('PartnerCustomerAccountListWithPagination/',PartnerCustomerAccountListWithPagination.as_view()),

path('SuperAdminUserNotificationListt/', SuperAdminUserNotificationList.as_view(), name='superadmin-notification-list'),
path('PartnerMyNotificationList/', PartnerMyNotificationList.as_view(), name='partner-my-notification-list'),
path('PartnerTeamMemberNotificationList/', PartnerTeamMemberNotificationList.as_view(), name='partner-team-member-notification-list'),
path('PartnerAssignMailAPI/',PartnerAssignMailAPI.as_view()),
path('partner-assign-mail/',PartnerAssignMailAPI.as_view(), name='partner-assign-mail'),
path('PartnerMailConfigurationCRUD/', PartnerMailConfigurationCRUD.as_view(), name='PartnerMailConfigurationCRUD'),

# Product Category
path('ProductCategoryCRUD/', ProductCategoryCRUD.as_view(), name='product-category-crud'),
path('ProductCategoryListwithPagination/', ProductCategoryListwithPagination.as_view(), name='product-category-list-paginated'),
path('ProductCategorySearch/', ProductCategorySearch.as_view(), name='product-category-search'),
path('ProductCategorylistwithoutpaginaton/', ProductCategorylistwithoutpaginaton.as_view(), name='product-category-list-without-pagination'),
path('ProductCategoryFilter/', ProductCategoryFilter.as_view(), name='product-category-filter'),

# Product Feature
path('ProductFeatureCRUD/', ProductFeatureCRUD.as_view(), name='product-feature-crud'),
path('ProductFeatureListwithPagination/', ProductFeatureListwithPagination.as_view(), name='product-feature-list-paginated'),
path('ProductFeatureSearch/', ProductFeatureSearch.as_view(), name='product-feature-search'),
path('ProductFeaturelistwithoutpaginaton/', ProductFeaturelistwithoutpaginaton.as_view(), name='product-feature-list-without-pagination'),
path('ProductFeatureFilter/', ProductFeatureFilter.as_view(), name='product-feature-filter'),
path('ProductFeatureExport/', ProductFeatureExportAPI.as_view(), name='product-feature-export'),

# Plan Feature
path('PlanFeatureCRUD/', PlanFeatureCRUD.as_view(), name='plan-feature-crud'),
path('PlanFeatureListwithPagination/', PlanFeatureListwithPagination.as_view(), name='plan-feature-list-paginated'),
path('PlanFeatureSearch/', PlanFeatureSearch.as_view(), name='plan-feature-search'),
path('PlanFeaturelistwithoutpaginaton/', PlanFeaturelistwithoutpaginaton.as_view(), name='plan-feature-list-without-pagination'),
path('PlanFeatureFilter/', PlanFeatureFilter.as_view(), name='plan-feature-filter'),

# Plan Limit
path('PlanLimitCRUD/', PlanLimitCRUD.as_view(), name='plan-limit-crud'),
path('PlanLimitListwithPagination/', PlanLimitListwithPagination.as_view(), name='plan-limit-list-paginated'),
path('PlanLimitSearch/', PlanLimitSearch.as_view(), name='plan-limit-search'),
path('PlanLimitlistwithoutpaginaton/', PlanLimitlistwithoutpaginaton.as_view(), name='plan-limit-list-without-pagination'),
path('PlanLimitFilter/', PlanLimitFilter.as_view(), name='plan-limit-filter'),

# Product Configuration
path('ProductConfigurationCRUD/', ProductConfigurationCRUD.as_view(), name='product-configuration-crud'),
path('ProductConfigurationListwithPagination/', ProductConfigurationListwithPagination.as_view(), name='product-configuration-list-paginated'),
path('ProductConfigurationSearch/', ProductConfigurationSearch.as_view(), name='product-configuration-search'),
path('ProductConfigurationlistwithoutpaginaton/', ProductConfigurationlistwithoutpaginaton.as_view(), name='product-configuration-list-without-pagination'),
path('ProductConfigurationFilter/', ProductConfigurationFilter.as_view(), name='product-configuration-filter'),

# Module Master
path('ModuleMasterCRUD/', ModuleMasterCRUD.as_view(), name='module-master-crud'),
path('ModuleMasterListwithPagination/', ModuleMasterListwithPagination.as_view(), name='module-master-list-paginated'),
path('ModuleMasterSearch/', ModuleMasterSearch.as_view(), name='module-master-search'),
path('ModuleMasterlistwithoutpaginaton/', ModuleMasterlistwithoutpaginaton.as_view(), name='module-master-list-without-pagination'),
path('ModuleMasterFilter/', ModuleMasterFilter.as_view(), name='module-master-filter'),

# Product Edition
path('ProductEditionCRUD/', ProductEditionCRUD.as_view(), name='product-edition-crud'),
path('ProductEditionListwithPagination/', ProductEditionListwithPagination.as_view(), name='product-edition-list-paginated'),
path('ProductEditionSearch/', ProductEditionSearch.as_view(), name='product-edition-search'),
path('ProductEditionlistwithoutpaginaton/', ProductEditionlistwithoutpaginaton.as_view(), name='product-edition-list-without-pagination'),
path('Planlistwithoutpaginaton/', Planlistwithoutpaginaton.as_view(), name='plan-list-without-pagination'),
path('ProductEditionFilter/', ProductEditionFilter.as_view(), name='product-edition-filter'),

# Product Pricing
path('ProductPricingCRUD/', ProductPricingCRUD.as_view(), name='product-pricing-crud'),
path('ProductPricingFilter/', ProductPricingFilterAPI.as_view(), name='product-pricing-filter'),
path('ProductPricingKPI/', ProductPricingKPIAPI.as_view(), name='product-pricing-kpi'),
path('ProductPricingExport/', ProductPricingExportAPI.as_view(), name='product-pricing-export'),
path('ProductPriceMatrix/', ProductPriceMatrixAPI.as_view(), name='product-price-matrix'),
path('ProductPricingBulkUpdate/', ProductPricingBulkUpdateAPI.as_view(), name='product-pricing-bulk-update'),
path('ProductPricingSchedule/', ProductPricingScheduleAPI.as_view(), name='product-pricing-schedule'),
path('ProductPriceHistory/', ProductPriceHistoryAPI.as_view(), name='product-price-history'),

# License & Entitlement Management (ProductCategory pattern + KPI + Actions)
path('LicenseMasterCRUD/', LicenseMasterCRUD.as_view(), name='license-master-crud'),
path('LicenseMasterListwithPagination/', LicenseMasterListwithPagination.as_view(), name='license-master-list-paginated'),
path('LicenseMasterSearch/', LicenseMasterSearch.as_view(), name='license-master-search'),
path('LicenseMasterlistwithoutpaginaton/', LicenseMasterlistwithoutpaginaton.as_view(), name='license-master-list-without-pagination'),
path('LicenseMasterFilter/', LicenseMasterFilter.as_view(), name='license-master-filter'),
path('LicenseMasterKPI/', LicenseMasterKPIAPI.as_view(), name='license-master-kpi'),
path('LicenseAction/', LicenseActionAPI.as_view(), name='license-action'),
path('LicenseUsageCompliance/', LicenseUsageComplianceAPI.as_view(), name='license-usage-compliance'),
path('LicenseLookups/', LicenseLookupsAPI.as_view(), name='license-lookups'),
path('LicenseMasterExport/', LicenseMasterExportAPI.as_view(), name='license-master-export'),

# License Entitlements
path('LicenseEntitlementCRUD/', LicenseEntitlementCRUD.as_view(), name='license-entitlement-crud'),
path('LicenseEntitlementListwithPagination/', LicenseEntitlementListwithPagination.as_view(), name='license-entitlement-list-paginated'),
path('LicenseEntitlementSearch/', LicenseEntitlementSearch.as_view(), name='license-entitlement-search'),
path('LicenseEntitlementlistwithoutpaginaton/', LicenseEntitlementlistwithoutpaginaton.as_view(), name='license-entitlement-list-without-pagination'),
path('LicenseEntitlementFilter/', LicenseEntitlementFilter.as_view(), name='license-entitlement-filter'),
path('LicenseEntitlementKPI/', LicenseEntitlementKPIAPI.as_view(), name='license-entitlement-kpi'),

# License Assignments
path('LicenseAssignmentCRUD/', LicenseAssignmentCRUD.as_view(), name='license-assignment-crud'),
path('LicenseAssignmentListwithPagination/', LicenseAssignmentListwithPagination.as_view(), name='license-assignment-list-paginated'),
path('LicenseAssignmentSearch/', LicenseAssignmentSearch.as_view(), name='license-assignment-search'),
path('LicenseAssignmentlistwithoutpaginaton/', LicenseAssignmentlistwithoutpaginaton.as_view(), name='license-assignment-list-without-pagination'),
path('LicenseAssignmentFilter/', LicenseAssignmentFilter.as_view(), name='license-assignment-filter'),

# License Renewals
path('LicenseRenewalCRUD/', LicenseRenewalCRUD.as_view(), name='license-renewal-crud'),
path('LicenseRenewalListwithPagination/', LicenseRenewalListwithPagination.as_view(), name='license-renewal-list-paginated'),
path('LicenseRenewalSearch/', LicenseRenewalSearch.as_view(), name='license-renewal-search'),
path('LicenseRenewallistwithoutpaginaton/', LicenseRenewallistwithoutpaginaton.as_view(), name='license-renewal-list-without-pagination'),
path('LicenseRenewalFilter/', LicenseRenewalFilter.as_view(), name='license-renewal-filter'),

# Trial Configuration (Single Table - ProductCategory pattern + KPI)
path('TrialConfigurationCRUD/', TrialConfigurationCRUD.as_view(), name='trial-configuration-crud'),
path('TrialConfigurationListwithPagination/', TrialConfigurationListwithPagination.as_view(), name='trial-configuration-list-paginated'),
path('TrialConfigurationSearch/', TrialConfigurationSearch.as_view(), name='trial-configuration-search'),
path('TrialConfigurationlistwithoutpaginaton/', TrialConfigurationlistwithoutpaginaton.as_view(), name='trial-configuration-list-without-pagination'),
path('TrialConfigurationFilter/', TrialConfigurationFilter.as_view(), name='trial-configuration-filter'),
path('TrialConfigurationKPI/', TrialConfigurationKPIAPI.as_view(), name='trial-configuration-kpi'),





# Purchase & Activation (ProductCategory pattern + KPI + Tabs + Actions)
path('PurchaseActivationCRUD/', PurchaseActivationCRUD.as_view(), name='purchase-activation-crud'),
path('PurchaseActivationListwithPagination/', PurchaseActivationListwithPagination.as_view(), name='purchase-activation-list-paginated'),
path('PurchaseActivationSearch/', PurchaseActivationSearch.as_view(), name='purchase-activation-search'),
path('PurchaseActivationlistwithoutpaginaton/', PurchaseActivationlistwithoutpaginaton.as_view(), name='purchase-activation-list-without-pagination'),
path('PurchaseActivationFilter/', PurchaseActivationFilter.as_view(), name='purchase-activation-filter'),
path('PurchaseActivationKPI/', PurchaseActivationKPIAPI.as_view(), name='purchase-activation-kpi'),
path('PurchaseActivationAction/', PurchaseActivationActionAPI.as_view(), name='purchase-activation-action'),
path('PurchaseActivationTabs/', PurchaseActivationTabAPI.as_view(), name='purchase-activation-tabs'),
path('PurchaseActivationLookups/', PurchaseActivationLookupsAPI.as_view(), name='purchase-activation-lookups'),
path('PurchaseActivationExport/', PurchaseActivationExportAPI.as_view(), name='purchase-activation-export'),

# Activations Screen (ProductCategory pattern + KPI + Actions + Export)
path('ActivationRecordCRUD/', ActivationRecordCRUD.as_view(), name='activation-record-crud'),
path('ActivationRecordListwithPagination/', ActivationRecordListwithPagination.as_view(), name='activation-record-list-paginated'),
path('ActivationRecordSearch/', ActivationRecordSearch.as_view(), name='activation-record-search'),
path('ActivationRecordlistwithoutpaginaton/', ActivationRecordlistwithoutpaginaton.as_view(), name='activation-record-list-without-pagination'),
path('ActivationRecordFilter/', ActivationRecordFilter.as_view(), name='activation-record-filter'),
path('ActivationRecordKPI/', ActivationRecordKPIAPI.as_view(), name='activation-record-kpi'),
path('ActivationRecordAction/', ActivationRecordActionAPI.as_view(), name='activation-record-action'),
path('ActivationRecordExport/', ActivationRecordExportAPI.as_view(), name='activation-record-export'),

# Activation Queue Screen (ProductCategory pattern + KPI + Actions + Export)
path('ActivationQueueRequestCRUD/', ActivationQueueRequestCRUD.as_view(), name='activation-queue-crud'),
path('ActivationQueueRequestListwithPagination/', ActivationQueueRequestListwithPagination.as_view(), name='activation-queue-list-paginated'),
path('ActivationQueueRequestSearch/', ActivationQueueRequestSearch.as_view(), name='activation-queue-search'),
path('ActivationQueueRequestlistwithoutpaginaton/', ActivationQueueRequestlistwithoutpaginaton.as_view(), name='activation-queue-list-without-pagination'),
path('ActivationQueueRequestFilter/', ActivationQueueRequestFilter.as_view(), name='activation-queue-filter'),
path('ActivationQueueRequestKPI/', ActivationQueueRequestKPIAPI.as_view(), name='activation-queue-kpi'),
path('ActivationQueueAction/', ActivationQueueActionAPI.as_view(), name='activation-queue-action'),
path('ActivationQueueExport/', ActivationQueueExportAPI.as_view(), name='activation-queue-export'),

# Payment Transactions Screen (ProductCategory pattern + KPI + Actions + Export)
path('PurchasePaymentTransactionCRUD/', PurchasePaymentTransactionCRUD.as_view(), name='purchase-payment-transaction-crud'),
path('PurchasePaymentTransactionListwithPagination/', PurchasePaymentTransactionListwithPagination.as_view(), name='purchase-payment-transaction-list-paginated'),
path('PurchasePaymentTransactionSearch/', PurchasePaymentTransactionSearch.as_view(), name='purchase-payment-transaction-search'),
path('PurchasePaymentTransactionlistwithoutpaginaton/', PurchasePaymentTransactionlistwithoutpaginaton.as_view(), name='purchase-payment-transaction-list-without-pagination'),
path('PurchasePaymentTransactionFilter/', PurchasePaymentTransactionFilter.as_view(), name='purchase-payment-transaction-filter'),
path('PurchasePaymentTransactionKPI/', PurchasePaymentTransactionKPIAPI.as_view(), name='purchase-payment-transaction-kpi'),
path('PurchasePaymentTransactionAction/', PurchasePaymentTransactionActionAPI.as_view(), name='purchase-payment-transaction-action'),
path('PurchasePaymentTransactionExport/', PurchasePaymentTransactionExportAPI.as_view(), name='purchase-payment-transaction-export'),

# Invoices Screen (ProductCategory pattern + KPI + Actions + Export)
path('PurchaseInvoiceCRUD/', PurchaseInvoiceCRUD.as_view(), name='purchase-invoice-crud'),
path('PurchaseInvoiceListwithPagination/', PurchaseInvoiceListwithPagination.as_view(), name='purchase-invoice-list-paginated'),
path('PurchaseInvoiceSearch/', PurchaseInvoiceSearch.as_view(), name='purchase-invoice-search'),
path('PurchaseInvoicelistwithoutpaginaton/', PurchaseInvoicelistwithoutpaginaton.as_view(), name='purchase-invoice-list-without-pagination'),
path('PurchaseInvoiceFilter/', PurchaseInvoiceFilter.as_view(), name='purchase-invoice-filter'),
path('PurchaseInvoiceKPI/', PurchaseInvoiceKPIAPI.as_view(), name='purchase-invoice-kpi'),
path('PurchaseInvoicePay/', purchase_invoice_checkout, name='purchase-invoice-pay'),
path('PurchaseInvoicePay/test/', confirm_local_invoice_test_payment, name='purchase-invoice-pay-test'),
path('PurchaseInvoicePay/start/', start_purchase_invoice_checkout, name='purchase-invoice-pay-start'),
path('PurchaseInvoicePaymentWebhook/', purchase_invoice_payment_webhook, name='purchase-invoice-payment-webhook'),
path('PurchaseInvoiceAction/', PurchaseInvoiceActionAPI.as_view(), name='purchase-invoice-action'),
path('PurchaseInvoiceExport/', PurchaseInvoiceExportAPI.as_view(), name='purchase-invoice-export'),

# 6-Step Purchase -> Payment -> Invoice -> Queue -> Activation -> Usage Orchestrator
path('PurchaseActivationFlow/', PurchaseActivationFlowAPI.as_view(), name='purchase-activation-flow'),


path('ProductMasterdropdownlist/', ProductMasterdropdownlist.as_view(), name='product-master-dropdown-list'),

path('SubscriptionCouponCRUD/',SubscriptionCouponCRUD.as_view()),
path('SubscriptionCouponListwithPagination/',SubscriptionCouponListwithPagination.as_view()),
path('SubscriptionCouponSearch/',SubscriptionCouponSearch.as_view()),
path('SubscriptionCouponlistwithoutpaginaton/',SubscriptionCouponlistwithoutpaginaton.as_view()),
path('SubscriptionCouponFilter/',SubscriptionCouponFilter.as_view()),
path('SubscriptionCouponKPI/',SubscriptionCouponKPIAPI.as_view(), name='subscription-coupon-kpi'),
path('SubscriptionCouponExport/',SubscriptionCouponExportAPI.as_view(), name='subscription-coupon-export'),
path('SubscriptionCouponApplicable/',SubscriptionCouponApplicableAPI.as_view(), name='subscription-coupon-applicable'),
path('SubscriptionTaxResolve/',SubscriptionTaxResolveAPI.as_view(), name='subscription-tax-resolve'),

path('SubscriptionCouponRedemptionCRUD/',SubscriptionCouponRedemptionCRUD.as_view()),
path('SubscriptionCouponRedemptionListwithPagination/',SubscriptionCouponRedemptionListwithPagination.as_view()),
path('SubscriptionCouponRedemptionSearch/',SubscriptionCouponRedemptionSearch.as_view()),
path('SubscriptionCouponRedemptionlistwithoutpagination/',SubscriptionCouponRedemptionlistwithoutpagination.as_view()),
path('SubscriptionCouponRedemptionFilter/',SubscriptionCouponRedemptionFilter.as_view()),

path('SubscriptionHistoryCRUD/',SubscriptionHistoryCRUD.as_view()),
path('SubscriptionHistoryListwithPagination/',SubscriptionHistoryListwithPagination.as_view()),
path('SubscriptionHistorySearch/',SubscriptionHistorySearch.as_view()),
path('SubscriptionHistorylistwithoutpaginaton/',SubscriptionHistorylistwithoutpaginaton.as_view()),
path('SubscriptionHistoryFilter/',SubscriptionHistoryFilter.as_view()),


 path('SubscriptionActivate/', SubscriptionActivate.as_view(), name='SubscriptionActivate'),
 path('SubscriptionChangePlan/', SubscriptionChangePlan.as_view(), name='SubscriptionChangePlan'),
 path('SubscriptionCancel/', SubscriptionCancel.as_view(), name='SubscriptionCancel'),
 path('SubscriptionSuspend/', SubscriptionSuspend.as_view(), name='SubscriptionSuspend'),
 path('SubscriptionReactivate/', SubscriptionReactivate.as_view(), name='SubscriptionReactivate'),
 path('SubscriptionAutoRenewalUpdate/', SubscriptionAutoRenewalUpdate.as_view(), name='SubscriptionAutoRenewalUpdate'),
 path('SubscriptionAutoRenewUpdate/', SubscriptionAutoRenewalUpdate.as_view(), name='SubscriptionAutoRenewUpdate'),

path('TenantTrialStart/', TenantTrialStart.as_view(), name='TenantTrialStart'),
path('TenantTrialExtend/', TenantTrialExtend.as_view(), name='TenantTrialExtend'),
path('TenantTrialConvert/', TenantTrialConvert.as_view(), name='TenantTrialConvert'),
path('SubscriptionUsageOverview/', SubscriptionUsageOverview.as_view(), name='SubscriptionUsageOverview'),
path('SubscriptionLifecycleFilter/', SubscriptionLifecycleFilterAPI.as_view(), name='subscription-lifecycle-filter'),
path('SubscriptionLifecycleKPI/', SubscriptionLifecycleKPIAPI.as_view(), name='subscription-lifecycle-kpi'),
path('SubscriptionLifecycleExport/', SubscriptionLifecycleExportAPI.as_view(), name='subscription-lifecycle-export'),
path('SubscriptionLifecycleDetail/', SubscriptionLifecycleDetailAPI.as_view(), name='subscription-lifecycle-detail'),
path('SubscriptionLifecycleDetail/<int:pk>/', SubscriptionLifecycleDetailAPI.as_view(), name='subscription-lifecycle-detail-pk'),

# Renewals & Expiry Management
path('RenewalFilter/', RenewalFilterAPI.as_view(), name='renewal-filter'),
path('RenewalKPI/', RenewalKPIAPI.as_view(), name='renewal-kpi'),
path('RenewalExport/', RenewalExportAPI.as_view(), name='renewal-export'),
path('RenewalDetail/', RenewalDetailAPI.as_view(), name='renewal-detail'),
path('RenewalDetail/<int:pk>/', RenewalDetailAPI.as_view(), name='renewal-detail-pk'),
path('RenewalPreview/', RenewalPreviewAPI.as_view(), name='renewal-preview'),
path('RenewalProcess/', RenewalProcessAPI.as_view(), name='renewal-process'),
path('RenewalInitiate/', RenewalProcessAPI.as_view(), name='renewal-initiate'),
path('RenewalPaymentLink/', RenewalPaymentLinkAPI.as_view(), name='renewal-payment-link'),
path('SubscriptionGracePeriodExtend/', SubscriptionGracePeriodExtendAPI.as_view(), name='subscription-grace-extend'),
path('SubscriptionRenewalHistory/', SubscriptionRenewalHistoryAPI.as_view(), name='subscription-renewal-history'),
path('SubscriptionReminderHistory/', SubscriptionReminderHistoryAPI.as_view(), name='subscription-reminder-history'),
path('RenewalBatchProcess/', RenewalBatchProcessAPI.as_view(), name='renewal-batch-process'),
path('RenewalModifyTerms/', RenewalModifyTermsAPI.as_view(), name='renewal-modify-terms'),
path('RenewalQuoteGenerate/', RenewalQuoteGenerateAPI.as_view(), name='renewal-quote-generate'),
path('RenewalPaymentRecord/', RenewalPaymentRecordAPI.as_view(), name='renewal-payment-record'),
path('RenewalReminderSend/', RenewalReminderSendAPI.as_view(), name='renewal-reminder-send'),



path('ResourceUsageOverview/', ResourceUsageOverview.as_view(), name='ResourceUsageOverview'),
path('APIUsageOverview/', APIUsageOverview.as_view(), name='APIUsageOverview'),
path('TenantUsageOverview/', TenantUsageOverview.as_view(), name='TenantUsageOverview'),
path('ProductUsageOverview/', ProductUsageOverview.as_view(), name='ProductUsageOverview'),
path('UserActivityOverview/', UserActivityOverview.as_view(), name='UserActivityOverview'),
path('UsageOverview/', UsageOverview.as_view(), name='UsageOverview'),
path('UsageTrend/', UsageTrend.as_view(), name='UsageTrend'),
path('ProjectExtensionComponentCRUD/', ProjectExtensionComponentCRUD.as_view(), name='ProjectExtensionComponentCRUD'),
path('ProjectExtensionComponentList/', ProjectExtensionComponentList.as_view(), name='ProjectExtensionComponentList'),
path('ExtensionPurchaseRequestCRUD/', ExtensionPurchaseRequestCRUD.as_view(), name='ExtensionPurchaseRequestCRUD'),
path('ExtensionPurchaseRequestAction/', ExtensionPurchaseRequestAction.as_view(), name='ExtensionPurchaseRequestAction'),
path('ExtensionPurchaseKPI/', ExtensionPurchaseKPI.as_view(), name='ExtensionPurchaseKPI'),
path('ExtensionEntitlementStatus/', ExtensionEntitlementStatus.as_view(), name='ExtensionEntitlementStatus'),
path('ExtensionInvoiceList/', ExtensionInvoiceList.as_view(), name='ExtensionInvoiceList'),
path('ExtensionInvoicePay/', extension_invoice_checkout, name='extension-invoice-pay'),
path('ExtensionInvoicePay/test/', confirm_local_extension_test_payment, name='extension-invoice-pay-test'),
path('ExtensionInvoicePay/start/', start_extension_invoice_checkout, name='extension-invoice-pay-start'),
path('ExtensionInvoicePaymentWebhook/', extension_invoice_payment_webhook, name='extension-invoice-payment-webhook'),
path('ExtensionPaymentList/', ExtensionPaymentList.as_view(), name='ExtensionPaymentList'),
path('ExtensionActivationList/', ExtensionActivationList.as_view(), name='ExtensionActivationList'),
path('ExtensionMediaUpload/', ExtensionMediaUploadAPI.as_view(), name='ExtensionMediaUpload'),
path('ExtensionMediaDirectUploadFinish/', ExtensionMediaDirectUploadFinishAPI.as_view(), name='ExtensionMediaDirectUploadFinish'),
path('ExtensionReviewCRUD/', ExtensionReviewCRUD.as_view(), name='ExtensionReviewCRUD'),
path('ExtensionReviewHelpful/', ExtensionReviewHelpful.as_view(), name='ExtensionReviewHelpful'),

path('CustomAssetCRUD/', CustomAssetCRUD.as_view()),
path('CustomAssetSearch/', CustomAssetSearch.as_view()),
path('CustomAssetFilter/', CustomAssetFilter.as_view()),
path('CustomAssetList/', CustomAssetList.as_view()),
path('CustomAssetwithoutpagination/', CustomAssetwithoutpagination.as_view()),
path('CustomAssetCategoryCount/', CustomAssetCategoryCount.as_view()),
path('CustomAssetBulkAction/', CustomAssetBulkAction.as_view()),

path('BrandingSettingCRUD/', BrandingSettingCRUD.as_view()),
path('BrandingSettingReset/', BrandingSettingReset.as_view()),

path('AuthenticationSettingCRUD/', AuthenticationSettingCRUD.as_view()),
path('AuthenticationSettingReset/', AuthenticationSettingReset.as_view()),
path('AuthenticationSettingSearch/', AuthenticationSettingSearch.as_view()),
path('AuthenticationSettingList/', AuthenticationSettingList.as_view()),
path('AuthenticationSettingwithoutpagination/', AuthenticationSettingwithoutpagination.as_view()),

path('JobQueueCRUD/', JobQueueCRUD.as_view()),
path('JobQueueList/', JobQueueList.as_view()),
path('JobQueueAction/', JobQueueAction.as_view()),
path('JobQueueMetrics/', JobQueueMetrics.as_view()),

path('BackgroundWorkerCRUD/', BackgroundWorkerCRUD.as_view()),
path('BackgroundWorkerList/', BackgroundWorkerList.as_view()),
path('BackgroundWorkerAction/', BackgroundWorkerAction.as_view()),
path('BackgroundWorkerMetrics/', BackgroundWorkerMetrics.as_view()),

path('PermissionSetCRUD/', PermissionSetCRUD.as_view()),
path('DataAccessRestrictionCRUD/', DataAccessRestrictionCRUD.as_view()),
path('AccessControlOverview/', AccessControlOverview.as_view()),
path('AccessControlMatrix/', AccessControlMatrix.as_view()),

path('AccessProfileCRUD/', AccessProfileCRUD.as_view()),
path('AccessProfileList/', AccessProfileList.as_view()),
path('AccessProfileKPI/', AccessProfileKPI.as_view()),

path('FeatureConfigurationCRUD/', FeatureConfigurationCRUD.as_view()),
path('FeatureBusinessRuleCRUD/', FeatureBusinessRuleCRUD.as_view()),
path('FeatureConfigurationSummary/', FeatureConfigurationSummary.as_view()),

path('PlatformTenantCRUD/', PlatformTenantCRUD.as_view()),
path('PlatformTenantList/', PlatformTenantList.as_view()),
path('PlatformTenantDomainCheck/', PlatformTenantDomainCheck.as_view()),

path('AuditMonitoringOverview/', AuditMonitoringOverview.as_view()),
path('AuditLogExport/', AuditLogExport.as_view()),
path('SecurityEventAlertCRUD/', SecurityEventAlertCRUD.as_view()),
path('SecurityEventAlertAction/', SecurityEventAlertAction.as_view()),

path('GeneralSettingCRUD/', GeneralSettingCRUD.as_view()),
path('GeneralSettingsCRUD/', GeneralSettingsCRUD.as_view()),
path('TenantGeneralSettingsEffective/', TenantGeneralSettingsEffective.as_view()),
path('TenantGeneralSettingsCRUD/', TenantGeneralSettingsCRUD.as_view()),
path('GeneralSecuritySettingCRUD/', GeneralSecuritySettingCRUD.as_view()),
path('SessionAccessSettingCRUD/', SessionAccessSettingCRUD.as_view()),
path('DataProtectionSettingCRUD/', DataProtectionSettingCRUD.as_view()),
path('ComplianceSettingCRUD/', ComplianceSettingCRUD.as_view()),
path('SystemParameterCRUD/', SystemParameterCRUD.as_view()),
path('ScheduledJobCRUD/', ScheduledJobCRUD.as_view()),
path('ScheduledJobAction/', ScheduledJobAction.as_view()),
path('JobHistoryCRUD/', JobHistoryCRUD.as_view()),
path('JobHistoryAction/', JobHistoryAction.as_view()),
path('JobAlertCRUD/', JobAlertCRUD.as_view()),
path('JobAlertAction/', JobAlertAction.as_view()),
path('TenantRuntimeConfig/', TenantRuntimeConfig.as_view()),

# Global Feature Flags (ProductCategory pattern + tenant-wise targeting & evaluation)
path('GlobalFeatureFlagCRUD/', GlobalFeatureFlagCRUD.as_view(), name='global-feature-flag-crud'),
path('GlobalFeatureFlagListwithPagination/', GlobalFeatureFlagListwithPagination.as_view(), name='global-feature-flag-list-paginated'),
path('GlobalFeatureFlagSearch/', GlobalFeatureFlagSearch.as_view(), name='global-feature-flag-search'),
path('GlobalFeatureFlaglistwithoutpaginaton/', GlobalFeatureFlaglistwithoutpaginaton.as_view(), name='global-feature-flag-list-without-pagination'),
path('GlobalFeatureFlagFilter/', GlobalFeatureFlagFilter.as_view(), name='global-feature-flag-filter'),
path('GlobalFeatureFlagKPI/', GlobalFeatureFlagKPIAPI.as_view(), name='global-feature-flag-kpi'),
path('GlobalFeatureFlagLookups/', GlobalFeatureFlagLookupsAPI.as_view(), name='global-feature-flag-lookups'),
path('GlobalFeatureFlagExport/', GlobalFeatureFlagExportAPI.as_view(), name='global-feature-flag-export'),
path('GlobalFeatureFlagToggle/', GlobalFeatureFlagToggleAPI.as_view(), name='global-feature-flag-toggle'),
path('GlobalFeatureFlagTenantOverrideCRUD/', GlobalFeatureFlagTenantOverrideCRUD.as_view(), name='global-feature-flag-tenant-override-crud'),
path('GlobalFeatureFlagEvaluate/', GlobalFeatureFlagEvaluateAPI.as_view(), name='global-feature-flag-evaluate'),

# Data Retention Policies (ProductCategory pattern + tenant-wise overrides & evaluation)
path('DataRetentionPolicyCRUD/', DataRetentionPolicyCRUD.as_view(), name='data-retention-policy-crud'),
path('DataRetentionPolicyListwithPagination/', DataRetentionPolicyListwithPagination.as_view(), name='data-retention-policy-list-paginated'),
path('DataRetentionPolicySearch/', DataRetentionPolicySearch.as_view(), name='data-retention-policy-search'),
path('DataRetentionPolicylistwithoutpaginaton/', DataRetentionPolicylistwithoutpaginaton.as_view(), name='data-retention-policy-list-without-pagination'),
path('DataRetentionPolicyFilter/', DataRetentionPolicyFilter.as_view(), name='data-retention-policy-filter'),
path('DataRetentionPolicyKPI/', DataRetentionPolicyKPIAPI.as_view(), name='data-retention-policy-kpi'),
path('DataRetentionPolicyLookups/', DataRetentionPolicyLookupsAPI.as_view(), name='data-retention-policy-lookups'),
path('DataRetentionPolicyExport/', DataRetentionPolicyExportAPI.as_view(), name='data-retention-policy-export'),
path('DataRetentionPolicyToggle/', DataRetentionPolicyToggleAPI.as_view(), name='data-retention-policy-toggle'),
path('DataRetentionPolicyEvaluate/', DataRetentionPolicyEvaluateAPI.as_view(), name='data-retention-policy-evaluate'),

# Demo Requests
path('DemoRequestCRUD/', DemoRequestCRUD.as_view(), name='demo-request-crud'),
path('DemoRequestListwithPagination/', DemoRequestListwithPagination.as_view(), name='demo-request-list-paginated'),
path('DemoRequestListWithoutPagination/', DemoRequestListWithoutPagination.as_view(), name='demo-request-list-without-pagination'),
path('DemoRequestSearch/', DemoRequestSearch.as_view(), name='demo-request-search'),
path('DemoRequestFilter/', DemoRequestFilter.as_view(), name='demo-request-filter'),
path('DemoRequestKPI/', DemoRequestKPIAPI.as_view(), name='demo-request-kpi'),
path('DemoRequestExport/', DemoRequestExportAPI.as_view(), name='demo-request-export'),

# Campaign Management
path('CampaignCRUD/', CampaignCRUD.as_view(), name='campaign-crud'),
path('CampaignListwithPagination/', CampaignListwithPagination.as_view(), name='campaign-list-paginated'),
path('CampaignListWithoutPagination/', CampaignListWithoutPagination.as_view(), name='campaign-list-without-pagination'),
path('CampaignSearch/', CampaignSearch.as_view(), name='campaign-search'),
path('CampaignFilter/', CampaignFilter.as_view(), name='campaign-filter'),
path('CampaignKPI/', CampaignKPIAPI.as_view(), name='campaign-kpi'),
path('CampaignExport/', CampaignExportAPI.as_view(), name='campaign-export'),
path('CampaignSendMail/', CampaignSendMailAPI.as_view(), name='campaign-send-mail'),
path('CampaignSendWhatsApp/', CampaignSendWhatsAppAPI.as_view(), name='campaign-send-whatsapp'),
path('WhatsAppConfig/', WhatsAppConfigAPI.as_view(), name='whatsapp-config'),
path('WhatsAppTest/', WhatsAppTestAPI.as_view(), name='whatsapp-test'),
path('CampaignSendLinkedIn/', CampaignSendLinkedInAPI.as_view(), name='campaign-send-linkedin'),
path('CampaignAttachmentLimits/', CampaignAttachmentLimitsAPI.as_view(), name='campaign-attachment-limits'),
path('LinkedInConfig/', LinkedInConfigAPI.as_view(), name='linkedin-config'),
path('LinkedInTest/', LinkedInTestAPI.as_view(), name='linkedin-test'),
path('CampaignPublicInfo/', CampaignPublicInfoAPI.as_view(), name='campaign-public-info'),
path('CampaignRegister/', CampaignRegisterAPI.as_view(), name='campaign-register'),
path('CampaignDirectory/', CampaignDirectoryAPI.as_view(), name='campaign-directory'),
path('CampaignRegistrations/', CampaignRegistrationsAPI.as_view(), name='campaign-registrations'),

# Partner Recruitment
path('PartnerRecruitmentCampaignLeads/', PartnerCampaignLeadsAPI.as_view()),
path('PartnerRecruitmentCampaignSendMail/', PartnerRecruitmentSendMail.as_view()),
path('PartnerRecruitmentCampaignSendWhatsApp/', PartnerRecruitmentSendWhatsAppAPI.as_view()),
path('PartnerRecruitmentCampaignSendLinkedIn/', PartnerRecruitmentSendLinkedInAPI.as_view()),
path('PartnerRecruitmentRegister/', PartnerRecruitmentRegister.as_view()),
path('PartnerRecruitmentCampaignCRUD/', PartnerRecruitmentCampaignCRUD.as_view(), name='partner-recruitment-campaign-crud'),
path('PartnerRecruitmentCampaignListwithPagination/', PartnerRecruitmentCampaignListwithPagination.as_view(), name='partner-recruitment-campaign-list-paginated'),
path('PartnerRecruitmentCampaignListWithoutPagination/', PartnerRecruitmentCampaignListWithoutPagination.as_view(), name='partner-recruitment-campaign-list-without-pagination'),
path('PartnerRecruitmentCampaignSearch/', PartnerRecruitmentCampaignSearch.as_view(), name='partner-recruitment-campaign-search'),
path('PartnerRecruitmentCampaignFilter/', PartnerRecruitmentCampaignFilter.as_view(), name='partner-recruitment-campaign-filter'),
path('PartnerRecruitmentCampaignApplicants/', PartnerRecruitmentCampaignApplicants.as_view(), name='partner-recruitment-campaign-applicants'),
path('PartnerRecruitmentCampaignKPI/', PartnerRecruitmentCampaignKPIAPI.as_view(), name='partner-recruitment-campaign-kpi'),
path('PartnerRecruitmentCampaignKPIAPI/', PartnerRecruitmentCampaignKPIAPI.as_view(), name='PartnerRecruitmentCampaignKPIAPI'),
path('PartnerRecruitmentCampaignExport/', PartnerRecruitmentCampaignExportAPI.as_view(), name='partner-recruitment-campaign-export'),
path('PartnerRecruitmentCampaignExportAPI/', PartnerRecruitmentCampaignExportAPI.as_view(), name='PartnerRecruitmentCampaignExportAPI'),

# Referral Tracking
path('ReferralOptions/', ReferralOptionsAPI.as_view(), name='referral-options'),
path('ReferralTrackingCRUD/', ReferralTrackingCRUD.as_view(), name='referral-tracking-crud'),
path('ReferralTrackingListwithPagination/', ReferralTrackingListwithPagination.as_view(), name='referral-tracking-list-paginated'),
path('ReferralTrackingListWithoutPagination/', ReferralTrackingListWithoutPagination.as_view(), name='referral-tracking-list-without-pagination'),
path('ReferralTrackingSearch/', ReferralTrackingSearch.as_view(), name='referral-tracking-search'),
path('ReferralTrackingFilter/', ReferralTrackingFilter.as_view(), name='referral-tracking-filter'),
path('ReferralTrackingKPI/', ReferralTrackingKPIAPI.as_view(), name='referral-tracking-kpi'),
path('ReferralTrackingDashboard/', ReferralTrackingKPIAPI.as_view(), name='referral-tracking-dashboard'),
path('ReferralTrackingExport/', ReferralTrackingExportAPI.as_view(), name='referral-tracking-export'),

# Conversion Analytics
path('ConversionAnalyticsOverview/', ConversionAnalyticsOverviewAPI.as_view(), name='conversion-analytics-overview'),
path('ConversionAnalyticsBreakdown/', ConversionAnalyticsBreakdownAPI.as_view(), name='conversion-analytics-breakdown'),
path('ConversionAnalyticsTrend/', ConversionAnalyticsTrendAPI.as_view(), name='conversion-analytics-trend'),
path('ConversionAnalyticsComparison/', ConversionAnalyticsComparisonAPI.as_view(), name='conversion-analytics-comparison'),
path('ConversionAnalyticsExport/', ConversionAnalyticsExportAPI.as_view(), name='conversion-analytics-export'),

# Knowledge base :-

path('KnowledgeBaseSettingsCRUD/',KnowledgeBaseSettingsCRUD.as_view()),
path('KnowledgeBaseSettingsListwithPagination/',KnowledgeBaseSettingsListwithPagination.as_view()),
path('KnowledgeBaseSettingsSearch/',KnowledgeBaseSettingsSearch.as_view()),
path('KnowledgeBaseSettingslistwithoutpaginaton/',KnowledgeBaseSettingslistwithoutpaginaton.as_view()),
path('KnowledgeBaseSettingsFilter/',KnowledgeBaseSettingsFilter.as_view()),

path('KnowledgeBaseCategoryCRUD/',KnowledgeBaseCategoryCRUD.as_view()),
path('KnowledgeBaseCategoryListwithPagination/',KnowledgeBaseCategoryListwithPagination.as_view()),
path('KnowledgeBaseCategorySearch/',KnowledgeBaseCategorySearch.as_view()),
path('KnowledgeBaseCategorylistwithoutpaginaton/',KnowledgeBaseCategorylistwithoutpaginaton.as_view()),
path('KnowledgeBaseCategoryFilter/',KnowledgeBaseCategoryFilter.as_view()),

path('KnowledgeBaseContentTypeCRUD/',KnowledgeBaseContentTypeCRUD.as_view()),
path('KnowledgeBaseContentTypeListwithPagination/',KnowledgeBaseContentTypeListwithPagination.as_view()),
path('KnowledgeBaseContentTypeSearch/',KnowledgeBaseContentTypeSearch.as_view()),
path('KnowledgeBaseContentTypelistwithoutpaginaton/',KnowledgeBaseContentTypelistwithoutpaginaton.as_view()),
path('KnowledgeBaseContentTypeFilter/',KnowledgeBaseContentTypeFilter.as_view()),

path('KnowledgeBaseArticleCRUD/',KnowledgeBaseArticleCRUD.as_view()),
path('KnowledgeBaseArticleListwithPagination/',KnowledgeBaseArticleListwithPagination.as_view()),
path('KnowledgeBaseArticleSearch/',KnowledgeBaseArticleSearch.as_view()),
path('KnowledgeBaseArticlelistwithoutpaginaton/',KnowledgeBaseArticlelistwithoutpaginaton.as_view()),
path('KnowledgeBaseArticleFilter/',KnowledgeBaseArticleFilter.as_view()),

path('KnowledgeBaseVersionCRUD/',KnowledgeBaseVersionCRUD.as_view()),
path('KnowledgeBaseVersionListwithPagination/',KnowledgeBaseVersionListwithPagination.as_view()),
path('KnowledgeBaseVersionSearch/',KnowledgeBaseVersionSearch.as_view()),
path('KnowledgeBaseVersionlistwithoutpaginaton/',KnowledgeBaseVersionlistwithoutpaginaton.as_view()),
path('KnowledgeBaseVersionFilter/',KnowledgeBaseVersionFilter.as_view()),

path('KnowledgeBaseApprovalCRUD/',KnowledgeBaseApprovalCRUD.as_view()),
path('KnowledgeBaseApprovalListwithPagination/',KnowledgeBaseApprovalListwithPagination.as_view()),
path('KnowledgeBaseApprovalSearch/',KnowledgeBaseApprovalSearch.as_view()),
path('KnowledgeBaseApprovallistwithoutpaginaton/',KnowledgeBaseApprovallistwithoutpaginaton.as_view()),
path('KnowledgeBaseApprovalFilter/',KnowledgeBaseApprovalFilter.as_view()),

path('KnowledgeBaseArticleWorkflow/', KnowledgeBaseArticleWorkflow.as_view()),
path('KnowledgeBaseVersionCompare/', KnowledgeBaseVersionCompare.as_view()),
path('KnowledgeBaseCategoryTree/', KnowledgeBaseCategoryTree.as_view()),
path('KnowledgeBaseFAQReorder/', KnowledgeBaseFAQReorder.as_view()),
path('KnowledgeBaseCustomer/', KnowledgeBaseCustomer.as_view()),
# Tax Masters - Tax Configuration
path('TaxMasterCRUD/', TaxMasterCRUD.as_view(), name='tax-master-crud'),
path('TaxMasterListwithPagination/', TaxMasterListwithPagination.as_view(), name='tax-master-list-paginated'),
path('TaxMasterSearch/', TaxMasterSearch.as_view(), name='tax-master-search'),
path('TaxMasterlistwithoutpaginaton/', TaxMasterlistwithoutpaginaton.as_view(), name='tax-master-list-without-pagination'),
path('TaxMasterFilter/', TaxMasterFilter.as_view(), name='tax-master-filter'),
path('TaxMasterExport/', TaxMasterExportAPI.as_view(), name='tax-master-export'),

# Tax Masters - Tax Rates
path('TaxRateCRUD/', TaxRateCRUD.as_view(), name='tax-rate-crud'),
path('TaxRateListwithPagination/', TaxRateListwithPagination.as_view(), name='tax-rate-list-paginated'),
path('TaxRateSearch/', TaxRateSearch.as_view(), name='tax-rate-search'),
path('TaxRatelistwithoutpaginaton/', TaxRatelistwithoutpaginaton.as_view(), name='tax-rate-list-without-pagination'),
path('TaxRateFilter/', TaxRateFilter.as_view(), name='tax-rate-filter'),
path('TaxRateExport/', TaxRateExportAPI.as_view(), name='tax-rate-export'),

# Tax Masters - Tax Rules
path('TaxRuleCRUD/', TaxRuleCRUD.as_view(), name='tax-rule-crud'),
path('TaxRuleListwithPagination/', TaxRuleListwithPagination.as_view(), name='tax-rule-list-paginated'),
path('TaxRuleSearch/', TaxRuleSearch.as_view(), name='tax-rule-search'),
path('TaxRulelistwithoutpaginaton/', TaxRulelistwithoutpaginaton.as_view(), name='tax-rule-list-without-pagination'),
path('TaxRuleFilter/', TaxRuleFilter.as_view(), name='tax-rule-filter'),
path('TaxRuleExport/', TaxRuleExportAPI.as_view(), name='tax-rule-export'),

# Tax Masters - Tax Mapping
path('TaxMappingCRUD/', TaxMappingCRUD.as_view(), name='tax-mapping-crud'),
path('TaxMappingListwithPagination/', TaxMappingListwithPagination.as_view(), name='tax-mapping-list-paginated'),
path('TaxMappingSearch/', TaxMappingSearch.as_view(), name='tax-mapping-search'),
path('TaxMappinglistwithoutpaginaton/', TaxMappinglistwithoutpaginaton.as_view(), name='tax-mapping-list-without-pagination'),
path('TaxMappingFilter/', TaxMappingFilter.as_view(), name='tax-mapping-filter'),
path('TaxMappingExport/', TaxMappingExportAPI.as_view(), name='tax-mapping-export'),

# Tax Masters - Exemptions
path('TaxExemptionCRUD/', TaxExemptionCRUD.as_view(), name='tax-exemption-crud'),
path('TaxExemptionListwithPagination/', TaxExemptionListwithPagination.as_view(), name='tax-exemption-list-paginated'),
path('TaxExemptionSearch/', TaxExemptionSearch.as_view(), name='tax-exemption-search'),
path('TaxExemptionlistwithoutpaginaton/', TaxExemptionlistwithoutpaginaton.as_view(), name='tax-exemption-list-without-pagination'),
path('TaxExemptionFilter/', TaxExemptionFilter.as_view(), name='tax-exemption-filter'),
path('TaxExemptionExport/', TaxExemptionExportAPI.as_view(), name='tax-exemption-export'),

# Tax Masters - Invoice Tax Detail & Reports
path('InvoiceTaxDetailCRUD/', InvoiceTaxDetailCRUD.as_view(), name='invoice-tax-detail-crud'),
path('InvoiceTaxDetailListwithPagination/', InvoiceTaxDetailListwithPagination.as_view(), name='invoice-tax-detail-list-paginated'),
path('InvoiceTaxDetailSearch/', InvoiceTaxDetailSearch.as_view(), name='invoice-tax-detail-search'),
path('InvoiceTaxDetaillistwithoutpaginaton/', InvoiceTaxDetaillistwithoutpaginaton.as_view(), name='invoice-tax-detail-list-without-pagination'),
path('InvoiceTaxDetailFilter/', InvoiceTaxDetailFilter.as_view(), name='invoice-tax-detail-filter'),
path('InvoiceTaxDetailExport/', InvoiceTaxDetailExportAPI.as_view(), name='invoice-tax-detail-export'),
path('TaxReportSummary/', TaxReportSummaryAPI.as_view(), name='tax-report-summary'),
path('TaxReportExport/', TaxReportExportAPI.as_view(), name='tax-report-export'),
path('TaxRateKPI/', TaxRateKPIAPI.as_view(), name='tax-rate-kpi'),
path('TaxRuleKPI/', TaxRuleKPIAPI.as_view(), name='tax-rule-kpi'),
path('TaxUnmappedItems/', TaxUnmappedItemsAPI.as_view(), name='tax-unmapped-items'),
path('TaxPurchaseMapping/', TaxPurchaseMappingAPI.as_view(), name='tax-purchase-mapping'),
path('TaxMappingKPI/', TaxMappingKPIAPI.as_view(), name='tax-mapping-kpi'),
path('TaxExemptionKPI/', TaxExemptionKPIAPI.as_view(), name='tax-exemption-kpi'),
path('TaxMasterKPI/', TaxMasterKPIAPI.as_view(), name='tax-master-kpi'),
path('TaxMasterLookups/', TaxMasterLookupsAPI.as_view(), name='tax-master-lookups'),

# Country & Currency - Countries
path('CountryCRUD/', CountryCRUD.as_view(), name='country-crud'),
path('CountryListwithPagination/', CountryListwithPagination.as_view(), name='country-list-paginated'),
path('CountrySearch/', CountrySearch.as_view(), name='country-search'),
path('Countrylistwithoutpaginaton/', Countrylistwithoutpaginaton.as_view(), name='country-list-without-pagination'),
path('CountryFilter/', CountryFilter.as_view(), name='country-filter'),
path('CountryExport/', CountryExportAPI.as_view(), name='country-export'),

# Country & Currency - Currencies
path('CurrencyCRUD/', CurrencyCRUD.as_view(), name='currency-crud'),
path('CurrencyListwithPagination/', CurrencyListwithPagination.as_view(), name='currency-list-paginated'),
path('CurrencySearch/', CurrencySearch.as_view(), name='currency-search'),
path('Currencylistwithoutpaginaton/', Currencylistwithoutpaginaton.as_view(), name='currency-list-without-pagination'),
path('CurrencyFilter/', CurrencyFilter.as_view(), name='currency-filter'),
path('CurrencyExport/', CurrencyExportAPI.as_view(), name='currency-export'),

# Country & Currency - Exchange Rates
path('ExchangeRateCRUD/', ExchangeRateCRUD.as_view(), name='exchange-rate-crud'),
path('ExchangeRateListwithPagination/', ExchangeRateListwithPagination.as_view(), name='exchange-rate-list-paginated'),
path('ExchangeRateSearch/', ExchangeRateSearch.as_view(), name='exchange-rate-search'),
path('ExchangeRatelistwithoutpaginaton/', ExchangeRatelistwithoutpaginaton.as_view(), name='exchange-rate-list-without-pagination'),
path('ExchangeRateFilter/', ExchangeRateFilter.as_view(), name='exchange-rate-filter'),
path('ExchangeRateExport/', ExchangeRateExportAPI.as_view(), name='exchange-rate-export'),

# Country & Currency - Country-Currency Mapping
path('CountryCurrencyMappingCRUD/', CountryCurrencyMappingCRUD.as_view(), name='country-currency-mapping-crud'),
path('CountryCurrencyMappingListwithPagination/', CountryCurrencyMappingListwithPagination.as_view(), name='country-currency-mapping-list-paginated'),
path('CountryCurrencyMappingSearch/', CountryCurrencyMappingSearch.as_view(), name='country-currency-mapping-search'),
path('CountryCurrencyMappinglistwithoutpaginaton/', CountryCurrencyMappinglistwithoutpaginaton.as_view(), name='country-currency-mapping-list-without-pagination'),
path('CountryCurrencyMappingFilter/', CountryCurrencyMappingFilter.as_view(), name='country-currency-mapping-filter'),
path('CountryCurrencyMappingExport/', CountryCurrencyMappingExportAPI.as_view(), name='country-currency-mapping-export'),

# Country & Currency - Settings
path('CountryCurrencySettingsCRUD/', CountryCurrencySettingsCRUD.as_view(), name='country-currency-settings-crud'),
path('CountryCurrencySettingsListwithPagination/', CountryCurrencySettingsListwithPagination.as_view(), name='country-currency-settings-list-paginated'),
path('CountryCurrencySettingsSearch/', CountryCurrencySettingsSearch.as_view(), name='country-currency-settings-search'),
path('CountryCurrencySettingslistwithoutpaginaton/', CountryCurrencySettingslistwithoutpaginaton.as_view(), name='country-currency-settings-list-without-pagination'),
path('CountryCurrencySettingsFilter/', CountryCurrencySettingsFilter.as_view(), name='country-currency-settings-filter'),
path('CountryCurrencySettingsExport/', CountryCurrencySettingsExportAPI.as_view(), name='country-currency-settings-export'),
path('CountryCurrencyKPI/', CountryCurrencyKPIAPI.as_view(), name='country-currency-kpi'),
path('CountryCurrencyLookups/', CountryCurrencyLookupsAPI.as_view(), name='country-currency-lookups'),


# Incident Management :-
path('IncidentManagementFiltersAPI/', IncidentManagementFiltersAPI.as_view(), name='incident-management-filters'),
path('IncidentManagementExportAPI/', IncidentManagementExportAPI.as_view(), name='incident-management-export'),

path('IncidentConfigurationCRUD/',IncidentConfigurationCRUD.as_view()),
path('IncidentConfigurationListwithPagination/',IncidentConfigurationListwithPagination.as_view()),
path('IncidentConfigurationSearch/',IncidentConfigurationSearch.as_view()),
path('IncidentConfigurationlistwithoutpaginaton/',IncidentConfigurationlistwithoutpaginaton.as_view()),
path('IncidentConfigurationFilter/',IncidentConfigurationFilter.as_view()),


path('IncidentSLAPolicyCRUD/',IncidentSLAPolicyCRUD.as_view()),
path('IncidentSLAPolicyListwithPagination/',IncidentSLAPolicyListwithPagination.as_view()),
path('IncidentSLAPolicySearch/',IncidentSLAPolicySearch.as_view()),
path('IncidentSLAPolicylistwithoutpaginaton/',IncidentSLAPolicylistwithoutpaginaton.as_view()),
path('IncidentSLAPolicyFilter/',IncidentSLAPolicyFilter.as_view()),


path('IncidentMasterCRUD/',IncidentMasterCRUD.as_view()),
path('IncidentMasterListwithPagination/',IncidentMasterListwithPagination.as_view()),
path('IncidentMasterSearch/',IncidentMasterSearch.as_view()),
path('IncidentMasterlistwithoutpaginaton/',IncidentMasterlistwithoutpaginaton.as_view()),
path('IncidentMasterFilter/',IncidentMasterFilter.as_view()),


path('IncidentHistoryCRUD/',IncidentHistoryCRUD.as_view()),
path('IncidentHistoryListwithPagination/',IncidentHistoryListwithPagination.as_view()),
path('IncidentHistorySearch/',IncidentHistorySearch.as_view()),
path('IncidentHistorylistwithoutpaginaton/',IncidentHistorylistwithoutpaginaton.as_view()),
path('IncidentHistoryFilter/',IncidentHistoryFilter.as_view()),


path('IncidentReviewCRUD/',IncidentReviewCRUD.as_view()),
path('IncidentReviewListwithPagination/',IncidentReviewListwithPagination.as_view()),
path('IncidentReviewSearch/',IncidentReviewSearch.as_view()),
path('IncidentReviewlistwithoutpaginaton/',IncidentReviewlistwithoutpaginaton.as_view()),
path('IncidentReviewFilter/',IncidentReviewFilter.as_view()),

path('IncidentConfigurationDropdown/', IncidentConfigurationDropdown.as_view()),
path('IncidentAffectedTenantDropdown/', IncidentAffectedTenantDropdown.as_view()),
path('IncidentAssignTeam/', IncidentAssignTeam.as_view()),
path('IncidentAllocateDeveloper/', IncidentAllocateDeveloper.as_view()),
path('IncidentAcknowledge/', IncidentAcknowledge.as_view()),
path('IncidentStartInvestigation/', IncidentStartInvestigation.as_view()),
path('IncidentAddComment/', IncidentAddComment.as_view()),
path('IncidentEscalate/', IncidentEscalate.as_view()),
path('IncidentResolve/', IncidentResolve.as_view()),
path('IncidentClose/', IncidentClose.as_view()),
path('IncidentReopen/', IncidentReopen.as_view()),
path('IncidentDetails/', IncidentDetails.as_view()),
path('IncidentSLAOverview/', IncidentSLAOverview.as_view()),
path('IncidentSLATracking/', IncidentSLATracking.as_view()),
path('IncidentReviewComplete/', IncidentReviewComplete.as_view()),
path('IncidentReviewActionUpdate/', IncidentReviewActionUpdate.as_view()),
path('IncidentServiceHealth/', IncidentServiceHealth.as_view()),
path('IncidentOverview/', IncidentOverview.as_view()),
path('IncidentTrend/', IncidentTrend.as_view()),

# Integration Management Phase 1: Registry, Credentials & Central Logs
path('IntegrationCategoryCRUD/', IntegrationCategoryCRUD.as_view(), name='integration-category-crud'),
path('IntegrationCategoryListwithPagination/', IntegrationCategoryListwithPagination.as_view(), name='integration-category-list-paginated'),
path('IntegrationCategorySearch/', IntegrationCategorySearch.as_view(), name='integration-category-search'),
path('IntegrationCategorylistwithoutpaginaton/', IntegrationCategorylistwithoutpaginaton.as_view(), name='integration-category-list-without-pagination'),
path('IntegrationCategoryFilter/', IntegrationCategoryFilter.as_view(), name='integration-category-filter'),
path('IntegrationCategoryExport/', IntegrationCategoryExportAPI.as_view(), name='integration-category-export'),

path('IntegrationProviderCRUD/', IntegrationProviderCRUD.as_view(), name='integration-provider-crud'),
path('IntegrationProviderListwithPagination/', IntegrationProviderListwithPagination.as_view(), name='integration-provider-list-paginated'),
path('IntegrationProviderSearch/', IntegrationProviderSearch.as_view(), name='integration-provider-search'),
path('IntegrationProviderlistwithoutpaginaton/', IntegrationProviderlistwithoutpaginaton.as_view(), name='integration-provider-list-without-pagination'),
path('IntegrationProviderFilter/', IntegrationProviderFilter.as_view(), name='integration-provider-filter'),
path('IntegrationProviderExport/', IntegrationProviderExportAPI.as_view(), name='integration-provider-export'),
path('IntegrationProviderTestConnection/', IntegrationProviderTestConnectionAPI.as_view(), name='integration-provider-test-connection'),
path('IntegrationProviderToggleStatus/', IntegrationProviderToggleStatusAPI.as_view(), name='integration-provider-toggle-status'),

path('IntegrationCredentialCRUD/', IntegrationCredentialCRUD.as_view(), name='integration-credential-crud'),
path('IntegrationCredentialListwithPagination/', IntegrationCredentialListwithPagination.as_view(), name='integration-credential-list-paginated'),
path('IntegrationCredentialSearch/', IntegrationCredentialSearch.as_view(), name='integration-credential-search'),
path('IntegrationCredentiallistwithoutpaginaton/', IntegrationCredentiallistwithoutpaginaton.as_view(), name='integration-credential-list-without-pagination'),
path('IntegrationCredentialFilter/', IntegrationCredentialFilter.as_view(), name='integration-credential-filter'),

path('IntegrationLogCRUD/', IntegrationLogCRUD.as_view(), name='integration-log-crud'),
path('IntegrationLogListwithPagination/', IntegrationLogListwithPagination.as_view(), name='integration-log-list-paginated'),
path('IntegrationLogSearch/', IntegrationLogSearch.as_view(), name='integration-log-search'),
path('IntegrationLoglistwithoutpaginaton/', IntegrationLoglistwithoutpaginaton.as_view(), name='integration-log-list-without-pagination'),
path('IntegrationLogFilter/', IntegrationLogFilter.as_view(), name='integration-log-filter'),
path('IntegrationLogExport/', IntegrationLogExportAPI.as_view(), name='integration-log-export'),
path('IntegrationLogsSummaryKPI/', IntegrationLogsSummaryKPIAPI.as_view(), name='integration-logs-summary-kpi'),

# Integration Management Phase 2: WhatsApp & Email + Payment Gateways
path('CommunicationTemplateCRUD/', CommunicationTemplateCRUD.as_view(), name='comm-template-crud'),
path('CommunicationTemplateListwithPagination/', CommunicationTemplateListwithPagination.as_view(), name='comm-template-list-paginated'),
path('CommunicationTemplateSearch/', CommunicationTemplateSearch.as_view(), name='comm-template-search'),
path('CommunicationTemplatelistwithoutpaginaton/', CommunicationTemplatelistwithoutpaginaton.as_view(), name='comm-template-list-without-pagination'),
path('CommunicationTemplateFilter/', CommunicationTemplateFilter.as_view(), name='comm-template-filter'),
path('CommunicationTemplateExport/', CommunicationTemplateExportAPI.as_view(), name='comm-template-export'),

path('CommunicationMessageCRUD/', CommunicationMessageCRUD.as_view(), name='comm-message-crud'),
path('CommunicationMessageListwithPagination/', CommunicationMessageListwithPagination.as_view(), name='comm-message-list-paginated'),
path('CommunicationMessageSearch/', CommunicationMessageSearch.as_view(), name='comm-message-search'),
path('CommunicationMessagelistwithoutpaginaton/', CommunicationMessagelistwithoutpaginaton.as_view(), name='comm-message-list-without-pagination'),
path('CommunicationMessageFilter/', CommunicationMessageFilter.as_view(), name='comm-message-filter'),
path('CommunicationMessageExport/', CommunicationMessageExportAPI.as_view(), name='comm-message-export'),
path('CommunicationSend/', CommunicationSendAPI.as_view(), name='comm-send'),
path('CommunicationWebhookCallback/', CommunicationWebhookCallbackAPI.as_view(), name='comm-webhook-callback'),


path('CommunicationCampaignCRUD/', CommunicationCampaignCRUD.as_view(), name='comm-campaign-crud'),
path('CommunicationCampaignListwithPagination/', CommunicationCampaignListwithPagination.as_view(), name='comm-campaign-list-paginated'),
path('CommunicationCampaignSearch/', CommunicationCampaignSearch.as_view(), name='comm-campaign-search'),
path('CommunicationCampaignlistwithoutpaginaton/', CommunicationCampaignlistwithoutpaginaton.as_view(), name='comm-campaign-list-without-pagination'),
path('CommunicationCampaignFilter/', CommunicationCampaignFilter.as_view(), name='comm-campaign-filter'),
path('CommunicationCampaignExport/', CommunicationCampaignExportAPI.as_view(), name='comm-campaign-export'),
path('CommunicationOverviewKPI/', CommunicationOverviewKPIAPI.as_view(), name='comm-overview-kpi'),

path('PaymentGatewayConfigurationCRUD/', PaymentGatewayConfigurationCRUD.as_view(), name='pg-config-crud'),
path('PaymentGatewayConfigurationListwithPagination/', PaymentGatewayConfigurationListwithPagination.as_view(), name='pg-config-list-paginated'),
path('PaymentGatewayConfigurationSearch/', PaymentGatewayConfigurationSearch.as_view(), name='pg-config-search'),
path('PaymentGatewayConfigurationlistwithoutpaginaton/', PaymentGatewayConfigurationlistwithoutpaginaton.as_view(), name='pg-config-list-without-pagination'),
path('PaymentGatewayConfigurationFilter/', PaymentGatewayConfigurationFilter.as_view(), name='pg-config-filter'),
path('PaymentGatewayConfigurationExport/', PaymentGatewayConfigurationExportAPI.as_view(), name='pg-config-export'),
path('PaymentGatewayTestConnection/', PaymentGatewayTestConnectionAPI.as_view(), name='pg-test-connection'),
path('PaymentGatewayTransactions/', PaymentGatewayTransactionsAPI.as_view(), name='pg-transactions'),
path('PaymentGatewayWebhookVerify/', PaymentGatewayWebhookVerifyAPI.as_view(), name='pg-webhook-verify'),

# Integration Management Phase 3: Connectors, API Keys, Webhooks & Interlinks
path('ThirdPartyConnectorCRUD/', ThirdPartyConnectorCRUD.as_view(), name='tp-connector-crud'),
path('ThirdPartyConnectorListwithPagination/', ThirdPartyConnectorListwithPagination.as_view(), name='tp-connector-list-paginated'),
path('ThirdPartyConnectorSearch/', ThirdPartyConnectorSearch.as_view(), name='tp-connector-search'),
path('ThirdPartyConnectorlistwithoutpaginaton/', ThirdPartyConnectorlistwithoutpaginaton.as_view(), name='tp-connector-list-without-pagination'),
path('ThirdPartyConnectorFilter/', ThirdPartyConnectorFilter.as_view(), name='tp-connector-filter'),
path('ThirdPartyConnectorExport/', ThirdPartyConnectorExportAPI.as_view(), name='tp-connector-export'),
path('ConnectorOAuthAuthorize/', ConnectorOAuthAuthorizeAPI.as_view(), name='tp-connector-oauth-authorize'),
path('ConnectorSyncRun/', ConnectorSyncRunAPI.as_view(), name='tp-connector-sync-run'),
path('ConnectorSyncJobListwithPagination/', ConnectorSyncJobListwithPagination.as_view(), name='tp-connector-sync-jobs'),

path('APIKeyCRUD/', APIKeyCRUD.as_view(), name='api-key-crud'),
path('APIKeyListwithPagination/', APIKeyListwithPagination.as_view(), name='api-key-list-paginated'),
path('APIKeySearch/', APIKeySearch.as_view(), name='api-key-search'),
path('APIKeylistwithoutpaginaton/', APIKeylistwithoutpaginaton.as_view(), name='api-key-list-without-pagination'),
path('APIKeyFilter/', APIKeyFilter.as_view(), name='api-key-filter'),
path('APIKeyRevoke/', APIKeyRevokeAPI.as_view(), name='api-key-revoke'),
path('APIKeyValidate/', APIKeyValidateAndTrackAPI.as_view(), name='api-key-validate'),

path('WebhookEndpointCRUD/', WebhookEndpointCRUD.as_view(), name='webhook-endpoint-crud'),
path('WebhookEndpointListwithPagination/', WebhookEndpointListwithPagination.as_view(), name='webhook-endpoint-list-paginated'),
path('WebhookEndpointSearch/', WebhookEndpointSearch.as_view(), name='webhook-endpoint-search'),
path('WebhookEndpointlistwithoutpaginaton/', WebhookEndpointlistwithoutpaginaton.as_view(), name='webhook-endpoint-list-without-pagination'),
path('WebhookEndpointFilter/', WebhookEndpointFilter.as_view(), name='webhook-endpoint-filter'),
path('WebhookDispatch/', WebhookDispatchAPI.as_view(), name='webhook-dispatch'),
path('WebhookDeliveryListwithPagination/', WebhookDeliveryListwithPagination.as_view(), name='webhook-delivery-list-paginated'),

path('IntegrationProviderInterlink/', IntegrationProviderDetailInterlinkAPI.as_view(), name='integration-provider-interlink'),
path('IntegrationOverviewDashboard/', IntegrationOverviewDashboardAPI.as_view(), name='integration-overview-dashboard'),

path('ProductAdminAccessCRUD/',ProductAdminAccessCRUD.as_view()),
path('ProductAdminAccessListwithPagination/',ProductAdminAccessListwithPagination.as_view()),
path('ProductAdminAccessSearch/',ProductAdminAccessSearch.as_view()),
path('ProductAdminAccesslistwithoutpaginaton/',ProductAdminAccesslistwithoutpaginaton.as_view()),
path('ProductAdminAccessFilter/',ProductAdminAccessFilter.as_view()),
path('ProductAdminDashboard/',ProductAdminDashboard.as_view()),
path('ProductWithAdminCount/',ProductWithAdminCount.as_view()),
path('MyProductAdminAccess/',MyProductAdminAccess.as_view()),

path('PartnerOrganizationCRUD/',PartnerOrganizationCRUD.as_view()),
path('PartnerAdminAccessCRUD/',PartnerAdminAccessCRUD.as_view()),
path('PartnerAdminAccessListwithPagination/',PartnerAdminAccessListwithPagination.as_view()),
path('PartnerAdminAccessSearch/',PartnerAdminAccessSearch.as_view()),
path('PartnerAdminAccesslistwithoutpaginaton/',PartnerAdminAccesslistwithoutpaginaton.as_view()),
path('PartnerAdminAccessFilter/',PartnerAdminAccessFilter.as_view()),
path('PartnerAdminDashboard/',PartnerAdminDashboard.as_view()),
path('PartnerWithAdminCount/',PartnerWithAdminCount.as_view()),
path('MyPartnerAdminAccess/',MyPartnerAdminAccess.as_view()),
path('PartnerEffectiveAccess/',PartnerEffectiveAccess.as_view()),

path('AccessGroupCRUD/',AccessGroupCRUD.as_view()),
path('AccessGroupListwithPagination/',AccessGroupListwithPagination.as_view()),
path('AccessGroupSearch/',AccessGroupSearch.as_view()),
path('AccessGrouplistwithoutpaginaton/',AccessGrouplistwithoutpaginaton.as_view()),
path('AccessGroupFilter/',AccessGroupFilter.as_view()),
path('AccessGroupDashboard/',AccessGroupDashboard.as_view()),
path('AccessGroupWithUserCount/',AccessGroupWithUserCount.as_view()),
path('AccessGroupEffectivePreview/',AccessGroupEffectivePreview.as_view()),

path('SuperAdminMenuCRUD/', SuperAdminMenuCRUD.as_view()),
path('SuperAdminMenuTree/', SuperAdminMenuTree.as_view()),
path('SuperAdminMenuSeed/', SuperAdminMenuSeed.as_view()),
path('SuperAdminRoleCRUD/', SuperAdminRoleCRUD.as_view()),
path('SuperAdminRolePermissionCRUD/', SuperAdminRolePermissionCRUD.as_view()),
path('UserEffectiveAccess/', UserEffectiveAccess.as_view()),

path('TicketManagementDashboard/',TicketManagementDashboard.as_view()),
path('TicketManagementExport/',TicketManagementExport.as_view()),

path('LoginPolicyCRUD/',LoginPolicyCRUD.as_view()),
path('SecuritySettingsCRUD/',SecuritySettingsCRUD.as_view()),
path('LoginSecurityDashboard/',LoginSecurityDashboard.as_view()),

path('RecentLoginActivity/', RecentLoginActivity.as_view()),
path('LoginActivityList/', LoginActivityList.as_view()),
path('LoginActivitySearch/', LoginActivitySearch.as_view()),
path('LoginActivityFilter/', LoginActivityFilter.as_view()),
path('LoginSecuritySummary/',LoginSecuritySummary.as_view()),

path('MFASettingsCRUD/',MFASettingsCRUD.as_view()),
path('SSOProviderCRUD/',SSOProviderCRUD.as_view()),
path('SSOProviderListwithPagination/',SSOProviderListwithPagination.as_view()),
path('SSOProviderSearch/',SSOProviderSearch.as_view()),
path('SSOProviderlistwithoutpaginaton/',SSOProviderlistwithoutpaginaton.as_view()),
path('SSOProviderFilter/',SSOProviderFilter.as_view()),

path('AccessReviewCRUD/',AccessReviewCRUD.as_view()),
path('AccessReviewListwithPagination/',AccessReviewListwithPagination.as_view()),
path('AccessReviewSearch/',AccessReviewSearch.as_view()),
path('AccessReviewlistwithoutpaginaton/',AccessReviewlistwithoutpaginaton.as_view()),
path('AccessReviewFilter/',AccessReviewFilter.as_view()),

path('AccessReviewDetailRetrieve/<int:pk>/', AccessReviewDetailRetrieve.as_view(), name='AccessReviewDetailRetrieve'),
path('AccessReviewDetailList/', AccessReviewDetailList.as_view(), name='AccessReviewDetailList'),
path('AccessReviewDetailSearch/', AccessReviewDetailSearch.as_view(), name='AccessReviewDetailSearch'),
path('AccessReviewDetailFilter/', AccessReviewDetailFilter.as_view(), name='AccessReviewDetailFilter'),

# Access Review Functional APIs
path('StartAccessReview/', StartAccessReview.as_view(), name='StartAccessReview'),
path('AccessReviewAction/', AccessReviewAction.as_view(), name='AccessReviewAction'),
path('CompleteAccessReview/', CompleteAccessReview.as_view(), name='CompleteAccessReview'),
path('AccessReviewHistory/', AccessReviewHistory.as_view(), name='AccessReviewHistory'),
path('AccessReviewDashboard/', AccessReviewDashboard.as_view(), name='AccessReviewDashboard'),


# Admin Activity Log APIs
path('AdminActivityLogRetrieve/<int:pk>/', AdminActivityLogRetrieve.as_view(), name='AdminActivityLogRetrieve'),
path('AdminActivityLogList/', AdminActivityLogList.as_view(), name='AdminActivityLogList'),
path('AdminActivityLogSearch/', AdminActivityLogSearch.as_view(), name='AdminActivityLogSearch'),
path('AdminActivityLogFilter/', AdminActivityLogFilter.as_view(), name='AdminActivityLogFilter'),

# Dashboard and Analytics APIs
path('AdminActivityLogDashboard/', AdminActivityLogDashboard.as_view(), name='AdminActivityLogDashboard'),
path('AdminActivityTrend/', AdminActivityTrend.as_view(), name='AdminActivityTrend'),
path('AdminActivityByModule/', AdminActivityByModule.as_view(), name='AdminActivityByModule'),
path('RecentCriticalActions/', RecentCriticalActions.as_view(), name='RecentCriticalActions'),
path('AdminActivityLogFilterOptions/', AdminActivityLogFilterOptions.as_view(), name='AdminActivityLogFilterOptions'),

# Export API
path('AdminActivityLogExport/', AdminActivityLogExport.as_view(), name='AdminActivityLogExport'),

path('SupportTeamCRUD/',SupportTeamCRUD.as_view()),
path('SupportTeamListwithPagination/',SupportTeamListwithPagination.as_view()),
path('SupportTeamSearch/',SupportTeamSearch.as_view()),
path('SupportTeamlistwithoutpaginaton/',SupportTeamlistwithoutpaginaton.as_view()),
path('SupportTeamFilter/',SupportTeamFilter.as_view()),

path('TicketAssignmentWorkflowCRUD/',TicketAssignmentWorkflowCRUD.as_view()),
path('TicketAssignmentWorkflowListwithPagination/',TicketAssignmentWorkflowListwithPagination.as_view()),
path('TicketAssignmentWorkflowSearch/',TicketAssignmentWorkflowSearch.as_view()),
path('TicketAssignmentWorkflowlistwithoutpaginaton/',TicketAssignmentWorkflowlistwithoutpaginaton.as_view()),
path('TicketAssignmentWorkflowFilter/',TicketAssignmentWorkflowFilter.as_view()),

path('TicketAssignmentWorkflowStepCRUD/',TicketAssignmentWorkflowStepCRUD.as_view()),
path('TicketAssignmentWorkflowStepListwithPagination/',TicketAssignmentWorkflowStepListwithPagination.as_view()),
path('TicketAssignmentWorkflowSteplistwithoutpaginaton/',TicketAssignmentWorkflowSteplistwithoutpaginaton.as_view()),

path('TicketAssignmentRuleCRUD/',TicketAssignmentRuleCRUD.as_view()),
path('TicketAssignmentRuleListwithPagination/',TicketAssignmentRuleListwithPagination.as_view()),
path('TicketAssignmentRuleSearch/',TicketAssignmentRuleSearch.as_view()),
path('TicketAssignmentRulelistwithoutpaginaton/',TicketAssignmentRulelistwithoutpaginaton.as_view()),
path('TicketAssignmentRuleFilter/',TicketAssignmentRuleFilter.as_view()),

path('TicketEscalationRuleCRUD/',TicketEscalationRuleCRUD.as_view()),
path('TicketEscalationRuleListwithPagination/',TicketEscalationRuleListwithPagination.as_view()),
path('TicketEscalationRuleSearch/',TicketEscalationRuleSearch.as_view()),
path('TicketEscalationRulelistwithoutpaginaton/',TicketEscalationRulelistwithoutpaginaton.as_view()),
path('TicketEscalationRuleFilter/',TicketEscalationRuleFilter.as_view()),


# Ticket Assignment and Allocation
path('TicketAssignmentRulePreview/', TicketAssignmentRulePreview.as_view(), name='TicketAssignmentRulePreview'),
path('TicketEligibleTeams/', TicketEligibleTeams.as_view(), name='TicketEligibleTeams'),
path('TicketEligibleTeamMembers/', TicketEligibleTeamMembers.as_view(), name='TicketEligibleTeamMembers'),
path('TicketAssign/', TicketAssign.as_view(), name='TicketAssign'),
path('TicketAllocate/', TicketAllocate.as_view(), name='TicketAllocate'),

# Ticket Escalation and Assignment History
path('TicketEscalate/', TicketEscalate.as_view(), name='TicketEscalate'),
path('TicketAssignmentHistory/', TicketAssignmentHistory.as_view(), name='TicketAssignmentHistory'),

]

# Register the same three operations for each supported report.
from .usage_reports import REPORTS as _analytics_reports

for _report in _analytics_reports:
    urlpatterns.extend([
        path(f'reports/{_report}/', AnalyticsReportAPI.as_view(), {'report': _report}, name=f'report-{_report}'),
        path(f'reports/{_report}/filters/', AnalyticsReportFiltersAPI.as_view(),
             {'report': _report}, name=f'report-{_report}-filters'),
        path(f'reports/{_report}/export/', AnalyticsReportAPI.as_view(export=True),
             {'report': _report}, name=f'report-{_report}-export'),
    ])
