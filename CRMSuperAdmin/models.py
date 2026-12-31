from uuid import uuid4
# =========================
# 1. Python Standard Library
# =========================
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from secrets import choice
from random import choices
from enum import unique
from email.policy import default

# =========================
# 2. Django Imports
# =========================
from django.db import models
from django.utils import timezone
from django.conf import settings

from django.contrib.auth import get_user_model
UserAdmin = get_user_model()
from django.contrib.auth.models import Group, Permission

from django.core.validators import MaxValueValidator, MinValueValidator

from django.db.models.signals import post_save
from django.dispatch import receiver

# =========================
# 3. Project-Specific Imports
# =========================
from tenant_management.Tenant_DB_Creation import create_tenant_database
from CRMUserAdmin.models import *


# Super Admin Models


# Auto increment function for Leads
def Lead_ID_I():
    Organizatio = Leads.objects.all().order_by('id').last()
    if not Organizatio:
        return "LED" + "000000001"
    Organizati = Organizatio.LeadId
    Organizat = int(Organizati[3:])
    Organiza = Organizat + 1
    Configur = "LED" + str(Organiza).zfill(9)
    return Configur



class Leads(models.Model):
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, blank=True, null=True)
    LeadId = models.CharField(unique=True, max_length=1000, default=Lead_ID_I, blank=True, null=True)
    Salutation = models.CharField(max_length=20, blank=True, null=True)
    LeadFirstName = models.CharField(max_length=50, blank=True, null=True)
    File = models.FileField(blank=True, null=True)
    FileName = models.CharField(max_length=250, blank=True, null=True)
    LeadLastName = models.CharField(max_length=50, blank=True, null=True)
    LeadType = models.CharField(max_length=100, blank=True, null=True)
    Pincode = models.CharField(max_length=250, blank=True, null=True)
    CompanyName = models.CharField(max_length=100, blank=True, null=True)
    PhoneNo = models.CharField(max_length=20, blank=True, null=True, unique=True)
    EmailId = models.CharField(max_length=100, unique=True, blank=True, null=True)
    WebsiteURL = models.CharField(max_length=10000, blank=True, null=True)
    BuildingDoorNo = models.CharField(max_length=10000, blank=True, null=True)
    StreetName = models.CharField(max_length=50, blank=True, null=True)
    AreaName = models.CharField(max_length=50, blank=True, null=True)
    City = models.CharField(max_length=50, blank=True, null=True)
    State = models.CharField(max_length=50, blank=True, null=True)
    Country = models.CharField(max_length=50, blank=True, null=True)
    LeadSource = models.CharField(max_length=1000, blank=True, null=True)
    LeadScore = models.IntegerField(default=0, blank=True, null=True)
    StatusChoice = [('Cool', 'Cool'), ('Warm', 'Warm'), ('Hot', 'Hot')]
    Lead_Stage = models.CharField(max_length=250, null=True, blank=True)
    Recommaned_Action = models.CharField(max_length=1000, null=True, blank=True)
    Lead_Status = models.CharField(max_length=100, default="open", blank=True, null=True)
    LifeCycleStage = models.CharField(max_length=250, null=True, blank=True)
    Maps = models.CharField(max_length=10000, default='', blank=True, null=True)
    LeadDescription = models.CharField(max_length=2500, null=True, blank=True)
    LeadMLQStatus = models.BooleanField(default=False, blank=True, null=True)
    LeadMLQuestions = models.JSONField(null=True, blank=True)
    LeadSLQStatus = models.BooleanField(default=False, blank=True, null=True)
    LeadSLQuestions = models.JSONField(null=True, blank=True)
    LeadQualifyStatus = models.BooleanField(default=False, blank=True, null=True)
    GrowthChoice = [('Up', 'Up'), ("Down", "Down")]
    Lead_Owner = models.CharField(max_length=100, blank=True, null=True)
    Lead_Owner_Id = models.ForeignKey(User, on_delete=models.CASCADE, related_name="leadownerqualified", blank=True, null=True)
    Job_Title = models.CharField(max_length=1000, blank=True, null=True)
    Job_Role = models.CharField(max_length=1000, blank=True, null=True)
    Designation = models.CharField(max_length=1000, blank=True, null=True)
    Decissionmaker = models.BooleanField(default=False, blank=True, null=True)
    Yrs_of_Experience = models.CharField(max_length=1000, blank=True, null=True)
    LeadNoOfEmployees = models.IntegerField(blank=True, null=True)
    Lead_Industry = models.CharField(max_length=100, blank=True, null=True)
    LeadCompanyTurnOver = models.FloatField(blank=True, null=True)
    Head_Quarter = models.CharField(max_length=1000, blank=True, null=True)
    LeadLocation = models.CharField(max_length=1000, null=True, blank=True)
    Year_of_Founded = models.CharField(max_length=1000, blank=True, null=True)
    Organization_structure = models.CharField(max_length=1000, blank=True, null=True)
    LeadSource = models.CharField(max_length=100, blank=True, null=True)
    Budget_Availability = models.CharField(max_length=1000, blank=True, null=True)
    Budget = models.CharField(max_length=1000, blank=True, null=True)
    Level_of_detail_provided = models.CharField(max_length=1000, blank=True, null=True)
    Previous_purchases = models.CharField(max_length=1000, blank=True, null=True)
    Campaign_Id = models.CharField(max_length=100, blank=True, null=True)
    ContactId = models.CharField(max_length=100, blank=True, null=True)
    Callconnected = models.BooleanField(default=False, blank=True, null=True)
    MobileCountry_Id = models.CharField(max_length=100, blank=True, null=True)
    Deal_Created = models.BooleanField(default=False, blank=True, null=True)
    LeadGrowth = models.CharField(max_length=250, choices=GrowthChoice, default="Down", blank=True, null=True)
    prediction = models.CharField(max_length=250, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Lead_Json = models.JSONField(default=dict, blank=True, null=True)
    Company_status = models.BooleanField(default=False, blank=True, null=True)
    MQL_Qualified_Date = models.DateField(default=date.today(), null=True, blank=True)
    SQL_Qualified_Date = models.DateField(default=date.today(), null=True, blank=True)
    Created_By = models.ForeignKey(User, on_delete=models.CASCADE, blank=True, null=True)
    Created_Date = models.DateField(default=timezone.localdate, blank=True, null=True)
    Updated_By = models.ForeignKey(User, on_delete=models.CASCADE, related_name='Userupdatedqualifiedlead', blank=True, null=True)
    Updated_Date = models.DateField(default=date.today(), blank=True, null=True)
    Ratings = models.CharField(max_length=250, blank=True, null=True)
    Tags = models.JSONField(default=list, null=True, blank=True)
    Source_Details = models.CharField(max_length=250, blank=True, null=True)
    Notes = models.CharField(max_length=250, blank=True, null=True)
    Prefered_Contact_Method = models.CharField(max_length=250, blank=True, null=True)
    Fax = models.CharField(max_length=250, blank=True, null=True)
    LinkedIn_Profile = models.CharField(max_length=250, blank=True, null=True)
    Twitter_Profile = models.CharField(max_length=250, blank=True, null=True)
    Date_Of_Birth = models.CharField(max_length=250, blank=True, null=True)
    Mobile_No = models.CharField(max_length=20, blank=True, null=True, unique=True)

    #shajitha on 19-11-2026
    Partner_Id = models.ForeignKey('partner.Partner', on_delete=models.CASCADE, blank=True, null=True)
    Customer_Id = models.IntegerField(default=1, blank=True, null=True)
    Partner_Or_Customer_Leads = models.CharField(max_length=250, blank=True, null=True)  # Partner Or Customer
    
    #
    Product_Name = models.CharField(max_length=100, blank=True, null=True)
    Product_Id = models.ForeignKey('ProductMaster', on_delete=models.CASCADE, blank=True, null=True, db_column='Product_Id', related_name='leads')
    Next_Followup_Date = models.DateField(blank=True, null=True)
    

    class Meta:
        db_table = 'Leads'


# Auto increment function for Deal
def Deal_ID_I():
    Organizatio = Deal.objects.all().order_by('id').last()
    if not Organizatio:
        return "DEA" + "000000001"
    Organizati = Organizatio.Deal_Id
    Organizat = int(Organizati[3:])
    Organiza = Organizat + 1
    Configur = "DEA" + str(Organiza).zfill(9)
    return Configur


class Deal(models.Model):

    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, blank=True, null=True)
    Deal_Id = models.CharField(unique=True, max_length=20, default=Deal_ID_I, blank=True, null=True)
    Deal_Code = models.CharField(max_length=100, blank=True, null=True)
    Deal_Name = models.CharField(max_length=100, blank=True, null=True)
    Deal_Type = models.CharField(max_length=100, blank=True, null=True)
    # Account_Id=models.ForeignKey(Account,on_delete=models.CASCADE,blank=True,null=True)
    Account_Name = models.CharField(max_length=100, blank=True, null=True)
    Lead_Id = models.ForeignKey('partner.PartnerCustomerLead', on_delete=models.CASCADE, blank=True, null=True)
    Lead_Name = models.CharField(max_length=100, blank=True, null=True)
    Contact_Person = models.CharField(max_length=100, blank=True, null=True)
    Phoene = models.CharField(max_length=100, blank=True, null=True)
    Contact_Email = models.EmailField(blank=True, null=True)
    Amount = models.IntegerField(default=0, blank=True, null=True)
    Deal_Owner = models.CharField(max_length=100, blank=True, null=True)
    Deal_Owner_Id = models.ForeignKey(User, on_delete=models.SET_NULL, blank=True, null=True, related_name="owned_deals")
    DealScore = models.FloatField(default=0, blank=True, null=True)
    ApproxDealAmount = models.FloatField(default=0, blank=True, null=True)
    ActualDealAmount = models.FloatField(default=0, blank=True, null=True)
    MinimumTurnOver = models.FloatField(default=0, blank=True, null=True)
    Current_Status = models.CharField(max_length=100, blank=True, null=True)
    Deal_Stage = models.CharField(max_length=255, blank=True, null=True)
    Lost_Reason = models.CharField(max_length=255, blank=True, null=True)
    Lead_Source = models.CharField(max_length=255, blank=True, null=True)
    # Deal_competitor=models.CharField(max_length=100,blank=True)
    # Competitor_Price=models.CharField(max_length=100,blank=True)
    Deal_Competitor = models.JSONField(default=dict, blank=True, null=True)
    Deal_Probablity = models.CharField(max_length=1000, blank=True, null=True)
    Probability_Id = models.IntegerField(default=0, blank=True, null=True)
    Next_Step = models.CharField(max_length=1000, blank=True, null=True)
    Deal_Note = models.TextField(max_length=10000, blank=True, null=True)
    ExpClosing_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Recommaned_Action = models.CharField(max_length=100, blank=True, null=True)
    Prediction = models.CharField(max_length=100, blank=True, null=True)
    Active_Flag = models.BooleanField(default=False, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Deal_Json = models.JSONField(default=dict, blank=True, null=True)
    Won_Deal_Date = models.DateField(blank=True, null=True)
    Created_By = models.ForeignKey(User, on_delete=models.CASCADE, blank=True, null=True)
    Created_Date = models.DateField(default=timezone.localdate, blank=True, null=True)
    Updated_By = models.ForeignKey(User, on_delete=models.CASCADE, related_name="updateDeal", blank=True, null=True)
    Updated_Date = models.DateField(default=date.today(), blank=True, null=True)
    Attachfile = models.FileField(blank=True, null=True)
    Pipeline_Name = models.CharField(max_length=100, blank=True, null=True)
    Campaign_Name = models.CharField(max_length=100, blank=True, null=True)
    #shajitha
    Partner_Id = models.ForeignKey('partner.Partner', on_delete=models.CASCADE, blank=True, null=True)   # need because customer leads will be here and assigend to partner's by superadmin
    Product_Name = models.CharField(max_length=100, blank=True, null=True)
    Product_Id = models.ForeignKey('ProductMaster', on_delete=models.CASCADE, blank=True, null=True, db_column='Product_Id', related_name='deals')

    @property
    def Products(self):
        return self.Product_Name

    @Products.setter
    def Products(self, value):
        self.Product_Name = value


    class Meta:
        db_table = 'Deal'




def Account_ID_I():
    Organizatio = Account.objects.all().order_by('id').last()
    if not Organizatio:
        return "ACC" + "000000001"
    Organizati = Organizatio.Account_Id
    Organizat = int(Organizati[3:])
    Organiza = Organizat + 1
    Configur = "ACC" + str(Organiza).zfill(9)
    return Configur


class Account(models.Model):

    #for customer
    Account_Status=models.CharField(max_length=1000,blank=True,null=True)
    Account_Classification=models.CharField(max_length=1000,blank=True,null=True)
    Primary_Product=models.CharField(max_length=1000,blank=True,null=True)
    Subscribed_Plan=models.CharField(max_length=1000,blank=True,null=True)
    Annual_Contract_ARR=models.CharField(max_length=1000,blank=True,null=True)
    Next_Renewal=models.CharField(max_length=1000,blank=True,null=True)
    Licensed_User_Seats=models.CharField(max_length=1000,blank=True,null=True)
    SLA_Tier=models.CharField(max_length=1000,blank=True,null=True)
    SLA_Policy_Id=models.ForeignKey('sa_notifications.SLAPolicy', on_delete=models.SET_NULL, related_name='accounts', blank=True, null=True)
    Description=models.CharField(max_length=1000,blank=True,null=True)
    Cloudflare_File=models.JSONField(max_length=1000,blank=True,null=True)




    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, blank=True, null=True)
    Account_Id = models.CharField(unique=True, max_length=20, default=Account_ID_I, blank=True, null=True)
    File = models.FileField(blank=True, null=True)
    FileName = models.CharField(max_length=250, blank=True, null=True)
    Contact_Name = models.CharField(max_length=100, blank=True, null=True)
    Account_Owner = models.CharField(max_length=100, blank=True, null=True)
    Country_Code = models.CharField(max_length=100, blank=True, null=True)
    Phone_Number = models.CharField(max_length=20, blank=True, null=True)
    Land_Line = models.CharField(max_length=20, blank=True, null=True)
    Mail = models.EmailField(unique=True, blank=True, null=True)
    Fax = models.CharField(max_length=100, blank=True, null=True)
    Decision_Maker = models.BooleanField(default=False, blank=True, null=True)
    Turn_Over = models.FloatField(default=0, null=True, blank=True)
    Employees = models.CharField(max_length=100, null=True, blank=True)
    Industry = models.CharField(max_length=100, null=True, blank=True)
    Website = models.CharField(max_length=100, null=True, blank=True)
    Country = models.CharField(max_length=1000, null=True, blank=True)
    State = models.CharField(max_length=1000, null=True, blank=True)
    City = models.CharField(max_length=1000, null=True, blank=True)
    Location = models.CharField(max_length=1000, null=True, blank=True)
    Latitude = models.CharField(max_length=1000, null=True, blank=True)
    Longitude = models.CharField(max_length=1000, null=True, blank=True)
    GST_No = models.CharField(max_length=15, null=True)
    PAN_No = models.CharField(max_length=10, null=True)
    Payment_Terms = models.CharField(max_length=1000, null=True, blank=True)
    Organization_Name = models.CharField(max_length=1000, null=True, blank=True)
    Address = models.JSONField(null=True, blank=True, max_length=1000)
    ReasonForChurn = models.CharField(null=True, blank=True, max_length=1000)
    LeadCheck = models.IntegerField(default=0, blank=True, null=True)
    Active_Flag = models.BooleanField(default=False, blank=True, null=True)
    Status_Flag = models.CharField(blank=True, null=True, max_length=1000)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, blank=True, null=True)
    Created_Date = models.DateField(default=date.today, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name="updateAccount", blank=True, null=True) # Need To discuss & Change
    Updated_Date = models.DateField(default=date.today, blank=True, null=True)

    # shajitha 19-11-2026
    # Additional Account fields - added based on comparison
    Company_Json = models.JSONField(default=dict, blank=True, null=True)
    Gender = models.CharField(max_length=1000, blank=True, null=True)
    Date_Of_Birth = models.DateField(blank=True, null=True)
    Lead_Source = models.CharField(max_length=1000, null=True, blank=True)
    Lead_Id = models.ForeignKey('partner.PartnerCustomerLead', on_delete=models.CASCADE, blank=True, null=True)   # lead id for customer coming from lead to customer
    Lead_Name = models.CharField(max_length=100, blank=True, null=True)
    Client_Type = models.CharField(max_length=1000, null=True, blank=True)
    Client_Status = models.CharField(max_length=1000, null=True, blank=True)
    Vat_Number = models.CharField(max_length=1000, null=True, blank=True)
    Reg_Number = models.CharField(max_length=1000, null=True, blank=True)
    Branch_Office = models.CharField(max_length=1000, null=True, blank=True)
    # Attachment = models.ManyToManyField(UserFilesandUrls,blank=True,related_name='account_attachments')
    Tags = models.JSONField(default=list, blank=True, null=True)
    About = models.TextField(blank=True, null=True)

    # shajitha on 19-11-2026
    Partner_Id = models.ForeignKey('partner.Partner', on_delete=models.CASCADE, blank=True, null=True)   # need because customer leads will be here and assigend to partner's by superadmin
    Partner_Or_Customer_Leads = models.CharField(max_length=250, blank=True, null=True)  # Partner Or Customer
    Deal_Id = models.ManyToManyField(Deal, blank=True)
    Product_Id = models.ForeignKey('ProductMaster', on_delete=models.CASCADE, blank=True, null=True, db_column='Product_Id', related_name='accounts')

    @property
    def Product(self):
        return self.Product_Id

    class Meta:
        db_table = 'Account'
        ordering = ['-id']





# Add-Ons Module - Pegatto Super Admin --> Santhosh P :-



# 1. ADD-ON CATEGORIES


def AddonCategory_I():
    Task= AddonCategory.objects.all().order_by('id').last()
    if not Task:
        return "ACI" + "000000001"
    Tasking = Task. AddonCategory_Id
    Taski=int(Tasking[3:])
    Tas= Taski + 1
    Configur = "ACI" + str(Tas).zfill(9)
    return Configur


def AddonProductCompatibility_I():
    return f'APC{uuid4().hex}'


def AddonPriceTemplate_I():
    Task= AddonPriceTemplate.objects.all().order_by('id').last()
    if not Task:
        return "APT" + "000000001"
    Tasking = Task. AddonPriceTemplate_Id
    Taski=int(Tasking[3:])
    Tas= Taski + 1
    Configur = "APT" + str(Tas).zfill(9)
    return Configur



def AddonPricing_I():
    Task= AddonPricing.objects.all().order_by('id').last()
    if not Task:
        return "API" + "000000001"
    Tasking = Task. AddonPricing_Id
    Taski=int(Tasking[3:])
    Tas= Taski + 1
    Configur = "API" + str(Tas).zfill(9)
    return Configur


def AddonTieredPricing_I():
    Task= AddonTieredPricing.objects.all().order_by('id').last()
    if not Task:
        return "ATPS" + "000000001"
    Tasking = Task. AddonTieredPricing_Id
    Taski=int(Tasking[4:])
    Tas= Taski + 1
    Configur = "ATPS" + str(Tas).zfill(9)
    return Configur


def AddonDiscountCoupon_I():
    Task= AddonDiscountCoupon.objects.all().order_by('id').last()
    if not Task:
        return "ADC" + "000000001"
    Tasking = Task. AddonDiscountCoupon_Id
    Taski=int(Tasking[4:])
    Tas= Taski + 1
    Configur = "ADC" + str(Tas).zfill(9)
    return Configur


def AddonPriceHistory_I():
    Task = AddonPriceHistory.objects.all().order_by('id').last()
    if not Task:
        return "APH" + "000000001"
    Tasking = Task.AddonPriceHistory_Id
    if not Tasking:
        return "APH" + "000000001"
    try:
        Taski = int(Tasking[3:])
        Tas = Taski + 1
        Configur = "APH" + str(Tas).zfill(9)
        return Configur
    except Exception:
        import re
        digits = re.findall(r'\d+', str(Tasking))
        if digits:
            Tas = int(digits[-1]) + 1
            return "APH" + str(Tas).zfill(9)
        return "APH" + "000000001"




def AddonMaster_I():
    # Match the generated format, ignoring legacy rows with missing or custom codes.
    latest = (
        AddonMaster.objects.filter(AddonMaster_Id__regex=r'^AME([0-9]{9}|[1-9][0-9]{9,46})$')
        .order_by(models.functions.Length('AddonMaster_Id').desc(), '-AddonMaster_Id')
        .values_list('AddonMaster_Id', flat=True)
        .first()
    )
    next_number = int(latest[3:]) + 1 if latest else 1
    return f"AME{next_number:09d}"





class AddonCategory(models.Model):
    AddonCategory_Id = models.CharField(max_length=50,unique=True,default=AddonCategory_I)
    Category_Code = models.CharField(max_length=50, unique=True,blank=True,null=True)
    Category_Name = models.CharField(max_length=150)
    Description = models.TextField(blank=True, null=True)
    Display_Order = models.PositiveIntegerField(default=0)
    Show_In_Marketplace = models.BooleanField(default=True)
    Status = models.CharField(max_length=100,blank=True,null=True)
    Category_Icon = models.CharField(max_length=255, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE,related_name="Created_AddonCategory")
    Created_Date = models.DateField(default=timezone.localdate)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE,related_name="Updated_AddonCategory") # Need To discuss & Change
    Updated_Date = models.DateField(default=timezone.localdate)

    class Meta:
        db_table = 'AddonCategory'
        ordering = ['-id']


# 2.Existing - ADD-ON MASTER


BILLING_CYCLE_CHOICES = [
    ('monthly', 'Monthly'),
    ('quarterly', 'Quarterly'),
    ('half_yearly', 'Half Yearly'),
    ('yearly', 'Yearly'),
    ('one_time', 'One Time'),
]




class DocumentMaster(models.Model):
    Document_Id = models.CharField(max_length=64, unique=True,blank=True,null=True)
    Account_Id = models.ForeignKey('Account',on_delete=models.CASCADE,related_name='documents')
    File = models.FileField(upload_to='account_documents/')
    FileName = models.CharField(max_length=250, blank=True, null=True)
    File_Type = models.CharField(max_length=100, blank=True, null=True)
    File_Size = models.CharField(max_length=50, blank=True, null=True)
    Description = models.CharField(max_length=1000, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE,related_name="document_create_by")
    Created_Date = models.DateField(default=timezone.now)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE,related_name="document_updated_by") # Need To discuss & Change
    Updated_Date = models.DateField(default=timezone.now)
    Is_Deleted = models.BooleanField(default=False)
    class Meta:
        db_table = 'DocumentMaster'


class AddonMaster(models.Model):
    BILLING_CYCLE_CHOICES = BILLING_CYCLE_CHOICES

    AddonMaster_Id = models.CharField(max_length=50,unique=True,default=AddonMaster_I)

    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, blank=True, null=True)
    Addon_Code = models.CharField(max_length=50, blank=True, null=True, unique=True)
    Addon_Name = models.CharField(max_length=250, blank=True, null=True)
    Description = models.TextField(blank=True, null=True)
    Products = models.ManyToManyField('ProductMaster', blank=True, db_table='AddonMaster_Products', related_name='addons')
    Plans = models.ManyToManyField('Plan', blank=True, db_table='AddonMaster_Plans', related_name='addons')
    Category = models.CharField(max_length=100, blank=True, null=True)
    Billing_Cycle = models.CharField(max_length=20, default='monthly', choices=BILLING_CYCLE_CHOICES, blank=True, null=True)
    Price = models.FloatField(default=0, blank=True, null=True)
    Tax = models.CharField(max_length=100, blank=True, null=True)
    TaxPercentage = models.FloatField(default=0, blank=True, null=True)
    TaxAmount = models.FloatField(default=0, blank=True, null=True)
    TotalAmount = models.FloatField(default=0, blank=True, null=True)
    NoofUsers = models.IntegerField(default=0, blank=True, null=True)
    Currency_code = models.CharField(max_length=10, default='INR', blank=True, null=True)
    Country = models.CharField(max_length=100, blank=True, null=True)
    Features = models.JSONField(default=list, blank=True, null=True)
    Cloudflare_Public_Id = models.JSONField(default=list, blank=True, null=True)
    Started_Date = models.DateField(default=date.today, blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='Created_addons_SAi1', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updatedaddons_SAi1', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    # New Field :- Santhosh P
    # Category = models.CharField(max_length=100, blank=True, null=True)
    Addon_Category = models.ForeignKey(AddonCategory, on_delete=models.CASCADE, blank=True, null=True)
    Status = models.CharField(max_length=100,blank=True,null=True)


    Minimum_Core_API_Version = models.CharField(max_length=100, blank=True, null=True)
    Known_Incompatibilities = models.TextField(blank=True, null=True)
    Release_Version = models.CharField(max_length=100, blank=True, null=True)
    Release_Status = models.CharField(max_length=100, blank=True, null=True)
    Release_Notes = models.TextField(blank=True, null=True)

    License_Model = models.CharField(max_length=20, choices=[
        ('Per Tenant', 'Per Tenant'), ('Per User', 'Per User'),
        ('Usage Based', 'Usage Based'), ('Tiered Volume', 'Tiered Volume'),
    ], default='Per Tenant')
    Trial_Available = models.BooleanField(default=False)
    Trial_Days = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = 'AddonMaster'
        ordering = ['-id']




# 3. PRODUCT COMPATIBILITY

class AddonProductCompatibility(models.Model):
    AddonProductCompatibility_Id = models.CharField(max_length=50,unique=True,default=AddonProductCompatibility_I)
    Addon = models.ForeignKey('AddonMaster', on_delete=models.CASCADE, related_name='ProductCompatibilities')
    Addon_Name = models.CharField(max_length=250, blank=True, null=True)
    Product_Name = models.CharField(max_length=250, blank=True, null=True)
    Product = models.ForeignKey('ProductMaster', on_delete=models.CASCADE, related_name='AddonCompatibilities')
    Is_Compatible = models.BooleanField(default=True)
    Compatibility_Type = models.CharField(max_length=20, blank=True,null=True)
    Dependencies = models.JSONField(default=list, blank=True)
    Version_Constraint = models.BooleanField(default=False)
    Minimum_Version = models.CharField(max_length=100, blank=True, default='')
    Maximum_Version = models.CharField(max_length=100, blank=True, default='')
    Rule_Description = models.TextField(blank=True, default='')
    Is_Active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE,related_name="Created_ProductCompatibility")
    Created_Date = models.DateField(default=timezone.localdate)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE,related_name="Updated_ProductCompatibility") # Need To discuss & Change
    Updated_Date = models.DateField(default=timezone.localdate)

    class Meta:
        db_table = 'AddonProductCompatibility'
        constraints = [
            models.UniqueConstraint(fields=['Addon', 'Product'], name='unique_addon_product_compatibility')
        ]


# 4. PRICE TEMPLATES

class AddonPriceTemplate(models.Model):
    AddonPriceTemplate_Id = models.CharField(max_length=50,unique=True,default=AddonPriceTemplate_I)
    Template_Code = models.CharField(max_length=50, unique=True)
    Template_Name = models.CharField(max_length=150)
    Description = models.TextField(blank=True, default='')
    Tiers = models.JSONField(default=list, blank=True)
    Discount_Percentage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    Show_For_New_Addons = models.BooleanField(default=False)
    Allow_Customization = models.BooleanField(default=False)
    Billing_Type = models.CharField(max_length=100,blank=True,null=True)
    Billing_Cycle = models.CharField(max_length=100,blank=True,null=True)
    Currency = models.CharField(max_length=10, default='INR')
    Is_Active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE,related_name="Created_AddonPriceTemplate")
    Created_Date = models.DateField(default=date.today, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE,related_name="Updated_AddonPriceTemplate") # Need To discuss & Change
    Updated_Date = models.DateField(default=date.today, blank=True, null=True)


    class Meta:
        db_table = 'AddonPriceTemplate'


# 5. ADD-ON PRICING

class AddonPricing(models.Model):

    AddonPricing_Id = models.CharField(max_length=50,unique=True,default=AddonPricing_I)
    Addon = models.ForeignKey('AddonMaster', on_delete=models.CASCADE, related_name='PricingDetails')
    Price_Template = models.ForeignKey('AddonPriceTemplate', on_delete=models.CASCADE, related_name='AddonPrices')
    Addon_Name = models.CharField(max_length=250, blank=True, null=True)
    Price_Template_Name = models.CharField(max_length=250, blank=True, null=True)
    Pricing_Options = models.JSONField(default=dict, blank=True)
    Tier_Schedule = models.JSONField(default=dict, blank=True)
    Base_Price = models.DecimalField(max_digits=12, decimal_places=2)
    Effective_From = models.DateField(default=date.today, blank=True, null=True)
    Effective_To = models.DateField(blank=True, null=True)
    Is_Active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE,related_name="Created_AddonPricing")
    Created_Date = models.DateField(default=date.today, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE,related_name="Updated_AddonPricing") # Need To discuss & Change
    Updated_Date = models.DateField(default=date.today, blank=True, null=True)

    class Meta:
        db_table = 'AddonPricing'


# 6. TIERED PRICING

class AddonTieredPricing(models.Model):
    AddonTieredPricing_Id = models.CharField(max_length=50,unique=True,default=AddonTieredPricing_I)
    Addon_Pricing = models.ForeignKey('AddonPricing', on_delete=models.CASCADE, related_name='Tiers')
    Name = models.CharField(max_length=100, blank=True, default='')
    Rate_Details = models.JSONField(default=dict, blank=True)
    Min_Employees = models.PositiveIntegerField()
    Max_Employees = models.PositiveIntegerField()
    Tier_Price = models.DecimalField(max_digits=12, decimal_places=2)
    Is_Active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='Created_TieredPricing', blank=True, null=True)
    Created_Date = models.DateTimeField(default=date.today, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updateTieredPricing', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=date.today, blank=True, null=True)

    class Meta:
        db_table = 'AddonTieredPricing'
        constraints = [
            models.CheckConstraint(
                condition=models.Q(Min_Employees__lte=models.F('Max_Employees')),
                name='valid_addon_employee_tier_range'
            )
        ]


# 7. DISCOUNTS & COUPONS

class AddonDiscountCoupon(models.Model):
    Name = models.CharField(max_length=150, blank=True, default='')
    Kind = models.CharField(max_length=10, choices=[('Discount', 'Discount'), ('Coupon', 'Coupon')], default='Coupon')
    Applicability = models.CharField(max_length=15, choices=[('Subscription', 'Subscription'), ('Add-on', 'Add-on'), ('All', 'All')], default='Add-on')
    Scope = models.CharField(max_length=15, choices=[('All', 'All'), ('New', 'New'), ('Existing', 'Existing')], default='All')
    Applicable_Products = models.ManyToManyField('ProductMaster', blank=True, related_name='DiscountCoupons')
    Applicable_Plans = models.ManyToManyField('Plan', blank=True, related_name='DiscountCoupons')
    Per_Customer_Limit = models.PositiveIntegerField(blank=True, null=True)
    AddonDiscountCoupon_Id = models.CharField(max_length=50,unique=True,default=AddonDiscountCoupon_I)
    Coupon_Code = models.CharField(max_length=50, unique=True)
    Discount_Type = models.CharField(max_length=100,blank=True,null=True)
    Discount_Value = models.DecimalField(max_digits=12, decimal_places=2)
    Applicable_Addons = models.ManyToManyField('AddonMaster', blank=True, related_name='DiscountCoupons')
    Valid_From = models.DateTimeField()
    Valid_To = models.DateTimeField()
    Usage_Limit = models.PositiveIntegerField(blank=True, null=True)
    Is_Active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='Created_Discount', blank=True, null=True)
    Created_Date = models.DateTimeField(default=date.today, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updateDiscount', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=date.today, blank=True, null=True)


    class Meta:
        db_table = 'AddonDiscountCoupon'


# 8. PRICE HISTORY

class AddonPriceHistory(models.Model):
    AddonPriceHistory_Id = models.CharField(max_length=50,unique=True,default=AddonPriceHistory_I)
    Addon_Pricing = models.ForeignKey('AddonPricing', on_delete=models.PROTECT, related_name='PriceHistory')
    Old_Base_Price = models.DecimalField(max_digits=12, decimal_places=2)
    New_Base_Price = models.DecimalField(max_digits=12, decimal_places=2)
    Reason = models.TextField(blank=True, null=True)
    Changed_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='Created_PriceHistory', blank=True, null=True)
    Change_Date = models.DateTimeField(default=date.today, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)

    class Meta:
        db_table = 'AddonPriceHistory'
        ordering = ['-Change_Date']






##created by Kavitha

def ProductCategory_I():
    Task = ProductCategory.objects.all().order_by('id').last()
    if not Task:
        return "PCY" + "000000001"
    Tasking = Task.Category_Id
    if not Tasking:
        return "PCY" + "000000001"
    try:
        Taski = int(Tasking[3:])
        Tas = Taski + 1
        Configur = "PCY" + str(Tas).zfill(9)
        return Configur
    except Exception:
        import re
        digits = re.findall(r'\d+', str(Tasking))
        if digits:
            Tas = int(digits[-1]) + 1
            return "PCY" + str(Tas).zfill(9)
        return "PCY" + "000000001"


class ProductCategory(models.Model):
    Category_Id = models.CharField(max_length=50, unique=True, default=ProductCategory_I)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, blank=True, null=True)
    Category_Code = models.CharField(max_length=100, blank=True, null=True)
    Category_Name = models.CharField(max_length=250, blank=True, null=True)
    Description = models.TextField(blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_product_category_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_product_category_set', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'ProductCategory'
        ordering = ['-id']
        constraints = [
            models.UniqueConstraint(
                fields=['Organization_Id', 'Category_Code'],
                name='unique_product_category_code_per_org'
            )
        ]

    def save(self, *args, **kwargs):
        if not self.Category_Id:
            self.Category_Id = ProductCategory_I()
        if not self.Category_Code:
            self.Category_Code = self.Category_Id
        super().save(*args, **kwargs)

    def __str__(self):
        return self.Category_Name or ''


def Product_Id_I():
    Task = ProductMaster.objects.all().order_by('id').last()
    if not Task:
        return "P_ID" + "000000001"
    Tasking = Task.Product_Id
    if not Tasking:
        return "P_ID" + "000000001"
    try:
        Taski = int(Tasking[4:])
        Tas = Taski + 1
        Configur = "P_ID" + str(Tas).zfill(9)
        return Configur
    except Exception:
        import re
        digits = re.findall(r'\d+', str(Tasking))
        if digits:
            Tas = int(digits[-1]) + 1
            return "P_ID" + str(Tas).zfill(9)
        return "P_ID" + "000000001"


def Product_Code_I():
    import re
    max_num = 0
    for code in ProductMaster.objects.values_list('Product_Code', flat=True):
        if code:
            match = re.match(r'^PRD(\d+)$', str(code).strip(), re.IGNORECASE)
            if match:
                max_num = max(max_num, int(match.group(1)))
    if max_num == 0:
        last_item = ProductMaster.objects.all().order_by('id').last()
        max_num = last_item.id if last_item else 0
    candidate = f"PRD{str(max_num + 1).zfill(4)}"
    while ProductMaster.objects.filter(Product_Code__iexact=candidate).exists():
        max_num += 1
        candidate = f"PRD{str(max_num + 1).zfill(4)}"
    return candidate


class ProductMaster(models.Model):
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, blank=True, null=True)
    Product_Id=models.CharField(max_length=1000,unique=True,default=Product_Id_I)
    Product_Code = models.CharField(max_length=100, blank=True, null=True, unique=True, default=Product_Code_I)
    Product_Name = models.CharField(max_length=250, blank=True, null=True)
    Description = models.TextField(blank=True, null=True)
    Detailed_Description = models.TextField(blank=True, null=True)
    Category = models.CharField(max_length=100, blank=True, null=True)
    Category_id = models.ForeignKey(ProductCategory, on_delete=models.CASCADE, blank=True, null=True)
    Features = models.JSONField(default=list, blank=True, null=True)
    Cloudflare_Public_Id = models.JSONField(default=list, blank=True, null=True)
    Status = models.CharField(max_length=250, blank=True, null=True)
    Current_version =  models.CharField(max_length=100, blank=True, null=True)
    Release_Date = models.DateField(blank=True, null=True)
    Product_Logo = models.CharField(max_length=500,blank=True,null=True)
    Product_Icon = models.CharField(max_length=500,blank=True,null=True)
    Lifecycle_stage = models.CharField(max_length=100,blank=True , null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_product_master_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_product_master_set', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'ProductMaster'
        ordering = ['-id']

    def save(self, *args, **kwargs):
        if not self.Product_Id:
            self.Product_Id = Product_Id_I()
        if not self.Product_Code or str(self.Product_Code).strip().lower() in ('automatic', 'auto'):
            self.Product_Code = Product_Code_I()
        super().save(*args, **kwargs)



def ProductEdition_I():
    Task= ProductEdition.objects.all().order_by('id').last()
    if not Task:
        return "PED" + "000000001"
    Tasking = Task. Edition_Id
    Taski=int(Tasking[3:])
    Tas= Taski + 1
    Configur = "PED" + str(Tas).zfill(9)
    return Configur



class ProductEdition(models.Model):

    Edition_Id = models.CharField(
        max_length=50,
        unique=True,
        default=ProductEdition_I
    )

    Organization_Id = models.ForeignKey(
        Userorganizationmaster,
        on_delete=models.CASCADE,
        blank=True,
        null=True
    )

    Product_Id = models.ForeignKey(
        ProductMaster,
        on_delete=models.CASCADE,
        related_name='product_editions'
    )

    Edition_Code = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )

    Edition_Name = models.CharField(
        max_length=250,
        blank=True,
        null=True
    )

    Description = models.TextField(
        blank=True,
        null=True
    )

    Edition_Logo = models.CharField(
        max_length=500,
        blank=True,
        null=True
    )

    Edition_Icon = models.CharField(
        max_length=500,
        blank=True,
        null=True
    )

    Is_Active = models.BooleanField(
        default=True,
        blank=True,
        null=True
    )

    Is_Deleted = models.BooleanField(
        default=False,
        blank=True,
        null=True
    )

    Created_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='created_product_edition_set',
        blank=True,
        null=True
    )

    Created_Date = models.DateTimeField(
        default=timezone.now,
        blank=True,
        null=True
    )

    Updated_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='updated_product_edition_set',
        blank=True,
        null=True
    )

    Updated_Date = models.DateTimeField(
        default=timezone.now,
        blank=True,
        null=True
    )

    class Meta:
        db_table = 'ProductEdition'
        ordering = ['-id']

    def save(self, *args, **kwargs):
        if not self.Edition_Id:
            self.Edition_Id = ProductEdition_I()
        if not self.Edition_Code:
            self.Edition_Code = self.Edition_Id

        super().save(*args, **kwargs)

    def __str__(self):
        return self.Edition_Name or ''


class Plan(models.Model):
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE,blank=True,null=True)
    Plan_Id = models.CharField(max_length=20,unique=True)
    Product = models.ForeignKey('ProductMaster', on_delete=models.CASCADE, blank=True, null=True, related_name='plans')
    Plan_price=models.JSONField(blank=True,null=True)    ##{Feature price list  "feature name":"whatsapp","price","1000"}
    Plan_per_month = models.BooleanField(default=False,blank=True,null=True)
    Plan_per_year = models.BooleanField(default=False,blank=True,null=True)
    Planmonth_price = models.IntegerField(default=0,blank=True,null=True)
    Planyear_price=models.IntegerField(default=0,blank=True,null=True)
    Description = models.TextField(default='',blank=True,null=True)
    ##--------
    Plan_Name = models.CharField(max_length=50,blank=True,null=True)  ##product Name
    Noofcontacts = models.IntegerField(blank=True,null=True)
    Noofmonths = models.IntegerField(blank=True,null=True)
    Country = models.CharField(max_length=50,blank=True,null=True)
    Plantype = models.CharField(max_length=20,blank=True,null=True)
    Trialperiod = models.IntegerField(blank=True,null=True)
    UnitPrice = models.FloatField(blank=True,null=True)
    Setupfees = models.FloatField(blank=True,null=True)
    Currency_Type = models.CharField(max_length=10,blank=True,null=True)
    No_Of_Users = models.IntegerField(blank=True,null=True)   ##minimun users
    AllocatedStorage = models.IntegerField(blank=True,null=True)  ##storage
    AllocatedAddons = models.ManyToManyField(AddonMaster, blank=True)
    billing_cycle = models.CharField(max_length=20, default='monthly', choices=BILLING_CYCLE_CHOICES, blank=True, null=True)
    Tax = models.CharField(max_length=100, blank=True, null=True)
    TaxPercentage = models.FloatField(default=0, blank=True, null=True)
    TaxAmount = models.FloatField(default=0, blank=True, null=True)
    TotalAmount = models.FloatField(default=0, blank=True, null=True)
    is_limited = models.BooleanField(default=False, blank=True, null=True)
    Is_Active_Flg = models.BooleanField(default=True,blank=True,null=True)
    # Modules = models.ManyToManyField(ModuleMaster, related_name="plans", blank=True) ##commented by kavi on 23 nov
    Is_Deleted = models.BooleanField(default=False,blank=True,null=True)
    Is_Archived = models.BooleanField(default=False,blank=True,null=True)
    ##updated fields
    Max_Leads = models.IntegerField(null=True, blank=True)
    ProductEdition_id = models.ForeignKey(ProductEdition,on_delete=models.CASCADE,related_name='created_productedition',blank=True,null=True)
    ProductEdition_Name = models.CharField(max_length=100,blank=True,null=True)
    Max_account = models.IntegerField(null=True, blank=True)
    Created_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='created_Plan_SA1i',blank=True,null=True)
    Created_Date = models.DateTimeField(default=timezone.now,blank=True,null=True)
    Updated_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='updatedplan_SA1i',blank=True,null=True)
    Updated_Date = models.DateTimeField(default=timezone.now,blank=True,null=True)
    # role = models.ForeignKey('authapp.Role', on_delete=models.SET_NULL, null=True, blank=True, related_name='plans')
    menu = models.ManyToManyField('authapp.Menu', blank=True, related_name='menus')
    Product_Feature=models.ManyToManyField('ProductFeature', blank=True)

    @property
    def PlanDetails(self):
        # Backward compatibility alias
        return self.Description or ""

    @property
    def Addstorage(self):
        # Backward compatibility alias
        return 0

    class Meta:
        db_table = 'Plan'
        ordering = ['-id']




def ProductFeature_I():
    Task = ProductFeature.objects.all().order_by('id').last()

    if not Task:
        return "PFT" + "000000001"

    Tasking = Task.Feature_Id

    if not Tasking:
        return "PFT" + "000000001"

    try:
        Taski = int(Tasking[3:])
        Tas = Taski + 1
        Configur = "PFT" + str(Tas).zfill(9)
        return Configur
    except Exception:
        import re
        digits = re.findall(r'\d+', str(Tasking))
        if digits:
            Tas = int(digits[-1]) + 1
            return "PFT" + str(Tas).zfill(9)

        return "PFT" + "000000001"


class ProductFeature(models.Model):

    Feature_Id = models.CharField(
        max_length=50,
        unique=True,
        default=ProductFeature_I
    )

    Organization_Id = models.ForeignKey(
        Userorganizationmaster,
        on_delete=models.CASCADE,
        blank=True,
        null=True
    )

    Product_Id = models.ForeignKey(
        ProductMaster,
        on_delete=models.CASCADE,
        related_name='product_features',
        blank=True,
        null=True
    )
    Module_Id = models.ForeignKey(
        'ModuleMaster', on_delete=models.PROTECT, related_name='owned_features',
        null=True, blank=True,
    )
    Edition_Ids = models.ManyToManyField(
        'ProductEdition', blank=True, related_name='catalog_features',
    )
    ProductCategory_id = models.ForeignKey(ProductCategory , on_delete=models.CASCADE,blank=True,null=True,related_name='product_featurecatname')

    Feature_Code = models.CharField(max_length=100,blank=True,null=True)
    Feature_Name = models.CharField(max_length=250,blank=True,null=True)
    Description = models.TextField(blank=True,null=True)
    Is_Active = models.BooleanField(default=True,blank=True,null=True)
    Is_Deleted = models.BooleanField(default=False,blank=True,null=True)
    Created_By = models.ForeignKey(UserAdmin,on_delete=models.CASCADE,related_name='created_product_feature_set',blank=True,null=True)
    Created_Date = models.DateTimeField(default=timezone.now,blank=True,null=True)
    Updated_By = models.ForeignKey(UserAdmin,on_delete=models.CASCADE,related_name='updated_product_feature_set',blank=True,null=True)
    Updated_Date = models.DateTimeField(default=timezone.now,blank=True,null=True)

    class Meta:
        db_table = 'ProductFeature'
        ordering = ['-id']

    def save(self, *args, **kwargs):
        if not self.Feature_Id:
            self.Feature_Id = ProductFeature_I()

        if not self.Feature_Code:
            self.Feature_Code = self.Feature_Id

        super().save(*args, **kwargs)

    def __str__(self):
        return self.Feature_Name or ''




def PlanFeature_I():
    Task = PlanFeature.objects.all().order_by('id').last()

    if not Task:
        return "PFL" + "000000001"

    Tasking = Task.PlanFeature_Id

    if not Tasking:
        return "PFL" + "000000001"

    try:
        Taski = int(Tasking[3:])
        Tas = Taski + 1
        return "PFL" + str(Tas).zfill(9)

    except Exception:
        import re
        digits = re.findall(r'\d+', str(Tasking))

        if digits:
            return "PFL" + str(int(digits[-1]) + 1).zfill(9)

        return "PFL" + "000000001"


class PlanFeature(models.Model):

    PlanFeature_Id = models.CharField(
        max_length=50,
        unique=True,
        default=PlanFeature_I
    )

    Organization_Id = models.ForeignKey(
        Userorganizationmaster,
        on_delete=models.CASCADE,
        blank=True,
        null=True
    )

    Plan_Id = models.ForeignKey(Plan,
        on_delete=models.CASCADE,
        related_name='plan_features'
    )

    Feature_Id = models.ForeignKey(
        ProductFeature,
        on_delete=models.CASCADE,
        related_name='feature_plans'
    )

    Is_Included = models.BooleanField(
        default=True
    )

    Feature_Price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    Is_Active = models.BooleanField(
        default=True
    )

    Is_Deleted = models.BooleanField(
        default=False
    )

    Created_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='created_plan_feature_set',
        blank=True,
        null=True
    )

    Created_Date = models.DateTimeField(
        default=timezone.now,
        blank=True,
        null=True
    )

    Updated_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='updated_plan_feature_set',
        blank=True,
        null=True
    )

    Updated_Date = models.DateTimeField(
        default=timezone.now,
        blank=True,
        null=True
    )

    class Meta:
        db_table = 'PlanFeature'
        ordering = ['-id']
        constraints = [
            models.UniqueConstraint(
                fields=['Plan_Id', 'Feature_Id'],
                name='unique_feature_per_plan'
            )
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        if (
            self.Plan_Id_id and
            self.Feature_Id_id and
            self.Plan_Id.Product_id != self.Feature_Id.Product_Id_id
        ):
            raise ValidationError(
                "The selected feature must belong to the same product as the plan."
            )

    def save(self, *args, **kwargs):
        if not self.PlanFeature_Id:
            self.PlanFeature_Id = PlanFeature_I()

        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return str(self.Plan_Id.Plan_Name or '')


def PlanLimit_I():
    Task = PlanLimit.objects.all().order_by('id').last()

    if not Task:
        return "PLM" + "000000001"

    Tasking = Task.PlanLimit_Id

    if not Tasking:
        return "PLM" + "000000001"

    try:
        Taski = int(Tasking[3:])
        Tas = Taski + 1
        return "PLM" + str(Tas).zfill(9)

    except Exception:
        import re
        digits = re.findall(r'\d+', str(Tasking))

        if digits:
            return "PLM" + str(int(digits[-1]) + 1).zfill(9)

        return "PLM" + "000000001"


class PlanLimit(models.Model):

    PlanLimit_Id = models.CharField(
        max_length=50,
        unique=True,
        default=PlanLimit_I
    )

    Organization_Id = models.ForeignKey(
        Userorganizationmaster,
        on_delete=models.CASCADE,
        blank=True,
        null=True
    )

    Plan_Id = models.ForeignKey(
        Plan,
        on_delete=models.CASCADE,
        related_name='plan_limits'
    )

    Limit_Name = models.CharField(
        max_length=150
    )

    Limit_Code = models.CharField(
        max_length=100
    )

    Limit_Value = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        null=True,
        blank=True
    )

    Unit = models.CharField(
        max_length=50,
        blank=True,
        null=True
    )

    Is_Unlimited = models.BooleanField(
        default=False
    )

    Is_Active = models.BooleanField(
        default=True
    )

    Is_Deleted = models.BooleanField(
        default=False
    )

    Created_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='created_plan_limit_set',
        blank=True,
        null=True
    )

    Created_Date = models.DateTimeField(
        default=timezone.now,
        blank=True,
        null=True
    )

    Updated_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='updated_plan_limit_set',
        blank=True,
        null=True
    )

    Updated_Date = models.DateTimeField(
        default=timezone.now,
        blank=True,
        null=True
    )

    class Meta:
        db_table = 'PlanLimit'
        ordering = ['-id']

        constraints = [
            models.UniqueConstraint(
                fields=['Plan_Id', 'Limit_Code'],
                name='unique_limit_code_per_plan'
            )
        ]

    def save(self, *args, **kwargs):
        if not self.PlanLimit_Id:
            self.PlanLimit_Id = PlanLimit_I()

        super().save(*args, **kwargs)

    def __str__(self):
        return self.Limit_Name or ''


def ProductConfiguration_I():
    Task = ProductConfiguration.objects.all().order_by('id').last()

    if not Task:
        return "PCF" + "000000001"

    Tasking = Task.Configuration_Id

    if not Tasking:
        return "PCF" + "000000001"

    try:
        Taski = int(Tasking[3:])
        Tas = Taski + 1
        return "PCF" + str(Tas).zfill(9)

    except Exception:
        import re
        digits = re.findall(r'\d+', str(Tasking))

        if digits:
            return "PCF" + str(int(digits[-1]) + 1).zfill(9)

        return "PCF" + "000000001"


class ProductConfiguration(models.Model):

    Configuration_Id = models.CharField(
        max_length=50,
        unique=True,
        default=ProductConfiguration_I
    )

    Organization_Id = models.ForeignKey(
        Userorganizationmaster,
        on_delete=models.CASCADE,
        blank=True,
        null=True
    )

    Product_Id = models.ForeignKey(
        ProductMaster,
        on_delete=models.CASCADE,
        related_name='product_configurations'
    )

    General_Settings = models.JSONField(
        default=dict,
        blank=True
    )

    Module_Configuration = models.JSONField(
        default=dict,
        blank=True
    )

    Feature_Controls = models.JSONField(
        default=dict,
        blank=True
    )

    Integrations = models.JSONField(
        default=dict,
        blank=True
    )

    Branding = models.JSONField(
        default=dict,
        blank=True
    )

    Advanced_Settings = models.JSONField(
        default=dict,
        blank=True
    )

    Version = models.PositiveIntegerField(
        default=1
    )

    Configuration_Status = models.CharField(
        max_length=20,
        choices=[
            ('Draft', 'Draft'),
            ('Published', 'Published'),
            ('Archived', 'Archived'),
        ],
        default='Draft'
    )

    Is_Active = models.BooleanField(
        default=True
    )

    Is_Deleted = models.BooleanField(
        default=False
    )

    Created_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='created_product_configuration_set',
        blank=True,
        null=True
    )

    Created_Date = models.DateTimeField(
        default=timezone.now,
        blank=True,
        null=True
    )

    Updated_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='updated_product_configuration_set',
        blank=True,
        null=True
    )

    Updated_Date = models.DateTimeField(
        default=timezone.now,
        blank=True,
        null=True
    )

    class Meta:
        db_table = 'ProductConfiguration'
        ordering = ['-id']

    def save(self, *args, **kwargs):
        if not self.Configuration_Id:
            self.Configuration_Id = ProductConfiguration_I()

        super().save(*args, **kwargs)

    def __str__(self):
        return str(self.Product_Id.Product_Name or '')



##Table for creation of modulemaster
# class ModuleMaster(models.Model):
#     PRODUCT_CHOICES = [
#         ('education', 'Education'),
#         ('retail', 'Retail'),
#         ('it', 'IT'),]
#     ModuleMasterId = models.CharField(unique=True, max_length=50)
#     Module_key = models.CharField(max_length=50)
#     Module_name = models.CharField(max_length=100)
#     Product = models.CharField(max_length=20, choices=PRODUCT_CHOICES)
#     # optional
#     Route = models.CharField(max_length=100, blank=True)
#     Icon = models.CharField(max_length=50, blank=True)
#     # Self-reference for submenus
#     # Parent_Module = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='submodules')

# # JSON dictionary storing allowed actions and their defaults
#     Permissions = models.JSONField(default=dict, blank=True)
#     Is_active = models.BooleanField(default=True)
#     Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE,related_name='CreatedModuleMaster')
#     Created_Date = models.DateTimeField(default=timezone.now())
#     Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='UpdatedModuleMaster')
#     Updated_Date = models.DateTimeField(default=timezone.now())
#     Is_Deleted = models.BooleanField(default=False)
#     Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE)

#     class Meta:
#         db_table = 'ModuleMaster'

def ModuleMaster_I():
    Task = ModuleMaster.objects.all().order_by('id').last()
    if not Task:
        return "MOD" + "000000001"
    Tasking = Task.ModuleMasterId
    if not Tasking:
        return "MOD" + "000000001"
    try:
        Taski = int(Tasking[3:])
        Tas = Taski + 1
        Configur = "MOD" + str(Tas).zfill(9)
        return Configur
    except Exception:
        import re
        digits = re.findall(r'\d+', str(Tasking))
        if digits:
            Tas = int(digits[-1]) + 1
            return "MOD" + str(Tas).zfill(9)
        return "MOD" + "000000001"


##Table for creation of modulemaster
class ModuleMaster(models.Model):
    ModuleMasterId = models.CharField(unique=True, max_length=50, default=ModuleMaster_I)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, blank=True, null=True)
    Product_Id = models.ForeignKey(
        ProductMaster, on_delete=models.PROTECT, related_name='product_modules',
        null=True, blank=True,
    )
    Module_Code = models.CharField(max_length=100, blank=True, null=True)
    Module_name = models.CharField(max_length=250, blank=True, null=True)
    Description = models.TextField(blank=True, null=True)
    Module_Type = models.CharField(max_length=100, blank=True, null=True)
    Status = models.CharField(max_length=50, blank=True, null=True, default='Active')

    # Existing compatibility fields
    Module_key = models.CharField(max_length=100, blank=True, null=True)
    ProductCategory_id = models.ForeignKey(ProductCategory , on_delete=models.CASCADE,blank=True,null=True,related_name='product_categoryname')
    Product_Edition_id = models.ManyToManyField(ProductEdition,blank=True)
    ProductFeature_id = models.ManyToManyField(ProductFeature,blank=True)
    ProductCategory = models.CharField(max_length=50, blank=True, null=True)
    Route = models.CharField(max_length=100, blank=True, null=True)
    Icon = models.CharField(max_length=50, blank=True, null=True)
    Is_active = models.BooleanField(default=True, blank=True, null=True)
    Parent_Module = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='submodules')
    Permissions = models.JSONField(default=dict, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='CreatedModuleMaster', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='UpdatedModuleMaster', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    @property
    def Module_Name(self):
        return self.Module_name

    @Module_Name.setter
    def Module_Name(self, value):
        self.Module_name = value

    class Meta:
        db_table = 'ModuleMaster'
        ordering = ['-id']

    def save(self, *args, **kwargs):
        if not self.ModuleMasterId:
            self.ModuleMasterId = ModuleMaster_I()
        if not self.Module_Code:
            self.Module_Code = self.Module_key or self.ModuleMasterId
        if not self.Module_key:
            self.Module_key = self.Module_Code or self.ModuleMasterId
        if not self.Module_Name:
            self.Module_Name = self.Module_name or ''
        if not self.Module_name:
            self.Module_name = self.Module_Name or ''
        if self.Status and self.Status.lower() == 'active':
            self.Is_active = True
        elif self.Status and self.Status.lower() in ['inactive', 'disabled']:
            self.Is_active = False
        elif self.Is_active is not None and not self.Status:
            self.Status = 'Active' if self.Is_active else 'Inactive'
        super().save(*args, **kwargs)

    def __str__(self):
        return self.Module_Name or self.Module_name or self.ModuleMasterId or ''


class AdditionalUserMaster(models.Model):
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE)
    AdditionalUser_Id = models.CharField(max_length=20, unique=True)
    No_Of_Users = models.IntegerField(default=0)
    Amount_Per_User = models.FloatField(default=0.0, blank=True, null=True)
    Total_Amount = models.FloatField(default=0.0, blank=True, null=True)
    Tax = models.CharField(max_length=100, blank=True, null=True)
    TaxPercentage = models.FloatField(default=0, blank=True, null=True)
    TaxAmount = models.FloatField(default=0, blank=True, null=True)
    Currency_code = models.CharField(max_length=250,blank=True, null=True)
    Country = models.CharField(max_length=100,blank=True, null=True)
    Is_active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin,on_delete=models.CASCADE,related_name="created_AdditionalUserMaster",)
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(UserAdmin,on_delete=models.CASCADE,related_name="updated_AdditionalUserMaster",)
    Updated_Date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "AdditionalUserMaster"
        ordering = ['-id']


class Storagemaster(models.Model):
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE)
    Storage_Id = models.CharField(max_length=20)
    Name = models.CharField(max_length=100,blank=True,null=True)
    Price = models.FloatField()
    Tax = models.CharField(max_length=100, blank=True, null=True)
    TaxPercentage = models.FloatField(default=0, blank=True, null=True)
    TaxAmount = models.FloatField(default=0, blank=True, null=True)
    TotalAmount = models.FloatField(default=0, blank=True, null=True)
    Storage_Type = models.CharField(max_length=100,blank=True,null=True)
    Storage_Size = models.IntegerField()
    Country = models.CharField(max_length=100,blank=True,null=True)
    Currency = models.CharField(max_length=100,blank=True,null=True)
    Is_Deleted = models.BooleanField(default=False)
    Is_active = models.BooleanField(default=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_Storagemaster_SA1i')
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_storage_SA1i')
    Updated_Date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'Storagemaster'
        ordering = ['-id']


class Subscriptions(models.Model):
    STATUS_CHOICES = (
        ("pending_payment", "Pending Payment"),
        ("trial", "Trial"),
        ("active", "Active"),
        ("grace_period", "Grace Period"),
        ("suspended", "Suspended"),
        ("expired", "Expired"),
        ("cancelled", "Cancelled"),
    )

    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE,blank=True,null=True)
    Subscription_Id = models.CharField(max_length=20,blank=True,null=True)
    Customer_Name=models.CharField(max_length=1000,blank=True,null=True)
    Plan_Name=models.CharField(max_length=1000,blank=True,null=True)
    Product_Id = models.ForeignKey('ProductMaster', on_delete=models.CASCADE, blank=True, null=True, db_column='Product_Id', related_name='subscriptions')
    Customer_Id = models.ForeignKey(Account, on_delete=models.CASCADE,blank=True,null=True)
    Plan_Id = models.ForeignKey(Plan, on_delete=models.CASCADE,blank=True,null=True)
    SubscriptionDate = models.DateField(default=timezone.now,blank=True,null=True)
    Base_Users = models.IntegerField(default=0,blank=True,null=True)
    Basestorage_Size = models.IntegerField(default=0,blank=True,null=True)
    UnitPrice = models.FloatField(default=0,blank=True,null=True)
    Subscription_Name=models.CharField(max_length=100,blank=True,null=True)
    SubscriptionPeriod = models.CharField(max_length=30,blank=True,null=True)
    discount=models.FloatField(blank=True,null=True)
    TaxPercentage = models.FloatField(default=0,blank=True,null=True)
    TaxAmount = models.FloatField(default=0,blank=True,null=True)
    Transaction_Type = models.CharField(max_length=10,blank=True,null=True)
    SuscriptionAmount = models.FloatField(default=0,blank=True,null=True)
    Is_Deleted = models.BooleanField(default=False)
    Is_Archived = models.BooleanField(default=False,blank=True,null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES,blank=True,null=True)
    previous_subscription = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL)
    start_date = models.DateField(blank=True,null=True)
    end_date = models.DateField(null=True, blank=True)
    is_trial = models.BooleanField(default=False)
    Server_cost = models.FloatField(default=0,blank=True,null=True)
    Operation_cost = models.FloatField(default=0,blank=True,null=True)
    ##New fields
    Additional_users = models.IntegerField(blank=True, null=True)
    Additional_storage = models.IntegerField(blank=True, null=True)
    Additional_Addon = models.CharField(max_length=100,blank=True,null=True)
    AllocatedAddons = models.ManyToManyField(AddonMaster,blank=True)
    Storage_Id=models.ManyToManyField(Storagemaster,blank=True)
    Addtionaluser_Id =models.ManyToManyField(AdditionalUserMaster,blank=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_subscription_SA1i')
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_subscription_SA1i',blank=True,null=True)
    Updated_Date = models.DateTimeField(default=timezone.now)
    ##new fields need to migrate
    Renewal_Date = models.DateField(blank=True, null=True)
    Next_Renewal_Date = models.DateField(blank=True, null=True)
    Last_Payment_Status = models.CharField(max_length=20,blank=True,null=True)
    Auto_Renewal_Flag = models.BooleanField(default=False,blank=True,null=True)
    Subscription_History = models.CharField(max_length=1000,blank=True,null=True)


    # Subscription Billing Configuration
    Currency_Code = models.CharField(max_length=10, default='INR')
    Grace_Period_Days = models.PositiveIntegerField(default=0)
    Grace_Period_End_Date = models.DateField(blank=True, null=True)
    Billing_Anchor_Day = models.PositiveSmallIntegerField(blank=True, null=True)
    Recurring_Mandate_Authorized = models.BooleanField(default=False)

    # Trial Management
    Trial_Start_Date = models.DateField(blank=True, null=True)
    Trial_End_Date = models.DateField(blank=True, null=True)
    Trial_Converted_Date = models.DateTimeField(blank=True, null=True)

    # Cancellation Management
    Cancelled_Date = models.DateTimeField(blank=True, null=True)
    Cancellation_Reason = models.TextField(blank=True, null=True)

    # Suspension Management
    Suspended_Date = models.DateTimeField(blank=True, null=True)
    Suspension_Reason = models.TextField(blank=True, null=True)

    # Scheduled Renewal Terms (staged via Modify Terms)
    Scheduled_Plan_Id = models.ForeignKey(
        Plan,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='scheduled_renewal_subscriptions',
    )
    Renewal_Remarks = models.TextField(blank=True, null=True)



    @property
    def Product(self):
        return self.Product_Id

    class Meta:
        db_table = 'Subscriptions'
        ordering = ['-id']


class SubscriptionCoupon(models.Model):

    # Coupon Details
    Coupon_Code = models.CharField(max_length=50, unique=True)
    Coupon_Name = models.CharField(max_length=150)

    # Discount Configuration
    Discount_Type = models.CharField(max_length=20, blank=True, null=True)
    Discount_Value = models.DecimalField(max_digits=12, decimal_places=2)
    Currency_Code = models.CharField(max_length=10, blank=True, null=True)

    # Applicability Configuration
    Applicable_Products = models.ManyToManyField(ProductMaster, blank=True, related_name='Subscription_Coupons')
    Applicable_Plans = models.ManyToManyField(Plan, blank=True, related_name='Subscription_Coupons')
    Applicable_Type = models.CharField(max_length=20, blank=True, null=True)

    # Validity Configuration
    Valid_From = models.DateField()
    Valid_To = models.DateField()

    # Redemption Configuration
    Maximum_Redemptions = models.PositiveIntegerField(blank=True, null=True)
    Redemptions_Per_Tenant = models.PositiveIntegerField(default=1)

    # Status Management
    Status = models.CharField(max_length=20, blank=True, null=True)
    Apply_Renewals = models.BooleanField(default=True)
    Allow_Stacking = models.BooleanField(default=False)
    Is_Deleted = models.BooleanField(default=False)

    # Audit Fields
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='Created_SubscriptionCoupon', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='Updated_SubscriptionCoupon', blank=True, null=True)
    Updated_Date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'SubscriptionCoupon'
        ordering = ['-id']


class SubscriptionCouponRedemption(models.Model):
    # Coupon and Subscription Details
    Coupon_Id = models.ForeignKey(SubscriptionCoupon, on_delete=models.CASCADE, related_name='Redemptions',blank=True,null=True)
    Subscription_Id = models.ForeignKey(Subscriptions, on_delete=models.CASCADE, related_name='Coupon_Redemptions',blank=True,null=True)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE,blank=True,null=True)

    # Amount Details
    Original_Amount = models.DecimalField(max_digits=12, decimal_places=2)
    Discount_Amount = models.DecimalField(max_digits=12, decimal_places=2)
    Final_Amount = models.DecimalField(max_digits=12, decimal_places=2)
    Currency_Code = models.CharField(max_length=10, default='INR')

    # Billing and Redemption Details
    Billing_Reference = models.CharField(max_length=100, unique=True)
    Redeemed_Date = models.DateTimeField(default=timezone.now)

    Is_Deleted = models.BooleanField(default=False,blank=True,null=True)
    Created_By = models.ForeignKey(UserAdmin,on_delete=models.CASCADE,related_name='created_coupon_Redemption',blank=True,null=True)
    Created_Date = models.DateTimeField(default=timezone.now,blank=True,null=True)
    Updated_By = models.ForeignKey(UserAdmin,on_delete=models.CASCADE,related_name='updated_coupon_Redemption',blank=True,null=True)
    Updated_Date = models.DateTimeField(default=timezone.now,blank=True,null=True)


    class Meta:
        db_table = 'SubscriptionCouponRedemption'
        ordering = ['-id']


class SubscriptionHistory(models.Model):

    # Subscription and Action Details
    Subscription_Id = models.ForeignKey(Subscriptions, on_delete=models.CASCADE, related_name='Lifecycle_History')
    Action = models.CharField(max_length=30, blank=True,null=True)

    # History Details
    Old_Data = models.JSONField(default=dict, blank=True,null=True)
    New_Data = models.JSONField(default=dict, blank=True,null=True)
    Remarks = models.TextField(blank=True, null=True)

    # Audit Fields
    Is_Deleted = models.BooleanField(default=False,blank=True,null=True)
    Created_By = models.ForeignKey(UserAdmin,on_delete=models.CASCADE,related_name='created_Subscription_History',blank=True,null=True)
    Created_Date = models.DateTimeField(default=timezone.now,blank=True,null=True)
    Updated_By = models.ForeignKey(UserAdmin,on_delete=models.CASCADE,related_name='updated_Subscription_History',blank=True,null=True)
    Updated_Date = models.DateTimeField(default=timezone.now,blank=True,null=True)

    class Meta:
        db_table = 'SubscriptionHistory'
        ordering = ['-id']





class Invoice(models.Model):
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE)
    Subscription_Id = models.ForeignKey(Subscriptions, on_delete=models.CASCADE, blank=True, null=True)
    Product_Id = models.ForeignKey('ProductMaster', on_delete=models.CASCADE, blank=True, null=True, db_column='Product_Id', related_name='invoices')
    Invoice_Id = models.CharField(max_length=20)
    Customer_Id = models.ForeignKey(Account, on_delete=models.CASCADE)
    InvoiceFor = models.CharField(max_length=100,blank=True,null=True)
    Invoice_Code = models.CharField(max_length=250,blank=True,null=True)
    Invoice_Date = models.DateTimeField(default=timezone.now)
    InvoiceAmount = models.FloatField()
    TaxAmount = models.FloatField()
    NetAmount = models.FloatField()
    Is_Archived = models.BooleanField(default=False)
    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='Created_Invoice_SA1i')
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='Updated_Bysubtransaction_SA1i')
    Updated_Date = models.DateTimeField(default=timezone.now)
    ##new field
    Payment_Status=models.CharField(max_length=1000,blank=True,null=True)
    Is_Combined = models.BooleanField(default=False, blank=True, null=True)
    Subscriptions = models.ManyToManyField(Subscriptions, blank=True, related_name='combined_invoices')
    Products = models.ManyToManyField('ProductMaster', blank=True, related_name='combined_invoices')

    @property
    def Product(self):
        return self.Product_Id

    class Meta:
        db_table = 'Invoice'
        ordering = ['-id']


class InvoiceLineItem(models.Model):
    ITEM_TYPE_CHOICES = (
        ('plan', 'Plan'),
        ('addon', 'Addon'),
        ('license', 'License'),
        ('storage', 'Storage'),
        ('other', 'Other'),
    )

    Invoice_Id = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='items', db_column='Invoice_Id')
    Product_Id = models.ForeignKey('ProductMaster', on_delete=models.CASCADE, related_name='invoice_items', db_column='Product_Id')
    Subscription_Id = models.ForeignKey(Subscriptions, on_delete=models.SET_NULL, null=True, blank=True, related_name='invoice_items', db_column='Subscription_Id')
    Plan_Id = models.ForeignKey(Plan, on_delete=models.SET_NULL, null=True, blank=True, related_name='invoice_items', db_column='Plan_Id')
    Item_Type = models.CharField(max_length=50, default='plan', choices=ITEM_TYPE_CHOICES)
    Description = models.CharField(max_length=500, blank=True, null=True)
    Quantity = models.PositiveIntegerField(default=1)
    UnitPrice = models.FloatField(default=0.0)
    Tax = models.CharField(max_length=100, blank=True, null=True)
    TaxPercentage = models.FloatField(default=0.0)
    TaxAmount = models.FloatField(default=0.0)
    TotalAmount = models.FloatField(default=0.0)
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_Date = models.DateTimeField(default=timezone.now)
    Is_Deleted = models.BooleanField(default=False)

    class Meta:
        db_table = 'InvoiceLineItem'
        ordering = ['id']

    def __str__(self):
        return f"{self.Invoice_Id.Invoice_Id} - {self.Product_Id.Product_Code if self.Product_Id else ''}: {self.Description}"


class ProformaInvoice(models.Model):
    Organization_Id = models.ForeignKey(Userorganizationmaster,on_delete=models.CASCADE)
    Subscription_Id = models.ForeignKey(Subscriptions,on_delete=models.CASCADE,blank=True,null=True)
    Customer_Id = models.ForeignKey(Account,on_delete=models.CASCADE)
    Invoice_id = models.ForeignKey(Invoice,on_delete=models.CASCADE,blank=True,null=True)
    ProformaInvoice_Date = models.DateTimeField(default=timezone.now)
    ProformaInvoiceAmount = models.FloatField(blank=True,null=True)
    TaxAmount = models.FloatField(blank=True,null=True)
    NetAmount = models.FloatField(blank=True,null=True)
    ProformaInvoice_Status = models.CharField(max_length=100,default="generated",blank=True,null=True)
    Payment_Status = models.CharField(max_length=100,default="pending",blank=True,null=True)
    Email_Sent_Flag = models.BooleanField(default=False)
    Is_Archived = models.BooleanField(default=False)
    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin,on_delete=models.CASCADE,related_name='created_performance_invoice',blank=True,null=True)
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(UserAdmin,on_delete=models.CASCADE,related_name='updated_performance_invoice',blank=True,null=True)
    Updated_Date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "ProformaInvoice"
        ordering = ['-id']


class Payments(models.Model):

    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE)
    Subscription_Id = models.ForeignKey(Subscriptions, on_delete=models.CASCADE)
    Product_Id = models.ForeignKey('ProductMaster', on_delete=models.CASCADE, blank=True, null=True, db_column='Product_Id', related_name='payments')
    Invoice_Id = models.ForeignKey(Invoice, on_delete=models.CASCADE,blank=True,null=True)
    PerformanceInvoice_id = models.ForeignKey(ProformaInvoice,on_delete=models.CASCADE,blank=True,null=True)
    Payment_Id = models.CharField(max_length=20)
    Payment_Mode=models.CharField(max_length=10000,blank=True,null=True)
    Payment_details=models.CharField(max_length=1000000,blank=True,null=True)
    Transaction_No=models.CharField(max_length=10000,blank=True,null=True)
    Customer_Name=models.CharField(max_length=10000,blank=True,null=True)
    Invoice_Date=models.DateField(default=timezone.now)
    Payment_Date=models.DateField(default=timezone.now)
    Customer_Id = models.ForeignKey(Account, on_delete=models.CASCADE)
    InvoiceFor = models.CharField(max_length=100)
    InvoiceAmount = models.FloatField(default=0)
    TaxAmount = models.FloatField(default=0)
    NetAmount = models.FloatField(default=0)
    grossAmount= models.FloatField(default=0)
    paid_amount= models.FloatField(default=0)
    Is_Archived = models.BooleanField(default=False)
    Is_Deleted = models.BooleanField(default=False)
    status = models.CharField(max_length=20)  # success, failed
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE,related_name='created_Bypaymentdetails_SA')
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='Updated_Bypaymentdetails_SA')
    Updated_Date = models.DateTimeField(default=timezone.now)
    ##new fields
    razorpay_order_id = models.CharField(max_length=255, null=True, blank=True)
    razorpay_payment_id = models.CharField(max_length=255, null=True, blank=True)
    razorpay_signature = models.CharField(max_length=255, null=True, blank=True)

    @property
    def Product(self):
        return self.Product_Id

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if (
            is_new
            and self.pk is not None
            and not self.Is_Deleted
            and (self.status or '').strip().lower() not in ('failed', 'refunded', 'cancelled')
        ):
            ensure_activation_queue_for_legacy_payment(self)

    class Meta:
        db_table = 'Payments'
        ordering = ['-id']




class Renewal(models.Model):
    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_renewal_SAi1',blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_renewal_SAi1',blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now)
    Renewal_Id=models.CharField(max_length=20,unique=True,blank=True)
    old_Subscription_id=models.ForeignKey(Subscriptions,on_delete=models.CASCADE,blank=True, null=True)
    new_Subscription_id=models.ForeignKey(Subscriptions,on_delete=models.CASCADE,related_name='Updatedsubscriptionid',blank=True, null=True)
    Product_Id = models.ForeignKey('ProductMaster', on_delete=models.CASCADE, blank=True, null=True, db_column='Product_Id', related_name='renewals')
    Customer_Id = models.ForeignKey(Account,on_delete=models.CASCADE,null=True,blank=True)
    Customer_Name = models.CharField(max_length=100,blank=True)
    Producttype = models.CharField(max_length=1000, blank=True, null=True)
    PlanNetAmount = models.FloatField(blank=True,null= True)
    PlangrossAmount = models.FloatField(blank=True,null= True)
    PlanTaxAmount = models.FloatField(blank=True,null= True)
    Tax = models.CharField(max_length=100, blank=True, null=True)
    TaxPercentage = models.FloatField(default=0, blank=True, null=True)
    TaxAmount = models.FloatField(default=0, blank=True, null=True)
    proformaInvoice_id = models.ForeignKey(ProformaInvoice,on_delete=models.CASCADE,blank=True,null=True)
    proformainvoice_Flag = models.BooleanField(default=False,blank=True,null= True)
    Invoice_id = models.ForeignKey(Invoice,on_delete=models.CASCADE,blank=True,null=True)
    InvoicegenFlag = models.BooleanField(default=False)
    Invoiceemail_Sent_Flag = models.BooleanField(default=False,blank=True,null= True)
    proformaemail_Sent_Flag = models.BooleanField(default=False,blank=True,null= True)
    Requested_By = models.CharField(max_length=100,blank=True, null=True)
    Requestedusers = models.IntegerField(blank=True,null=True)
    status = models.CharField(max_length=100,blank=True,null= True)
    RequestedPlan_Id = models.ForeignKey(Plan,on_delete=models.CASCADE,blank=True,null=True)
    Renewal_Status = models.CharField(max_length=20,default="pending",blank=True,null= True)
    Approved_By = models.ForeignKey(UserAdmin,on_delete=models.CASCADE,null=True,blank=True,related_name="approved_renewals")
    Approved_Date = models.DateTimeField(null=True,blank=True)
    Rejected_Reason = models.TextField(null=True,blank=True)
    Payment_id = models.ForeignKey(Payments,on_delete=models.CASCADE,null=True,blank=True)
    Payment_Status = models.CharField(max_length=20,default="pending",blank=True,null= True)
    TenantSubscription_Id = models.IntegerField(default=0, blank=True, null=True)

    # Unified Renewal Cycle & Modern Billing Links (additive)
    RENEWAL_MODE_CHOICES = [
        ('manual', 'Manual'),
        ('automatic', 'Automatic'),
    ]
    Purchase_Order_Id = models.ForeignKey(
        'PurchaseActivation',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='renewal_records',
    )
    Purchase_Invoice_Id = models.ForeignKey(
        'PurchaseInvoice',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='renewal_records',
    )
    Renewal_Mode = models.CharField(max_length=20, choices=RENEWAL_MODE_CHOICES, default='manual', blank=True, null=True)
    Cycle_Key = models.CharField(max_length=100, unique=True, blank=True, null=True)
    Billing_Cycle = models.CharField(max_length=30, blank=True, null=True)
    Previous_Start_Date = models.DateField(blank=True, null=True)
    Previous_End_Date = models.DateField(blank=True, null=True)
    Renewal_Start_Date = models.DateField(blank=True, null=True)
    Renewal_End_Date = models.DateField(blank=True, null=True)
    Renewal_Due_Date = models.DateField(blank=True, null=True)
    Grace_Period_End_Date = models.DateField(blank=True, null=True)
    Plan_Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, blank=True, null=True)
    Addon_Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, blank=True, null=True)
    Discount_Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, blank=True, null=True)
    Coupon_Code = models.CharField(max_length=50, blank=True, null=True)
    Coupon_Discount = models.DecimalField(max_digits=12, decimal_places=2, default=0, blank=True, null=True)
    Taxable_Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, blank=True, null=True)
    Total_Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, blank=True, null=True)
    Currency = models.CharField(max_length=10, default='INR', blank=True, null=True)
    Renewed_Date = models.DateTimeField(blank=True, null=True)
    Renewed_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='completed_renewals',
    )

    @property
    def Product(self):
        return self.Product_Id

    class Meta:
        db_table = 'Renewal'
        ordering = ['-id']


class RenewalReminderLog(models.Model):
    Subscription_Id = models.ForeignKey(
        Subscriptions,
        on_delete=models.CASCADE,
        related_name='renewal_reminders',
    )
    Reminder_Type = models.CharField(max_length=30, default='manual')
    Channel = models.CharField(max_length=20, default='both')
    Recipient_Email = models.EmailField(blank=True, null=True)
    Subject = models.CharField(max_length=255, blank=True, default='')
    Message = models.TextField(blank=True, default='')
    Status = models.CharField(max_length=20, default='sent')
    Error_Message = models.TextField(blank=True, null=True)
    Sent_At = models.DateTimeField(default=timezone.now)
    Cycle_End_Date = models.DateField(blank=True, null=True)
    Dedupe_Key = models.CharField(max_length=120, unique=True, blank=True, null=True)
    Next_Reminder_Date = models.DateField(blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_renewal_reminders',
    )
    Created_Date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'RenewalReminderLog'
        ordering = ['-Sent_At', '-id']

class Addsubscriptionrequest(models.Model):
    Addonsubscriptionid= models.CharField(max_length=100,blank=True, null=True)
    Subscription_Id =models.ForeignKey(Subscriptions, on_delete=models.CASCADE)
    Product_Id = models.ForeignKey('ProductMaster', on_delete=models.CASCADE, blank=True, null=True, db_column='Product_Id', related_name='addon_subscription_requests')
    addonMasterid =models.ForeignKey(AddonMaster,on_delete=models.CASCADE,blank=True,null=True)  #changed
    Plan_Id =models.ForeignKey(Plan, on_delete=models.CASCADE)
    TenantSubscription_Id = models.IntegerField(default=0,blank=True,null=True)
    Customer_Id = models.ForeignKey(Account,on_delete=models.CASCADE,null=True,blank=True)
    Invoice_Id = models.ForeignKey(Invoice,on_delete=models.CASCADE,null=True,blank=True)
    proformaInvoiceid= models.ForeignKey(ProformaInvoice, on_delete=models.CASCADE,null=True,blank=True)
    Customername = models.CharField(max_length=100,blank=True,null=True)
    Planname = models.CharField(max_length=100,blank=True,null=True)
    RequestDate = models.DateField(default=date.today())
    Requested_By = models.CharField(max_length=100,blank=True, null=True)
    Requestedaddon = models.IntegerField(blank=True,null=True)
    addonPerAmount = models.IntegerField(blank=True,null=True)
    addonTotalAmount = models.IntegerField(blank=True,null=True)
    Tax = models.CharField(max_length=100, blank=True, null=True)
    TaxPercentage = models.FloatField(default=0, blank=True, null=True)
    TaxAmount = models.FloatField(default=0, blank=True, null=True)
    Currency_code = models.CharField(max_length=250,blank=True, null=True)
    Country = models.CharField(max_length=100,blank=True, null=True)
    proformaInvoiceflg = models.BooleanField(default=False)
    Invoiceflg = models.BooleanField(default=False)
    Paymentsflg = models.BooleanField(default=False)
    sync_status = models.CharField(max_length=100,blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='UsersubscriptionCreatedBy',blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now())
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='UserSubscriptionUpdatedBy',blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now())

    @property
    def Product(self):
        return self.Product_Id

    class Meta:
        db_table = 'Addsubscriptionrequest'
        ordering = ['-id']

class Additionallicenserequest(models.Model):
    Subscription_Id =models.ForeignKey(Subscriptions, on_delete=models.CASCADE)
    Product_Id = models.ForeignKey('ProductMaster', on_delete=models.CASCADE, blank=True, null=True, db_column='Product_Id', related_name='additional_license_requests')
    userMasterid =models.ForeignKey(AdditionalUserMaster,on_delete=models.CASCADE,blank=True,null=True)  #changed
    Plan_Id =models.ForeignKey(Plan, on_delete=models.CASCADE)
    TenantSubscription_Id = models.IntegerField(default=0,blank=True,null=True)
    Customer_Id = models.ForeignKey(Account,on_delete=models.CASCADE,null=True,blank=True)
    Invoice_Id = models.ForeignKey(Invoice,on_delete=models.CASCADE,null=True,blank=True)
    proformaInvoiceid= models.ForeignKey(ProformaInvoice, on_delete=models.CASCADE,null=True,blank=True)
    Licensereqid = models.CharField(max_length=100,blank=True,null=True)
    Customername = models.CharField(max_length=100,blank=True,null=True)
    Planname = models.CharField(max_length=100,blank=True,null=True)
    RequestDate = models.DateField(default=date.today())
    Requested_By = models.CharField(max_length=100,blank=True, null=True)
    Requestedusers = models.IntegerField(blank=True,null=True)
    UserPerAmount = models.IntegerField(blank=True,null=True)
    UserTotalAmount = models.IntegerField(blank=True,null=True)
    Tax = models.CharField(max_length=100, blank=True, null=True)
    TaxPercentage = models.FloatField(default=0, blank=True, null=True)
    TaxAmount = models.FloatField(default=0, blank=True, null=True)
    Currency_code = models.CharField(max_length=250,blank=True, null=True)
    Country = models.CharField(max_length=100,blank=True, null=True)
    proformaInvoiceflg = models.BooleanField(default=False)
    Invoiceflg = models.BooleanField(default=False)
    Paymentsflg = models.BooleanField(default=False)
    sync_status = models.CharField(max_length=100,blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='UserAddorcancellicenseCreatedBy',blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now())
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='UserAddorcancellicenseUpdatedBy',blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now())

    @property
    def Product(self):
        return self.Product_Id

    class Meta:
        db_table = 'Additionallicenserequest'
        ordering = ['-id']

class Additionalstoragerequest(models.Model):
    AddStorageRequestKey = models.CharField(max_length=100,blank=True,null=True)
    Subscription_Id = models.ForeignKey(Subscriptions, on_delete=models.CASCADE)
    Product_Id = models.ForeignKey('ProductMaster', on_delete=models.CASCADE, blank=True, null=True, db_column='Product_Id', related_name='additional_storage_requests')
    storageMasterid = models.ForeignKey(Storagemaster,on_delete=models.CASCADE,null=True,blank=True)
    Plan_Id =models.ForeignKey(Plan, on_delete=models.CASCADE)
    TenantSubscription_Id = models.IntegerField(default=0,blank=True,null=True)
    Customer_Id = models.ForeignKey(Account,on_delete=models.CASCADE,null=True,blank=True)
    Invoice_Id = models.ForeignKey(Invoice,on_delete=models.CASCADE,null=True,blank=True)
    proformaInvoiceid= models.ForeignKey(ProformaInvoice, on_delete=models.CASCADE,null=True,blank=True)
    Customername = models.CharField(max_length=100,blank=True,null=True)
    Planname = models.CharField(max_length=100,blank=True,null=True)
    RequestDate = models.DateField(default=date.today())
    Requested_By = models.CharField(max_length=100,blank=True, null=True)
    Requestedstorage = models.IntegerField(blank=True,null=True)
    storagePerAmount = models.IntegerField(blank=True,null=True)
    storageTotalAmount = models.IntegerField(blank=True,null=True)
    Tax = models.CharField(max_length=100, blank=True, null=True)
    TaxPercentage = models.FloatField(default=0, blank=True, null=True)
    TaxAmount = models.FloatField(default=0, blank=True, null=True)
    Currency_code = models.CharField(max_length=250,blank=True, null=True)
    Country = models.CharField(max_length=100,blank=True, null=True)
    proformaInvoiceflg = models.BooleanField(default=False)
    Invoiceflg = models.BooleanField(default=False)
    Paymentsflg = models.BooleanField(default=False)
    sync_status = models.CharField(max_length=100,blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='UseradditionalstorageCreatedBy',blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now())
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='UseradditionalstorageupdateddBy',blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now())

    @property
    def Product(self):
        return self.Product_Id

    class Meta:
        db_table = 'Additionalstoragerequest'
        ordering = ['-id']

class Cancelplans(models.Model):
    OrganizationId = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE)
    Cancelplan_Id = models.CharField(max_length=20,unique=True)
    Product_Id = models.ForeignKey('ProductMaster', on_delete=models.CASCADE, blank=True, null=True, db_column='Product_Id', related_name='cancel_plans')
    Plan_Name=models.CharField(max_length=100,blank=True)
    Domain_Name = models.CharField(max_length=100,blank=True)
    Customer_Name = models.CharField(max_length=100,blank=True)
    NoofUsers = models.IntegerField(blank=True)
    Expiry_Date = models.DateField(default=timezone.now)
    NextRenewal_Date = models.DateField(default=timezone.now)
    Pending_Payment = models.FloatField(blank=True)
    Is_Deleted = models.BooleanField(default=False)
    status = models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='Cancelplan_CreatedBy_S1iA')
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='Cancelplan_UpdatedBy_Si1A')
    Updated_Date = models.DateTimeField(default=timezone.now)

    @property
    def Product(self):
        return self.Product_Id

    class Meta:
        db_table = 'Cancelplans'
        ordering = ['-id']

# Re-exported from tenant_management app
from tenant_management.models import TenantLifecycleProfile


class WebsiteVistors(models.Model):

    VistorName = models.CharField(max_length=10000)
    VistorEmailID = models.EmailField(max_length=10000000)
    CompanyName = models.CharField(max_length=10000)

    class Meta:
        db_table = 'WebsiteVistors'
        ordering = ['-id']

class UserActivity(models.Model):

    ACTION_CHOICES = (
        ("login", "Login"),
        ("create_lead", "Create Lead"),
        ("view_dashboard", "View Dashboard"),
        ("export_report", "Export Report"),
        ("api_call", "API Call"),
        ("payment","Payment"),
    )

    # 🔥 IMPORTANT CHANGE
    external_user_id = models.CharField(max_length=100)
    instance = models.ForeignKey(TenantLifecycleProfile, on_delete=models.SET_NULL, blank=True, null=True)
    action = models.CharField(max_length=50, choices=ACTION_CHOICES)
    metadata = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-id']
        indexes = [
            models.Index(fields=["created_at"]),
            models.Index(fields=["external_user_id"]),
            models.Index(fields=["instance"]),
        ]
##created this model from crmuser

class UserMailConfiguration(models.Model):
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE)
    User_Id = models.ForeignKey(UserAdmin, on_delete=models.CASCADE,unique=True)
    SMTPHost = models.CharField(max_length=250)
    SMTPPort = models.CharField(max_length=25)
    IMAPHost = models.CharField(max_length=250)
    IMAPPort = models.CharField(max_length=25)
    MailId = models.EmailField(unique=True)
    MailPassword = models.CharField(max_length=250)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='Usercreateduseremail')
    Created_Date = models.DateTimeField(default=timezone.now())
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='Userupdateuseremail')
    Updated_Date = models.DateTimeField(default=timezone.now())

    class Meta:
        db_table = 'UserMailConfiguration'
        ordering = ['-id']

class AccountMailMaster(models.Model):
    MailId = models.CharField(max_length=25, unique=True)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE)
    MailConfiguration = models.ForeignKey(UserMailConfiguration, on_delete=models.CASCADE)
    MailSubject = models.CharField(max_length=25000)
    MailBody = models.TextField()
    file=models.CharField(max_length=2500000,null=True)
    Account_Id=models.ForeignKey(Account, on_delete=models.CASCADE)
    RecevierMailId = models.CharField(max_length=250)
    NoofTimesMailOpened = models.IntegerField(default=0)
    NoofTimesMailClicked = models.IntegerField(default=0)
    NoofTimesFileisDownloaded = models.IntegerField(default=0)
    RecevierResponded = models.BooleanField(default=False)
    MailBouned = models.BooleanField(default=False)
    MailReplied = models.BooleanField(default=False)
    MailSentDate = models.DateField(default=date.today())
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='AccountMailCreatedBy')
    Created_Date = models.DateTimeField(default=timezone.now())
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='AccountMailUpdatedBy')
    Updated_Date = models.DateTimeField(default=timezone.now())

    class Meta:
        db_table = 'AccountMailMaster'
        ordering = ['-id']

class AccountNotes(models.Model):
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE)
    AccountNotes_Id=models.CharField(unique=True, max_length=20)
    Subject=models.CharField(max_length=1000,blank=True)
    Account_Id=models.ForeignKey(Account, on_delete=models.CASCADE)
    Notes=models.CharField(max_length=10000)
    Active_Flag=models.BooleanField(default=False)
    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE)
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE,related_name="updateAccountNotes")
    Updated_Date = models.DateTimeField(default=timezone.now)
    class Meta:
        db_table ='AccountNotes'
        ordering = ['-id']

class AccountAddress(models.Model):
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE)
    Address_Id=models.ForeignKey(Useraddress,on_delete=models.CASCADE)
    Account_Id=models.ForeignKey(Account, on_delete=models.CASCADE)
    Active_Flag=models.BooleanField(default=False)
    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE)
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE,related_name="updateAccountAddress")
    Updated_Date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table ='AccountAddress'
        ordering = ['-id']

class AccountCommunication(models.Model):
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE)
    Communication_Id=models.CharField(unique=True, max_length=20)  # Need To Discuss
    Account_Id=models.ForeignKey(Account, on_delete=models.CASCADE)
    Active_Flag=models.BooleanField(default=False)
    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE)
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE,related_name="updateAccountCommunication") # Need To discuss & Change
    Updated_Date = models.DateTimeField(default=timezone.now)
    class Meta:
        db_table ='AccountCommunication'
        ordering = ['-id']

##used this model from crmuser
class Calls(models.Model):
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE)
    Call_Id=models.CharField(unique=True, max_length=20)
    Start_DateTime=models.DateTimeField(default=timezone.now)
    End_DateTime=models.DateTimeField(default=timezone.now)
    Duration=models.IntegerField(default=0)
    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE)
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE,related_name="UpdateCalls")
    Updated_Date = models.DateTimeField(default=timezone.now)
    class Meta:
        db_table ='Calls'
        ordering = ['-id']

class AccountCalls(models.Model):
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE)
    Call_Id=models.ForeignKey(Calls, on_delete=models.CASCADE)  # Need To Discuss
    Account_Id=models.ForeignKey(Account, on_delete=models.CASCADE)
    Active_Flag=models.BooleanField(default=False)
    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE)
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE,related_name="updateAccountCalls") # Need To discuss & Change
    Updated_Date = models.DateTimeField(default=timezone.now)
    class Meta:
        db_table ='AccountCalls'
        ordering = ['-id']

##used this model from crmuser
class UserRemainder(models.Model):
    RemainderDueDate=models.CharField(max_length=10000,blank=True)
    Remainder_Id=models.CharField(unique=True,max_length=100)
    Repeat_EveryDay=models.CharField(max_length=10000,blank=True)
    ReminderFor=models.CharField(max_length=10000,blank=True)
    RemainderMessage=models.CharField(max_length=10000,blank=True)
    Is_Deleted=models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='CreatedUserRemainder')
    Created_Date = models.DateField(default=date.today())
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='UpdatedUserRemainder')
    Updated_Date = models.DateField(default=date.today())

    class Meta:
        db_table = "UserRemainder"
        ordering = ['-id']

class AccountMeeting(models.Model):
    Subject=models.CharField(max_length=1000,blank=True)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE)
    AccountMeeting_Id=models.CharField(unique=True,max_length=100) # Need To Discuss
    Account_Id=models.ForeignKey(Account, on_delete=models.CASCADE)
    FromDate_Time=models.TimeField()
    ToDate_Time=models.TimeField()
    Date=models.DateField(default=date.today())
    Location=models.CharField(max_length=100)
    Venue=models.CharField(max_length=100)
    Details=models.CharField(max_length=100000,blank=True)
    Active_Flag=models.BooleanField(default=False)
    Is_Deleted = models.BooleanField(default=False)
    Reminder_Id=models.ForeignKey(UserRemainder, on_delete=models.CASCADE,blank=True,null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE)
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE,related_name="updateAccountMeeting") # Need To discuss & Change
    Updated_Date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table ='AccountMeeting'
        ordering = ['-id']


class UserFilesandUrls(models.Model):

    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE)
    FileID = models.CharField(max_length=250)
    FileName = models.CharField(max_length=250,unique=True)
    File = models.FileField(blank=True)
    Urls = models.CharField(max_length=250,blank=True)
    Description = models.TextField(default='')
    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE)
    Created_Date = models.DateTimeField(default=timezone.now())
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='UserUpdateFileAndUrl')
    Updated_Date = models.DateTimeField(default=timezone.now())

    class Meta:
        db_table ='UserFilesandUrls'
        ordering = ['-id']

##Account overview
class UserNotification(models.Model):
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE)
    Notification_Id = models.CharField(max_length=20, unique=True)
    NotificationModule = models.CharField(max_length=100, null=True)
    Notificationname = models.CharField(max_length=5000, null=True)
    NotificationMsg = models.CharField(max_length=50000, null=True)
    Notification_Time = models.DateTimeField(default=timezone.now)
    Is_Deleted = models.BooleanField(default=False)
    Open_flg = models.BooleanField(default=False)
    Created_By = models.ForeignKey(User, on_delete=models.CASCADE)
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(User, on_delete=models.CASCADE, related_name='updatednotification')
    Updated_Date = models.DateTimeField(default=timezone.now)
    # Shajitha -> to display the notification to superadmin and the partner
    Partner_Id = models.ForeignKey('partner.Partner',on_delete=models.CASCADE,related_name='PartnerNotifications',blank=True,null=True)
    PartnerTeamMember_Id = models.ForeignKey('partner.PartnerTeamMember',on_delete=models.CASCADE,related_name='PartnerTeamMemberNotifications',blank=True,null=True)


    class Meta:
        db_table = 'UserNotification'
        ordering = ['-id']

class AccountActivities(models.Model):

    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE)
    AccountActivities_Id=models.CharField(unique=True,max_length=20)
    Account_Id=models.ForeignKey(Account,on_delete=models.CASCADE)
    Task=models.CharField(max_length=10000)
    Task_Description=models.CharField(max_length=10000)
    Expected_Date=models.DateField(default=date.today())
    Subject=models.CharField(max_length=1000,blank=True)
    Expected_Time=models.TimeField()
    Activity_Type=models.CharField(max_length=100)
    Active_Flag=models.BooleanField(default=False)
    Reminder_Id=models.ForeignKey(UserRemainder, on_delete=models.CASCADE,blank=True,null=True)
    Is_Deleted = models.BooleanField(default=False)
    Default_Date = models.DateTimeField(default=timezone.now)
    Created_By = models.ForeignKey(User,on_delete=models.CASCADE,related_name="AccountActivities")
    Created_Date = models.DateField(default=date.today())
    Updated_By = models.ForeignKey(User,on_delete=models.CASCADE,related_name="UpdatedAccountActivities")
    Updated_Date = models.DateField(default=date.today())

    class Meta:
        db_table ='AccountActivities'
        ordering = ['-id']

class AccountHistory(models.Model):

    Document_Id=models.CharField(max_length=100,blank=True)
    # Record_Id=models.CharField(unique=True, max_length=20,blank=True)
    Module_Name=models.CharField(max_length=100,blank=True)
    Updated_Person=models.CharField(max_length=100,blank=True)
    Updated_Field = models.CharField(max_length=250,blank=True)
    Updated_Time = models.DateTimeField(default=timezone.now())
    Account_Id=models.ForeignKey(Account,on_delete=models.CASCADE)
    Modified_By=models.CharField(max_length=100,blank=True)
    Is_Deleted = models.BooleanField(default=False)
    Updated_By = models.ForeignKey(User, on_delete=models.CASCADE, related_name='updatedAccountHistory')
    Updated_Date = models.DateField(default=date.today())

    class Meta:

        db_table = 'AccountHistory'
        ordering = ['-id']

class InboxEmail(models.Model):
    unique_identifier = models.CharField(max_length=255, unique=True)
    subject = models.CharField(max_length=100000)
    Account_Id=models.ForeignKey(Account,on_delete=models.CASCADE,blank=True)
    sender = models.EmailField(max_length=10000000)  # Increase the max_length value
    recipient = models.EmailField(max_length=10000000)  # Increase the max_length value
    body = models.TextField(null=True)
    received_date = models.DateTimeField(null=True)

    class Meta:

        db_table="InboxEmail"
        ordering = ['-id']


from django.db import models
from django.utils import timezone
from datetime import timedelta


class OTPVerification(models.Model):
    email = models.EmailField(db_index=True)
    otp_hash = models.CharField(max_length=255)
    expires_at = models.DateTimeField()
    attempts = models.IntegerField(default=0)
    is_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "OTPVerification"
        ordering = ['-id']

    def is_expired(self):
        return timezone.now() > self.expires_at


##Ticket and task management
##the below tables are including project and task management

class UserSales(models.Model):

    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE,related_name="UserSalesORG")
    Sale_Id=models.CharField(unique=True,max_length=100)
    SalesUser_Id=models.ForeignKey(User, on_delete=models.CASCADE, related_name="updatedSalesUser")
    Po_Number =models.CharField(max_length=10000)
    Po_Date=models.DateField(default=date.today())
    Payment_Terms=models.CharField(max_length=1000000,blank=True,null=True)
    Delivery_Terms=models.CharField(max_length=1000000,blank=True,null=True)
    freight=models.CharField(max_length=10000,blank=True,null=True)
    Account_Id=models.ForeignKey(Account,on_delete=models.CASCADE)
    # Quotation_Id = models.ForeignKey(ProductOffer,on_delete=models.CASCADE)
    Price_Book=models.CharField(max_length=10000,blank=True,null=True)
    Total_Amount=models.FloatField(default=0.0)
    Net_Amount=models.FloatField(default=0.0)
    Sales_Person=models.CharField(max_length=200,blank=True,null=True)
    Note=models.CharField(max_length=10000000,blank=True,null=True)
    # Lead_Id=models.ForeignKey(UserQualifiedLeads, on_delete=models.CASCADE,blank=True,null=True)
    # Deal_Id=models.ForeignKey(Deal, on_delete=models.CASCADE,blank=True,null=True)
    Total_Discount=models.CharField(max_length=10000,blank=True,null=True)
    Customer_Name=models.CharField(max_length=1000)
    SalesOrder_Details=models.JSONField(blank=True,null=True)
    Spl_Discount=models.IntegerField(default=0,blank=True,null=True)
    ScheduledSalesOrder_Details=models.JSONField(blank=True,null=True)
    isSchedule = models.BooleanField(default=False)
    isScheduleClosed = models.BooleanField(default=False)
    Schedule_Status=models.CharField(max_length=1000)
    StatusTrack =models.CharField(max_length=1000,blank=True,null=True)
    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(User, on_delete=models.CASCADE,related_name="createdSalesOrder")
    Created_Date = models.DateField(default=date.today())
    Updated_By = models.ForeignKey(User, on_delete=models.CASCADE,related_name="updatedSalesOrder")
    Updated_Date = models.DateField(default=date.today())


    class Meta:
        db_table ='UserSales'
        ordering = ['-id']
class Project(models.Model):
    UserSales_Id= models.ForeignKey(UserSales, on_delete = models.CASCADE, blank=True, null=True)
    project_id = models.CharField(unique=True,max_length=255)
    project_name = models.CharField(max_length=255)
    Customer_Name = models.CharField(max_length=255,blank=True,null=True)
    Project_Iniit_No = models.CharField(max_length=255,blank=True,null=True)
    Project_Cost = models.FloatField(default=0.0,blank=True,null=True)
    project_description = models.TextField()
    project_duration = models.CharField(max_length=255)
    project_owner_id = models.ForeignKey(User, on_delete=models.CASCADE, related_name='owned_projects')
    project_owner=models.CharField(max_length=255,blank=True,null=True)
    Status = models.CharField(max_length=255,blank=True,null=True)
    project_estimation_start_date = models.DateTimeField(default=timezone.now)
    project_estimation_end_date = models.DateTimeField(default=timezone.now)
    Is_Deleted=models.BooleanField(default=False)
    Completion_Date = models.DateTimeField(blank=True, null=True)
    Created_By = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_projects')
    Created_Date = models.DateTimeField(default=timezone.now())
    Updated_By = models.ForeignKey(User, on_delete=models.CASCADE, related_name='updated_projects')
    Updated_Date = models.DateTimeField(default=timezone.now())
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE)
    class Meta:
        db_table = 'Project'
        ordering = ['-id']

#Task and Ticket Management

def Nonproject_TaskManagement_I():
    Task= Nonproject_TaskManagement.objects.all().order_by('id').last()
    if not Task:
        return "NPT" + "000000001"
    Tasking = Task.Nonproject_TaskManagement_Id
    Taski=int(Tasking[4:])
    Tas= Taski + 1
    Configur = "NPT" + str(Tas).zfill(9)
    return Configur

class Nonproject_TaskManagement(models.Model):
    Nonproject_TaskManagement_Id = models.CharField(max_length=100,blank=True,null=True,unique=True,default=Nonproject_TaskManagement_I)
    Project_Id = models.ForeignKey(Project, on_delete=models.CASCADE,blank=True, null=True)
    Project_Name = models.CharField(max_length=255,blank=True,null=True)
    TASK_STATUS_CHOICES = [('Non-Project', 'Non-Project'),('Project', 'Project')]
    Task_Type = models.CharField(max_length=255, choices=TASK_STATUS_CHOICES, default='Non-Project')
    Task_Name= models.CharField(max_length=255,blank=True,null=True)
    Task_Category= models.CharField(max_length=500,blank=True,null=True)
    Label = models.CharField(max_length=255,blank=True,null=True)
    Sprint = models.CharField(max_length=500,blank=True,null=True)
    Branch = models.CharField(max_length=500,blank=True,null=True)
    Priority = models.CharField(max_length=255,blank=True,null=True)
    Completion_Date = models.DateTimeField(default=timezone.now, blank=True,null=True)
    Closed_Date= models.DateTimeField(default=timezone.now, blank=True,null=True)
    Start_Date= models.DateTimeField(default=timezone.now, blank=True,null=True)
    Closed_Hours = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    Estimation_Hours = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    Completion_Hours = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    Assigned_To = models.ForeignKey(User, on_delete=models.CASCADE,related_name="Assignednametask" ,blank=True,null=True)
    Assigned_By = models.ForeignKey(User,on_delete=models.CASCADE,related_name='Assignedbynametask',blank=True,null=True)
    Reviewed_By = models.ForeignKey(User,on_delete=models.CASCADE,related_name='Reviewednametask',blank=True,null=True)
    STATUS_CHOICES = [('New', 'New'),('In Progress', 'In Progress'), ('Pending', 'Pending'), ('Completed', 'Completed')]
    Status = models.CharField(max_length=255, choices=STATUS_CHOICES, default='New')
    # SprintBacklog_Id= models.ForeignKey(SprintBacklog, on_delete=models.CASCADE,blank=True,null=True)
    Severity = models.CharField(max_length=255,blank=True,null=True)
    Environment= models.CharField(max_length=255,blank=True,null=True)
    Steps_To_Reproduce= models.TextField(blank=True, null=True)
    Expected_Result= models.TextField(blank=True, null=True)
    Actual_Result= models.TextField(blank=True, null=True)
    Remarks = models.CharField(max_length=10000,  blank=True, null=True)
    Attachment= models.ManyToManyField(UserFilesandUrls,blank=True,null=True, related_name='task_files_attachments')
    Description = models.TextField(blank=True, null=True)
    Child_Task = models.ManyToManyField('self', symmetrical=False, blank=True, related_name='Parent_task')
    Developer_Action_Flag= models.BooleanField(default=False)
    Assigned_History = models.JSONField(default=dict, blank=True, null= True)
    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(User,on_delete=models.CASCADE,blank=True,null=True,related_name='CreatedNonproject_TaskManagement')
    Created_Date = models.DateField(default=date.today())
    Updated_By = models.ForeignKey(User,on_delete=models.CASCADE,blank=True,null=True,related_name='UpdatedNonproject_TaskManagement')
    Updated_Date = models.DateField(default=date.today())

    class Meta:
        db_table = "Nonproject_TaskManagement"
        ordering = ['-id']



class TicketManagement(models.Model):

    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE)  #ITCRM
    Email_UID = models.CharField(max_length=255, blank=True, null=True, unique=True)
    TicketManagement_Id=models.CharField(unique=True,max_length=100)   #ITCRM
    Related_Module=models.CharField(max_length=1000,blank=True,null=True)   #ITCRM- Ticket title
    Mail_Id=models.EmailField(blank=True,null=True)
    STATUS_CHOICES = [('New', 'New'),('Open', 'Open'),('In Progress', 'In Progress'), ('Pending', 'Pending'), ('Testing', 'Testing'),('Fixed', 'Fixed'),('Reopen', 'Reopen')]
    Ticket_Status = models.CharField(max_length=255, choices=STATUS_CHOICES, default='New')   #ITCRM
    Assigned_Person=models.CharField(max_length=1000,blank=True,null=True)    #ITCRM
    PRIORITY_STATUS_CHOICES= [('P0-Critical', 'P0-Critical'), ('P1-High', 'P1-High'), ('P2-Medium', 'P2-Medium'), ('P3-Low', 'P3-Low')]
    Priority=models.CharField(max_length=1000,choices=PRIORITY_STATUS_CHOICES)    #ITCRM
    Name=models.CharField(max_length=1000,blank=True,null=True)
    Order_Number=models.CharField(max_length=1000,blank=True,null=True)
    Remarks=models.CharField(max_length=1000,blank=True,null=True)   #ITCRM
    Completion_Date = models.DateTimeField(default=timezone.now, blank=True,null=True) #added 03-04    #ITCRM
    Start_Date= models.DateTimeField(default=timezone.now, blank=True,null=True)  #added 03-04    #ITCRM
    Estimation_Hours = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)  #added 03-04    #ITCRM
    Completion_Hours = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)  #added 03-04    #ITCRM
    Closed_Hours = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)  #added 03-04    #ITCRM
    Attachment= models.ManyToManyField(UserFilesandUrls,blank=True,null=True, related_name='ticketmanagement_files_attachments')  #added 03-04   #ITCRM
    Due_Date=models.DateField(default=date.today(),blank=True,null=True)
    File=models.FileField(blank=True,null=True)
    Ticket_Description=models.CharField(max_length=100000)    #ITCRM
    Instance=models.CharField(max_length=1000,blank=True,null=True)
    # Type = models.ForeignKey(TicketTypeSupportConfiguration,on_delete=models.CASCADE, null=True, blank=True) # payment ,account,lead
    Type_Name = models.CharField(max_length=100, blank=True, null=True)  # To identify it (customer,Partner ,Internal)
    Type_Name = models.CharField(max_length=100, blank=True, null=True)  # To identify it (customer,Partner ,Internal)
    Category = models.CharField(max_length=250, blank=True, null=True)   #ITCRM
    Ticket_Level = models.CharField(max_length=100, blank=True, null=True)
    Allocated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Closed_Date = models.DateTimeField(blank=True, null=True)    #ITCRM
    Assigned_History= models.JSONField(default=dict, blank=True, null= True)    #ITCRM
    Assigned_To=models.ForeignKey(User, on_delete=models.CASCADE,related_name="updatedTicketManagement",blank=True,null=True )    #ITCRM
    Is_Deleted = models.BooleanField(default=False)    #ITCRM
    Created_By = models.ForeignKey(User, on_delete=models.CASCADE,blank=True,null=True)   #ITCRM
    Created_Date = models.DateTimeField(default=timezone.now)   #ITCRM
    Updated_By = models.ForeignKey(User, on_delete=models.CASCADE,related_name="updatedUserTicketManagement",blank=True,null=True)   #ITCRM
    Updated_Date = models.DateTimeField(default=timezone.now)   #ITCRM
    Partner_Id = models.ForeignKey('partner.Partner', on_delete=models.CASCADE,related_name="PartnerTicketManagement",blank=True,null=True )
    PartnerTeamMember_Id = models.ForeignKey('partner.PartnerTeamMember', on_delete=models.CASCADE,related_name="PartnerTeamMemberTicketManagement",blank=True,null=True )

    # New Fields :-
    Subject = models.CharField(max_length=1000, blank=True, null=True)
    Sub_Category = models.CharField(max_length=1000, blank=True, null=True)
    Impact = models.CharField(max_length=1000, blank=True, null=True)
    Urgency = models.CharField(max_length=1000, blank=True, null=True)
    Source = models.CharField(max_length=1000,  default='Portal', blank=True, null=True)
    Requester_Phone = models.CharField(max_length=1000, blank=True, null=True)
    Requester_Department = models.CharField(max_length=1000, blank=True, null=True)
    Requester_Location = models.CharField(max_length=1000, blank=True, null=True)
    Team = models.CharField(max_length=1000, blank=True, null=True)
    SLA = models.CharField(max_length=1000, blank=True, null=True)
    Backup_Assigned_To = models.ForeignKey(User,on_delete=models.CASCADE,null=True,blank=True, related_name="backup_ticket_assignments")
   
    # New Fields :-
    Tenant_Id = models.ForeignKey(TenantLifecycleProfile, on_delete=models.PROTECT, null=True, blank=True, related_name='tenant_tickets')
    Product_Id = models.ForeignKey(ProductMaster, on_delete=models.PROTECT, null=True, blank=True, related_name='product_tickets')
    # New Fields :-
    Tenant_Id = models.ForeignKey(TenantLifecycleProfile, on_delete=models.PROTECT, null=True, blank=True, related_name='tenant_tickets')
    Product_Id = models.ForeignKey(ProductMaster, on_delete=models.PROTECT, null=True, blank=True, related_name='product_tickets')

    class Meta:
        db_table ='TicketManagement'
        ordering = ['-id']





# audit history model
class AuditHistory(models.Model):
    Audit_Id = models.CharField(max_length=64, unique=True, blank=True, null=True)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.SET_NULL, blank=True, null=True, related_name='audit_organization')
    User_Id = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='audit_user')
    Module_Name = models.CharField(max_length=100)
    Table_Name = models.CharField(max_length=100)
    Record_Id = models.CharField(max_length=100)
    Action = models.CharField(max_length=50)
    Old_Data = models.JSONField(blank=True, null=True)
    New_Data = models.JSONField(blank=True, null=True)
    Description = models.TextField(blank=True, null=True)
    IP_Address = models.GenericIPAddressField(blank=True, null=True)
    User_Agent = models.CharField(max_length=500, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='audit_created_by')
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='audit_updated_by')
    Updated_Date = models.DateTimeField(blank=True, null=True)
    Action_Status = models.CharField(max_length=50, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False)

    class Meta:
        db_table = 'AuditHistory'
        ordering = ['-id']
        indexes = [
            models.Index(fields=['Table_Name', 'Record_Id']),
            models.Index(fields=['Organization_Id', 'Created_Date']),
            models.Index(fields=['User_Id', 'Created_Date']),
            models.Index(fields=['Is_Deleted']),
        ]


class ProductPricing(models.Model):
    Pricing_Id = models.CharField(max_length=50, unique=True)
    Pricing_Code = models.CharField(max_length=100, blank=True, null=True)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.SET_NULL, blank=True, null=True, related_name='org_product_pricings')
    Category_Id = models.ForeignKey(ProductCategory, on_delete=models.SET_NULL, blank=True, null=True, related_name='category_pricings')
    Product_Id = models.ForeignKey('ProductMaster', on_delete=models.CASCADE, related_name='product_pricings')
    Edition_Id = models.ForeignKey('ProductEdition', on_delete=models.SET_NULL, related_name='edition_pricings', blank=True, null=True)
    Plan_Id = models.ForeignKey('Plan', on_delete=models.SET_NULL, related_name='plan_pricings', blank=True, null=True)
    Country = models.CharField(max_length=100, blank=True, null=True)
    Region = models.CharField(max_length=100, blank=True, null=True)
    Currency = models.CharField(max_length=20, blank=True, null=True, default='INR')
    Currency_Symbol = models.CharField(max_length=10, blank=True, null=True, default='₹')
    Price = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    Billing_Cycle = models.CharField(max_length=30, blank=True, null=True, default='Monthly')
    Pricing_Model = models.CharField(max_length=50, blank=True, null=True, default='Per Tenant')
    Status = models.CharField(max_length=30, blank=True, null=True, default='Active')
    Effective_From = models.DateField(blank=True, null=True)
    Effective_To = models.DateField(blank=True, null=True)
    Tax_Treatment = models.CharField(max_length=50, blank=True, null=True, default='Exclusive of Tax')
    HSN_SAC_Code = models.CharField(max_length=100, blank=True, null=True)
    Tax_Rate = models.DecimalField(max_digits=6, decimal_places=2, blank=True, null=True)
    Tax_Label = models.CharField(max_length=50, blank=True, null=True)
    Configured_Tiers = models.JSONField(default=list, blank=True, null=True)
    Applicability = models.JSONField(default=dict, blank=True, null=True)
    Terms_And_Notes = models.TextField(blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='created_product_pricings')
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='updated_product_pricings')
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'ProductPricing'
        ordering = ['-id']


class ProductPriceHistory(models.Model):
    History_Id = models.CharField(max_length=50, unique=True)
    Product_Pricing = models.ForeignKey(ProductPricing, on_delete=models.CASCADE, related_name='price_history')
    Pricing_Id = models.CharField(max_length=50, blank=True, null=True)
    Product_Label = models.CharField(max_length=250, blank=True, null=True)
    Old_Price = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    New_Price = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    Currency = models.CharField(max_length=20, default='INR')
    Reason = models.TextField(blank=True, null=True)
    Changed_By_Name = models.CharField(max_length=150, blank=True, null=True)
    Changed_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='product_price_changes')
    Change_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Status = models.CharField(max_length=30, default='Applied')
    Is_Deleted = models.BooleanField(default=False)

    class Meta:
        db_table = 'ProductPriceHistory'
        ordering = ['-Change_Date', '-id']


# ==========================================
# License & Entitlement Management Models
# ==========================================

def _generate_prefixed_code(model_cls, field_name, prefix, width=9):
    """Generate sequential prefixed code without hyphen like PUR000000001."""
    values = model_cls.objects.filter(**{f"{field_name}__startswith": prefix}).values_list(field_name, flat=True)
    max_num = 0
    prefix_len = len(prefix)
    for raw_val in values:
        suffix = str(raw_val or '')[prefix_len:]
        if suffix.isdigit():
            num = int(suffix)
            if num > max_num:
                max_num = num
    next_num = max_num + 1
    candidate = f"{prefix}{str(next_num).zfill(width)}"
    while model_cls.objects.filter(**{field_name: candidate}).exists():
        next_num += 1
        candidate = f"{prefix}{str(next_num).zfill(width)}"
    return candidate


def LicenseMaster_I():
    return _generate_prefixed_code(LicenseMaster, 'License_Id', 'LIC', 9)


def LicenseEntitlement_I():
    return _generate_prefixed_code(LicenseEntitlement, 'Entitlement_Id', 'ENT', 9)


def LicenseAssignment_I():
    return _generate_prefixed_code(LicenseAssignment, 'Assignment_Id', 'LAS', 9)


def LicenseRenewal_I():
    return _generate_prefixed_code(LicenseRenewal, 'Renewal_Id', 'LRN', 9)


def _generate_license_key(product_obj=None):
    """Generate human-readable license key like PGT-CRM-100001."""
    import re
    prod_code = 'GEN'
    if product_obj is not None:
        raw_code = getattr(product_obj, 'Product_Code', None) or getattr(product_obj, 'Product_Name', None) or 'GEN'
        cleaned = re.sub(r'[^A-Za-z0-9]', '', str(raw_code).upper())
        if cleaned:
            prod_code = cleaned[:4]
    last_obj = LicenseMaster.objects.order_by('-id').first()
    next_seq = 100001
    if last_obj:
        digits = re.findall(r'\d+', str(last_obj.License_Key or ''))
        next_seq = (int(digits[-1]) + 1) if digits else (100000 + last_obj.id + 1)
    return f"PGT-{prod_code}-{next_seq}"


class LicenseMaster(models.Model):
    License_Id = models.CharField(max_length=50, unique=True, default=LicenseMaster_I)
    License_Key = models.CharField(max_length=100, unique=True, blank=True, null=True)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, blank=True, null=True)
    Customer_Id = models.ForeignKey('Account', on_delete=models.CASCADE, blank=True, null=True, related_name='licenses')
    Customer_Name = models.CharField(max_length=250, blank=True, null=True)
    Product_Id = models.ForeignKey('ProductMaster', on_delete=models.CASCADE, blank=True, null=True, related_name='product_licenses')
    Product_Name = models.CharField(max_length=250, blank=True, null=True)
    Plan_Id = models.ForeignKey('Plan', on_delete=models.SET_NULL, blank=True, null=True, related_name='plan_licenses')
    ProductEdition_id = models.ForeignKey('ProductEdition', on_delete=models.SET_NULL, blank=True, null=True, related_name='edition_licenses')
    Plan_Edition_Name = models.CharField(max_length=150, blank=True, null=True)
    Subscription_Id = models.ForeignKey('Subscriptions', on_delete=models.SET_NULL, blank=True, null=True, related_name='subscription_licenses')
    License_Type = models.CharField(max_length=50, default='Subscription', blank=True, null=True)
    Entitled_Users = models.IntegerField(default=0, blank=True, null=True)
    Assigned_Users = models.IntegerField(default=0, blank=True, null=True)
    Valid_From = models.DateField(default=timezone.localdate, blank=True, null=True)
    Valid_To = models.DateField(blank=True, null=True)
    Activated_On = models.DateField(default=timezone.localdate, blank=True, null=True)
    Last_Activity = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Status = models.CharField(max_length=50, default='Active', blank=True, null=True)
    Auto_Renew = models.BooleanField(default=True, blank=True, null=True)
    Notes = models.TextField(blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_license_master_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_license_master_set', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'LicenseMaster'
        ordering = ['-id']

    def save(self, *args, **kwargs):
        if not self.License_Id:
            self.License_Id = LicenseMaster_I()
        if not self.License_Key:
            self.License_Key = _generate_license_key(self.Product_Id)
        if self.Customer_Id and not self.Customer_Name:
            self.Customer_Name = (
                getattr(self.Customer_Id, 'Organization_Name', None)
                or getattr(self.Customer_Id, 'Contact_Name', None)
            )
        if self.Product_Id and not self.Product_Name:
            self.Product_Name = getattr(self.Product_Id, 'Product_Name', None)
        if not self.Plan_Edition_Name:
            if self.ProductEdition_id and getattr(self.ProductEdition_id, 'Edition_Name', None):
                self.Plan_Edition_Name = self.ProductEdition_id.Edition_Name
            elif self.Plan_Id and getattr(self.Plan_Id, 'Plan_Name', None):
                self.Plan_Edition_Name = self.Plan_Id.Plan_Name
        if self.Status in ('Suspended', 'Revoked', 'Expired', 'Inactive'):
            self.Is_Active = False
        elif self.Status in ('Active', 'Expiring'):
            self.Is_Active = True
        super().save(*args, **kwargs)

    def __str__(self):
        return self.License_Key or self.License_Id or ''


class LicenseEntitlement(models.Model):
    Entitlement_Id = models.CharField(max_length=50, unique=True, default=LicenseEntitlement_I)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, blank=True, null=True)
    License_Id = models.ForeignKey(LicenseMaster, on_delete=models.CASCADE, related_name='entitlements')
    Entitlement_Name = models.CharField(max_length=250, blank=True, null=True)
    Entitlement_Type = models.CharField(max_length=50, default='Feature', blank=True, null=True)
    Feature_Id = models.ForeignKey('ProductFeature', on_delete=models.SET_NULL, blank=True, null=True, related_name='license_entitlements')
    Addon_Id = models.ForeignKey('AddonMaster', on_delete=models.SET_NULL, blank=True, null=True, related_name='license_entitlements')
    Module_Id = models.ForeignKey('ModuleMaster', on_delete=models.SET_NULL, blank=True, null=True, related_name='license_entitlements')
    Qty_Limit = models.CharField(max_length=100, default='Included', blank=True, null=True)
    Limit_Value = models.IntegerField(blank=True, null=True)
    Used_Value = models.IntegerField(default=0, blank=True, null=True)
    Unit = models.CharField(max_length=50, blank=True, null=True)
    Status = models.CharField(max_length=50, default='Enabled', blank=True, null=True)
    Scope = models.CharField(max_length=50, blank=True, null=True)
    Description = models.TextField(blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_license_entitlement_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_license_entitlement_set', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'LicenseEntitlement'
        ordering = ['-id']

    def save(self, *args, **kwargs):
        if not self.Entitlement_Id:
            self.Entitlement_Id = LicenseEntitlement_I()
        if not self.Entitlement_Name:
            if self.Feature_Id and getattr(self.Feature_Id, 'Feature_Name', None):
                self.Entitlement_Name = self.Feature_Id.Feature_Name
            elif self.Addon_Id and getattr(self.Addon_Id, 'Addon_Name', None):
                self.Entitlement_Name = self.Addon_Id.Addon_Name
            elif self.Module_Id and getattr(self.Module_Id, 'Module_name', None):
                self.Entitlement_Name = self.Module_Id.Module_name
        if self.Status in ('Disabled', 'Suspended'):
            self.Is_Active = False
        elif self.Status == 'Enabled':
            self.Is_Active = True
        super().save(*args, **kwargs)

    def __str__(self):
        return self.Entitlement_Name or self.Entitlement_Id or ''


class LicenseAssignment(models.Model):
    Assignment_Id = models.CharField(max_length=50, unique=True, default=LicenseAssignment_I)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, blank=True, null=True)
    License_Id = models.ForeignKey(LicenseMaster, on_delete=models.CASCADE, related_name='assignments')
    Customer_Id = models.ForeignKey('Account', on_delete=models.SET_NULL, blank=True, null=True, related_name='license_assignments')
    Assigned_User_Id = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='assigned_licenses')
    Assignee_Name = models.CharField(max_length=250, blank=True, null=True)
    Assignee_Email = models.EmailField(blank=True, null=True)
    Role_Name = models.CharField(max_length=100, blank=True, null=True)
    Seats_Allocated = models.IntegerField(default=1, blank=True, null=True)
    Assigned_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Last_Active = models.DateTimeField(blank=True, null=True)
    Status = models.CharField(max_length=50, default='Active', blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_license_assignment_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_license_assignment_set', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'LicenseAssignment'
        ordering = ['-id']

    def save(self, *args, **kwargs):
        if not self.Assignment_Id:
            self.Assignment_Id = LicenseAssignment_I()
        if not self.Customer_Id and self.License_Id and self.License_Id.Customer_Id:
            self.Customer_Id = self.License_Id.Customer_Id
        super().save(*args, **kwargs)

    def __str__(self):
        return self.Assignee_Name or self.Assignment_Id or ''


class LicenseRenewal(models.Model):
    Renewal_Id = models.CharField(max_length=50, unique=True, default=LicenseRenewal_I)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, blank=True, null=True)
    License_Id = models.ForeignKey(LicenseMaster, on_delete=models.CASCADE, related_name='license_renewals')
    Previous_Valid_To = models.DateField(blank=True, null=True)
    New_Valid_To = models.DateField(blank=True, null=True)
    Extended_Days = models.IntegerField(default=0, blank=True, null=True)
    Renewal_Type = models.CharField(max_length=50, default='Manual Extension', blank=True, null=True)
    Renewal_Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, blank=True, null=True)
    Renewal_Status = models.CharField(max_length=50, default='Completed', blank=True, null=True)
    Renewal_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Notes = models.TextField(blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_license_renewal_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_license_renewal_set', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'LicenseRenewal'
        ordering = ['-id']

    def save(self, *args, **kwargs):
        if not self.Renewal_Id:
            self.Renewal_Id = LicenseRenewal_I()
        if self.Previous_Valid_To and self.New_Valid_To and not self.Extended_Days:
            self.Extended_Days = max(0, (self.New_Valid_To - self.Previous_Valid_To).days)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.Renewal_Id or ''


# ==========================================
# Trial Configuration (Single Table)
# ==========================================

def TrialConfiguration_I():
    return _generate_prefixed_code(TrialConfiguration, 'Trial_Id', 'TRL', 9)


class TrialConfiguration(models.Model):
    Trial_Id = models.CharField(max_length=50, unique=True, default=TrialConfiguration_I)
    Trial_Code = models.CharField(max_length=100, blank=True, null=True)
    Trial_Plan_Name = models.CharField(max_length=250)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, blank=True, null=True)
    Product_Id = models.ForeignKey('ProductMaster', on_delete=models.CASCADE, related_name='trial_configurations')
    Edition_Id = models.ForeignKey('ProductEdition', on_delete=models.SET_NULL, blank=True, null=True, related_name='trial_configurations')
    Plan_Id = models.ForeignKey('Plan', on_delete=models.SET_NULL, blank=True, null=True, related_name='trial_configurations')
    Category_Id = models.ForeignKey('ProductCategory', on_delete=models.SET_NULL, blank=True, null=True, related_name='trial_configurations')
    Trial_Duration_Days = models.PositiveIntegerField(default=14)
    Feature_Scope = models.CharField(max_length=50, default='Selected Features', blank=True, null=True)
    Enabled_Features = models.ManyToManyField('ProductFeature', blank=True, related_name='trial_configurations')
    Features_Summary = models.CharField(max_length=250, blank=True, null=True)
    Allow_Conversion_To_Paid = models.BooleanField(default=True, blank=True, null=True)
    Default_Converted_Plan_Id = models.ForeignKey('Plan', on_delete=models.SET_NULL, blank=True, null=True, related_name='converted_from_trials')
    Retain_Trial_Data = models.BooleanField(default=True, blank=True, null=True)
    Auto_Expire_Trial = models.BooleanField(default=True, blank=True, null=True)
    User_Limit = models.PositiveIntegerField(blank=True, null=True)
    Storage_Limit_GB = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    Trial_Rules = models.JSONField(default=dict, blank=True, null=True)
    Conversion_Settings = models.JSONField(default=dict, blank=True, null=True)
    Email_Notifications = models.JSONField(default=dict, blank=True, null=True)
    Description = models.TextField(blank=True, null=True)
    Status = models.CharField(max_length=30, default='Draft', blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_trial_config_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_trial_config_set', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'TrialConfiguration'
        ordering = ['-id']

    def save(self, *args, **kwargs):
        if not self.Trial_Id:
            self.Trial_Id = TrialConfiguration_I()
        if not self.Trial_Code:
            self.Trial_Code = self.Trial_Id
        if self.Product_Id and not self.Category_Id and getattr(self.Product_Id, 'Category_id', None):
            self.Category_Id = self.Product_Id.Category_id
        if self.Status:
            status_lower = str(self.Status).strip().lower()
            if status_lower == 'active':
                self.Is_Active = True
            elif status_lower in ('inactive', 'draft'):
                self.Is_Active = False
        super().save(*args, **kwargs)

    def __str__(self):
        return self.Trial_Plan_Name or self.Trial_Id or ''


# ==========================================
# Purchase & Activation Models
# ==========================================

def PurchaseActivation_I():
    return _generate_prefixed_code(PurchaseActivation, 'Purchase_Id', 'PUR', 9)


class PurchaseActivation(models.Model):
    Purchase_Id = models.CharField(max_length=50, unique=True, default=PurchaseActivation_I)
    Purchase_Code = models.CharField(max_length=100, blank=True, null=True)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, blank=True, null=True)
    Customer_Id = models.ForeignKey('Account', on_delete=models.CASCADE, blank=True, null=True, related_name='purchase_activations')
    Customer_Name = models.CharField(max_length=250, blank=True, null=True)
    Product_Id = models.ForeignKey('ProductMaster', on_delete=models.CASCADE, blank=True, null=True, related_name='purchase_activations')
    Product_Name = models.CharField(max_length=250, blank=True, null=True)
    Plan_Id = models.ForeignKey('Plan', on_delete=models.SET_NULL, blank=True, null=True, related_name='purchase_activations')
    Edition_Id = models.ForeignKey('ProductEdition', on_delete=models.SET_NULL, blank=True, null=True, related_name='purchase_activations')
    Plan_Edition_Name = models.CharField(max_length=150, blank=True, null=True)
    Purchase_Channel = models.CharField(max_length=100, default='Direct', blank=True, null=True)
    ORDER_TYPE_CHOICES = [
        ('new_subscription', 'New Subscription'),
        ('renewal', 'Renewal'),
        ('upgrade', 'Upgrade'),
        ('downgrade', 'Downgrade'),
    ]
    Order_Type = models.CharField(max_length=30, choices=ORDER_TYPE_CHOICES, default='new_subscription', blank=True, null=True)
    Renewal_Cycle_Key = models.CharField(max_length=100, unique=True, blank=True, null=True)
    Partner_Id = models.ForeignKey('partner.Partner', on_delete=models.SET_NULL, blank=True, null=True, related_name='purchase_activations')
    Purchase_Date = models.DateField(default=timezone.localdate, blank=True, null=True)
    Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, blank=True, null=True)
    Currency = models.CharField(max_length=10, default='INR', blank=True, null=True)
    Currency_Symbol = models.CharField(max_length=10, default='₹', blank=True, null=True)
    Payment_Status = models.CharField(max_length=50, default='Pending', blank=True, null=True)
    Activation_Status = models.CharField(max_length=50, default='Pending', blank=True, null=True)
    Activation_Date = models.DateTimeField(blank=True, null=True)
    License_Id = models.ForeignKey('LicenseMaster', on_delete=models.SET_NULL, blank=True, null=True, related_name='purchase_activations')
    Subscription_Id = models.ForeignKey('Subscriptions', on_delete=models.SET_NULL, blank=True, null=True, related_name='purchase_activations')
    # Payment_Id = models.ForeignKey('Payments', on_delete=models.SET_NULL, blank=True, null=True, related_name='purchase_activations')
    # Invoice_Id = models.ForeignKey('Invoice', on_delete=models.SET_NULL, blank=True, null=True, related_name='purchase_activations')
    License_Valid_From = models.DateField(blank=True, null=True)
    License_Valid_To = models.DateField(blank=True, null=True)
    Entitled_Users = models.IntegerField(default=0, blank=True, null=True)
    Assigned_Users = models.IntegerField(default=0, blank=True, null=True)
    Addons_Count = models.IntegerField(default=0, blank=True, null=True)
    Allocated_Addons = models.ManyToManyField('AddonMaster', blank=True, related_name='purchase_activations')
    Activation_Timeline = models.JSONField(default=list, blank=True, null=True)
    Failure_Reason = models.TextField(blank=True, null=True)
    Notes = models.TextField(blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_purchase_activation_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_purchase_activation_set', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'PurchaseActivation'
        ordering = ['-id']

    def build_default_timeline(self):
        now_iso = timezone.now().isoformat()
        act_ts = self.Activation_Date.isoformat() if self.Activation_Date else now_iso
        pay_lower = (self.Payment_Status or '').lower()
        act_lower = (self.Activation_Status or '').lower()
        timeline = [
            {
                'step': 'Purchase Received',
                'status': 'completed',
                'timestamp': (self.Created_Date.isoformat() if self.Created_Date else now_iso),
            }
        ]
        if pay_lower == 'paid':
            timeline.append({'step': 'Payment Confirmed', 'status': 'completed', 'timestamp': now_iso})
        elif pay_lower == 'failed':
            timeline.append({'step': 'Payment Failed', 'status': 'failed', 'timestamp': now_iso})
        else:
            timeline.append({'step': 'Payment Pending', 'status': 'pending', 'timestamp': now_iso})

        if act_lower == 'activated':
            timeline.append({'step': 'License Provisioned', 'status': 'completed', 'timestamp': act_ts})
            if self.Addons_Count:
                timeline.append({'step': f'Add-ons Activated ({self.Addons_Count})', 'status': 'completed', 'timestamp': act_ts})
            timeline.append({'step': 'Activation Completed', 'status': 'completed', 'timestamp': act_ts})
        elif act_lower == 'failed':
            timeline.append({'step': 'Activation Failed', 'status': 'failed', 'timestamp': now_iso})
        else:
            timeline.append({'step': 'Awaiting Activation', 'status': 'pending', 'timestamp': now_iso})
        return timeline

    def save(self, *args, **kwargs):
        if not self.Purchase_Id:
            self.Purchase_Id = PurchaseActivation_I()
        if not self.Purchase_Code:
            self.Purchase_Code = self.Purchase_Id
        if self.Customer_Id and not self.Customer_Name:
            self.Customer_Name = (
                getattr(self.Customer_Id, 'Organization_Name', None)
                or getattr(self.Customer_Id, 'Contact_Name', None)
            )
        if self.Product_Id and not self.Product_Name:
            self.Product_Name = getattr(self.Product_Id, 'Product_Name', None)
        if not self.Plan_Edition_Name:
            if self.Edition_Id and getattr(self.Edition_Id, 'Edition_Name', None):
                self.Plan_Edition_Name = self.Edition_Id.Edition_Name
            elif self.Plan_Id and getattr(self.Plan_Id, 'Plan_Name', None):
                self.Plan_Edition_Name = self.Plan_Id.Plan_Name
        if (self.Activation_Status or '').lower() == 'activated' and not self.Activation_Date:
            self.Activation_Date = timezone.now()
        if (self.Activation_Status or '').lower() in ('failed', 'cancelled'):
            self.Is_Active = False
        elif (self.Activation_Status or '').lower() in ('activated', 'pending', 'in progress'):
            self.Is_Active = True
        if not self.Activation_Timeline:
            self.Activation_Timeline = self.build_default_timeline()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.Purchase_Id or ''


# ==========================================
# Activations & Activation Queue Models
# ==========================================

def ActivationRecord_I():
    return _generate_prefixed_code(ActivationRecord, 'Activation_Id', 'ACT', 9)


def ActivationQueueRequest_I():
    return _generate_prefixed_code(ActivationQueueRequest, 'Request_Id', 'AQ', 9)


class ActivationRecord(models.Model):
    Activation_Id = models.CharField(max_length=50, unique=True, default=ActivationRecord_I)
    Activation_Code = models.CharField(max_length=100, blank=True, null=True)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, blank=True, null=True)
    Purchase_Id = models.ForeignKey(PurchaseActivation, on_delete=models.SET_NULL, blank=True, null=True, related_name='activation_records')
    Customer_Id = models.ForeignKey('Account', on_delete=models.CASCADE, blank=True, null=True, related_name='activation_records')
    Customer_Name = models.CharField(max_length=250, blank=True, null=True)
    Product_Id = models.ForeignKey('ProductMaster', on_delete=models.CASCADE, blank=True, null=True, related_name='activation_records')
    Product_Name = models.CharField(max_length=250, blank=True, null=True)
    Plan_Id = models.ForeignKey('Plan', on_delete=models.SET_NULL, blank=True, null=True, related_name='activation_records')
    Edition_Id = models.ForeignKey('ProductEdition', on_delete=models.SET_NULL, blank=True, null=True, related_name='activation_records')
    Plan_Edition_Name = models.CharField(max_length=150, blank=True, null=True)
    License_Id = models.ForeignKey('LicenseMaster', on_delete=models.SET_NULL, blank=True, null=True, related_name='activation_records')
    License_Key = models.CharField(max_length=120, blank=True, null=True)
    Subscription_Id = models.ForeignKey('Subscriptions', on_delete=models.SET_NULL, blank=True, null=True, related_name='activation_records')
    Activated_On = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Valid_From = models.DateField(default=timezone.localdate, blank=True, null=True)
    Valid_To = models.DateField(blank=True, null=True)
    Renewal_Count = models.IntegerField(default=0, blank=True, null=True)
    Entitled_Users = models.IntegerField(default=0, blank=True, null=True)
    Assigned_Users = models.IntegerField(default=0, blank=True, null=True)
    Storage_Limit_GB = models.DecimalField(max_digits=10, decimal_places=2, default=0, blank=True, null=True)
    Core_Modules = models.CharField(max_length=500, blank=True, null=True)
    Addons_Names = models.CharField(max_length=500, blank=True, null=True)
    Addons_Count = models.IntegerField(default=0, blank=True, null=True)
    Allocated_Addons = models.ManyToManyField('AddonMaster', blank=True, related_name='activation_records')
    Entitlements_Summary = models.JSONField(default=dict, blank=True, null=True)
    Activation_Timeline = models.JSONField(default=list, blank=True, null=True)
    Status = models.CharField(max_length=50, default='Active', blank=True, null=True)
    Failure_Reason = models.TextField(blank=True, null=True)
    Notes = models.TextField(blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_activation_record_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_activation_record_set', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'ActivationRecord'
        ordering = ['-id']

    def build_default_timeline(self):
        act_ts = self.Activated_On.isoformat() if self.Activated_On else timezone.now().isoformat()
        status_lower = (self.Status or '').lower()
        if status_lower == 'failed':
            return [
                {'step': 'Purchase Completed', 'status': 'completed', 'timestamp': act_ts},
                {'step': 'Activation Failed', 'status': 'failed', 'timestamp': act_ts},
            ]
        if status_lower == 'pending':
            return [
                {'step': 'Purchase Completed', 'status': 'completed', 'timestamp': act_ts},
                {'step': 'Awaiting Activation', 'status': 'pending', 'timestamp': act_ts},
            ]
        steps = [
            {'step': 'Purchase Completed', 'status': 'completed', 'timestamp': act_ts},
            {'step': 'License Provisioned', 'status': 'completed', 'timestamp': act_ts},
        ]
        if self.Addons_Count:
            steps.append({'step': f'Add-ons Activated ({self.Addons_Count})', 'status': 'completed', 'timestamp': act_ts})
        steps.append({'step': 'Activation Completed', 'status': 'completed', 'timestamp': act_ts})
        return steps

    def save(self, *args, **kwargs):
        if not self.Activation_Id:
            self.Activation_Id = ActivationRecord_I()
        if not self.Activation_Code:
            self.Activation_Code = self.Activation_Id
        if self.Customer_Id and not self.Customer_Name:
            self.Customer_Name = (
                getattr(self.Customer_Id, 'Organization_Name', None)
                or getattr(self.Customer_Id, 'Contact_Name', None)
            )
        if self.Product_Id and not self.Product_Name:
            self.Product_Name = getattr(self.Product_Id, 'Product_Name', None)
        if not self.Plan_Edition_Name:
            if self.Edition_Id and getattr(self.Edition_Id, 'Edition_Name', None):
                self.Plan_Edition_Name = self.Edition_Id.Edition_Name
            elif self.Plan_Id and getattr(self.Plan_Id, 'Plan_Name', None):
                self.Plan_Edition_Name = self.Plan_Id.Plan_Name
        if self.License_Id and not self.License_Key:
            self.License_Key = getattr(self.License_Id, 'License_Key', None)
        if (self.Status or '').lower() in ('deactivated', 'revoked', 'failed', 'expired'):
            self.Is_Active = False
        elif (self.Status or '').lower() in ('active', 'pending'):
            self.Is_Active = True
        if not self.Activation_Timeline:
            self.Activation_Timeline = self.build_default_timeline()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.Activation_Id or ''


class ActivationQueueRequest(models.Model):
    Request_Id = models.CharField(max_length=50, unique=True, default=ActivationQueueRequest_I)
    Request_Code = models.CharField(max_length=100, blank=True, null=True)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, blank=True, null=True)
    Purchase_Id = models.ForeignKey(PurchaseActivation, on_delete=models.SET_NULL, blank=True, null=True, related_name='queue_requests')
    Activation_Id = models.ForeignKey(ActivationRecord, on_delete=models.SET_NULL, blank=True, null=True, related_name='queue_requests')
    Customer_Id = models.ForeignKey('Account', on_delete=models.CASCADE, blank=True, null=True, related_name='activation_queue_requests')
    Customer_Name = models.CharField(max_length=250, blank=True, null=True)
    Product_Id = models.ForeignKey('ProductMaster', on_delete=models.CASCADE, blank=True, null=True, related_name='activation_queue_requests')
    Product_Name = models.CharField(max_length=250, blank=True, null=True)
    Plan_Id = models.ForeignKey('Plan', on_delete=models.SET_NULL, blank=True, null=True, related_name='activation_queue_requests')
    Edition_Id = models.ForeignKey('ProductEdition', on_delete=models.SET_NULL, blank=True, null=True, related_name='activation_queue_requests')
    Plan_Edition_Name = models.CharField(max_length=150, blank=True, null=True)
    License_Id = models.ForeignKey('LicenseMaster', on_delete=models.SET_NULL, blank=True, null=True, related_name='activation_queue_requests')
    Request_Type = models.CharField(max_length=50, default='Activation', blank=True, null=True)
    Requested_On = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Requested_By = models.CharField(max_length=250, blank=True, null=True)
    Priority = models.CharField(max_length=30, default='Medium', blank=True, null=True)
    Status = models.CharField(max_length=50, default='Pending', blank=True, null=True)
    Approval_Status = models.CharField(max_length=50, default='Pending', blank=True, null=True)
    Is_Approved = models.BooleanField(default=False, blank=True, null=True)
    Assigned_Reviewer = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='assigned_queue_requests')
    Reviewed_At = models.DateTimeField(blank=True, null=True)
    Processed_At = models.DateTimeField(blank=True, null=True)
    Processing_Time_Minutes = models.IntegerField(blank=True, null=True)
    Rejection_Reason = models.TextField(blank=True, null=True)
    Notes = models.TextField(blank=True, null=True)
    Activation_Process = models.JSONField(default=list, blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_activation_queue_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_activation_queue_set', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'ActivationQueueRequest'
        ordering = ['-id']

    def build_default_process(self):
        req_ts = self.Requested_On.isoformat() if self.Requested_On else timezone.now().isoformat()
        rev_ts = self.Reviewed_At.isoformat() if self.Reviewed_At else None
        proc_ts = self.Processed_At.isoformat() if self.Processed_At else None
        st = (self.Status or 'Pending').lower()
        return [
            {'step': 'Request Received', 'status': 'completed', 'timestamp': req_ts},
            {
                'step': 'Under Review',
                'status': 'completed' if st in ('approved', 'rejected') else ('in_progress' if st == 'in review' else 'pending'),
                'timestamp': rev_ts,
            },
            {
                'step': 'Approval & Provisioning',
                'status': 'completed' if st == 'approved' else ('rejected' if st == 'rejected' else 'pending'),
                'timestamp': proc_ts,
            },
            {
                'step': 'Activation & Notification',
                'status': 'completed' if st == 'approved' else 'pending',
                'timestamp': proc_ts,
            },
        ]

    def save(self, *args, **kwargs):
        if not self.Request_Id:
            self.Request_Id = ActivationQueueRequest_I()
        if not self.Request_Code:
            self.Request_Code = self.Request_Id
        if self.Customer_Id and not self.Customer_Name:
            self.Customer_Name = (
                getattr(self.Customer_Id, 'Organization_Name', None)
                or getattr(self.Customer_Id, 'Contact_Name', None)
            )
        if self.Product_Id and not self.Product_Name:
            self.Product_Name = getattr(self.Product_Id, 'Product_Name', None)
        if not self.Plan_Edition_Name:
            if self.Edition_Id and getattr(self.Edition_Id, 'Edition_Name', None):
                self.Plan_Edition_Name = self.Edition_Id.Edition_Name
            elif self.Plan_Id and getattr(self.Plan_Id, 'Plan_Name', None):
                self.Plan_Edition_Name = self.Plan_Id.Plan_Name
        if self.Processed_At and self.Requested_On and self.Processing_Time_Minutes is None:
            delta_secs = max(0, (self.Processed_At - self.Requested_On).total_seconds())
            self.Processing_Time_Minutes = int(round(delta_secs / 60.0))
        if (self.Status or '').lower() == 'rejected':
            self.Is_Active = False
        else:
            self.Is_Active = True
        status_lower = (self.Status or '').strip().lower()
        approval_lower = (self.Approval_Status or '').strip().lower()
        if status_lower == 'rejected' or approval_lower == 'rejected':
            self.Approval_Status = 'Rejected'
            self.Is_Approved = False
        elif status_lower == 'approved' or approval_lower == 'approved' or self.Is_Approved is True:
            self.Approval_Status = 'Approved'
            self.Is_Approved = True
        else:
            if not self.Approval_Status:
                self.Approval_Status = 'Pending'
            if self.Is_Approved is None:
                self.Is_Approved = False
        if not self.Activation_Process:
            self.Activation_Process = self.build_default_process()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.Request_Id or ''


# ==========================================
# Purchase Payment Transactions & Invoices
# ==========================================

def PurchasePaymentTransaction_I():
    return _generate_prefixed_code(PurchasePaymentTransaction, 'Transaction_Id', 'TXN', 9)


def _generate_order_id():
    return _generate_prefixed_code(PurchasePaymentTransaction, 'Order_Id', 'ORD', 9)


def PurchaseInvoice_I():
    return _generate_prefixed_code(PurchaseInvoice, 'Invoice_No', 'INV', 9)


class PurchasePaymentTransaction(models.Model):
    Transaction_Id = models.CharField(max_length=50, unique=True, default=PurchasePaymentTransaction_I)
    Transaction_Code = models.CharField(max_length=100, blank=True, null=True)
    Order_Id = models.CharField(max_length=100, blank=True, null=True)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, blank=True, null=True)
    Purchase_Id = models.ForeignKey(PurchaseActivation, on_delete=models.SET_NULL, blank=True, null=True, related_name='payment_transactions')
    Invoice_Id = models.ForeignKey('PurchaseInvoice', on_delete=models.PROTECT, blank=True, null=True, related_name='payment_transactions')
    Request_Key = models.UUIDField(null=True, blank=True, unique=True, editable=False)
    Legacy_Payment_Id = models.ForeignKey('Payments', on_delete=models.SET_NULL, blank=True, null=True, related_name='purchase_transactions')
    Customer_Id = models.ForeignKey('Account', on_delete=models.CASCADE, blank=True, null=True, related_name='purchase_payment_transactions')
    Customer_Name = models.CharField(max_length=250, blank=True, null=True)
    Product_Id = models.ForeignKey('ProductMaster', on_delete=models.CASCADE, blank=True, null=True, related_name='purchase_payment_transactions')
    Product_Name = models.CharField(max_length=250, blank=True, null=True)
    Plan_Id = models.ForeignKey('Plan', on_delete=models.SET_NULL, blank=True, null=True, related_name='purchase_payment_transactions')
    Edition_Id = models.ForeignKey('ProductEdition', on_delete=models.SET_NULL, blank=True, null=True, related_name='purchase_payment_transactions')
    Plan_Edition_Name = models.CharField(max_length=150, blank=True, null=True)
    Transaction_Type = models.CharField(max_length=50, default='Purchase', blank=True, null=True)
    Payment_Method = models.CharField(max_length=100, default='Razorpay (UPI)', blank=True, null=True)
    Payment_Ref_No = models.CharField(max_length=150, blank=True, null=True)
    Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, blank=True, null=True)
    Refunded_Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, blank=True, null=True)
    Currency = models.CharField(max_length=10, default='INR', blank=True, null=True)
    Currency_Symbol = models.CharField(max_length=10, default='₹', blank=True, null=True)
    Transaction_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Status = models.CharField(max_length=50, default='Success', blank=True, null=True)
    Payment_Timeline = models.JSONField(default=list, blank=True, null=True)
    Failure_Reason = models.TextField(blank=True, null=True)
    Notes = models.TextField(blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_purchase_txn_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_purchase_txn_set', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'PurchasePaymentTransaction'
        ordering = ['-id']

    def build_default_timeline(self):
        txn_ts = self.Transaction_Date.isoformat() if self.Transaction_Date else timezone.now().isoformat()
        st = (self.Status or 'Pending').lower()
        steps = [{'step': 'Payment Initiated', 'status': 'completed', 'timestamp': txn_ts}]
        if st in ('success', 'paid'):
            steps.append({'step': 'Payment Successful', 'status': 'completed', 'timestamp': txn_ts})
            if self.Purchase_Id and (self.Purchase_Id.Activation_Status or '').lower() == 'activated':
                steps.append({'step': 'License Activated', 'status': 'completed', 'timestamp': txn_ts})
        elif st == 'refunded':
            steps.append({'step': 'Payment Successful', 'status': 'completed', 'timestamp': txn_ts})
            steps.append({'step': 'Payment Refunded', 'status': 'completed', 'timestamp': txn_ts})
        elif st == 'failed':
            steps.append({'step': 'Payment Failed', 'status': 'failed', 'timestamp': txn_ts})
        else:
            steps.append({'step': 'Payment Pending', 'status': 'pending', 'timestamp': txn_ts})
        return steps

    def save(self, *args, **kwargs):
        save = super().save
        if self.Invoice_Id_id:
            from .purchase_billing import save_invoice_payment
            return save_invoice_payment(self, save, args, kwargs)
        return self._save_transaction(save, args, kwargs)

    def _save_transaction(self, save, args, kwargs):
        is_new = self.pk is None
        if not self.Transaction_Id:
            self.Transaction_Id = PurchasePaymentTransaction_I()
        if not self.Transaction_Code:
            self.Transaction_Code = self.Transaction_Id
        if not self.Order_Id:
            self.Order_Id = _generate_order_id()
        if self.Customer_Id and not self.Customer_Name:
            self.Customer_Name = (
                getattr(self.Customer_Id, 'Organization_Name', None)
                or getattr(self.Customer_Id, 'Contact_Name', None)
            )
        if self.Product_Id and not self.Product_Name:
            self.Product_Name = getattr(self.Product_Id, 'Product_Name', None)
        if not self.Plan_Edition_Name:
            if self.Edition_Id and getattr(self.Edition_Id, 'Edition_Name', None):
                self.Plan_Edition_Name = self.Edition_Id.Edition_Name
            elif self.Plan_Id and getattr(self.Plan_Id, 'Plan_Name', None):
                self.Plan_Edition_Name = self.Plan_Id.Plan_Name
        if (self.Status or '').lower() in ('failed', 'refunded'):
            self.Is_Active = False
        else:
            self.Is_Active = True
        if not self.Payment_Timeline:
            self.Payment_Timeline = self.build_default_timeline()
        save(*args, **kwargs)
        if (
            is_new
            and not self.Invoice_Id_id
            and self.pk is not None
            and not self.Is_Deleted
            and (self.Status or 'Success').strip().lower() not in ('failed', 'refunded', 'cancelled')
        ):
            ensure_activation_queue_for_payment_txn(self)

    def __str__(self):
        return self.Transaction_Id or ''


def _resolve_queue_requester(user_obj, fallback_name=None):
    """Return display label for Requested_By from user or customer name."""
    if user_obj:
        full_name = getattr(user_obj, 'get_full_name', lambda: '')()
        if full_name:
            return full_name
        for attr in ('username', 'email'):
            val = getattr(user_obj, attr, None)
            if val:
                return val
    return fallback_name or ''


def _ensure_activation_queue_request(
    *,
    organization=None,
    purchase=None,
    customer=None,
    customer_name=None,
    product=None,
    product_name=None,
    plan=None,
    edition=None,
    plan_edition_name=None,
    license_obj=None,
    request_type='Activation',
    requested_on=None,
    requested_by='',
    source_ref=None,
    legacy_ref=None,
    created_by=None,
    updated_by=None,
):
    """Create a pending ActivationQueueRequest idempotently for a newly created payment."""
    if purchase is not None:
        existing = ActivationQueueRequest.objects.filter(Purchase_Id=purchase, Is_Deleted=False).order_by('-id').first()
        if existing:
            return existing
    for ref in (source_ref, legacy_ref):
        if ref:
            existing = ActivationQueueRequest.objects.filter(Notes__icontains=ref, Is_Deleted=False).order_by('-id').first()
            if existing:
                return existing

    note_ref = source_ref or legacy_ref or ''
    return ActivationQueueRequest.objects.create(
        Organization_Id=organization,
        Purchase_Id=purchase,
        Customer_Id=customer,
        Customer_Name=customer_name,
        Product_Id=product,
        Product_Name=product_name,
        Plan_Id=plan,
        Edition_Id=edition,
        Plan_Edition_Name=plan_edition_name,
        License_Id=license_obj,
        Request_Type=request_type or 'Activation',
        Requested_On=requested_on or timezone.now(),
        Requested_By=requested_by or '',
        Priority='Medium',
        Status='Pending',
        Approval_Status='Pending',
        Is_Approved=False,
        Notes=f"Auto-generated from payment {note_ref}".strip(),
        Created_By=created_by,
        Updated_By=updated_by or created_by,
    )


def ensure_activation_queue_for_payment_txn(txn):
    """Ensure a Pending ActivationQueueRequest exists for a PurchasePaymentTransaction."""
    pur = getattr(txn, 'Purchase_Id', None)
    tx_type = (getattr(txn, 'Transaction_Type', None) or '').strip()
    req_type = 'Activation' if not tx_type or tx_type.lower() == 'purchase' else tx_type
    customer = getattr(txn, 'Customer_Id', None) or (getattr(pur, 'Customer_Id', None) if pur else None)
    customer_name = getattr(txn, 'Customer_Name', None) or (getattr(pur, 'Customer_Name', None) if pur else None)
    created_by = getattr(txn, 'Created_By', None) or (getattr(pur, 'Created_By', None) if pur else None)
    legacy_payment = getattr(txn, 'Legacy_Payment_Id', None)
    legacy_ref = getattr(legacy_payment, 'Payment_Id', None) or (f"PAY#{legacy_payment.pk}" if legacy_payment and legacy_payment.pk else None)
    return _ensure_activation_queue_request(
        organization=getattr(txn, 'Organization_Id', None) or (getattr(pur, 'Organization_Id', None) if pur else None),
        purchase=pur,
        customer=customer,
        customer_name=customer_name,
        product=getattr(txn, 'Product_Id', None) or (getattr(pur, 'Product_Id', None) if pur else None),
        product_name=getattr(txn, 'Product_Name', None) or (getattr(pur, 'Product_Name', None) if pur else None),
        plan=getattr(txn, 'Plan_Id', None) or (getattr(pur, 'Plan_Id', None) if pur else None),
        edition=getattr(txn, 'Edition_Id', None) or (getattr(pur, 'Edition_Id', None) if pur else None),
        plan_edition_name=getattr(txn, 'Plan_Edition_Name', None) or (getattr(pur, 'Plan_Edition_Name', None) if pur else None),
        license_obj=getattr(pur, 'License_Id', None) if pur else None,
        request_type=req_type,
        requested_on=getattr(txn, 'Transaction_Date', None),
        requested_by=_resolve_queue_requester(created_by, customer_name),
        source_ref=getattr(txn, 'Transaction_Id', None) or f"TXN#{txn.pk}",
        legacy_ref=legacy_ref,
        created_by=created_by,
        updated_by=getattr(txn, 'Updated_By', None) or created_by,
    )


def ensure_activation_queue_for_legacy_payment(payment):
    """Ensure a Pending ActivationQueueRequest exists for a Payments record."""
    linked_txn = PurchasePaymentTransaction.objects.filter(Legacy_Payment_Id=payment, Is_Deleted=False).order_by('-id').first()
    if linked_txn:
        return ensure_activation_queue_for_payment_txn(linked_txn)

    sub = getattr(payment, 'Subscription_Id', None)
    pur = PurchaseActivation.objects.filter(Subscription_Id=sub, Is_Deleted=False).order_by('-id').first() if sub else None
    plan = getattr(sub, 'Plan_Id', None) if sub else None
    product = getattr(payment, 'Product_Id', None) or (getattr(sub, 'Product_Id', None) if sub else None)
    customer = getattr(payment, 'Customer_Id', None)
    customer_name = getattr(payment, 'Customer_Name', None) or (
        getattr(customer, 'Organization_Name', None) or getattr(customer, 'Contact_Name', None) if customer else None
    )
    plan_edition_name = (getattr(sub, 'Plan_Name', None) if sub else None) or (getattr(plan, 'Plan_Name', None) if plan else None)
    pay_ref = getattr(payment, 'Payment_Id', None) or f"PAY#{payment.pk}"
    req_type = 'Renewal' if 'renew' in (getattr(payment, 'InvoiceFor', None) or '').lower() else 'Activation'
    return _ensure_activation_queue_request(
        organization=getattr(payment, 'Organization_Id', None),
        purchase=pur,
        customer=customer,
        customer_name=customer_name,
        product=product,
        product_name=getattr(product, 'Product_Name', None) if product else None,
        plan=plan,
        edition=getattr(pur, 'Edition_Id', None) if pur else None,
        plan_edition_name=plan_edition_name,
        license_obj=getattr(pur, 'License_Id', None) if pur else None,
        request_type=req_type,
        requested_on=getattr(payment, 'Created_Date', None),
        requested_by=_resolve_queue_requester(getattr(payment, 'Created_By', None), customer_name),
        source_ref=pay_ref,
        created_by=getattr(payment, 'Created_By', None),
        updated_by=getattr(payment, 'Updated_By', None) or getattr(payment, 'Created_By', None),
    )


class PurchaseInvoice(models.Model):
    Invoice_No = models.CharField(max_length=50, unique=True, default=PurchaseInvoice_I)
    Invoice_Code = models.CharField(max_length=100, blank=True, null=True)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, blank=True, null=True)
    Purchase_Id = models.ForeignKey(PurchaseActivation, on_delete=models.SET_NULL, blank=True, null=True, related_name='purchase_invoices')
    Customer_Id = models.ForeignKey('Account', on_delete=models.CASCADE, blank=True, null=True, related_name='purchase_invoices')
    Customer_Name = models.CharField(max_length=250, blank=True, null=True)
    Product_Id = models.ForeignKey('ProductMaster', on_delete=models.CASCADE, blank=True, null=True, related_name='purchase_invoices')
    Product_Name = models.CharField(max_length=250, blank=True, null=True)
    Plan_Id = models.ForeignKey('Plan', on_delete=models.SET_NULL, blank=True, null=True, related_name='purchase_invoices')
    Edition_Id = models.ForeignKey('ProductEdition', on_delete=models.SET_NULL, blank=True, null=True, related_name='purchase_invoices')
    Plan_Edition_Name = models.CharField(max_length=150, blank=True, null=True)
    Invoice_Date = models.DateField(default=timezone.localdate, blank=True, null=True)
    Due_Date = models.DateField(blank=True, null=True)
    Amount_Excl_Tax = models.DecimalField(max_digits=12, decimal_places=2, default=0, blank=True, null=True)
    Tax_Percentage = models.DecimalField(max_digits=7, decimal_places=4, default=18, blank=True, null=True)
    Tax_Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, blank=True, null=True)
    Total_Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, blank=True, null=True)
    Currency = models.CharField(max_length=10, default='INR', blank=True, null=True)
    Currency_Symbol = models.CharField(max_length=10, default='₹', blank=True, null=True)
    Status = models.CharField(max_length=50, default='Pending', blank=True, null=True)
    Payment_Method = models.CharField(max_length=100, blank=True, null=True)
    Payment_Date = models.DateTimeField(blank=True, null=True)
    Payment_Ref_No = models.CharField(max_length=150, blank=True, null=True)
    Invoice_Timeline = models.JSONField(default=list, blank=True, null=True)
    Sent_To_Email = models.EmailField(blank=True, null=True)
    Sent_At = models.DateTimeField(blank=True, null=True)
    Notes = models.TextField(blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_purchase_invoice_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_purchase_invoice_set', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'PurchaseInvoice'
        ordering = ['-id']

    def build_default_timeline(self):
        from datetime import datetime as dt_cls, time as time_cls
        inv_ts = dt_cls.combine(self.Invoice_Date, time_cls(10, 18)).isoformat() if self.Invoice_Date else timezone.now().isoformat()
        pay_ts = self.Payment_Date.isoformat() if self.Payment_Date else timezone.now().isoformat()
        st = (self.Status or 'Pending').lower()
        steps = [{'step': 'Invoice Created', 'status': 'completed', 'timestamp': inv_ts}]
        if st == 'paid':
            steps.append({'step': 'Payment Received', 'status': 'completed', 'timestamp': pay_ts})
            steps.append({'step': 'Invoice Closed', 'status': 'completed', 'timestamp': pay_ts})
        elif st == 'overdue':
            steps.append({'step': 'Payment Overdue', 'status': 'failed', 'timestamp': pay_ts})
        elif st == 'cancelled':
            steps.append({'step': 'Invoice Cancelled', 'status': 'cancelled', 'timestamp': pay_ts})
        elif st == 'draft':
            steps.append({'step': 'Awaiting Issue', 'status': 'pending', 'timestamp': inv_ts})
        else:
            steps.append({'step': 'Awaiting Payment', 'status': 'pending', 'timestamp': inv_ts})
        return steps

    def save(self, *args, **kwargs):
        from datetime import timedelta as td
        from decimal import Decimal, ROUND_HALF_UP, ROUND_HALF_UP
        if not self.Invoice_No:
            self.Invoice_No = PurchaseInvoice_I()
        if not self.Invoice_Code:
            self.Invoice_Code = self.Invoice_No
        if not self.Due_Date and self.Invoice_Date:
            self.Due_Date = self.Invoice_Date + td(days=15)
        if self.Customer_Id and not self.Customer_Name:
            self.Customer_Name = (
                getattr(self.Customer_Id, 'Organization_Name', None)
                or getattr(self.Customer_Id, 'Contact_Name', None)
            )
        if self.Product_Id and not self.Product_Name:
            self.Product_Name = getattr(self.Product_Id, 'Product_Name', None)
        if not self.Plan_Edition_Name:
            if self.Edition_Id and getattr(self.Edition_Id, 'Edition_Name', None):
                self.Plan_Edition_Name = self.Edition_Id.Edition_Name
            elif self.Plan_Id and getattr(self.Plan_Id, 'Plan_Name', None):
                self.Plan_Edition_Name = self.Plan_Id.Plan_Name

        tax_pct = Decimal(str(self.Tax_Percentage if self.Tax_Percentage is not None else 18))
        total_dec = Decimal(str(self.Total_Amount or 0))
        excl_dec = Decimal(str(self.Amount_Excl_Tax or 0))
        tax_dec = Decimal(str(self.Tax_Amount or 0))
        factor = Decimal('1') + (tax_pct / Decimal('100'))
        if total_dec > 0 and excl_dec == 0 and tax_dec == 0 and factor > 0:
            excl_calc = (total_dec / factor).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            self.Amount_Excl_Tax = excl_calc
            self.Tax_Amount = (total_dec - excl_calc).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        elif excl_dec > 0 and total_dec == 0:
            tax_calc = (excl_dec * (tax_pct / Decimal('100'))).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            self.Tax_Amount = tax_calc
            self.Total_Amount = (excl_dec + tax_calc).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

        if self.Purchase_Id_id and self.Purchase_Id:
            latest_txn = self.payment_transactions.filter(Is_Deleted=False, Status__iexact='Success').order_by('-id').first() if self.pk else None
            if not latest_txn and self.pk:
                latest_txn = self.Purchase_Id.payment_transactions.filter(Invoice_Id__isnull=True, Is_Deleted=False, Status__iexact='Success').order_by('-id').first()
            if latest_txn:
                if not self.Payment_Method:
                    self.Payment_Method = latest_txn.Payment_Method
                if not self.Payment_Ref_No:
                    self.Payment_Ref_No = latest_txn.Payment_Ref_No
                if (self.Status or '').lower() == 'paid' and not self.Payment_Date:
                    self.Payment_Date = latest_txn.Transaction_Date
        if (self.Status or '').lower() == 'paid' and not self.Payment_Date:
            self.Payment_Date = timezone.now()
        if (self.Status or '').lower() == 'cancelled':
            self.Is_Active = False
        else:
            self.Is_Active = True
        if not self.Invoice_Timeline:
            self.Invoice_Timeline = self.build_default_timeline()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.Invoice_No or ''






       

def ProjectExtensionComponent_I():
    Task = ProjectExtensionComponent.objects.all().order_by('id').last()
    if not Task or not Task.Extension_Id:
        return "EXT" + "000000001"
    Tasking = Task.Extension_Id
    try:
        Tas = int(Tasking[3:]) + 1
        return "EXT" + str(Tas).zfill(9)
    except Exception:
        import re
        digits = re.findall(r'\d+', str(Tasking))
        if digits:
            return "EXT" + str(int(digits[-1]) + 1).zfill(9)
        return "EXT" + "000000001"


class ProjectExtensionComponent(models.Model):
    OFFER_TYPE_CHOICES = [
        ('NONE', 'None'),
        ('PERCENTAGE', 'Percentage'),
        ('FLAT', 'Flat'),
        ('FREE_MONTHS', 'Free Months'),
    ]

    Extension_Id = models.CharField(max_length=50, unique=True, default=ProjectExtensionComponent_I)
    Product_Id = models.ForeignKey(
        ProductMaster,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='extension_components',
    )
    Product_Name = models.CharField(max_length=200, blank=True, default='')
    Products = models.ManyToManyField(
        ProductMaster,
        blank=True,
        related_name='multi_extension_components',
    )
    Project_Code = models.CharField(max_length=100, blank=True, default='', help_text="e.g. IT_CRM, EDUCATION_CRM, REALESTATE_CRM")
    Component_Key = models.CharField(max_length=120, help_text="e.g. call-management, chat, ai-research, whatsapp")
    Component_Name = models.CharField(max_length=250)
    Category = models.CharField(max_length=100, blank=True, null=True)
    Route_Path = models.CharField(max_length=250, blank=True, null=True, help_text="e.g. /call-management/call-lists, /chats")
    Description = models.TextField(blank=True, null=True)

    # Play Store Overview Content & Media
    Publisher_Name = models.CharField(max_length=150, default='Foyer CRM Core', blank=True, null=True)
    Icon_Url = models.TextField(blank=True, null=True)
    Hero_Banner_Url = models.TextField(blank=True, null=True)
    Tagline = models.CharField(max_length=300, blank=True, null=True)
    Overview_Content = models.TextField(blank=True, null=True)
    Whats_New = models.JSONField(default=list, blank=True)
    Feature_Tags = models.JSONField(default=list, blank=True)
    Screenshots = models.JSONField(default=list, blank=True)
    Version = models.CharField(max_length=50, default='v1.0.0', blank=True, null=True)
    Verified_Badge_Text = models.CharField(max_length=150, default='Verified for CRM', blank=True, null=True)
    Support_Email = models.CharField(max_length=200, default='support@foyertech.com', blank=True, null=True)
    Support_Url = models.CharField(max_length=300, blank=True, null=True)
    Module_Requirements = models.JSONField(default=list, blank=True)
    Data_Safety_Items = models.JSONField(default=list, blank=True)

    # Pricing & Annual Free Months
    Is_Free = models.BooleanField(default=False)
    Monthly_Price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    Annual_Price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    Annual_Free_Months = models.PositiveIntegerField(default=0)
    Currency_Code = models.CharField(max_length=10, default='INR')
    Tax_Percentage = models.DecimalField(max_digits=5, decimal_places=2, default=18)

    # Offer Configuration
    Has_Offer = models.BooleanField(default=False)
    Offer_Title = models.CharField(max_length=150, blank=True, null=True)
    Offer_Type = models.CharField(max_length=30, choices=OFFER_TYPE_CHOICES, default='NONE')
    Offer_Discount_Percentage = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    Offer_Discount_Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    Offer_Valid_From = models.DateField(blank=True, null=True)
    Offer_Valid_Until = models.DateField(blank=True, null=True)

    Is_Active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.SET_NULL,
        related_name='created_project_extensions',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.SET_NULL,
        related_name='updated_project_extensions',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'ProjectExtensionComponent'
        ordering = ['-id']
        constraints = [
            models.UniqueConstraint(
                fields=['Project_Code', 'Component_Key'],
                condition=models.Q(Is_Deleted=False),
                name='unique_active_project_component_key',
            )
        ]

    def save(self, *args, **kwargs):
        if not self.Extension_Id:
            self.Extension_Id = ProjectExtensionComponent_I()
        if self.Project_Code:
            self.Project_Code = self.Project_Code.strip().upper()
        if self.Component_Key:
            self.Component_Key = self.Component_Key.strip().lower()

        monthly = Decimal(str(self.Monthly_Price or 0))
        annual = Decimal(str(self.Annual_Price or 0))
        free_months = int(self.Annual_Free_Months or 0)
        if monthly > 0 and annual == 0:
            billable_months = max(1, 12 - min(free_months, 11))
            self.Annual_Price = (monthly * Decimal(str(billable_months))).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

        self.Updated_Date = timezone.now()
        super().save(*args, **kwargs)

    def get_pricing_summary(self):
        if self.Is_Free:
            return {
                'Is_Free': True,
                'Currency_Code': self.Currency_Code,
                'Monthly_Price': 0.0,
                'Annual_Price': 0.0,
                'Annual_Free_Months': 0,
                'Offer_Active_Now': False,
                'Effective_Monthly_Price': 0.0,
                'Effective_Annual_Price': 0.0,
                'Annual_List_Price': 0.0,
                'Annual_Savings': 0.0,
                'Tax_Percentage': 0.0,
                'Monthly_Tax_Amount': 0.0,
                'Monthly_Total_With_Tax': 0.0,
                'Annual_Tax_Amount': 0.0,
                'Annual_Total_With_Tax': 0.0,
            }
        monthly = Decimal(str(self.Monthly_Price or 0))
        annual = Decimal(str(self.Annual_Price or 0))
        free_months = int(self.Annual_Free_Months or 0)
        tax_pct = Decimal(str(self.Tax_Percentage if self.Tax_Percentage is not None else 18))

        today = timezone.localdate()
        offer_active = bool(self.Has_Offer)
        if offer_active and self.Offer_Valid_From and today < self.Offer_Valid_From:
            offer_active = False
        if offer_active and self.Offer_Valid_Until and today > self.Offer_Valid_Until:
            offer_active = False

        eff_monthly = monthly
        eff_annual = annual
        if offer_active:
            if self.Offer_Type == 'PERCENTAGE' and self.Offer_Discount_Percentage:
                pct = Decimal(str(self.Offer_Discount_Percentage)) / Decimal('100')
                eff_monthly = max(Decimal('0'), (monthly * (Decimal('1') - pct)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))
                eff_annual = max(Decimal('0'), (annual * (Decimal('1') - pct)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))
            elif self.Offer_Type == 'FLAT' and self.Offer_Discount_Amount:
                flat = Decimal(str(self.Offer_Discount_Amount))
                eff_monthly = max(Decimal('0'), (monthly - flat).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))
                eff_annual = max(Decimal('0'), (annual - flat).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))

        monthly_tax = (eff_monthly * (tax_pct / Decimal('100'))).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        annual_tax = (eff_annual * (tax_pct / Decimal('100'))).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        annual_list_price = (monthly * Decimal('12')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        annual_savings = max(Decimal('0'), (annual_list_price - eff_annual).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))

        return {
            'Is_Free': False,
            'Currency_Code': self.Currency_Code,
            'Monthly_Price': float(monthly),
            'Annual_Price': float(annual),
            'Annual_Free_Months': free_months,
            'Offer_Active_Now': offer_active,
            'Effective_Monthly_Price': float(eff_monthly),
            'Effective_Annual_Price': float(eff_annual),
            'Annual_List_Price': float(annual_list_price),
            'Annual_Savings': float(annual_savings),
            'Tax_Percentage': float(tax_pct),
            'Monthly_Tax_Amount': float(monthly_tax),
            'Monthly_Total_With_Tax': float(eff_monthly + monthly_tax),
            'Annual_Tax_Amount': float(annual_tax),
            'Annual_Total_With_Tax': float(eff_annual + annual_tax),
        }

    def __str__(self):
        return f"{self.Project_Code} :: {self.Component_Key}"


def ExtensionPurchaseRequest_I():
    Task = ExtensionPurchaseRequest.objects.all().order_by('id').last()
    if not Task or not Task.Purchase_Request_Id:
        return "EXTPUR000000001"
    Tasking = Task.Purchase_Request_Id
    try:
        Tas = int(Tasking[6:]) + 1
        return "EXTPUR" + str(Tas).zfill(9)
    except Exception:
        import re
        digits = re.findall(r'\d+', str(Tasking))
        if digits:
            return "EXTPUR" + str(int(digits[-1]) + 1).zfill(9)
        return "EXTPUR000000001"


class ExtensionPriceHistory(models.Model):
    Extension = models.ForeignKey(
        ProjectExtensionComponent,
        on_delete=models.CASCADE,
        related_name='price_history',
    )
    Old_Monthly_Price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    New_Monthly_Price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    Old_Annual_Price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    New_Annual_Price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    Old_Free_Months = models.PositiveIntegerField(default=0)
    New_Free_Months = models.PositiveIntegerField(default=0)
    Reason = models.TextField(blank=True, null=True)
    Changed_By_Name = models.CharField(max_length=150, blank=True, null=True)
    Effective_Date = models.DateField(default=timezone.localdate)
    Change_Date = models.DateTimeField(default=timezone.now)
    Is_Deleted = models.BooleanField(default=False)

    class Meta:
        db_table = 'ExtensionPriceHistory'
        ordering = ['-Change_Date', '-id']


class ExtensionPurchaseRequest(models.Model):
    BILLING_CYCLE_CHOICES = [
        ('MONTHLY', 'Monthly'),
        ('ANNUAL', 'Annual'),
    ]
    REQUEST_STATUS_CHOICES = [
        ('REQUESTED', 'Requested'),
        ('INVOICE_GENERATED', 'Invoice Generated'),
        ('PAID', 'Paid'),
        ('ACTIVATED', 'Activated'),
        ('REJECTED', 'Rejected'),
        ('CANCELLED', 'Cancelled'),
    ]
    PAYMENT_STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('PAID', 'Paid'),
        ('FAILED', 'Failed'),
    ]
    ACTIVATION_STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('ACTIVATED', 'Activated'),
        ('SUSPENDED', 'Suspended'),
    ]

    Purchase_Request_Id = models.CharField(max_length=50, unique=True, default=ExtensionPurchaseRequest_I)
    Customer_Id = models.ForeignKey(
        Account,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='extension_purchase_requests',
    )
    Customer_Name = models.CharField(max_length=250, blank=True, null=True)
    Project_Code = models.CharField(max_length=100)
    Component_Id = models.ForeignKey(
        ProjectExtensionComponent,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='purchase_requests',
    )
    Component_Key = models.CharField(max_length=120)
    Component_Name = models.CharField(max_length=250)

    # Tenant & Admin Requester Info (from IT CRM / Education CRM)
    Tenant_Slug = models.CharField(max_length=150, blank=True, null=True)
    Organization_Id = models.CharField(max_length=100, blank=True, null=True)
    Organization_Name = models.CharField(max_length=250, blank=True, null=True)
    Admin_User_Id = models.CharField(max_length=100, blank=True, null=True)
    Admin_Name = models.CharField(max_length=250, blank=True, null=True)
    Admin_Email = models.EmailField(blank=True, null=True)
    Admin_Username = models.CharField(max_length=150, blank=True, null=True)

    # Plan & Pricing Snapshot
    Billing_Cycle = models.CharField(max_length=20, choices=BILLING_CYCLE_CHOICES, default='MONTHLY')
    Base_Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    Discount_Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    Tax_Percentage = models.DecimalField(max_digits=5, decimal_places=2, default=18)
    Tax_Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    Total_Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    Currency_Code = models.CharField(max_length=10, default='INR')
    Offer_Title = models.CharField(max_length=150, blank=True, null=True)

    # Workflow Statuses
    Request_Status = models.CharField(max_length=30, choices=REQUEST_STATUS_CHOICES, default='REQUESTED')
    Payment_Status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='PENDING')
    Activation_Status = models.CharField(max_length=20, choices=ACTIVATION_STATUS_CHOICES, default='PENDING')

    # Invoice Details
    Invoice_No = models.CharField(max_length=60, blank=True, null=True)
    Invoice_Generated_Date = models.DateTimeField(blank=True, null=True)
    Invoice_Due_Date = models.DateField(blank=True, null=True)
    Invoice_Notes = models.TextField(blank=True, null=True)

    # Payment Details
    Payment_Method = models.CharField(max_length=100, blank=True, null=True)
    Payment_Ref_No = models.CharField(max_length=150, blank=True, null=True)
    Payment_Date = models.DateTimeField(blank=True, null=True)

    # Activation Details
    Plan_Start_Date = models.DateField(blank=True, null=True)
    Plan_End_Date = models.DateField(blank=True, null=True)
    Activated_Date = models.DateTimeField(blank=True, null=True)
    Activated_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.SET_NULL,
        related_name='activated_extension_requests',
        blank=True,
        null=True,
    )
    Timeline = models.JSONField(default=list, blank=True, null=True)
    Notes = models.TextField(blank=True, null=True)

    Is_Active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False)
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_Date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'ExtensionPurchaseRequest'
        ordering = ['-id']

    def __str__(self):
        return f"{self.Purchase_Request_Id} :: {self.Project_Code} :: {self.Component_Key}"


def ExtensionInvoice_I():
    last = ExtensionInvoice.objects.all().order_by('id').last()
    if not last or not last.Invoice_No:
        return "EXTINV000000001"
    digits = __import__('re').findall(r'\d+', str(last.Invoice_No))
    if digits:
        return "EXTINV" + str(int(digits[-1]) + 1).zfill(9)
    return "EXTINV000000001"


class ExtensionInvoice(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('PAID', 'Paid'),
        ('OVERDUE', 'Overdue'),
        ('CANCELLED', 'Cancelled'),
    ]

    Invoice_No = models.CharField(max_length=60, unique=True, default=ExtensionInvoice_I)
    Purchase_Request_Id = models.ForeignKey(
        ExtensionPurchaseRequest,
        on_delete=models.CASCADE,
        related_name='extension_invoices',
    )
    Customer_Id = models.ForeignKey(
        Account,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='extension_invoices',
    )
    Customer_Name = models.CharField(max_length=250, blank=True, null=True)
    Component_Id = models.ForeignKey(
        ProjectExtensionComponent,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='extension_invoices',
    )
    Project_Code = models.CharField(max_length=100)
    Component_Key = models.CharField(max_length=120)
    Component_Name = models.CharField(max_length=250)
    Tenant_Slug = models.CharField(max_length=150, blank=True, null=True)
    Organization_Id = models.CharField(max_length=100, blank=True, null=True)
    Organization_Name = models.CharField(max_length=250, blank=True, null=True)
    Admin_Name = models.CharField(max_length=250, blank=True, null=True)
    Admin_Email = models.EmailField(blank=True, null=True)
    Billing_Cycle = models.CharField(max_length=20, default='MONTHLY')
    Invoice_Date = models.DateField(default=timezone.localdate)
    Due_Date = models.DateField(blank=True, null=True)
    Base_Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    Discount_Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    Tax_Percentage = models.DecimalField(max_digits=5, decimal_places=2, default=18)
    Tax_Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    Total_Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    Currency_Code = models.CharField(max_length=10, default='INR')
    Status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    Payment_Link = models.URLField(max_length=500, blank=True, null=True)
    Sent_Date = models.DateTimeField(blank=True, null=True)
    Sent_To = models.EmailField(blank=True, null=True)
    Notes = models.TextField(blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False)
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_Date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'ExtensionInvoice'
        ordering = ['-id']

    def __str__(self):
        return f"{self.Invoice_No} ({self.Status})"


def ExtensionPaymentTransaction_I():
    last = ExtensionPaymentTransaction.objects.all().order_by('id').last()
    if not last or not last.Transaction_Id:
        return "EXTPAY000000001"
    digits = __import__('re').findall(r'\d+', str(last.Transaction_Id))
    if digits:
        return "EXTPAY" + str(int(digits[-1]) + 1).zfill(9)
    return "EXTPAY000000001"


class ExtensionPaymentTransaction(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('PAID', 'Paid'),
        ('FAILED', 'Failed'),
    ]

    Transaction_Id = models.CharField(max_length=60, unique=True, default=ExtensionPaymentTransaction_I)
    Purchase_Request_Id = models.ForeignKey(
        ExtensionPurchaseRequest,
        on_delete=models.CASCADE,
        related_name='extension_payments',
    )
    Invoice_Id = models.ForeignKey(
        ExtensionInvoice,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='extension_payments',
    )
    Customer_Id = models.ForeignKey(
        Account,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='extension_payments',
    )
    Customer_Name = models.CharField(max_length=250, blank=True, null=True)
    Project_Code = models.CharField(max_length=100)
    Component_Key = models.CharField(max_length=120)
    Tenant_Slug = models.CharField(max_length=150, blank=True, null=True)
    Organization_Id = models.CharField(max_length=100, blank=True, null=True)
    Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    Currency_Code = models.CharField(max_length=10, default='INR')
    Payment_Method = models.CharField(max_length=100, default='UPI')
    Payment_Ref_No = models.CharField(max_length=150, blank=True, null=True)
    Payment_Status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PAID')
    Payment_Date = models.DateTimeField(default=timezone.now)
    Notes = models.TextField(blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False)
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_Date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'ExtensionPaymentTransaction'
        ordering = ['-id']

    def __str__(self):
        return f"{self.Transaction_Id} ({self.Payment_Status})"


def ExtensionActivation_I():
    last = ExtensionActivation.objects.all().order_by('id').last()
    if not last or not last.Activation_Id:
        return "EXTACT000000001"
    digits = __import__('re').findall(r'\d+', str(last.Activation_Id))
    if digits:
        return "EXTACT" + str(int(digits[-1]) + 1).zfill(9)
    return "EXTACT000000001"


class ExtensionActivation(models.Model):
    STATUS_CHOICES = [
        ('ACTIVATED', 'Activated'),
        ('SUSPENDED', 'Suspended'),
        ('EXPIRED', 'Expired'),
    ]

    Activation_Id = models.CharField(max_length=60, unique=True, default=ExtensionActivation_I)
    Purchase_Request_Id = models.ForeignKey(
        ExtensionPurchaseRequest,
        on_delete=models.CASCADE,
        related_name='extension_activations',
    )
    Invoice_Id = models.ForeignKey(
        ExtensionInvoice,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='extension_activations',
    )
    Payment_Id = models.ForeignKey(
        ExtensionPaymentTransaction,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='extension_activations',
    )
    Component_Id = models.ForeignKey(
        ProjectExtensionComponent,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='extension_activations',
    )
    Customer_Id = models.ForeignKey(
        Account,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='extension_activations',
    )
    Customer_Name = models.CharField(max_length=250, blank=True, null=True)
    Project_Code = models.CharField(max_length=100)
    Component_Key = models.CharField(max_length=120)
    Component_Name = models.CharField(max_length=250)
    Tenant_Slug = models.CharField(max_length=150, blank=True, null=True)
    Organization_Id = models.CharField(max_length=100, blank=True, null=True)
    Billing_Cycle = models.CharField(max_length=20, default='MONTHLY')
    Plan_Start_Date = models.DateField(default=timezone.localdate)
    Plan_End_Date = models.DateField(blank=True, null=True)
    Activation_Status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ACTIVATED')
    Activated_Date = models.DateTimeField(default=timezone.now)
    Activated_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.SET_NULL,
        related_name='extension_activations_by_user',
        blank=True,
        null=True,
    )
    Is_Active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False)
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_Date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'ExtensionActivation'
        ordering = ['-id']

    def __str__(self):
        return f"{self.Activation_Id} :: {self.Project_Code} :: {self.Component_Key} ({self.Activation_Status})"


class ExtensionPurchaseRequestItem(models.Model):
    Purchase_Request_Id = models.ForeignKey(
        ExtensionPurchaseRequest,
        on_delete=models.CASCADE,
        related_name='items',
    )
    Component_Id = models.ForeignKey(
        ProjectExtensionComponent,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='purchase_request_items',
    )
    Extension_Id = models.CharField(max_length=50, blank=True, null=True)
    Project_Code = models.CharField(max_length=100)
    Component_Key = models.CharField(max_length=120)
    Component_Name = models.CharField(max_length=250)
    Billing_Cycle = models.CharField(max_length=20, default='MONTHLY')
    Base_Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    Discount_Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    Tax_Percentage = models.DecimalField(max_digits=5, decimal_places=2, default=18)
    Tax_Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    Total_Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    Currency_Code = models.CharField(max_length=10, default='INR')
    Offer_Title = models.CharField(max_length=150, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False)
    Created_Date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'ExtensionPurchaseRequestItem'
        ordering = ['id']

    def __str__(self):
        return f"{self.Purchase_Request_Id_id} :: {self.Component_Key} ({self.Billing_Cycle})"


def ExtensionReview_I():
    last = ExtensionReview.objects.all().order_by('id').last()
    if not last or not last.Review_Id:
        return "EXTREV" + "000000001"
    try:
        num = int(str(last.Review_Id)[6:]) + 1
        return "EXTREV" + str(num).zfill(9)
    except Exception:
        return "EXTREV" + str(last.id + 1).zfill(9)


class ExtensionReview(models.Model):
    DEVICE_CHOICES = [
        ('desktop', 'Desktop'),
        ('tablet', 'Tablet'),
        ('phone', 'Phone'),
    ]

    Review_Id = models.CharField(max_length=50, unique=True, default=ExtensionReview_I)
    Component_Id = models.ForeignKey(
        ProjectExtensionComponent,
        on_delete=models.CASCADE,
        related_name='extension_reviews',
        blank=True,
        null=True,
    )
    Project_Code = models.CharField(max_length=100, default='EDUCATION_CRM')
    Component_Key = models.CharField(max_length=120)
    Tenant_Slug = models.CharField(max_length=120, blank=True, null=True)
    Organization_Id = models.CharField(max_length=100, blank=True, null=True)
    Reviewer_Name = models.CharField(max_length=200)
    Reviewer_Email = models.CharField(max_length=200, blank=True, null=True)
    Rating = models.PositiveSmallIntegerField(default=5, validators=[MinValueValidator(1), MaxValueValidator(5)])
    Review_Text = models.TextField(blank=True, null=True)
    Device_Type = models.CharField(max_length=20, choices=DEVICE_CHOICES, default='desktop')
    Helpful_Yes = models.PositiveIntegerField(default=0)
    Helpful_No = models.PositiveIntegerField(default=0)
    Is_Verified_Purchase = models.BooleanField(default=True)
    Is_Active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False)
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_Date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'ExtensionReview'
        ordering = ['-id']

    def __str__(self):
        return f"{self.Review_Id} :: {self.Component_Key} ({self.Rating}★)"










from django.contrib.auth import get_user_model
User = get_user_model()

# ===============================================================
# Branding & UI Module
# ===============================================================

# -----------------------------------------------------------------------
# Custom Assets  (Screen 5 - all uploaded files are saved here)
# -----------------------------------------------------------------------

class CustomAsset(models.Model):
    Tenant_Id = models.IntegerField(null=True, blank=True, db_index=True)
    Asset_Category = models.CharField(max_length=50, default='Other Assets', null=True, blank=True)     # Logos, Favicons / App Icons, Banners / Sliders, Login Backgrounds ...
    Asset_Name = models.CharField(max_length=255, null=True, blank=True)                               # logo-light.png
    Asset_File = models.FileField(null=True, blank=True)
    Asset_File_Type = models.CharField(max_length=20, null=True, blank=True)                           # PNG, JPG, ICO, SVG, PDF
    Asset_Mime_Type = models.CharField(max_length=100, null=True, blank=True)                          # image/png
    Asset_File_Size_In_Bytes = models.BigIntegerField(null=True, blank=True)                           # 24580
    Asset_Width_In_Px = models.IntegerField(null=True, blank=True)                                     # 300
    Asset_Height_In_Px = models.IntegerField(null=True, blank=True)                                    # 80
    Asset_Usage = models.CharField(max_length=50, default='Other', null=True, blank=True)              # Logo, Favicon, Banner, Login Background, Email Asset, UI Icon
    Asset_Tags = models.TextField(null=True, blank=True)                                               # comma separated: "dark,header,education"
    Asset_Alt_Text = models.CharField(max_length=255, null=True, blank=True)
    Asset_Description = models.TextField(null=True, blank=True)
    Asset_Status = models.CharField(max_length=20, default='Active', null=True, blank=True)            # Active / Inactive
    Is_Default_Asset = models.BooleanField(default=False, null=True, blank=True)
    Asset_Version = models.IntegerField(default=1, null=True, blank=True)                              # +1 when file is replaced

    Uploaded_By = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='customasset_uploaded')
    Created_Date = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    Updated_By = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='customasset_updated')
    Updated_Date = models.DateTimeField(auto_now=True, null=True, blank=True)
    Is_Deleted = models.BooleanField(default=False, null=True, blank=True)

    class Meta:
        db_table = 'CustomAsset'
        ordering = ['-id']


# -------------------------------------------------------------------
# Table 2 : Branding Setting  (only 1 row - setup for screens 1 to 4)
# Each screen's fields start with that screen's name.
# Each screen's Save Changes sends only its own fields (PATCH).
# All images are FK to CustomAsset.
# -------------------------------------------------------------------

class BrandingSetting(models.Model):
    Tenant_Id = models.IntegerField(null=True, blank=True, unique=True)
    # ===========================================================
    # Branding & Appearance
    # ===========================================================
    # Brand Identity
    Branding_Platform_Name = models.CharField(max_length=150, default='Pegatto', null=True, blank=True)
    Branding_Tagline = models.CharField(max_length=255, null=True, blank=True)
    Branding_Company_Name = models.CharField(max_length=200, null=True, blank=True)
    Branding_Support_Email = models.CharField(max_length=255, null=True, blank=True)
    # Logo & Favicon
    Branding_Platform_Logo = models.ForeignKey(CustomAsset, on_delete=models.SET_NULL, null=True, blank=True, related_name='Branding_Platform_Logo_+')     # 300 x 80 px
    Branding_Favicon = models.ForeignKey(CustomAsset, on_delete=models.SET_NULL, null=True, blank=True, related_name='Branding_Favicon_+')           # 32 x 32 px
    # Color Theme
    Branding_Primary_Color = models.CharField(max_length=20, default='#6A00FF', null=True, blank=True)
    Branding_Secondary_Color = models.CharField(max_length=20, default='#00B4FF', null=True, blank=True)
    Branding_Accent_Color = models.CharField(max_length=20, default='#FF4D8D', null=True, blank=True)
    Branding_Background_Color = models.CharField(max_length=20, default='#F8FAFC', null=True, blank=True)
    # Application Theme
    Branding_Application_Theme = models.CharField(max_length=20, default='Light', null=True, blank=True)    # Light / Dark / System
    # Typography
    Branding_Font_Family = models.CharField(max_length=100, default='Inter', null=True, blank=True)
    # Layout & UI Options
    Branding_Show_Platform_Tagline_On_Login = models.BooleanField(default=True, null=True, blank=True)
    Branding_Compact_Sidebar = models.BooleanField(default=False, null=True, blank=True)
    Branding_Rounded_Corners = models.BooleanField(default=True, null=True, blank=True)
    Branding_Enable_Animations_And_Transitions = models.BooleanField(default=True, null=True, blank=True)
    # Custom Styling (Advanced)
    Branding_Custom_CSS = models.TextField(null=True, blank=True)
    # ===========================================================
    # Email Branding
    # ===========================================================
    Email_Enable_Branded_Emails = models.BooleanField(default=True, null=True, blank=True)
    # Sender Details
    Email_From_Name = models.CharField(max_length=150, null=True, blank=True)
    Email_From_Email = models.CharField(max_length=255, null=True, blank=True)
    Email_Reply_To_Email = models.CharField(max_length=255, null=True, blank=True)
    Email_Enable_Delivery_And_Open_Tracking = models.BooleanField(default=True, null=True, blank=True)
    # Email Header & Footer
    Email_Header_Logo = models.ForeignKey(CustomAsset, on_delete=models.SET_NULL, null=True, blank=True, related_name='Email_Header_Logo_+')          # 300 x 80 px
    Email_Header_Color = models.CharField(max_length=20, default='#6A00FF', null=True, blank=True)
    Email_Background_Color = models.CharField(max_length=20, default='#F8FAFC', null=True, blank=True)
    Email_Footer_Content = models.TextField(null=True, blank=True)
    Email_Show_Company_Address = models.BooleanField(default=True, null=True, blank=True)
    Email_Show_Social_Media_Links = models.BooleanField(default=True, null=True, blank=True)
    Email_LinkedIn_URL = models.CharField(max_length=255, null=True, blank=True)
    Email_Facebook_URL = models.CharField(max_length=255, null=True, blank=True)
    Email_Instagram_URL = models.CharField(max_length=255, null=True, blank=True)
    Email_YouTube_URL = models.CharField(max_length=255, null=True, blank=True)
    # Email Template Styling
    Email_Font_Family = models.CharField(max_length=100, default='Inter', null=True, blank=True)
    Email_Font_Size = models.CharField(max_length=10, default='14px', null=True, blank=True)
    Email_Primary_Button_Color = models.CharField(max_length=20, default='#6A00FF', null=True, blank=True)
    Email_Button_Text_Color = models.CharField(max_length=20, default='#FFFFFF', null=True, blank=True)
    Email_Button_Style = models.CharField(max_length=30, default='Rounded', null=True, blank=True)          # Rounded / Square / Pill
    # (Email Templates list on this screen -> use your Notification Templates table)
    # ===========================================================
    # Login & Portal Branding
    # ===========================================================
    # Portal Branding
    Login_Portal_Enable_Custom_Branding = models.BooleanField(default=True, null=True, blank=True)
    Login_Portal_Title = models.CharField(max_length=150, null=True, blank=True)
    Login_Portal_Tagline = models.CharField(max_length=255, null=True, blank=True)
    Login_Portal_URL_Subdomain = models.CharField(max_length=255, null=True, blank=True)                   # login.pegatto.in
    # Logo & Favicon
    Login_Portal_Logo = models.ForeignKey(CustomAsset, on_delete=models.SET_NULL, null=True, blank=True, related_name='Login_Portal_Logo_+')          # 300 x 100 px
    Login_Portal_Favicon = models.ForeignKey(CustomAsset, on_delete=models.SET_NULL, null=True, blank=True, related_name='Login_Portal_Favicon_+')       # 32 x 32 px
    # Login Page Design
    Login_Portal_Layout_Style = models.CharField(max_length=50, default='Split', null=True, blank=True)        # Split (Image + Login Form) / Centered
    Login_Portal_Background_Type = models.CharField(max_length=30, default='Image', null=True, blank=True)     # Image / Color / Gradient
    Login_Portal_Background_Image = models.ForeignKey(CustomAsset, on_delete=models.SET_NULL, null=True, blank=True, related_name='Login_Portal_Background_Image_+')
    Login_Portal_Overlay_Opacity_Percent = models.IntegerField(default=40, null=True, blank=True)              # 0 - 100
    Login_Portal_Show_Tagline_On_Login = models.BooleanField(default=True, null=True, blank=True)
    Login_Portal_Show_Product_Icons = models.BooleanField(default=True, null=True, blank=True)
    Login_Portal_Card_Style = models.CharField(max_length=50, default='Rounded with Shadow', null=True, blank=True)
    # Portal Access & Links
    Login_Portal_Show_Forgot_Password = models.BooleanField(default=True, null=True, blank=True)
    Login_Portal_Show_Sign_Up_Trial = models.BooleanField(default=True, null=True, blank=True)
    Login_Portal_Show_Help_Support = models.BooleanField(default=True, null=True, blank=True)
    Login_Portal_Display_Social_Login_SSO = models.BooleanField(default=True, null=True, blank=True)
    Login_Portal_SSO_Microsoft = models.BooleanField(default=False, null=True, blank=True)
    Login_Portal_SSO_Google = models.BooleanField(default=False, null=True, blank=True)
    Login_Portal_SSO_LinkedIn = models.BooleanField(default=False, null=True, blank=True)
    # Portal Theme Colors
    Login_Portal_Primary_Color = models.CharField(max_length=20, default='#6A00FF', null=True, blank=True)
    Login_Portal_Secondary_Color = models.CharField(max_length=20, default='#00B4FF', null=True, blank=True)
    Login_Portal_Accent_Color = models.CharField(max_length=20, default='#FF4D8D', null=True, blank=True)
    # ===========================================================
    # White Labeling
    # ===========================================================
    White_Label_Enable = models.BooleanField(default=False, null=True, blank=True)
    # Brand Information
    White_Label_Brand_Name = models.CharField(max_length=150, null=True, blank=True)
    White_Label_Brand_Tagline = models.CharField(max_length=255, null=True, blank=True)
    White_Label_Support_Email = models.CharField(max_length=255, null=True, blank=True)
    White_Label_Support_Phone = models.CharField(max_length=20, null=True, blank=True)
    White_Label_Website_URL = models.CharField(max_length=255, null=True, blank=True)
    # Brand Assets
    White_Label_Logo_Light = models.ForeignKey(CustomAsset, on_delete=models.SET_NULL, null=True, blank=True, related_name='White_Label_Logo_Light_+')     # 300 x 80 px
    White_Label_Logo_Dark = models.ForeignKey(CustomAsset, on_delete=models.SET_NULL, null=True, blank=True, related_name='White_Label_Logo_Dark_+')
    White_Label_Favicon = models.ForeignKey(CustomAsset, on_delete=models.SET_NULL, null=True, blank=True, related_name='White_Label_Favicon_+')        # 32 x 32 px
    # Product & Platform Branding
    White_Label_Platform_Name = models.CharField(max_length=150, null=True, blank=True)        # instead of Pegatto
    White_Label_Product_Name = models.CharField(max_length=150, null=True, blank=True)         # e.g. Academy
    White_Label_Hide_Pegatto_References = models.BooleanField(default=True, null=True, blank=True)
    White_Label_Help_And_Docs_URL = models.CharField(max_length=255, null=True, blank=True)
    White_Label_Custom_Footer_Text = models.CharField(max_length=255, null=True, blank=True)
    # Portal Branding Scope (where white labeling applies)
    White_Label_Apply_To_Login_Page = models.BooleanField(default=True, null=True, blank=True)
    White_Label_Apply_To_Admin_Portal = models.BooleanField(default=True, null=True, blank=True)
    White_Label_Apply_To_Emails_And_Notifications = models.BooleanField(default=True, null=True, blank=True)
    White_Label_Apply_To_User_Portals = models.BooleanField(default=True, null=True, blank=True)        # Customer / Tenant
    White_Label_Apply_To_Partner_Portal = models.BooleanField(default=True, null=True, blank=True)
    White_Label_Apply_To_Help_Center = models.BooleanField(default=True, null=True, blank=True)
    # Advanced Settings
    White_Label_Use_Custom_Domain = models.BooleanField(default=False, null=True, blank=True)           # CNAME
    White_Label_Custom_Domain_Name = models.CharField(max_length=255, null=True, blank=True)            # app.yourcompany.com
    White_Label_Hide_Powered_By_Text = models.BooleanField(default=True, null=True, blank=True)
    White_Label_Use_Custom_Terms_And_Privacy_Links = models.BooleanField(default=False, null=True, blank=True)
    White_Label_Terms_URL = models.CharField(max_length=255, null=True, blank=True)
    White_Label_Privacy_URL = models.CharField(max_length=255, null=True, blank=True)
    # ===========================================================
    # Audit
    # ===========================================================
    Created_By = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='brandingsetting_created_by')
    Created_Date = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    Updated_By = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='brandingsetting_updated_by')
    Updated_Date = models.DateTimeField(auto_now=True, null=True, blank=True)
    Is_Deleted = models.BooleanField(default=False, null=True, blank=True)

    class Meta:
        db_table = 'BrandingSetting'
        ordering = ['-id']


# ---------------------------------------------------------------
# Authentication Setting  (Security Configuration -> Authentication)
# Setup screen - usually only 1 row.
# Each section's fields start with the section name.
# ---------------------------------------------------------------
class AuthenticationSetting(models.Model):
    Tenant_Id = models.IntegerField(null=True, blank=True, unique=True)
    # ================= Login Policy =================
    Login_Policy_Authentication_Mode = models.CharField(max_length=100, default='Username & Password', null=True, blank=True)    # Username & Password / Email & Password / SSO Only
    Login_Policy_Password_Policy_Profile = models.CharField(max_length=100, default='Strong', null=True, blank=True)             # Strong / Medium / Basic
    Login_Policy_Enforce_Strong_Passwords = models.BooleanField(default=True, null=True, blank=True)
    Login_Policy_Allow_Only_Registered_Users = models.BooleanField(default=True, null=True, blank=True)
    Login_Policy_Allow_Self_Registration_With_Approval = models.BooleanField(default=False, null=True, blank=True)
    Login_Policy_Block_Login_After_Failed_Attempts = models.BooleanField(default=False, null=True, blank=True)
    Login_Policy_Max_Failed_Attempts = models.IntegerField(default=5, null=True, blank=True)
    # ================= Multi-Factor Authentication (MFA) =================
    MFA_Enable = models.BooleanField(default=True, null=True, blank=True)
    # MFA Methods (select one or more)
    MFA_Method_OTP_Via_Email = models.BooleanField(default=True, null=True, blank=True)
    MFA_Method_OTP_Via_SMS = models.BooleanField(default=True, null=True, blank=True)
    MFA_Method_Authenticator_App_TOTP = models.BooleanField(default=False, null=True, blank=True)
    MFA_Method_Hardware_Security_Key_FIDO2 = models.BooleanField(default=False, null=True, blank=True)
    # MFA Enforcement
    MFA_Enforcement = models.CharField(max_length=50, default='All Users', null=True, blank=True)        # All Users / Admin & Internal Users Only / By Role / User Group / Optional (User Choice)
    MFA_Enforcement_Roles_Or_Groups = models.TextField(null=True, blank=True)                            # only when "By Role / User Group" -> comma separated role / group ids
    # ================= Single Sign-On (SSO) =================
    SSO_Enable = models.BooleanField(default=False, null=True, blank=True)
    SSO_Identity_Provider = models.CharField(max_length=100, null=True, blank=True)                      # Microsoft Entra (Azure AD) / Google / Okta
    SSO_Protocol = models.CharField(max_length=50, default='SAML 2.0', null=True, blank=True)            # SAML 2.0 / OAuth 2.0 / OpenID Connect
    # Configure SSO popup
    SSO_Client_ID = models.CharField(max_length=255, null=True, blank=True)
    SSO_Client_Secret = models.CharField(max_length=500, null=True, blank=True)
    SSO_Tenant_ID = models.CharField(max_length=255, null=True, blank=True)
    SSO_Metadata_URL = models.CharField(max_length=500, null=True, blank=True)
    SSO_Redirect_URL = models.CharField(max_length=500, null=True, blank=True)
    # ================= Two-Factor Authentication (2FA) =================
    Two_FA_Enable = models.BooleanField(default=True, null=True, blank=True)
    Two_FA_Method_TOTP_Authenticator_App = models.BooleanField(default=True, null=True, blank=True)
    Two_FA_Method_OTP_Via_Email = models.BooleanField(default=True, null=True, blank=True)
    Two_FA_Method_OTP_Via_SMS = models.BooleanField(default=True, null=True, blank=True)
    # ================= Account Verification =================
    Account_Verification_Email_For_New_Accounts = models.BooleanField(default=True, null=True, blank=True)
    Account_Verification_Phone_OTP = models.BooleanField(default=True, null=True, blank=True)
    Account_Verification_Require_Admin_Approval_For_New_Users = models.BooleanField(default=False, null=True, blank=True)
    Account_Verification_On_Sensitive_Actions = models.BooleanField(default=True, null=True, blank=True)     # password reset, email change
    # ================= Login Security Options =================
    Login_Security_Session_Timeout_Inactivity = models.CharField(max_length=50, default='30 Minutes', null=True, blank=True)
    Login_Security_Remember_Me_Persistent_Login = models.BooleanField(default=True, null=True, blank=True)
    Login_Security_Restrict_Login_From_Untrusted_Devices_IPs = models.BooleanField(default=True, null=True, blank=True)
    Login_Security_Allow_Concurrent_Sessions = models.CharField(max_length=50, default='1 (Single Session)', null=True, blank=True)
    # ================= Audit =================
    Created_By = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='authenticationsetting_created')
    Created_Date = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    Updated_By = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='authenticationsetting_updated')
    Updated_Date = models.DateTimeField(auto_now=True, null=True, blank=True)
    Is_Deleted = models.BooleanField(default=False, null=True, blank=True)

    class Meta:
        db_table = 'AuthenticationSetting'
        ordering = ['-id']




class SystemParameter(models.Model):
    Tenant_Id = models.IntegerField(null=True, blank=True, unique=True)   # change to FK of your Tenant model
    # Master Data / Numbering / Templates
    Master_Data = models.JSONField(null=True, blank=True)
    Numbering_Rules = models.JSONField(null=True, blank=True)
    Email_Templates = models.JSONField(null=True, blank=True)
    # System Preferences
    Enable_Multi_Tenant_Mode = models.BooleanField(default=True)
    Enable_Audit_Logging = models.BooleanField(default=True)
    Enable_Notifications = models.BooleanField(default=True)
    Enable_Data_Masking = models.BooleanField(default=True)
    Allow_Self_Tenant_Registration = models.BooleanField(default=False)
    Show_Partner_Option_To_Tenants = models.BooleanField(default=True)
    # Date, Time & Localization
    Default_Time_Zone = models.CharField(max_length=100, default="Asia/Kolkata",null=True, blank=True)
    Date_Format = models.CharField(max_length=20, default="DD MMM YYYY",null=True, blank=True)
    Time_Format = models.CharField(max_length=20, default="12 Hour",null=True, blank=True)
    Default_Language = models.CharField(max_length=20, default="en-IN",null=True, blank=True)
    # Email & Notification
    SMTP_Provider = models.CharField(max_length=50, default="GoDaddy",null=True, blank=True)
    From_Email = models.EmailField(default="noreply@pegatto.in",null=True, blank=True)
    From_Name = models.CharField(max_length=150, default="Pegatto Platform",null=True, blank=True)
    # File & Storage
    Storage_Type = models.CharField(max_length=50, default="Cloud",null=True, blank=True)
    Max_File_Size_MB = models.PositiveIntegerField(default=100,null=True, blank=True)
    Allowed_File_Types = models.CharField(max_length=255, default="pdf,doc,docx,xls,xlsx,ppt,jpg,png",null=True, blank=True)
    File_Retention_Years = models.PositiveIntegerField(default=3,null=True, blank=True)
    # API & System Limits
    API_Rate_Limit_Per_Minute = models.PositiveIntegerField(default=1000,null=True, blank=True)
    Max_API_Keys_Per_Tenant = models.PositiveIntegerField(default=10,null=True, blank=True)
    Session_Timeout_Minutes = models.PositiveIntegerField(default=30,null=True, blank=True)
    Max_Concurrent_Logins = models.PositiveIntegerField(default=3,null=True, blank=True)
    # Other Parameters
    Enable_Product_Trial_By_Default = models.BooleanField(default=True)
    Allow_Addon_Purchase_Online = models.BooleanField(default=True)
    Auto_Provision_Modules_On_Plan_Change = models.BooleanField(default=False)
    Enable_System_Announcements = models.BooleanField(default=True)
    Enable_Usage_Quota_Monitoring = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False)
    Created_Date = models.DateTimeField(auto_now_add=True,null=True, blank=True)
    Updated_Date = models.DateTimeField(auto_now=True,null=True, blank=True)
    Created_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='systemparameter_created')
    Updated_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='systemparameter_updated')

    class Meta:
        db_table = 'SystemParameter'
        ordering = ['-id']


# ---------------------------------------------------------------
# Job Queue Config  (Platform Configuration -> Job Queues)
# ---------------------------------------------------------------
class JobQueueConfig(models.Model):
    Tenant_Id = models.IntegerField(null=True, blank=True, db_index=True)
    Queue_Name = models.CharField(max_length=100)
    Description = models.CharField(max_length=255, null=True, blank=True)
    Priority = models.CharField(max_length=20, default='Normal', null=True, blank=True)  # Normal / High / Low
    Concurrency = models.PositiveIntegerField(default=4, null=True, blank=True)
    Retry_Attempts = models.PositiveIntegerField(default=3, null=True, blank=True)
    Retry_Delay_Minutes = models.PositiveIntegerField(default=5, null=True, blank=True)
    Job_Timeout_Minutes = models.PositiveIntegerField(default=30, null=True, blank=True)
    Dead_Letter_On_Max_Retry = models.BooleanField(default=True, null=True, blank=True)
    Status = models.CharField(max_length=20, default='Running', null=True, blank=True)  # Running / Paused / Idle
    Is_Deleted = models.BooleanField(default=False, null=True, blank=True)
    Created_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='jobqueue_created')
    Created_Date = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    Updated_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='jobqueue_updated')
    Updated_Date = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        db_table = 'JobQueueConfig'
        ordering = ['id']


# ---------------------------------------------------------------
# Background Worker Config  (Platform Configuration -> Background Workers)
# ---------------------------------------------------------------
class BackgroundWorkerConfig(models.Model):
    Tenant_Id = models.IntegerField(null=True, blank=True, db_index=True)
    Worker_Name = models.CharField(max_length=120)
    Host_Node = models.CharField(max_length=120, default='app-01', null=True, blank=True)
    Worker_Type = models.CharField(max_length=50, default='Celery Worker', null=True, blank=True)
    Concurrency = models.PositiveIntegerField(default=4, null=True, blank=True)
    Queues = models.JSONField(default=list, null=True, blank=True)
    Auto_Restart = models.BooleanField(default=True, null=True, blank=True)
    Instances = models.PositiveIntegerField(default=1, null=True, blank=True)
    Max_Memory_MB = models.PositiveIntegerField(default=2048, null=True, blank=True)
    Max_Tasks_Per_Child = models.PositiveIntegerField(default=1000, null=True, blank=True)
    Enable_Autoscaling = models.BooleanField(default=True, null=True, blank=True)
    Status = models.CharField(max_length=20, default='Running', null=True, blank=True)  # Running / Paused / Stopped
    Is_Deleted = models.BooleanField(default=False, null=True, blank=True)
    Created_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='bgworker_created')
    Created_Date = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    Updated_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='bgworker_updated')
    Updated_Date = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        db_table = 'BackgroundWorkerConfig'
        ordering = ['id']


# ---------------------------------------------------------------
# Access Control  (Security Configuration -> Access Control)
# ---------------------------------------------------------------
class PermissionSet(models.Model):
    Tenant_Id = models.IntegerField(null=True, blank=True, db_index=True)
    Name = models.CharField(max_length=120)
    Description = models.CharField(max_length=255, null=True, blank=True)
    Modules_Count = models.CharField(max_length=30, default='0', null=True, blank=True)
    Modules = models.JSONField(default=list, null=True, blank=True)
    Permissions = models.JSONField(default=dict, null=True, blank=True)
    Status = models.CharField(max_length=20, default='Active', null=True, blank=True)
    Is_Deleted = models.BooleanField(default=False, null=True, blank=True)
    Created_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='permset_created')
    Created_Date = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    Updated_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='permset_updated')
    Updated_Date = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        db_table = 'PermissionSet'
        ordering = ['id']


class DataAccessRestriction(models.Model):
    Tenant_Id = models.IntegerField(null=True, blank=True, db_index=True)
    Role_Id = models.IntegerField(null=True, blank=True, db_index=True)
    Data_Access_Scope = models.CharField(max_length=60, default='Tenant Level', null=True, blank=True)
    Record_Restriction = models.CharField(max_length=60, default='Own & Assigned', null=True, blank=True)
    Data_Masking = models.BooleanField(default=True, null=True, blank=True)
    Is_Deleted = models.BooleanField(default=False, null=True, blank=True)
    Created_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='dataaccess_created')
    Created_Date = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    Updated_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='dataaccess_updated')
    Updated_Date = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        db_table = 'DataAccessRestriction'
        ordering = ['-id']


# ---------------------------------------------------------------
# Access Profile  (User Access & Setup -> Access Profile)
# ---------------------------------------------------------------
class AccessProfile(models.Model):
    Tenant_Id = models.IntegerField(null=True, blank=True, db_index=True)
    Profile_Name = models.CharField(max_length=150)
    Description = models.TextField(null=True, blank=True)
    Status = models.CharField(max_length=20, default='Active', null=True, blank=True)
    Is_Draft = models.BooleanField(default=False, null=True, blank=True)
    Module_Feature_Access = models.JSONField(default=list, null=True, blank=True)
    Data_Access = models.JSONField(default=dict, null=True, blank=True)
    Other_Settings = models.JSONField(default=dict, null=True, blank=True)
    Assigned_Users = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name='access_profiles')
    Is_Deleted = models.BooleanField(default=False, null=True, blank=True)
    Created_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='accessprofile_created')
    Created_Date = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    Updated_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='accessprofile_updated')
    Updated_Date = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        db_table = 'AccessProfile'
        ordering = ['id']


# ---------------------------------------------------------------
# Feature Configuration  (Platform Configuration -> Feature Configuration)
# ---------------------------------------------------------------
class FeatureConfiguration(models.Model):
    Tenant_Id = models.IntegerField(null=True, blank=True, db_index=True)
    Module = models.ForeignKey('ModuleMaster', on_delete=models.SET_NULL, null=True, blank=True, related_name='feature_configs')
    Feature = models.ForeignKey('ProductFeature', on_delete=models.SET_NULL, null=True, blank=True, related_name='feature_configs')
    Module_Name = models.CharField(max_length=150, null=True, blank=True)
    Feature_Name = models.CharField(max_length=150, null=True, blank=True)
    Is_Enabled = models.BooleanField(default=True)
    Is_Draft = models.BooleanField(default=False)

    # Advanced Rules
    Feature_Dependency_Enabled = models.BooleanField(default=False)
    Feature_Dependency_Value = models.CharField(max_length=255, null=True, blank=True)
    Conditional_Visibility_Enabled = models.BooleanField(default=False)
    Conditional_Visibility_Value = models.CharField(max_length=255, null=True, blank=True)
    Field_Level_Access_Enabled = models.BooleanField(default=False)
    Field_Level_Access_Config = models.JSONField(default=dict, null=True, blank=True)
    Data_Scoping_Enabled = models.BooleanField(default=False)
    Data_Scoping_Value = models.CharField(max_length=100, default='Own / Team / All Data', null=True, blank=True)
    Automation_Workflow_Enabled = models.BooleanField(default=False)
    Automation_Workflow_Value = models.CharField(max_length=255, null=True, blank=True)

    # Access & Permissions (Role Access / User Access / Data Access Ownership)
    Role_Access = models.JSONField(default=list, null=True, blank=True)
    User_Access = models.JSONField(default=list, null=True, blank=True)
    Data_Access_Ownership = models.JSONField(default=dict, null=True, blank=True)

    Is_Deleted = models.BooleanField(default=False, null=True, blank=True)
    Created_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='featureconfig_created')
    Created_Date = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    Updated_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='featureconfig_updated')
    Updated_Date = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        db_table = 'FeatureConfiguration'
        ordering = ['-id']


class FeatureBusinessRule(models.Model):
    Feature_Config = models.ForeignKey(FeatureConfiguration, on_delete=models.CASCADE, related_name='business_rules')
    Rule_Name = models.CharField(max_length=150)
    Condition_Logic = models.CharField(max_length=255, null=True, blank=True)
    Action = models.CharField(max_length=255, null=True, blank=True)
    Status = models.CharField(max_length=20, default='Active', null=True, blank=True)
    Is_Deleted = models.BooleanField(default=False, null=True, blank=True)
    Created_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='featurerule_created')
    Created_Date = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    Updated_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='featurerule_updated')
    Updated_Date = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        db_table = 'FeatureBusinessRule'
        ordering = ['id']

# ---------------------------------------------------------------
# Security Event Alert  (Security Configuration -> Audit & Monitoring)
# ---------------------------------------------------------------
class SecurityEventAlert(models.Model):
    Tenant_Id = models.IntegerField(null=True, blank=True, db_index=True)
    Title = models.CharField(max_length=255)
    Event_Type = models.CharField(max_length=100, null=True, blank=True)
    Severity = models.CharField(max_length=20, default='Medium', null=True, blank=True)
    Status = models.CharField(max_length=30, default='Open', null=True, blank=True)
    Details = models.TextField(null=True, blank=True)
    User_Email = models.CharField(max_length=255, null=True, blank=True)
    IP_Address = models.CharField(max_length=64, null=True, blank=True)
    Is_Deleted = models.BooleanField(default=False, null=True, blank=True)
    Created_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='secalert_created')
    Created_Date = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    Updated_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='secalert_updated')
    Updated_Date = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        db_table = 'SecurityEventAlert'
        ordering = ['-id']


# ---------------------------------------------------------------
# Platform Configuration Models (General Settings, Security, System Parameters, Scheduler)
# ---------------------------------------------------------------
class GeneralSetting(models.Model):
    Tenant_Id = models.IntegerField(null=True, blank=True, db_index=True)
    Platform_Name = models.CharField(max_length=150, default='Pegatto')
    Platform_URL = models.CharField(max_length=255, default='https://app.pegatto.in')
    Default_Language = models.CharField(max_length=100, default='English (India)')
    Default_Time_Zone = models.CharField(max_length=100, default='Asia/Kolkata (IST)')
    Date_Format = models.CharField(max_length=100, default='DD MMM YYYY (02 Dec 2026)')
    Time_Format = models.CharField(max_length=50, default='12 Hour (AM/PM)')
    Currency = models.CharField(max_length=50, default='INR (₹)')
    Week_Start_Day = models.CharField(max_length=30, default='Monday')
    Enable_Multi_Tenant = models.BooleanField(default=True)
    Enable_Self_Registration = models.BooleanField(default=True)
    Enable_Localization = models.BooleanField(default=True)
    Allow_User_Profile_Customization = models.BooleanField(default=True)
    Enable_Themes = models.BooleanField(default=True)
    Show_Product_Announcements = models.BooleanField(default=True)
    Enable_Auto_Updates = models.BooleanField(default=True)
    Session_Timeout = models.IntegerField(default=30)
    Idle_Timeout = models.IntegerField(default=15)
    Remember_Me = models.BooleanField(default=True)
    Allow_Concurrent_Sessions = models.BooleanField(default=True)
    Force_Password_Change = models.BooleanField(default=False)
    Password_Change_Days = models.IntegerField(default=90)
    Config_JSON = models.JSONField(default=dict, null=True, blank=True)
    Is_Deleted = models.BooleanField(default=False, null=True, blank=True)
    Created_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='gensetting_created')
    Created_Date = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    Updated_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='gensetting_updated')
    Updated_Date = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        db_table = 'GeneralSetting'
        ordering = ['-id']


class GeneralSecuritySetting(models.Model):
    Tenant_Id = models.IntegerField(null=True, blank=True, db_index=True)
    Security_Level = models.CharField(max_length=50, default='Standard')
    Config_JSON = models.JSONField(default=dict, null=True, blank=True)
    Is_Deleted = models.BooleanField(default=False, null=True, blank=True)
    Created_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='gensec_created')
    Created_Date = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    Updated_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='gensec_updated')
    Updated_Date = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        db_table = 'GeneralSecuritySetting'
        ordering = ['-id']


class SessionAccessSetting(models.Model):
    Tenant_Id = models.IntegerField(null=True, blank=True, db_index=True)
    Config_JSON = models.JSONField(default=dict, null=True, blank=True)
    Active_Sessions = models.JSONField(default=list, null=True, blank=True)
    Is_Deleted = models.BooleanField(default=False, null=True, blank=True)
    Created_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='sessaccess_created')
    Created_Date = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    Updated_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='sessaccess_updated')
    Updated_Date = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        db_table = 'SessionAccessSetting'
        ordering = ['-id']


class DataProtectionSetting(models.Model):
    Tenant_Id = models.IntegerField(null=True, blank=True, db_index=True)
    Config_JSON = models.JSONField(default=dict, null=True, blank=True)
    Is_Deleted = models.BooleanField(default=False, null=True, blank=True)
    Created_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='dataprot_created')
    Created_Date = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    Updated_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='dataprot_updated')
    Updated_Date = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        db_table = 'DataProtectionSetting'
        ordering = ['-id']


class ComplianceSetting(models.Model):
    Tenant_Id = models.IntegerField(null=True, blank=True, db_index=True)
    Config_JSON = models.JSONField(default=dict, null=True, blank=True)
    Is_Deleted = models.BooleanField(default=False, null=True, blank=True)
    Created_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='compliance_created')
    Created_Date = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    Updated_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='compliance_updated')
    Updated_Date = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        db_table = 'ComplianceSetting'
        ordering = ['-id']


class SystemParameterSetting(models.Model):
    Tenant_Id = models.IntegerField(null=True, blank=True, db_index=True)
    Config_JSON = models.JSONField(default=dict, null=True, blank=True)
    Is_Deleted = models.BooleanField(default=False, null=True, blank=True)
    Created_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='sysparam_created')
    Created_Date = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    Updated_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='sysparam_updated')
    Updated_Date = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        db_table = 'SystemParameterSetting'
        ordering = ['-id']


class ScheduledJob(models.Model):
    Tenant_Id = models.IntegerField(null=True, blank=True, db_index=True)
    Job_Name = models.CharField(max_length=150)
    Job_Type = models.CharField(max_length=50, default='System')
    Schedule = models.CharField(max_length=150, default='Every 15 Minutes')
    Time_Zone = models.CharField(max_length=100, default='UTC')
    Job_Action = models.CharField(max_length=255, null=True, blank=True)
    Next_Run = models.CharField(max_length=100, null=True, blank=True)
    Status = models.CharField(max_length=30, default='Enabled')
    Enable_Job = models.BooleanField(default=True)
    Run_As_Background = models.BooleanField(default=True)
    Retain_History = models.BooleanField(default=True)
    Max_Retries = models.IntegerField(default=3)
    Is_Deleted = models.BooleanField(default=False, null=True, blank=True)
    Created_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='schedjob_created')
    Created_Date = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    Updated_By = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='schedjob_updated')
    Updated_Date = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        db_table = 'ScheduledJob'
        ordering = ['id']


class JobExecutionHistory(models.Model):
    Tenant_Id = models.IntegerField(null=True, blank=True, db_index=True)
    Executed_On = models.CharField(max_length=100)
    Job_Name = models.CharField(max_length=150)
    Job_Type = models.CharField(max_length=50, default='System')
    Queue = models.CharField(max_length=100, default='default')
    Duration = models.CharField(max_length=50, default='1.2s')
    Status = models.CharField(max_length=30, default='Succeeded')
    Records = models.IntegerField(default=0)
    Retry_Count = models.CharField(max_length=30, default='0 / 3')
    Error_Message = models.TextField(null=True, blank=True)
    Is_Deleted = models.BooleanField(default=False, null=True, blank=True)
    Created_Date = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    class Meta:
        db_table = 'JobExecutionHistory'
        ordering = ['-id']


class JobAlert(models.Model):
    Tenant_Id = models.IntegerField(null=True, blank=True, db_index=True)
    Alert_Time = models.CharField(max_length=100)
    Job_Name = models.CharField(max_length=150)
    Alert_Type = models.CharField(max_length=100, default='Failure')
    Severity = models.CharField(max_length=30, default='High')
    Message = models.TextField()
    Status = models.CharField(max_length=30, default='Open')
    Is_Deleted = models.BooleanField(default=False, null=True, blank=True)
    Created_Date = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    Updated_Date = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        db_table = 'JobAlert'
        ordering = ['-id']




def KnowledgeBaseSettings_I():
    Task= KnowledgeBaseSettings.objects.all().order_by('id').last()
    if not Task:
        return "KBS" + "000000001"
    Tasking = Task.Settings_Id
    Taski=int(Tasking[3:])
    Tas= Taski + 1
    Configur = "KBS" + str(Tas).zfill(9)
    return Configur


class KnowledgeBaseSettings(models.Model):
    Settings_Id = models.CharField(max_length=50, unique=True,default=KnowledgeBaseSettings_I )
    Is_Enabled = models.BooleanField(default=True)
    Article_Approval_Required = models.BooleanField(default=True)
    FAQ_Approval_Required = models.BooleanField(default=True)
    Auto_Publish_After_Approval = models.BooleanField(default=False)
    Default_Visibility = models.CharField(max_length=30, blank=True,null=True)
    Allow_Attachments = models.BooleanField(default=True)
    Max_Attachment_Size_MB = models.PositiveIntegerField(default=10)
    Enable_Related_Articles = models.BooleanField(default=True)
    Enable_Customer_Search = models.BooleanField(default=True)
    Enable_Approval_Notifications = models.BooleanField(default=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='kb_settings_created')
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='kb_settings_updated')
    Updated_Date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'KnowledgeBaseSettings'



def KnowledgeBaseCategory_I():
    Task= KnowledgeBaseCategory.objects.all().order_by('id').last()
    if not Task:
        return "KBC" + "000000001"
    Tasking = Task.Category_Id
    Taski=int(Tasking[3:])
    Tas= Taski + 1
    Configur = "KBC" + str(Tas).zfill(9)
    return Configur



class KnowledgeBaseCategory(models.Model):
    Category_Id = models.CharField(max_length=50, unique=True,default=KnowledgeBaseCategory_I)
    Category_Code = models.CharField(max_length=50, unique=True)
    Category_Name = models.CharField(max_length=250)
    Parent_Category = models.ForeignKey('self', on_delete=models.PROTECT, blank=True, null=True, related_name='sub_categories')
    Description = models.TextField(blank=True, null=True)
    Products = models.ManyToManyField(ProductMaster, blank=True, related_name='kb_categories')
    Category_Icon = models.CharField(max_length=100, blank=True, null=True)
    Display_Order = models.PositiveIntegerField(default=0)
    Status = models.CharField(max_length=20,  blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='kb_categories_created')
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='kb_categories_updated')
    Updated_Date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'KnowledgeBaseCategory'



def KnowledgeBaseContentType_I():
    Task= KnowledgeBaseContentType.objects.all().order_by('id').last()
    if not Task:
        return "KBT" + "000000001"
    Tasking = Task.ContentType_Id
    Taski=int(Tasking[3:])
    Tas= Taski + 1
    Configur = "KBT" + str(Tas).zfill(9)
    return Configur



class KnowledgeBaseContentType(models.Model):
    ContentType_Id = models.CharField(max_length=50, unique=True,default=KnowledgeBaseContentType_I)
    ContentType_Code = models.CharField(max_length=50, unique=True)
    ContentType_Name = models.CharField(max_length=150,  blank=True, null=True)
    Description = models.TextField(blank=True, null=True)
    Content_Kind = models.CharField(max_length=20,  blank=True, null=True)
    ContentType_Icon = models.CharField(max_length=100, blank=True, null=True)
    Approval_Required = models.BooleanField(default=True)
    Display_Order = models.PositiveIntegerField(default=0)
    Status = models.CharField(max_length=20,  blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='kb_content_types_created')
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='kb_content_types_updated')
    Updated_Date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'KnowledgeBaseContentType'
    




def KnowledgeBaseArticle_I():
    Task= KnowledgeBaseArticle.objects.all().order_by('id').last()
    if not Task:
        return "KBA" + "000000001"
    Tasking = Task.Article_Id
    Taski=int(Tasking[3:])
    Tas= Taski + 1
    Configur = "KBA" + str(Tas).zfill(9)
    return Configur



class KnowledgeBaseArticle(models.Model):
    Article_Id = models.CharField(max_length=50, unique=True,default=KnowledgeBaseArticle_I)
    Article_Code = models.CharField(max_length=50, unique=True)
    Article_Title = models.CharField(max_length=250, blank=True, null=True)
    Slug = models.CharField(max_length=250, blank=True, null=True)
    Content_Kind = models.CharField(max_length=20, blank=True, null=True)
    Category = models.ForeignKey(KnowledgeBaseCategory, on_delete=models.PROTECT, related_name='articles',blank=True,null=True)
    Content_Type = models.ForeignKey(KnowledgeBaseContentType, on_delete=models.PROTECT, related_name='articles',blank=True,null=True)
    Products = models.ManyToManyField(ProductMaster, blank=True, related_name='kb_articles')
    Tenants = models.ManyToManyField(Userorganizationmaster, blank=True, related_name='kb_articles')
    Summary = models.TextField(blank=True, null=True)
    Article_Content = models.TextField()
    Tags = models.JSONField(default=list, blank=True,null=True)
    Attachments = models.JSONField(default=list, blank=True,null=True)
    Related_Articles = models.ManyToManyField('self', symmetrical=False, blank=True, related_name='referenced_articles')
    Visibility = models.CharField(max_length=30,  blank=True, null=True)
    Current_Version = models.ForeignKey('KnowledgeBaseVersion', on_delete=models.SET_NULL, blank=True, null=True, related_name='current_articles')
    Published_Version = models.ForeignKey('KnowledgeBaseVersion', on_delete=models.SET_NULL, blank=True, null=True, related_name='published_articles')
    Published_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='kb_articles_published')
    Published_Date = models.DateTimeField(blank=True, null=True)
    Display_Order = models.PositiveIntegerField(default=0)
    Status = models.CharField(max_length=30, blank=True, null=True)
    Version = models.CharField(max_length=50, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='kb_articles_created')
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='kb_articles_updated')
    Updated_Date = models.DateTimeField(auto_now=True)
    Version = models.CharField(max_length=50, blank=True, null=True)
    class Meta:
        db_table = 'KnowledgeBaseArticle'



def KnowledgeBaseVersion_I():
    Task= KnowledgeBaseVersion.objects.all().order_by('id').last()
    if not Task:
        return "KBV" + "000000001"
    Tasking = Task.Version_Id
    Taski=int(Tasking[3:])
    Tas= Taski + 1
    Configur = "KBV" + str(Tas).zfill(9)
    return Configur



class KnowledgeBaseVersion(models.Model):
    Version_Id = models.CharField(max_length=50, unique=True,default=KnowledgeBaseVersion_I)
    Article = models.ForeignKey(KnowledgeBaseArticle, on_delete=models.PROTECT, related_name='versions')
    Version_Number = models.CharField(max_length=20)
    Version_Sequence = models.PositiveIntegerField(default=1)
    Article_Title = models.CharField(max_length=250, blank=True, null=True)
    Summary = models.TextField(blank=True, null=True)
    Article_Content = models.TextField()
    Content_Snapshot = models.JSONField(default=dict, blank=True)
    Change_Description = models.TextField(blank=True, null=True)
    Restored_From = models.ForeignKey('self', on_delete=models.SET_NULL, blank=True, null=True, related_name='restored_versions')
    Status = models.CharField(max_length=30,  blank=True, null=True)
    Approval_Status = models.CharField(max_length=30, default='Draft', blank=True, null=True)
    Publication_Status = models.CharField(max_length=30, default='Unpublished', blank=True, null=True)
    Published_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='kb_versions_published')
    Published_Date = models.DateTimeField(blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='kb_versions_created')
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='kb_versions_updated')
    Updated_Date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'KnowledgeBaseVersion'




def KnowledgeBaseApproval_I():
    Task= KnowledgeBaseApproval.objects.all().order_by('id').last()
    if not Task:
        return "KBA" + "000000001"
    Tasking = Task.Approval_Id
    Taski=int(Tasking[3:])
    Tas= Taski + 1
    Configur = "KBA" + str(Tas).zfill(9)
    return Configur



class KnowledgeBaseApproval(models.Model):
    Approval_Id = models.CharField(max_length=50, unique=True,default=KnowledgeBaseApproval_I)
    Version = models.ForeignKey(KnowledgeBaseVersion, on_delete=models.PROTECT, related_name='approvals')
    Submitted_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='kb_approvals_submitted')
    Submitted_Date = models.DateTimeField(default=timezone.now)
    Reviewer = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='kb_approvals_assigned')
    Reviewed_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='kb_approvals_reviewed')
    Reviewed_Date = models.DateTimeField(blank=True, null=True)
    Submission_Remarks = models.TextField(blank=True, null=True)
    Review_Remarks = models.TextField(blank=True, null=True)
    Status = models.CharField(max_length=20,  blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='kb_approvals_created')
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='kb_approvals_updated')
    Updated_Date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'KnowledgeBaseApproval'


# ==========================================
# Country & Currency Masters (5 Tabs)
# ==========================================

def _generate_country_currency_code(model_cls, field_name, prefix, width=9):
    values = model_cls.objects.filter(**{f'{field_name}__startswith': prefix}).values_list(field_name, flat=True)
    max_num = 0
    prefix_len = len(prefix)
    for raw_val in values:
        suffix = str(raw_val or '')[prefix_len:]
        if suffix.isdigit():
            num = int(suffix)
            if num > max_num:
                max_num = num
    next_num = max_num + 1
    candidate = f"{prefix}{str(next_num).zfill(width)}"
    while model_cls.objects.filter(**{field_name: candidate}).exists():
        next_num += 1
        candidate = f"{prefix}{str(next_num).zfill(width)}"
    return candidate


def Country_I():
    return _generate_country_currency_code(Country, 'Country_Id', 'CNT')


def Currency_I():
    return _generate_country_currency_code(Currency, 'Currency_Id', 'CUR')


def ExchangeRate_I():
    return _generate_country_currency_code(ExchangeRate, 'ExchangeRate_Id', 'EXR')


def CountryCurrencyMapping_I():
    return _generate_country_currency_code(CountryCurrencyMapping, 'Mapping_Id', 'CCM')


def CountryCurrencySettings_I():
    return _generate_country_currency_code(CountryCurrencySettings, 'Settings_Id', 'CCS')


class Country(models.Model):
    Country_Id = models.CharField(
        max_length=50,
        unique=True,
        default=Country_I,
    )
    Organization_Id = models.ForeignKey(
        Userorganizationmaster,
        on_delete=models.CASCADE,
        blank=True,
        null=True,
    )
    Country_Name = models.CharField(max_length=150)
    ISO_Code = models.CharField(max_length=10)
    ISO3_Code = models.CharField(max_length=10, blank=True, null=True)
    Phone_Code = models.CharField(max_length=20, blank=True, null=True)
    Region = models.CharField(max_length=100, blank=True, null=True)
    Default_Currency_Code = models.CharField(max_length=10, blank=True, null=True)
    Status = models.CharField(max_length=20, default='Active', blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='created_country_set',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='updated_country_set',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'Country'
        ordering = ['-id']


class Currency(models.Model):
    Currency_Id = models.CharField(
        max_length=50,
        unique=True,
        default=Currency_I,
    )
    Organization_Id = models.ForeignKey(
        Userorganizationmaster,
        on_delete=models.CASCADE,
        blank=True,
        null=True,
    )
    Currency_Name = models.CharField(max_length=150)
    Currency_Code = models.CharField(max_length=10)
    Symbol = models.CharField(max_length=20, blank=True, null=True)
    Decimal_Places = models.PositiveIntegerField(default=2, blank=True, null=True)
    Status = models.CharField(max_length=20, default='Active', blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='created_currency_set',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='updated_currency_set',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'Currency'
        ordering = ['-id']


class ExchangeRate(models.Model):
    ExchangeRate_Id = models.CharField(
        max_length=50,
        unique=True,
        default=ExchangeRate_I,
    )
    Organization_Id = models.ForeignKey(
        Userorganizationmaster,
        on_delete=models.CASCADE,
        blank=True,
        null=True,
    )
    From_Currency_Id = models.ForeignKey(
        Currency,
        on_delete=models.CASCADE,
        related_name='outgoing_exchange_rates',
    )
    To_Currency_Id = models.ForeignKey(
        Currency,
        on_delete=models.CASCADE,
        related_name='incoming_exchange_rates',
    )
    Rate = models.DecimalField(max_digits=18, decimal_places=6)
    Effective_Date = models.DateField(blank=True, null=True)
    Source = models.CharField(max_length=100, blank=True, null=True)
    Status = models.CharField(max_length=20, default='Active', blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='created_exchange_rate_set',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='updated_exchange_rate_set',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'ExchangeRate'
        ordering = ['-id']


class CountryCurrencyMapping(models.Model):
    Mapping_Id = models.CharField(
        max_length=50,
        unique=True,
        default=CountryCurrencyMapping_I,
    )
    Organization_Id = models.ForeignKey(
        Userorganizationmaster,
        on_delete=models.CASCADE,
        blank=True,
        null=True,
    )
    Country_Id = models.ForeignKey(
        Country,
        on_delete=models.CASCADE,
        related_name='currency_mappings',
    )
    Currency_Id = models.ForeignKey(
        Currency,
        on_delete=models.CASCADE,
        related_name='country_mappings',
    )
    Is_Default = models.BooleanField(default=True, blank=True, null=True)
    Status = models.CharField(max_length=20, default='Active', blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='created_country_currency_mapping_set',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='updated_country_currency_mapping_set',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'CountryCurrencyMapping'
        ordering = ['-id']


class CountryCurrencySettings(models.Model):
    Settings_Id = models.CharField(
        max_length=50,
        unique=True,
        default=CountryCurrencySettings_I,
    )
    Organization_Id = models.ForeignKey(
        Userorganizationmaster,
        on_delete=models.CASCADE,
        blank=True,
        null=True,
    )
    Default_Country_Id = models.ForeignKey(
        Country,
        on_delete=models.SET_NULL,
        related_name='default_settings',
        blank=True,
        null=True,
    )
    Default_Currency_Id = models.ForeignKey(
        Currency,
        on_delete=models.SET_NULL,
        related_name='default_settings',
        blank=True,
        null=True,
    )
    Exchange_Rate_Source = models.CharField(max_length=100, default='Manual', blank=True, null=True)
    Auto_Update_Rates = models.BooleanField(default=False, blank=True, null=True)
    Date_Format = models.CharField(max_length=50, default='DD-MM-YYYY', blank=True, null=True)
    Number_Format = models.CharField(max_length=50, default='1,00,000.00', blank=True, null=True)
    Status = models.CharField(max_length=20, default='Published', blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='created_country_currency_settings_set',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='updated_country_currency_settings_set',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'CountryCurrencySettings'
        ordering = ['-id']

    

# Incident Management :--


def IncidentConfiguration_I():
    Task= IncidentConfiguration.objects.all().order_by('id').last()
    if not Task:
        return "ICA" + "000000001"
    Tasking = Task.Configuration_Code
    Taski=int(Tasking[3:])
    Tas= Taski + 1
    Configur = "ICA" + str(Tas).zfill(9)
    return Configur



class IncidentConfiguration(models.Model):

    # Configuration Details
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.PROTECT, blank=True, null=True)
    Configuration_Code = models.CharField(max_length=50, unique=True)
    Configuration_Name = models.CharField(max_length=150)
    Configuration_Type = models.CharField(max_length=100, blank=True ,null=True)
    Description = models.TextField(blank=True, null=True)

    # Team Details
    Team_Lead = models.ForeignKey(UserAdmin, on_delete=models.PROTECT, related_name='incident_team_lead', blank=True, null=True)
    Team_Members = models.ManyToManyField(UserAdmin, related_name='incident_team_members', blank=True)

    # Review Policies
    RCA_Required = models.BooleanField(default=False)
    Post_Incident_Required = models.BooleanField(default=False)

    # Configuration Status
    Display_Order = models.PositiveIntegerField(default=0)
    Status = models.CharField(max_length=20, blank=True ,null=True)

    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, related_name='created_incident_configuration', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, related_name='updated_incident_configuration', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'IncidentConfiguration'
    

class IncidentSLAPolicy(models.Model):
    # SLA Details
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, blank=True, null=True)
    SLA_Code = models.CharField(max_length=50, unique=True)
    SLA_Name = models.CharField(max_length=150)
    Priority_Id = models.ForeignKey(IncidentConfiguration,on_delete=models.CASCADE,related_name='incident_sla_priority')

    # SLA Timings (Minutes)
    Response_Time = models.PositiveIntegerField()
    Resolution_Time = models.PositiveIntegerField()

    # SLA Status
    Description = models.TextField(blank=True, null=True)
    Status = models.CharField(max_length=20, blank=True ,null=True)

    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, related_name='created_incident_sla', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, related_name='updated_incident_sla', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'IncidentSLAPolicy'





def IncidentMaster_I():
    Task= IncidentMaster.objects.all().order_by('id').last()
    if not Task:
        return "IMA" + "000000001"
    Tasking = Task.Incident_Id
    Taski=int(Tasking[3:])
    Tas= Taski + 1
    Configur = "IMA" + str(Tas).zfill(9)
    return Configur




class IncidentMaster(models.Model):

    # Incident Details
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, blank=True, null=True)
    Incident_Id = models.CharField(max_length=50, default=IncidentMaster_I,unique=True)
    Incident_Title = models.CharField(max_length=250)
    Description = models.TextField()

    # Product and Tenant Details
    Product_Id = models.ForeignKey(ProductMaster, on_delete=models.CASCADE, related_name='product_incidents')
    Affected_Tenants = models.ManyToManyField(Userorganizationmaster, related_name='affected_incidents', blank=True)
    Affected_Profiles = models.ManyToManyField(
        'tenant_management.TenantLifecycleProfile', related_name='affected_incidents',
        db_table='incident_affected_profiles', blank=True,
    )
    All_Tenants_Affected = models.BooleanField(default=False)

    # Incident Classification
    Category_Id = models.ForeignKey(IncidentConfiguration,on_delete=models.CASCADE,related_name='incident_category')
    Priority_Id = models.ForeignKey(IncidentConfiguration,on_delete=models.CASCADE,related_name='incident_priority')
    Source_Id = models.ForeignKey(IncidentConfiguration,on_delete=models.CASCADE,related_name='incident_source')

    # Manual Team Assignment
    Assigned_Team = models.ForeignKey(IncidentConfiguration,on_delete=models.PROTECT,related_name='assigned_incidents',blank=True,null=True)
    Assigned_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, related_name='incident_assigned_by', blank=True, null=True)
    Assigned_Date = models.DateTimeField(blank=True, null=True)

    # Manual Developer Allocation
    Allocated_To = models.ForeignKey(UserAdmin, on_delete=models.PROTECT, related_name='allocated_incidents', blank=True, null=True)
    Allocated_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, related_name='incident_allocated_by', blank=True, null=True)
    Allocated_Date = models.DateTimeField(blank=True, null=True)

    # SLA Details
    SLA_Policy_Id = models.ForeignKey(IncidentSLAPolicy, on_delete=models.PROTECT, related_name='sla_incidents')
    Response_Due_Date = models.DateTimeField()
    Resolution_Due_Date = models.DateTimeField()
    Acknowledged_Date = models.DateTimeField(blank=True, null=True)

    # Review Requirements
    RCA_Required = models.BooleanField(default=False)
    Post_Incident_Required = models.BooleanField(default=False)

    # Incident Lifecycle
    Status = models.CharField(max_length=100, blank=True ,null=True)
    Incident_Start_Date = models.DateTimeField(blank=True, null=True)
    Investigation_Start_Date = models.DateTimeField(blank=True, null=True)

    # Escalation Details
    Is_Escalated = models.BooleanField(default=False)

    # Resolution Details
    Resolution_Notes = models.TextField(blank=True, null=True)
    Resolved_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, related_name='resolved_incidents', blank=True, null=True)
    Resolved_Date = models.DateTimeField(blank=True, null=True)

    # Closure Details
    Closure_Notes = models.TextField(blank=True, null=True)
    Closed_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, related_name='closed_incidents', blank=True, null=True)
    Closed_Date = models.DateTimeField(blank=True, null=True)

    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, related_name='created_incident', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, related_name='updated_incident', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'IncidentMaster'


class IncidentHistory(models.Model):


    # Incident Details
    Incident_Id = models.ForeignKey(IncidentMaster, on_delete=models.PROTECT, related_name='Incident_History')
    Action = models.CharField(max_length=100, blank=True ,null=True)

    # Activity Details
    Old_Data = models.JSONField(default=dict, blank=True)
    New_Data = models.JSONField(default=dict, blank=True)
    Remarks = models.TextField(blank=True, null=True)

    # Activity Audit Details
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, related_name='created_incident_history', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'IncidentHistory'
      

class IncidentReview(models.Model):
    # Review Details
    Incident_Id = models.ForeignKey(IncidentMaster, on_delete=models.CASCADE, related_name='Incident_Reviews')
    Review_Type = models.CharField(max_length=100, blank=True ,null=True)
    Review_Title = models.CharField(max_length=250, blank=True ,null=True)

    # Root Cause Details
    Root_Cause = models.TextField(blank=True, null=True)
    Impact_Analysis = models.TextField(blank=True, null=True)
    Corrective_Action = models.TextField(blank=True, null=True)

    # Post Incident Details
    Lessons_Learned = models.TextField(blank=True, null=True)
    Preventive_Action = models.TextField(blank=True, null=True)

    # Preventive Action Tracking
    Action_Owner = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='incident_review_action_owner', blank=True, null=True)
    Action_Due_Date = models.DateField(blank=True, null=True)
    Action_Status = models.CharField(max_length=30, blank=True, null=True)

    # Review Completion
    Status = models.CharField(max_length=30, blank=True ,null=True)
    Completed_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='completed_incident_review', blank=True, null=True)
    Completed_Date = models.DateTimeField(blank=True, null=True)

    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_incident_review', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_incident_review', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'IncidentReview'





def Demo_Request_ID_I():
    year = timezone.localdate().year
    prefix = f"DR-{year}-"
    last_obj = DemoRequest.objects.filter(Demo_Request_ID__startswith=prefix).order_by('id').last()
    if not last_obj or not last_obj.Demo_Request_ID:
        return prefix + "0001"
    try:
        last_num = int(last_obj.Demo_Request_ID[len(prefix):])
        return prefix + str(last_num + 1).zfill(4)
    except Exception:
        return prefix + "0001"


class DemoRequest(models.Model):
    STATUS_CHOICES = [
        ('New', 'New'),
        ('Scheduled', 'Scheduled'),
        ('Completed', 'Completed'),
        ('Converted', 'Converted'),
        ('Cancelled / No-show', 'Cancelled / No-show'),
    ]

    Demo_Request_ID = models.CharField(max_length=30, unique=True, default=Demo_Request_ID_I, blank=True)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, blank=True, null=True)
    Company_Name = models.CharField(max_length=250)
    City = models.CharField(max_length=100, blank=True, null=True)
    Contact_Name = models.CharField(max_length=150)
    Contact_Email = models.EmailField()
    Phone_Number = models.CharField(max_length=20)
    Product_Id = models.ForeignKey('ProductMaster', on_delete=models.CASCADE, blank=True, null=True, db_column='Product_Id', related_name='demo_requests')
    Product = models.CharField(max_length=150, blank=True, null=True)
    Request_Source = models.CharField(max_length=100)
    Demo_Mode = models.CharField(max_length=100)
    Preferred_Demo_Date = models.DateField()
    Preferred_Time_Slot = models.CharField(max_length=50)
    Assigned_Specialist = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, blank=True, null=True, related_name='assigned_demo_requests')
    Status = models.CharField(max_length=50, choices=STATUS_CHOICES, default='New')
    Demo_Notes = models.TextField(blank=True, null=True)
    Requested_On = models.DateTimeField(auto_now_add=True)
    Updated_At = models.DateTimeField(auto_now=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_demo_request_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_demo_request_set', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'Demo_Requests'
        ordering = ['-id']


def Campaign_ID_I():
    year = timezone.localdate().year
    prefix = f"CAM-{year}-"
    last_obj = Campaign.objects.filter(Campaign_ID__startswith=prefix).order_by('id').last()
    if not last_obj or not last_obj.Campaign_ID:
        return prefix + "0001"
    try:
        last_num = int(last_obj.Campaign_ID[len(prefix):])
        return prefix + str(last_num + 1).zfill(4)
    except Exception:
        return prefix + "0001"


class Campaign(models.Model):
    STATUS_CHOICES = [
        ('Draft', 'Draft'),
        ('Scheduled', 'Scheduled'),
        ('Running', 'Running'),
        ('Completed', 'Completed'),
    ]

    Campaign_ID = models.CharField(max_length=30, unique=True, default=Campaign_ID_I, blank=True)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, blank=True, null=True)
    Campaign_Name = models.CharField(max_length=250)
    Product_Id = models.ForeignKey('ProductMaster', on_delete=models.CASCADE, blank=True, null=True, db_column='Product_Id', related_name='campaigns')
    Product = models.CharField(max_length=150, blank=True, null=True)
    Objective = models.CharField(max_length=150)
    Target_Audience = models.CharField(max_length=500)
    Start_Date = models.DateField()
    End_Date = models.DateField()
    Budget = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True, validators=[MinValueValidator(0)])
    Target_Leads = models.PositiveIntegerField(default=0, blank=True, null=True)
    Channels = models.JSONField(default=list)
    Channel_Templates = models.JSONField(default=dict, blank=True)
    Mail_Sent = models.BooleanField(default=False)
    Status = models.CharField(max_length=50, default='Draft')
    Campaign_Notes = models.TextField(blank=True, null=True)
    Created_At = models.DateTimeField(auto_now_add=True)
    Updated_At = models.DateTimeField(auto_now=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_campaign_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_campaign_set', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'Campaign_Management'
        ordering = ['-id']


class CampaignLead(models.Model):
    STATES = ('New', 'Contacted', 'Interested', 'Qualified', 'Rejected', 'Converted')
    CampaignLead_Id = models.BigAutoField(primary_key=True)
    Campaign = models.ForeignKey(Campaign, on_delete=models.PROTECT, related_name='registrations')
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.PROTECT)
    Product_Id = models.ForeignKey(ProductMaster, on_delete=models.SET_NULL, null=True)
    Product_Name = models.CharField(max_length=150, blank=True)
    Full_Name = models.CharField(max_length=250)
    Company_Name = models.CharField(max_length=100)
    Email = models.EmailField(max_length=100)
    Mobile_No = models.CharField(max_length=20)
    City = models.CharField(max_length=50, blank=True)
    Source = models.CharField(max_length=40, default='Email Campaign')
    Status = models.CharField(max_length=20, choices=[(s, s) for s in STATES], default='New')
    Notes = models.TextField(blank=True)
    Remarks = models.TextField(blank=True)
    Assigned_To = models.ForeignKey(UserAdmin, null=True, on_delete=models.SET_NULL)
    Lead = models.ForeignKey(Leads, on_delete=models.PROTECT, null=True, related_name='campaign_registrations')
    Created_Date = models.DateTimeField(auto_now_add=True)
    Updated_Date = models.DateTimeField(auto_now=True)
    Is_Deleted = models.BooleanField(default=False)

    class Meta:
        db_table = 'CampaignLeads'
        constraints = [
            models.UniqueConstraint(models.F('Campaign'), models.functions.Lower('Email'),
                                    condition=models.Q(Is_Deleted=False), name='campaign_registration_email'),
            models.UniqueConstraint(fields=['Campaign', 'Mobile_No'], condition=models.Q(Is_Deleted=False),
                                    name='campaign_registration_phone'),
        ]


def PartnerRecruitmentCampaign_I():
    year = timezone.localdate().year
    prefix = f"PRC-{year}-"
    last_obj = PartnerRecruitmentCampaign.objects.filter(Recruitment_Campaign_ID__startswith=prefix).order_by('id').last()
    if not last_obj or not last_obj.Recruitment_Campaign_ID:
        return prefix + "0001"
    try:
        last_num = int(last_obj.Recruitment_Campaign_ID[len(prefix):])
        return prefix + str(last_num + 1).zfill(4)
    except Exception:
        return prefix + "0001"


class PartnerRecruitmentCampaign(models.Model):
    STATUS_CHOICES = (('Planned', 'Planned'), ('Running', 'Running'), ('Completed', 'Completed'))

    Recruitment_Campaign_ID = models.CharField(max_length=50, unique=True, default=PartnerRecruitmentCampaign_I)
    Organization_Id = models.PositiveIntegerField(db_index=True)
    Tracking_Mode = models.CharField(max_length=12, choices=(('Live', 'Live'), ('Manual', 'Manual')), default='Live')
    Start_Date = models.DateField(null=True, blank=True)
    End_Date = models.DateField(null=True, blank=True)
    Campaign_Name = models.CharField(max_length=250)
    Target_Region = models.CharField(max_length=250, blank=True)
    Channels = models.JSONField(default=list, blank=True)
    Channel_Templates = models.JSONField(default=dict, blank=True)
    Mail_Sent = models.BooleanField(default=False)
    Period_Label = models.CharField(max_length=100, blank=True)
    Status = models.CharField(max_length=30, default='Planned')
    Reach = models.PositiveIntegerField(default=0)
    Signups = models.PositiveIntegerField(default=0)
    Qualified = models.PositiveIntegerField(default=0)
    Onboarded = models.PositiveIntegerField(default=0)
    Certified = models.PositiveIntegerField(default=0)
    Is_Active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, related_name='created_recruitment_campaigns', null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, related_name='updated_recruitment_campaigns', null=True)
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_Date = models.DateTimeField(auto_now=True)

    @property
    def Conversion(self):
        signups = self.metric('Signups')
        return round(self.metric('Onboarded') * 100 / signups, 1) if signups else 0.0

    def metric(self, name):
        if self.Tracking_Mode == 'Live' and name != 'Reach':
            return getattr(self, 'live_' + name, 0)
        return getattr(self, name)

    class Meta:
        db_table = 'PartnerRecruitmentCampaign'
        indexes = [models.Index(fields=['Organization_Id', 'Is_Deleted', 'Status'], name='recruitment_org_status')]
        constraints = [
            models.CheckConstraint(condition=models.Q(End_Date__gte=models.F('Start_Date')), name='recruitment_dates_ordered'),
            models.CheckConstraint(
                condition=models.Q(Signups__gte=models.F('Qualified'), Qualified__gte=models.F('Onboarded'),
                                   Onboarded__gte=models.F('Certified')),
                name='recruitment_funnel_ordered',
            ),
        ]


class PartnerCampaignLead(models.Model):
    STATES = ('New', 'Contacted', 'Interested', 'Qualified', 'Rejected', 'Converted')
    CampaignLead_Id = models.BigAutoField(primary_key=True)
    Campaign = models.ForeignKey(PartnerRecruitmentCampaign, on_delete=models.PROTECT, related_name='campaign_leads')
    Organization_Id = models.PositiveIntegerField(db_index=True)
    Full_Name = models.CharField(max_length=250)
    Company_Name = models.CharField(max_length=250)
    Email = models.EmailField()
    Mobile_No = models.CharField(max_length=32)
    City = models.CharField(max_length=100, blank=True)
    Source = models.CharField(max_length=30, default='Campaign')
    Status = models.CharField(max_length=20, choices=[(s, s) for s in STATES], default='New')
    Remarks = models.TextField(blank=True)
    Assigned_To = models.ForeignKey(UserAdmin, null=True, blank=True, on_delete=models.SET_NULL)
    PartnerApplication = models.OneToOneField('partner.PartnerApplication', null=True, blank=True,
                                              on_delete=models.PROTECT, related_name='campaign_lead')
    Created_Date = models.DateTimeField(auto_now_add=True)
    Updated_Date = models.DateTimeField(auto_now=True)
    Is_Deleted = models.BooleanField(default=False)

    class Meta:
        db_table = 'PartnerCampaignLeads'
        constraints = [
            models.UniqueConstraint(models.F('Campaign'), models.functions.Lower('Email'),
                                    condition=models.Q(Is_Deleted=False), name='partner_lead_unique_email'),
        ]


class PartnerRecruitmentApplication(models.Model):
    Campaign = models.ForeignKey(PartnerRecruitmentCampaign, on_delete=models.CASCADE, related_name='attributions')
    Application = models.OneToOneField('partner.PartnerApplication', on_delete=models.CASCADE, related_name='recruitment')

    class Meta:
        db_table = 'PartnerRecruitmentApplication'


def Referral_ID_I():
    year = timezone.localdate().year
    prefix = f"REF-{year}-"
    last_obj = ReferralTracking.objects.filter(Referral_ID__startswith=prefix).order_by('id').last()
    if not last_obj or not last_obj.Referral_ID:
        return prefix + "0001"
    try:
        last_num = int(last_obj.Referral_ID[len(prefix):])
        return prefix + str(last_num + 1).zfill(4)
    except Exception:
        return prefix + "0001"


class ReferralTracking(models.Model):
    REFERRER_TYPE_CHOICES = [
        ('Partner', 'Partner'),
        ('Customer', 'Customer'),
        ('Employee', 'Employee'),
        ('Other', 'Other'),
    ]

    STATUS_CHOICES = [
        ('Submitted', 'Submitted'),
        ('Contacted', 'Contacted'),
        ('Qualified', 'Qualified'),
        ('Demo Scheduled', 'Demo Scheduled'),
        ('Proposal Sent', 'Proposal Sent'),
        ('Converted', 'Converted'),
        ('Rejected', 'Rejected'),
        ('Expired', 'Expired'),
    ]

    Referral_ID = models.CharField(max_length=1000, unique=True, default=Referral_ID_I, blank=True)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, blank=True, null=True)
    Referrer_Type = models.CharField(max_length=1000, choices=REFERRER_TYPE_CHOICES)
    Referrer_Name = models.CharField(max_length=1000, blank=True, null=True)
    referrer_partner = models.ForeignKey('partner.Partner', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    referrer_customer = models.ForeignKey(Account, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    referrer_employee = models.ForeignKey(UserAdmin, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    Referred_Company = models.CharField(max_length=1000, blank=True, null=True)
    Referred_Name = models.CharField(max_length=1000, blank=True, null=True)
    Referred_Email = models.EmailField(blank=True, null=True)
    Referred_Phone = models.CharField(max_length=1000, blank=True, null=True)
    Product_Id = models.ForeignKey('ProductMaster', on_delete=models.CASCADE, blank=True, null=True, db_column='Product_Id', related_name='referral_trackings')
    Product = models.CharField(max_length=1000, blank=True, null=True)
    Status = models.CharField(max_length=1000, choices=STATUS_CHOICES, default='Submitted')
    Referred_Date = models.DateField(default=timezone.localdate, blank=True, null=True)
    Deal_Value = models.DecimalField(max_digits=12, decimal_places=2, default=0, blank=True, null=True, validators=[MinValueValidator(0)])
    Reward_Amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, blank=True, null=True, validators=[MinValueValidator(0)])
    Payout_Date = models.DateField(blank=True, null=True)
    Notes = models.TextField(blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_referral_tracking_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_referral_tracking_set', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'Referral_Tracking'
        ordering = ['-id']



# ==========================================
# Tax Masters Module
# ==========================================

def TaxMaster_I():
    return _generate_prefixed_code(TaxMaster, 'Tax_Id', 'TAX', 9)


def TaxRate_I():
    return _generate_prefixed_code(TaxRate, 'TaxRate_Id', 'TXR', 9)


def TaxRule_I():
    return _generate_prefixed_code(TaxRule, 'TaxRule_Id', 'TXL', 9)


def TaxMapping_I():
    return _generate_prefixed_code(TaxMapping, 'TaxMapping_Id', 'TXM', 9)


def TaxExemption_I():
    return _generate_prefixed_code(TaxExemption, 'Exemption_Id', 'TEX', 9)


def InvoiceTaxDetail_I():
    return _generate_prefixed_code(InvoiceTaxDetail, 'InvoiceTaxDetail_Id', 'TXD', 9)


class TaxMaster(models.Model):
    TAX_TYPE_CHOICES = (
        ('GST', 'GST'),
        ('IGST', 'IGST'),
        ('CGST', 'CGST'),
        ('SGST', 'SGST'),
        ('VAT', 'VAT'),
        ('Custom', 'Custom'),
    )
    APPLICABILITY_CHOICES = (
        ('Goods', 'Goods'),
        ('Services', 'Services'),
        ('Both', 'Both'),
    )

    Tax_Id = models.CharField(max_length=50, unique=True, default=TaxMaster_I)
    Organization_Id = models.ForeignKey(
        Userorganizationmaster,
        on_delete=models.CASCADE,
        blank=True,
        null=True,
    )
    Tax_Name = models.CharField(max_length=150)
    Tax_Code = models.CharField(max_length=100, blank=True, null=True)
    Tax_Type = models.CharField(max_length=50, choices=TAX_TYPE_CHOICES, default='GST')
    Country = models.CharField(max_length=100, blank=True, null=True)
    Applicability = models.CharField(max_length=30, choices=APPLICABILITY_CHOICES, default='Both')
    Tax_Category = models.CharField(max_length=100, blank=True, null=True)
    Description = models.TextField(blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='created_tax_master_set',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='updated_tax_master_set',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'TaxMaster'
        ordering = ['-id']


class TaxRate(models.Model):
    STATUS_CHOICES = (
        ('Draft', 'Draft'),
        ('Published', 'Published'),
        ('Inactive', 'Inactive'),
    )

    TaxRate_Id = models.CharField(max_length=50, unique=True, default=TaxRate_I)
    Organization_Id = models.ForeignKey(
        Userorganizationmaster,
        on_delete=models.CASCADE,
        blank=True,
        null=True,
    )
    Tax_Id = models.ForeignKey(
        TaxMaster,
        on_delete=models.PROTECT,
        related_name='tax_rates',
    )
    Rate = models.DecimalField(
        max_digits=10,
        decimal_places=4,
        validators=[MinValueValidator(Decimal('0.0000')), MaxValueValidator(Decimal('100.0000'))],
    )
    Effective_From = models.DateField()
    Effective_To = models.DateField(blank=True, null=True)
    Version = models.PositiveIntegerField(default=1)
    Status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Draft')
    Change_Reason = models.TextField(blank=True, null=True)
    Published_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.SET_NULL,
        related_name='published_tax_rate_set',
        blank=True,
        null=True,
    )
    Published_Date = models.DateTimeField(blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='created_tax_rate_set',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='updated_tax_rate_set',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'TaxRate'
        ordering = ['-id']


class TaxRule(models.Model):
    TRANSACTION_TYPE_CHOICES = (
        ('Purchase', 'Purchase'),
        ('Subscription', 'Subscription'),
        ('Renewal', 'Renewal'),
        ('Addon', 'Addon'),
        ('Storage', 'Storage'),
        ('Service', 'Service'),
    )
    CALCULATION_METHOD_CHOICES = (
        ('Exclusive', 'Exclusive'),
        ('Inclusive', 'Inclusive'),
    )

    TaxRule_Id = models.CharField(max_length=50, unique=True, default=TaxRule_I)
    Organization_Id = models.ForeignKey(
        Userorganizationmaster,
        on_delete=models.CASCADE,
        blank=True,
        null=True,
    )
    Rule_Name = models.CharField(max_length=200)
    Rule_Code = models.CharField(max_length=100, blank=True, null=True)
    Tax_Id = models.ForeignKey(
        TaxMaster,
        on_delete=models.PROTECT,
        related_name='tax_rules',
    )
    Transaction_Type = models.CharField(max_length=50, choices=TRANSACTION_TYPE_CHOICES)
    Applicability = models.CharField(max_length=30, choices=TaxMaster.APPLICABILITY_CHOICES, default='Both')
    Calculation_Method = models.CharField(max_length=30, choices=CALCULATION_METHOD_CHOICES, default='Exclusive')
    Conditions = models.JSONField(default=dict, blank=True)
    Priority = models.PositiveIntegerField(default=1)
    Effective_From = models.DateField()
    Effective_To = models.DateField(blank=True, null=True)
    Status = models.CharField(max_length=20, choices=TaxRate.STATUS_CHOICES, default='Draft')
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='created_tax_rule_set',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='updated_tax_rule_set',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'TaxRule'
        ordering = ['-id']


class TaxMapping(models.Model):
    MAPPING_TYPE_CHOICES = (
        ('Product', 'Product'),
        ('Plan', 'Plan'),
        ('Addon', 'Addon'),
        ('Storage', 'Storage'),
        ('Service', 'Service'),
    )

    TaxMapping_Id = models.CharField(max_length=50, unique=True, default=TaxMapping_I)
    Organization_Id = models.ForeignKey(
        Userorganizationmaster,
        on_delete=models.CASCADE,
        blank=True,
        null=True,
    )
    Mapping_Name = models.CharField(max_length=200)
    Mapping_Type = models.CharField(max_length=30, choices=MAPPING_TYPE_CHOICES)
    Product_Id = models.ForeignKey(
        ProductMaster,
        on_delete=models.CASCADE,
        related_name='tax_mappings',
        blank=True,
        null=True,
    )
    Plan_Id = models.ForeignKey(
        Plan,
        on_delete=models.CASCADE,
        related_name='tax_mappings',
        blank=True,
        null=True,
    )
    Mapping_Reference_Id = models.CharField(max_length=100, blank=True, null=True)
    TaxRule_Id = models.ForeignKey(
        TaxRule,
        on_delete=models.PROTECT,
        related_name='tax_mappings',
    )
    Effective_From = models.DateField()
    Effective_To = models.DateField(blank=True, null=True)
    Status = models.CharField(max_length=20, choices=TaxRate.STATUS_CHOICES, default='Draft')
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='created_tax_mapping_set',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='updated_tax_mapping_set',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'TaxMapping'
        ordering = ['-id']


class TaxExemption(models.Model):
    EXEMPTION_TYPE_CHOICES = (
        ('Full', 'Full'),
        ('Partial', 'Partial'),
        ('Reduced', 'Reduced'),
    )
    APPROVAL_STATUS_CHOICES = (
        ('Pending', 'Pending'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
        ('Revoked', 'Revoked'),
    )

    Exemption_Id = models.CharField(max_length=50, unique=True, default=TaxExemption_I)
    Organization_Id = models.ForeignKey(
        Userorganizationmaster,
        on_delete=models.CASCADE,
        blank=True,
        null=True,
    )
    Customer_Id = models.ForeignKey(
        Account,
        on_delete=models.CASCADE,
        related_name='tax_exemptions',
    )
    Tax_Id = models.ForeignKey(
        TaxMaster,
        on_delete=models.PROTECT,
        related_name='tax_exemptions',
    )
    Exemption_Name = models.CharField(max_length=200)
    Exemption_Type = models.CharField(max_length=30, choices=EXEMPTION_TYPE_CHOICES, default='Full')
    Exemption_Percentage = models.DecimalField(
        max_digits=10,
        decimal_places=4,
        validators=[MinValueValidator(Decimal('0.0000')), MaxValueValidator(Decimal('100.0000'))],
    )
    Certificate_Number = models.CharField(max_length=150, blank=True, null=True)
    Certificate_Document = models.CharField(max_length=500, blank=True, null=True)
    Valid_From = models.DateField()
    Valid_To = models.DateField(blank=True, null=True)
    Reason = models.TextField(blank=True, null=True)
    Approval_Status = models.CharField(max_length=20, choices=APPROVAL_STATUS_CHOICES, default='Pending')
    Approved_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.SET_NULL,
        related_name='approved_tax_exemption_set',
        blank=True,
        null=True,
    )
    Approved_Date = models.DateTimeField(blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='created_tax_exemption_set',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='updated_tax_exemption_set',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'TaxExemption'
        ordering = ['-id']


class InvoiceTaxDetail(models.Model):
    InvoiceTaxDetail_Id = models.CharField(max_length=50, unique=True, default=InvoiceTaxDetail_I)
    Organization_Id = models.ForeignKey(
        Userorganizationmaster,
        on_delete=models.CASCADE,
        blank=True,
        null=True,
    )
    Invoice_Id = models.ForeignKey(
        Invoice,
        on_delete=models.PROTECT,
        related_name='tax_details',
        blank=True,
        null=True,
    )
    InvoiceLineItem_Id = models.ForeignKey(
        InvoiceLineItem,
        on_delete=models.PROTECT,
        related_name='tax_details',
        blank=True,
        null=True,
    )
    PurchaseInvoice_Id = models.ForeignKey(
        PurchaseInvoice,
        on_delete=models.PROTECT,
        related_name='tax_details',
        blank=True,
        null=True,
    )
    Tax_Id = models.ForeignKey(
        TaxMaster,
        on_delete=models.PROTECT,
        related_name='invoice_tax_details',
    )
    TaxRate_Id = models.ForeignKey(
        TaxRate,
        on_delete=models.PROTECT,
        related_name='invoice_tax_details',
    )
    TaxRule_Id = models.ForeignKey(
        TaxRule,
        on_delete=models.PROTECT,
        related_name='invoice_tax_details',
        blank=True,
        null=True,
    )
    Tax_Code = models.CharField(max_length=100)
    Tax_Name = models.CharField(max_length=150)
    Tax_Rate = models.DecimalField(
        max_digits=10,
        decimal_places=4,
        validators=[MinValueValidator(Decimal('0.0000')), MaxValueValidator(Decimal('100.0000'))],
    )
    Taxable_Amount = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    Tax_Amount = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    Total_Amount = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    Calculation_Method = models.CharField(
        max_length=30,
        choices=TaxRule.CALCULATION_METHOD_CHOICES,
        default='Exclusive',
    )
    Created_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='created_invoice_tax_detail_set',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(
        UserAdmin,
        on_delete=models.CASCADE,
        related_name='updated_invoice_tax_detail_set',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'InvoiceTaxDetail'
        ordering = ['-id']





def IntegrationCategory_I():
    return _generate_prefixed_code(IntegrationCategory, 'Category_Id', 'ICT', 9)


def IntegrationProvider_I():
    return _generate_prefixed_code(IntegrationProvider, 'Integration_Id', 'IPR', 9)


def IntegrationCredential_I():
    return _generate_prefixed_code(IntegrationCredential, 'Credential_Id', 'ICR', 9)


def IntegrationLog_I():
    return _generate_prefixed_code(IntegrationLog, 'Log_Id', 'ILG', 9)


def mask_integration_secret(value):
    if value in (None, ''):
        return ''
    s = str(value).strip()
    if len(s) <= 4:
        return '*' * len(s)
    return ('*' * min(12, len(s) - 4)) + s[-4:]


class IntegrationCategory(models.Model):
    Category_Id = models.CharField(max_length=50, unique=True, default=IntegrationCategory_I)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, related_name='integration_categories', blank=True, null=True)
    Category_Name = models.CharField(max_length=150)
    Category_Code = models.CharField(max_length=100, blank=True, null=True)
    Description = models.TextField(blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_integration_category_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_integration_category_set', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'IntegrationCategory'
        ordering = ['-id']

    def __str__(self):
        return self.Category_Name or self.Category_Id


class IntegrationProvider(models.Model):
    PROTOCOL_CHOICES = (
        ('REST API', 'REST API'),
        ('SMTP', 'SMTP'),
        ('OAuth2', 'OAuth2'),
        ('GraphQL', 'GraphQL'),
        ('Webhook', 'Webhook'),
    )
    STATUS_CHOICES = (
        ('Connected', 'Connected'),
        ('Disconnected', 'Disconnected'),
        ('Disabled', 'Disabled'),
        ('Error', 'Error'),
    )

    Integration_Id = models.CharField(max_length=50, unique=True, default=IntegrationProvider_I)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, related_name='integration_providers', blank=True, null=True)
    Category_Id = models.ForeignKey(IntegrationCategory, on_delete=models.SET_NULL, related_name='providers', blank=True, null=True)
    Provider_Name = models.CharField(max_length=200)
    Provider_Code = models.CharField(max_length=100, blank=True, null=True)
    Protocol = models.CharField(max_length=30, choices=PROTOCOL_CHOICES, default='REST API')
    Version = models.CharField(max_length=50, default='v1.0', blank=True, null=True)
    Description = models.TextField(blank=True, null=True)
    Status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='Disconnected')
    Last_Sync_At = models.DateTimeField(blank=True, null=True)
    Last_Tested_At = models.DateTimeField(blank=True, null=True)
    Last_Test_Message = models.TextField(blank=True, null=True)
    Webhook_URL = models.CharField(max_length=500, blank=True, null=True)
    Sync_Settings = models.JSONField(default=dict, blank=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_integration_provider_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_integration_provider_set', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'IntegrationProvider'
        permissions = [('execute_integrationprovider', 'Can execute integrations')]
        ordering = ['-id']

    def __str__(self):
        return self.Provider_Name or self.Integration_Id


class IntegrationCredential(models.Model):
    Credential_Id = models.CharField(max_length=50, unique=True, default=IntegrationCredential_I)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, related_name='integration_credentials', blank=True, null=True)
    Integration_Id = models.ForeignKey(IntegrationProvider, on_delete=models.CASCADE, related_name='credentials')
    App_Id = models.CharField(max_length=250, blank=True, null=True)
    Phone_Instance_Id = models.CharField(max_length=250, blank=True, null=True)
    Waba_Id = models.CharField(max_length=250, blank=True, null=True)
    Access_Token = models.TextField(blank=True, null=True)
    Verify_Token = models.CharField(max_length=500, blank=True, null=True)
    Api_Key = models.CharField(max_length=500, blank=True, null=True)
    Api_Secret = models.TextField(blank=True, null=True)
    Extra_Config = models.JSONField(default=dict, blank=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_integration_credential_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_integration_credential_set', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'IntegrationCredential'
        ordering = ['-id']

    def __str__(self):
        return self.Credential_Id


class IntegrationLog(models.Model):
    LOG_TYPE_CHOICES = (
        ('API Call', 'API Call'),
        ('Webhook', 'Webhook'),
        ('Sync', 'Sync'),
        ('Connection Test', 'Connection Test'),
        ('Auth', 'Auth'),
    )
    STATUS_CHOICES = (
        ('Success', 'Success'),
        ('Failed', 'Failed'),
        ('In Progress', 'In Progress'),
    )

    Log_Id = models.CharField(max_length=50, unique=True, default=IntegrationLog_I)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, related_name='integration_logs', blank=True, null=True)
    Integration_Id = models.ForeignKey(IntegrationProvider, on_delete=models.SET_NULL, related_name='logs', blank=True, null=True)
    Request_Id = models.CharField(max_length=100, db_index=True, blank=True, null=True)
    Integration_Name = models.CharField(max_length=200, blank=True, null=True)
    Log_Type = models.CharField(max_length=50, choices=LOG_TYPE_CHOICES, default='API Call')
    Endpoint_Or_Event = models.CharField(max_length=300, blank=True, null=True)
    Method = models.CharField(max_length=20, default='POST', blank=True, null=True)
    Status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='Success')
    Response_Time_Ms = models.PositiveIntegerField(default=0, blank=True, null=True)
    Message = models.TextField(blank=True, null=True)
    Request_Metadata = models.JSONField(default=dict, blank=True)
    Response_Metadata = models.JSONField(default=dict, blank=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_integration_log_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'IntegrationLog'
        ordering = ['-id']

    def __str__(self):
        return self.Request_Id or self.Log_Id


def CommunicationTemplate_I():
    return _generate_prefixed_code(CommunicationTemplate, 'Template_Id', 'CMT', 9)


def CommunicationMessage_I():
    return _generate_prefixed_code(CommunicationMessage, 'Message_Id', 'CMD', 9)


def CommunicationCampaign_I():
    return _generate_prefixed_code(CommunicationCampaign, 'Campaign_Id', 'CMC', 9)


def PaymentGatewayConfiguration_I():
    return _generate_prefixed_code(PaymentGatewayConfiguration, 'Gateway_Id', 'PGC', 9)


class CommunicationTemplate(models.Model):
    CHANNEL_CHOICES = (
        ('Email', 'Email'),
        ('WhatsApp', 'WhatsApp'),
        ('Instagram', 'Instagram'),
        ('Facebook', 'Facebook'),
        ('LinkedIn', 'LinkedIn'),
        ('YouTube', 'YouTube'),
    )
    MODULE_CHOICES = (
        ('campaign', 'Campaign Management'),
        ('partner_recruitment', 'Partner Recruitment'),
        ('communication', 'Communication'),
    )
    APPROVAL_STATUS_CHOICES = (
        ('Pending', 'Pending'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
    )
    STATUS_CHOICES = (
        ('Active', 'Active'),
        ('Inactive', 'Inactive'),
        ('Draft', 'Draft'),
    )

    Template_Id = models.CharField(max_length=50, unique=True, default=CommunicationTemplate_I)

    @property
    def effective_status(self):
        # Earlier campaign editors saved drafts as Inactive with a metadata flag.
        if (self.Module in ('campaign', 'partner_recruitment') and self.Status == 'Inactive'
                and isinstance(self.Channel_Metadata, dict) and self.Channel_Metadata.get('email_draft') == 'true'):
            return 'Draft'
        return self.Status

    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, related_name='communication_templates', blank=True, null=True)
    Module = models.CharField(max_length=40, choices=MODULE_CHOICES, default='communication', db_index=True)
    Template_Name = models.CharField(max_length=200)
    Channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES, default='Email')
    Category = models.CharField(max_length=100, default='Promotional', blank=True, null=True)
    Subject = models.CharField(max_length=300, blank=True, null=True)
    Body_Template = models.TextField()
    Dynamic_Variables = models.JSONField(default=list, blank=True)
    Media_Attachments = models.JSONField(default=list, blank=True)
    CTA_Label = models.CharField(max_length=120, blank=True, default='')
    CTA_Url = models.CharField(max_length=500, blank=True, default='')
    Channel_Metadata = models.JSONField(default=dict, blank=True)
    Html_Enabled = models.BooleanField(default=True, blank=True, null=True)
    Approval_Status = models.CharField(max_length=20, choices=APPROVAL_STATUS_CHOICES, default='Approved')
    Provider_Template_Id = models.CharField(max_length=150, blank=True, null=True)
    Status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Active')
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_comm_template_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_comm_template_set', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'CommunicationTemplate'
        ordering = ['-id']

    def __str__(self):
        return self.Template_Name or self.Template_Id


class CommunicationMessage(models.Model):
    CHANNEL_CHOICES = (
        ('WhatsApp', 'WhatsApp'),
        ('Email', 'Email'),
    )
    RECIPIENT_TYPE_CHOICES = (
        ('Contact', 'Contact'),
        ('Lead', 'Lead'),
        ('Customer', 'Customer'),
        ('Multiple', 'Multiple'),
    )
    DELIVERY_STATUS_CHOICES = (
        ('Scheduled', 'Scheduled'),
        ('Accepted', 'Accepted'),
        ('Delivered', 'Delivered'),
        ('Read', 'Read'),
        ('Bounced', 'Bounced'),
        ('Failed', 'Failed'),
    )

    Message_Id = models.CharField(max_length=50, unique=True, default=CommunicationMessage_I)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, related_name='communication_messages', blank=True, null=True)
    Provider_Id = models.ForeignKey(IntegrationProvider, on_delete=models.SET_NULL, related_name='communication_messages', blank=True, null=True)
    Template_Id = models.ForeignKey(CommunicationTemplate, on_delete=models.SET_NULL, related_name='messages', blank=True, null=True)
    Channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES, default='WhatsApp')
    Message_Type = models.CharField(max_length=50, default='Notification', blank=True, null=True)
    Recipient_Type = models.CharField(max_length=30, choices=RECIPIENT_TYPE_CHOICES, default='Contact')
    Recipients = models.JSONField(default=list, blank=True)
    Subject = models.CharField(max_length=300, blank=True, null=True)
    Message_Body = models.TextField()
    Attachments = models.JSONField(default=list, blank=True)
    Scheduled_At = models.DateTimeField(blank=True, null=True)
    Sent_At = models.DateTimeField(blank=True, null=True)
    Provider_Message_Id = models.CharField(max_length=150, db_index=True, blank=True, null=True)
    Delivery_Status = models.CharField(max_length=30, choices=DELIVERY_STATUS_CHOICES, default='Accepted')
    Error_Message = models.TextField(blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_comm_message_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_comm_message_set', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'CommunicationMessage'
        ordering = ['-id']

    def __str__(self):
        return self.Message_Id


class CommunicationCampaign(models.Model):
    CHANNEL_CHOICES = (
        ('WhatsApp', 'WhatsApp'),
        ('Email', 'Email'),
    )
    STATUS_CHOICES = (
        ('Draft', 'Draft'),
        ('Scheduled', 'Scheduled'),
        ('In Progress', 'In Progress'),
        ('Completed', 'Completed'),
        ('Failed', 'Failed'),
        ('Cancelled', 'Cancelled'),
    )

    Campaign_Id = models.CharField(max_length=50, unique=True, default=CommunicationCampaign_I)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, related_name='communication_campaigns', blank=True, null=True)
    Linked_Campaign_Id = models.ForeignKey(Campaign, on_delete=models.SET_NULL, related_name='communication_campaigns', blank=True, null=True)
    Template_Id = models.ForeignKey(CommunicationTemplate, on_delete=models.SET_NULL, related_name='campaigns', blank=True, null=True)
    Campaign_Name = models.CharField(max_length=250)
    Channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES, default='WhatsApp')
    Audience_Type = models.CharField(max_length=100, default='All Contacts', blank=True, null=True)
    Audience_Count = models.PositiveIntegerField(default=0, blank=True, null=True)
    Audience_Filters = models.JSONField(default=dict, blank=True)
    Scheduled_At = models.DateTimeField(blank=True, null=True)
    Sent_At = models.DateTimeField(blank=True, null=True)
    Status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='Draft')
    Sent_Count = models.PositiveIntegerField(default=0, blank=True, null=True)
    Delivered_Count = models.PositiveIntegerField(default=0, blank=True, null=True)
    Opened_Count = models.PositiveIntegerField(default=0, blank=True, null=True)
    Failed_Count = models.PositiveIntegerField(default=0, blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_comm_campaign_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_comm_campaign_set', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'CommunicationCampaign'
        ordering = ['-id']

    def __str__(self):
        return self.Campaign_Name or self.Campaign_Id


class PaymentGatewayConfiguration(models.Model):
    GATEWAY_TYPE_CHOICES = (
        ('Razorpay', 'Razorpay'),
        ('Cashfree', 'Cashfree'),
        ('PayU', 'PayU'),
        ('Stripe', 'Stripe'),
        ('PayPal', 'PayPal'),
    )
    MODE_CHOICES = (
        ('Test', 'Test'),
        ('Live', 'Live'),
    )

    Gateway_Id = models.CharField(max_length=50, unique=True, default=PaymentGatewayConfiguration_I)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, related_name='payment_gateway_configs', blank=True, null=True)
    Provider_Id = models.ForeignKey(IntegrationProvider, on_delete=models.SET_NULL, related_name='payment_gateways', blank=True, null=True)
    Display_Name = models.CharField(max_length=150)
    Gateway_Type = models.CharField(max_length=30, choices=GATEWAY_TYPE_CHOICES, default='Razorpay')
    Mode = models.CharField(max_length=20, choices=MODE_CHOICES, default='Test')
    Test_Key_Id = models.CharField(max_length=250, blank=True, null=True)
    Test_Key_Secret = models.TextField(blank=True, null=True)
    Live_Key_Id = models.CharField(max_length=250, blank=True, null=True)
    Live_Key_Secret = models.TextField(blank=True, null=True)
    Webhook_Secret = models.CharField(max_length=500, blank=True, null=True)
    Supported_Currency = models.CharField(max_length=20, default='INR')
    Supported_Methods = models.JSONField(default=list, blank=True)
    Description = models.TextField(blank=True, null=True)
    Enable_Subscriptions = models.BooleanField(default=False, blank=True, null=True)
    Enable_Addons = models.BooleanField(default=False, blank=True, null=True)
    Enable_Invoices = models.BooleanField(default=False, blank=True, null=True)
    Timeout_Seconds = models.PositiveIntegerField(default=30, blank=True, null=True)
    Retry_Count = models.PositiveIntegerField(default=3, blank=True, null=True)
    Api_Version = models.CharField(max_length=50, blank=True, null=True)
    Is_Enabled = models.BooleanField(default=False, blank=True, null=True)
    Last_Tested_At = models.DateTimeField(blank=True, null=True)
    Last_Test_Message = models.TextField(blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_pg_config_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_pg_config_set', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'PaymentGatewayConfiguration'
        ordering = ['-id']

    def __str__(self):
        return f"{self.Display_Name} ({self.Gateway_Type})"


def ThirdPartyConnector_I():
    return _generate_prefixed_code(ThirdPartyConnector, 'Connector_Id', 'TPC', 9)


def ConnectorSyncJob_I():
    return _generate_prefixed_code(ConnectorSyncJob, 'SyncJob_Id', 'CSJ', 9)


def APIKey_I():
    return _generate_prefixed_code(APIKey, 'APIKey_Id', 'APK', 9)


def WebhookEndpoint_I():
    return _generate_prefixed_code(WebhookEndpoint, 'Webhook_Id', 'WHE', 9)


def WebhookDelivery_I():
    return _generate_prefixed_code(WebhookDelivery, 'Delivery_Record_Id', 'WHD', 9)


class ThirdPartyConnector(models.Model):
    STATUS_CHOICES = (
        ('Connected', 'Connected'),
        ('Disconnected', 'Disconnected'),
        ('Disabled', 'Disabled'),
        ('Pending Auth', 'Pending Auth'),
    )

    Connector_Id = models.CharField(max_length=50, unique=True, default=ThirdPartyConnector_I)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, related_name='third_party_connectors', blank=True, null=True)
    Provider_Id = models.ForeignKey(IntegrationProvider, on_delete=models.SET_NULL, related_name='connectors', blank=True, null=True)
    Connector_Name = models.CharField(max_length=200)
    Connector_Code = models.CharField(max_length=100, blank=True, null=True)
    Category = models.CharField(max_length=100, default='Productivity', blank=True, null=True)
    Description = models.TextField(blank=True, null=True)
    Client_Id = models.CharField(max_length=300, blank=True, null=True)
    Client_Secret = models.TextField(blank=True, null=True)
    Admin_Email = models.EmailField(blank=True, null=True)
    Redirect_URI = models.CharField(max_length=500, blank=True, null=True)
    Sync_Modules = models.JSONField(default=list, blank=True)
    Scopes = models.JSONField(default=list, blank=True)
    Sync_Settings = models.JSONField(default=dict, blank=True)
    Advanced_Settings = models.JSONField(default=dict, blank=True)
    OAuth_Access_Token = models.TextField(blank=True, null=True)
    OAuth_Refresh_Token = models.TextField(blank=True, null=True)
    Token_Expires_At = models.DateTimeField(blank=True, null=True)
    Status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='Disconnected')
    Last_Sync_At = models.DateTimeField(blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_tp_connector_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_tp_connector_set', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'ThirdPartyConnector'
        ordering = ['-id']

    def __str__(self):
        return self.Connector_Name or self.Connector_Id


class ConnectorSyncJob(models.Model):
    DIRECTION_CHOICES = (
        ('Inbound', 'Inbound'),
        ('Outbound', 'Outbound'),
        ('Bidirectional', 'Bidirectional'),
    )
    STATUS_CHOICES = (
        ('In Progress', 'In Progress'),
        ('Success', 'Success'),
        ('Failed', 'Failed'),
    )

    SyncJob_Id = models.CharField(max_length=50, unique=True, default=ConnectorSyncJob_I)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, related_name='connector_sync_jobs', blank=True, null=True)
    Connector_Id = models.ForeignKey(ThirdPartyConnector, on_delete=models.CASCADE, related_name='sync_jobs')
    Sync_Module = models.CharField(max_length=100, default='contacts')
    Direction = models.CharField(max_length=30, choices=DIRECTION_CHOICES, default='Bidirectional')
    Trigger_Type = models.CharField(max_length=30, default='Manual')
    Records_Processed = models.PositiveIntegerField(default=0)
    Status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='Success')
    Message = models.TextField(blank=True, null=True)
    Started_At = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Completed_At = models.DateTimeField(blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_connector_sync_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'ConnectorSyncJob'
        ordering = ['-id']

    def __str__(self):
        return self.SyncJob_Id


class APIKey(models.Model):
    ENVIRONMENT_CHOICES = (
        ('Test', 'Test'),
        ('Production', 'Production'),
    )
    ACCESS_LEVEL_CHOICES = (
        ('Read', 'Read'),
        ('Read / Write', 'Read / Write'),
    )

    APIKey_Id = models.CharField(max_length=50, unique=True, default=APIKey_I)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, related_name='api_keys', blank=True, null=True)
    Provider_Id = models.ForeignKey(IntegrationProvider, on_delete=models.SET_NULL, related_name='api_keys', blank=True, null=True)
    Key_Name = models.CharField(max_length=200)
    Key_Prefix = models.CharField(max_length=20, default='pk_live_')
    Key_Masked = models.CharField(max_length=100, blank=True, null=True)
    Key_Hash = models.CharField(max_length=128, unique=True, blank=True, null=True)
    Environment = models.CharField(max_length=20, choices=ENVIRONMENT_CHOICES, default='Production')
    Access_Level = models.CharField(max_length=30, choices=ACCESS_LEVEL_CHOICES, default='Read / Write')
    Permissions = models.JSONField(default=list, blank=True)
    Rate_Limit_Per_Hour = models.PositiveIntegerField(default=10000)
    Usage_Count_Current_Hour = models.PositiveIntegerField(default=0)
    Usage_Window_Start = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Total_Requests = models.PositiveIntegerField(default=0)
    Failed_Requests = models.PositiveIntegerField(default=0)
    Rate_Limited_Requests = models.PositiveIntegerField(default=0)
    Expires_At = models.DateTimeField(blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_api_key_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_api_key_set', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'APIKey'
        ordering = ['-id']

    def __str__(self):
        return self.Key_Name or self.APIKey_Id


class WebhookEndpoint(models.Model):
    DELIVERY_STATUS_CHOICES = (
        ('Pending', 'Pending'),
        ('Success', 'Success'),
        ('Failed', 'Failed'),
    )

    Webhook_Id = models.CharField(max_length=50, unique=True, default=WebhookEndpoint_I)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, related_name='webhook_endpoints', blank=True, null=True)
    Provider_Id = models.ForeignKey(IntegrationProvider, on_delete=models.SET_NULL, related_name='webhooks', blank=True, null=True)
    Webhook_Name = models.CharField(max_length=200)
    Endpoint_URL = models.URLField(max_length=500)
    Subscribed_Events = models.JSONField(default=list, blank=True)
    Signing_Secret = models.CharField(max_length=255, blank=True, null=True)
    Retry_Max_Attempts = models.PositiveIntegerField(default=3)
    Retry_Delays_Minutes = models.JSONField(default=list, blank=True)
    Last_Delivery_At = models.DateTimeField(blank=True, null=True)
    Last_Delivery_Status = models.CharField(max_length=30, choices=DELIVERY_STATUS_CHOICES, default='Pending')
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='created_webhook_endpoint_set', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(UserAdmin, on_delete=models.CASCADE, related_name='updated_webhook_endpoint_set', blank=True, null=True)
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'WebhookEndpoint'
        ordering = ['-id']

    def __str__(self):
        return self.Webhook_Name or self.Webhook_Id


class WebhookDelivery(models.Model):
    STATUS_CHOICES = (
        ('Pending', 'Pending'),
        ('Success', 'Success'),
        ('Failed', 'Failed'),
        ('Retrying', 'Retrying'),
    )

    Delivery_Record_Id = models.CharField(max_length=50, unique=True, default=WebhookDelivery_I)
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.CASCADE, related_name='webhook_deliveries', blank=True, null=True)
    Webhook_Id = models.ForeignKey(WebhookEndpoint, on_delete=models.CASCADE, related_name='deliveries')
    Delivery_Id = models.CharField(max_length=100, unique=True)
    Event_Name = models.CharField(max_length=150)
    Payload = models.JSONField(default=dict, blank=True)
    Attempt_No = models.PositiveIntegerField(default=1)
    HTTP_Status = models.PositiveIntegerField(blank=True, null=True)
    Response_Snippet = models.TextField(blank=True, null=True)
    Status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='Success')
    Next_Retry_At = models.DateTimeField(blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'WebhookDelivery'
        ordering = ['-id']

    def __str__(self):
        return self.Delivery_Id




# Product Admin Access :-


class ProductAdminAccess(models.Model):

    # Organization and User Details
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.PROTECT)
    User_Id = models.ForeignKey(User, on_delete=models.PROTECT)
    Product_Id = models.ForeignKey(ProductMaster, on_delete=models.PROTECT)
    Role_Id = models.ForeignKey(Group, on_delete=models.PROTECT)

    # Access Configuration
    Access_Scope = models.CharField(max_length=20,blank=True,null=True)
    Status = models.CharField(max_length=20,blank=True,null=True)
    Effective_From = models.DateField(blank=True, null=True)
    Effective_To = models.DateField(blank=True, null=True)
    Remarks = models.TextField(blank=True, null=True)
    Assigned_Tenants = models.ManyToManyField('tenant_management.TenantLifecycleProfile', blank=True)
    Modules = models.ManyToManyField('ModuleMaster', blank=True)
    Permissions = models.ManyToManyField(Permission, blank=True)

    # Status Management
    is_active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False)

    # Audit Fields
    Created_By = models.ForeignKey(User, on_delete=models.PROTECT, related_name='product_admin_created', null=True, blank=True)
    Created_Date = models.DateTimeField(auto_now_add=True)
    Updated_By = models.ForeignKey(User, on_delete=models.PROTECT, related_name='product_admin_updated', null=True, blank=True)
    Updated_Date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'ProductAdminAccess'


# Partner Admin Access :-

class PartnerAdminAccess(models.Model):
    # Organization and Partner Details
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.PROTECT)
    Partner_Id = models.ForeignKey('partner.Partner', on_delete=models.PROTECT)
    User_Id = models.ForeignKey(User, on_delete=models.PROTECT)
    Role_Id = models.ForeignKey(Group, on_delete=models.PROTECT)

    # Access Configuration
    Products = models.ManyToManyField(ProductMaster, blank=True)
    Product_Access_Scope = models.CharField(max_length=40, default='All Assigned Products', blank=True, null=True)
    Customer_Access_Scope = models.CharField(max_length=40, default='All Assigned Customers', blank=True, null=True)
    Assigned_Tenants = models.ManyToManyField('tenant_management.TenantLifecycleProfile', blank=True, related_name='partner_admin_access_tenants')
    Permissions = models.ManyToManyField(Permission, blank=True)
    Portal_Privileges = models.JSONField(default=list, blank=True)
    Effective_From = models.DateField(blank=True, null=True)
    Effective_To = models.DateField(blank=True, null=True)
    Remarks = models.TextField(blank=True, null=True)

    # Status Management
    Status = models.CharField(max_length=20,blank=True,null=True)
    is_active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False)

    # Audit Fields
    Created_By = models.ForeignKey(User, on_delete=models.PROTECT, related_name='partner_admin_created', blank=True, null=True)
    Created_Date = models.DateTimeField(auto_now_add=True)
    Updated_By = models.ForeignKey(User, on_delete=models.PROTECT, related_name='partner_admin_updated', blank=True, null=True)
    Updated_Date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'PartnerAdminAccess'


class AccessGroup(models.Model):
    ACCESS_TYPE_CHOICES = (
        ('Existing', 'Existing User Permissions'),
        ('Role_Based', 'Role-Based Access'),
        ('Custom', 'Custom Access'),
    )

    # Organization and Group Details
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.PROTECT)
    Group_Name = models.CharField(max_length=150)
    Description = models.TextField(blank=True, null=True)
    Access_Type = models.CharField(max_length=30, choices=ACCESS_TYPE_CHOICES, default='Existing')

    # Access Configuration
    Users = models.ManyToManyField(User, related_name='access_groups', blank=True)
    Roles = models.ManyToManyField(Group, related_name='access_group_roles', blank=True)
    SuperAdmin_Roles = models.ManyToManyField('SuperAdminRole', related_name='access_group_sa_roles', blank=True)
    Products = models.ManyToManyField(ProductMaster, related_name='access_group_products', blank=True)
    Permissions = models.ManyToManyField(Permission, related_name='access_group_permissions', blank=True)

    # Status Management
    Status = models.CharField(max_length=20,blank=True,null=True)
    is_active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False)


    # Audit Fields
    Created_By = models.ForeignKey(User, on_delete=models.PROTECT, related_name='access_group_created', blank=True, null=True)
    Created_Date = models.DateTimeField(auto_now_add=True)
    Updated_By = models.ForeignKey(User, on_delete=models.PROTECT, related_name='access_group_updated', blank=True, null=True)
    Updated_Date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'AccessGroup'


from partner.models import *



class LoginPolicy(models.Model):
    # Organization Details
    Organization_Id = models.OneToOneField(Userorganizationmaster, on_delete=models.PROTECT, related_name='login_policy')

    # Password Policy
    Min_Password_Length = models.PositiveIntegerField(default=10, validators=[MinValueValidator(8)])
    Require_Uppercase = models.BooleanField(default=True)
    Require_Lowercase = models.BooleanField(default=True)
    Require_Number = models.BooleanField(default=True)
    Require_Special_Character = models.BooleanField(default=True)
    Password_Expiry_Days = models.PositiveIntegerField(default=0)

    # Login and Account Lockout Policy
    Max_Login_Attempts = models.PositiveIntegerField(default=5, validators=[MinValueValidator(1)])
    Account_Lockout_Minutes = models.PositiveIntegerField(default=30, validators=[MinValueValidator(1)])

    # Session Management
    Idle_Timeout_Minutes = models.PositiveIntegerField(default=30, validators=[MinValueValidator(1)])
    Max_Concurrent_Sessions = models.PositiveIntegerField(default=2, validators=[MinValueValidator(1)])

    # Audit Fields
    Created_By = models.ForeignKey(User, on_delete=models.PROTECT, related_name='login_policy_created', blank=True, null=True)
    Created_Date = models.DateTimeField(auto_now_add=True)
    Updated_By = models.ForeignKey(User, on_delete=models.PROTECT, related_name='login_policy_updated', blank=True, null=True)
    Updated_Date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'LoginPolicy'


class SecuritySettings(models.Model):
    # Organization Details
    Organization_Id = models.OneToOneField(Userorganizationmaster, on_delete=models.PROTECT, related_name='security_settings')

    # Security Settings
    Enforce_HTTPS = models.BooleanField(default=True)
    Remember_Me = models.BooleanField(default=True)
    Device_Tracking = models.BooleanField(default=True)
    Login_Notifications = models.BooleanField(default=True)

    # Audit Fields
    Created_By = models.ForeignKey(User, on_delete=models.PROTECT, related_name='security_settings_created', blank=True, null=True)
    Created_Date = models.DateTimeField(auto_now_add=True)
    Updated_By = models.ForeignKey(User, on_delete=models.PROTECT, related_name='security_settings_updated', blank=True, null=True)
    Updated_Date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'SecuritySettings'




# Login Activity :-

class LoginActivity(models.Model):
   
    # Organization and User Details
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.PROTECT, blank=True, null=True)
    User_Id = models.ForeignKey(User, on_delete=models.SET_NULL, related_name='login_activities', blank=True, null=True)

    # Login Details
    Login_Identifier = models.CharField(max_length=255, blank=True, null=True)
    IP_Address = models.GenericIPAddressField(blank=True, null=True)
    Location = models.CharField(max_length=255, blank=True, null=True)
    Device = models.CharField(max_length=100, blank=True, null=True)
    Browser = models.CharField(max_length=100, blank=True, null=True)

    # Login Status
    Login_Status = models.CharField(max_length=20, blank=True,null=True)
    Failure_Reason = models.CharField(max_length=255, blank=True, null=True)
    Login_Date = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = 'LoginActivity'


class MFASettings(models.Model):
    # Organization Details
    Organization_Id = models.OneToOneField(Userorganizationmaster, on_delete=models.PROTECT, related_name='mfa_settings')

    # MFA Configuration
    MFA_Enabled = models.BooleanField(default=False)
    Email_OTP = models.BooleanField(default=False)
    SMS_OTP = models.BooleanField(default=False)
    Authenticator_App = models.BooleanField(default=False)
    Security_Key = models.BooleanField(default=False)

    # MFA Enforcement
    MFA_Required_Roles = models.ManyToManyField(Group, related_name='mfa_required_roles', blank=True)

    # SSO Configuration
    SSO_Enabled = models.BooleanField(default=False)
    SSO_Required_Roles = models.ManyToManyField(Group, related_name='sso_required_roles', blank=True)

    # Audit Fields
    Created_By = models.ForeignKey(User, on_delete=models.PROTECT, related_name='mfa_settings_created', blank=True, null=True)
    Created_Date = models.DateTimeField(auto_now_add=True)
    Updated_By = models.ForeignKey(User, on_delete=models.PROTECT, related_name='mfa_settings_updated', blank=True, null=True)
    Updated_Date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'MFASettings'




class SSOProvider(models.Model):

    # Organization and Provider Details
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.PROTECT, related_name='sso_providers')
    Provider_Name = models.CharField(max_length=150)
    Provider_Type = models.CharField(max_length=50,blank=True,null=True)

    # SSO Configuration
    Client_Id = models.CharField(max_length=500)
    Client_Secret_Reference = models.CharField(max_length=500, blank=True, null=True)
    Tenant_Id = models.CharField(max_length=255, blank=True, null=True)
    Issuer_URL = models.URLField(max_length=500)
    Redirect_URL = models.URLField(max_length=500)
    Allowed_Domains = models.JSONField(default=list, blank=True)

    # Status Management
    is_active = models.BooleanField(default=False)
    Is_Deleted = models.BooleanField(default=False)

    # Audit Fields
    Created_By = models.ForeignKey(User, on_delete=models.PROTECT, related_name='sso_provider_created', blank=True, null=True)
    Created_Date = models.DateTimeField(auto_now_add=True)
    Updated_By = models.ForeignKey(User, on_delete=models.PROTECT, related_name='sso_provider_updated', blank=True, null=True)
    Updated_Date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'SSOProvider'


class AccessReview(models.Model):

    # Organization and Review Details
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.PROTECT)
    Review_Name = models.CharField(max_length=200)
    Description = models.TextField(blank=True, null=True)

    # Review Configuration
    Scope = models.CharField(max_length=50, null=True,blank=True)
    Frequency = models.CharField(max_length=50, null=True,blank=True)
    Due_Date = models.DateField()
    Reviewer = models.ForeignKey(User, on_delete=models.PROTECT, related_name='assigned_access_reviews')

    # Status Management
    Status = models.CharField(max_length=30,null=True,blank=True )
    Completed_Date = models.DateTimeField(blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False)

    # Audit Fields
    Created_By = models.ForeignKey(User, on_delete=models.PROTECT, related_name='access_review_created', blank=True, null=True)
    Created_Date = models.DateTimeField(auto_now_add=True)
    Updated_By = models.ForeignKey(User, on_delete=models.PROTECT, related_name='access_review_updated', blank=True, null=True)
    Updated_Date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'AccessReview'



class AccessReviewDetail(models.Model):
    
    # Review and User Details
    AccessReview_Id = models.ForeignKey(AccessReview, on_delete=models.PROTECT, related_name='review_details')
    User_Id = models.ForeignKey(User, on_delete=models.PROTECT, related_name='user_access_reviews')
    Reviewer = models.ForeignKey(User, on_delete=models.PROTECT, related_name='assigned_user_access_reviews')

    # Access Snapshot
    Current_Access = models.JSONField(default=dict, blank=True)
    Updated_Access = models.JSONField(default=dict, blank=True)

    # Review Status
    Review_Status = models.CharField(max_length=30, blank=True,null=True)
    Remarks = models.TextField(blank=True, null=True)
    Reviewed_Date = models.DateTimeField(blank=True, null=True)

    # Audit Fields
    Created_Date = models.DateTimeField(auto_now_add=True)
    Updated_Date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'AccessReviewDetail'



class SuperAdminRole(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=100, unique=True, db_index=True, blank=True)
    description = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "sa_roles"
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.code})"

    def save(self, *args, **kwargs):
        if not self.code:
            last_id = (SuperAdminRole.objects.order_by('-id').values_list('id', flat=True).first() or 0) + 1
            candidate = f"ROL-{last_id:04d}"
            while SuperAdminRole.objects.filter(code=candidate).exclude(pk=self.pk).exists():
                last_id += 1
                candidate = f"ROL-{last_id:04d}"
            self.code = candidate
        super().save(*args, **kwargs)


class SuperAdminMenu(models.Model):
    MENU_TYPE_CHOICES = (
        ("module", "Module"),
        ("submodule", "Sub Module"),
        ("form", "Form"),
    )

    name = models.CharField(max_length=100)
    code = models.CharField(max_length=100, unique=True, db_index=True, blank=True)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE, related_name="children")
    menu_type = models.CharField(max_length=50, choices=MENU_TYPE_CHOICES)
    icon = models.CharField(max_length=100, blank=True, null=True)
    route = models.CharField(max_length=255, blank=True, null=True)
    display_order = models.PositiveIntegerField(default=0)
    description = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "sa_menus"
        ordering = ["display_order", "id"]

    def __str__(self):
        return f"{self.name} ({self.code})"

    def save(self, *args, **kwargs):
        if not self.code:
            import re
            slug = re.sub(r'[^a-z0-9]+', '_', (self.name or 'menu').lower()).strip('_') or 'menu'
            candidate = slug[:90]
            suffix = 1
            while SuperAdminMenu.objects.filter(code=candidate).exclude(pk=self.pk).exists():
                candidate = f"{slug[:80]}_{suffix}"
                suffix += 1
            self.code = candidate
        super().save(*args, **kwargs)


class SuperAdminRolePermission(models.Model):
    role = models.OneToOneField(SuperAdminRole, on_delete=models.CASCADE, related_name="permissions")
    permission_codes = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "sa_role_permissions"

    def __str__(self):
        return f"Role: {self.role.code} ({len(self.permission_codes)} permissions)"


class AdminActivityLog(models.Model):
    # Organization and User Details
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.PROTECT)
    User_Id = models.ForeignKey(User, on_delete=models.SET_NULL, related_name='admin_activity_logs', blank=True, null=True)
    User_Name = models.CharField(max_length=255, blank=True, null=True)

    # Activity Details
    Activity = models.CharField(max_length=150)
    Module = models.CharField(max_length=150)
    Details = models.TextField(blank=True, null=True)
    Record_Id = models.CharField(max_length=100, blank=True, null=True)

    # Data Change History
    Old_Data = models.JSONField(default=dict, blank=True)
    New_Data = models.JSONField(default=dict, blank=True)

    # Request Details
    IP_Address = models.GenericIPAddressField(blank=True, null=True)

    # Status Management
    Status = models.CharField(max_length=20, )
    Is_Critical = models.BooleanField(default=False)

    # Activity Timestamp
    Created_Date = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = 'AdminActivityLog'


# Ticket Management :-

class SupportTeam(models.Model):
    LEVEL_CHOICES = (
        ('L1', 'L1'),
        ('L2', 'L2'),
        ('L3', 'L3'),
        ('L4', 'L4'),
    )

    # Organization and Team Details
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.PROTECT)
    AccessGroup_Id = models.ForeignKey(
        AccessGroup,
        on_delete=models.PROTECT,
        related_name='Support_Teams',
        blank=True,
        null=True,
    )
    Team_Name = models.CharField(max_length=150, blank=True, default='')
    Product_Id = models.ForeignKey(ProductMaster, on_delete=models.PROTECT, related_name='Support_Teams')
    Ticket_Level = models.CharField(max_length=10, choices=LEVEL_CHOICES)
    Description = models.TextField(blank=True, null=True)

    # Team Lead and Members (Team_Members retained for backward compatibility; AccessGroup.Users is primary)
    Team_Lead = models.ForeignKey(User, on_delete=models.PROTECT, related_name='Support_Team_Lead')
    Team_Members = models.ManyToManyField(User, related_name='Support_Team_Members', blank=True)

    # Status Management
    is_active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False)

    # Audit Fields
    Created_By = models.ForeignKey(User, on_delete=models.SET_NULL, related_name='Created_Support_Teams', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(User, on_delete=models.SET_NULL, related_name='Updated_Support_Teams', blank=True, null=True)
    Updated_Date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'SupportTeam'
        ordering = ['-id']
        constraints = [
            models.UniqueConstraint(
                fields=['Organization_Id', 'Product_Id', 'Team_Name'],
                condition=models.Q(Is_Deleted=False),
                name='unique_product_support_team'
            ),
            models.UniqueConstraint(
                fields=['Organization_Id', 'Product_Id', 'AccessGroup_Id', 'Ticket_Level'],
                condition=models.Q(Is_Deleted=False, AccessGroup_Id__isnull=False),
                name='unique_org_product_access_group_level'
            ),
        ]

    @property
    def resolved_team_name(self):
        if self.AccessGroup_Id_id and self.AccessGroup_Id:
            return self.AccessGroup_Id.Group_Name
        return self.Team_Name

    def eligible_members_qs(self):
        if self.AccessGroup_Id_id and self.AccessGroup_Id:
            return self.AccessGroup_Id.Users.filter(is_active=True)
        return self.Team_Members.filter(is_active=True)

    def __str__(self):
        return self.resolved_team_name or f"SupportTeam #{self.pk}"


class TicketAssignmentWorkflow(models.Model):
    # Organization and Workflow Details
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.PROTECT)
    Workflow_Name = models.CharField(max_length=150)
    Product_Id = models.ForeignKey(ProductMaster, on_delete=models.PROTECT, related_name='Ticket_Assignment_Workflows')
    Description = models.TextField(blank=True, null=True)

    # Status Management
    is_active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False)

    # Audit Fields
    Created_By = models.ForeignKey(User, on_delete=models.SET_NULL, related_name='Created_Ticket_Workflows', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(User, on_delete=models.SET_NULL, related_name='Updated_Ticket_Workflows', blank=True, null=True)
    Updated_Date = models.DateTimeField(auto_now=True)
    

    class Meta:
        db_table = 'TicketAssignmentWorkflow'
        ordering = ['-id']
        constraints = [
            models.UniqueConstraint(
                fields=['Organization_Id', 'Product_Id', 'Workflow_Name'],
                condition=models.Q(Is_Deleted=False),
                name='unique_product_ticket_workflow'
            )
        ]

    def __str__(self):
        return self.Workflow_Name


class TicketAssignmentWorkflowStep(models.Model):
    # Workflow and Support Team Details
    Workflow_Id = models.ForeignKey(TicketAssignmentWorkflow, on_delete=models.PROTECT, related_name='Workflow_Steps')
    Team_Id = models.ForeignKey(SupportTeam, on_delete=models.PROTECT, related_name='Ticket_Workflow_Steps')
    Step_Order = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    Is_Deleted = models.BooleanField(default=False)
    class Meta:
        db_table = 'TicketAssignmentWorkflowStep'
        ordering = ['Step_Order']
        constraints = [
            models.UniqueConstraint(fields=['Workflow_Id', 'Step_Order'], name='unique_ticket_workflow_step_order'),
            models.UniqueConstraint(fields=['Workflow_Id', 'Team_Id'], name='unique_team_in_ticket_workflow')
        ]

    def __str__(self):
        return f"{self.Workflow_Id.Workflow_Name} - {self.Step_Order} - {self.Team_Id.Team_Name}"


class TicketAssignmentRule(models.Model):
    TICKET_TYPE_CHOICES = (
        ('Customer', 'Customer'),
        ('Partner', 'Partner'),
        ('Internal', 'Internal'),
    )

    PRIORITY_CHOICES = (
        ('P0-Critical', 'P0-Critical'),
        ('P1-High', 'P1-High'),
        ('P2-Medium', 'P2-Medium'),
        ('P3-Low', 'P3-Low'),
    )

    # Organization and Rule Details
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.PROTECT)
    Rule_Name = models.CharField(max_length=150)

    # Assignment Conditions
    Product_Id = models.ForeignKey(ProductMaster, on_delete=models.PROTECT, related_name='Ticket_Assignment_Rules')
    Type_Name = models.CharField(max_length=100, choices=TICKET_TYPE_CHOICES, blank=True, null=True)
    Category = models.CharField(max_length=250, blank=True, null=True)
    Priority = models.CharField(max_length=100, choices=PRIORITY_CHOICES, blank=True, null=True)

    # Recommended Workflow Entry Step
    WorkflowStep_Id = models.ForeignKey(TicketAssignmentWorkflowStep, on_delete=models.PROTECT, related_name='Assignment_Rules')

    # Status Management
    is_active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False)

    # Audit Fields
    Created_By = models.ForeignKey(User, on_delete=models.SET_NULL, related_name='Created_Ticket_Assignment_Rules', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(User, on_delete=models.SET_NULL, related_name='Updated_Ticket_Assignment_Rules', blank=True, null=True)
    Updated_Date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'TicketAssignmentRule'
        ordering = ['-id']

    def __str__(self):
        return self.Rule_Name


class TicketEscalationRule(models.Model):
    ESCALATION_TYPE_CHOICES = (
        ('No_Allocation', 'No Allocation'),
        ('No_Update', 'No Update'),
        ('No_Resolution', 'No Resolution'),
        ('SLA_Breach', 'SLA Breach'),
        ('Manual_Request', 'Manual Request'),
        ('Customer_Request', 'Customer Request'),
    )

    ESCALATION_MODE_CHOICES = (
        ('Manual', 'Manual'),
        ('Automatic', 'Automatic'),
    )

    PRIORITY_CHOICES = (
        ('P0-Critical', 'P0-Critical'),
        ('P1-High', 'P1-High'),
        ('P2-Medium', 'P2-Medium'),
        ('P3-Low', 'P3-Low'),
    )

    # Organization and Rule Details
    Organization_Id = models.ForeignKey(Userorganizationmaster, on_delete=models.PROTECT)
    Rule_Name = models.CharField(max_length=150)

    # Workflow Details
    WorkflowStep_Id = models.ForeignKey(TicketAssignmentWorkflowStep, on_delete=models.PROTECT, related_name='Escalation_Rules')

    # Escalation Conditions
    Escalation_Type = models.CharField(max_length=50, choices=ESCALATION_TYPE_CHOICES)
    Escalation_Mode = models.CharField(max_length=20, choices=ESCALATION_MODE_CHOICES, default='Manual')
    Priority = models.CharField(max_length=100, choices=PRIORITY_CHOICES, blank=True, null=True)
    Escalation_Hours = models.PositiveIntegerField(validators=[MinValueValidator(1)], blank=True, null=True)

    # Status Management
    is_active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False)

    # Audit Fields
    Created_By = models.ForeignKey(User, on_delete=models.SET_NULL, related_name='Created_Ticket_Escalation_Rules', blank=True, null=True)
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(User, on_delete=models.SET_NULL, related_name='Updated_Ticket_Escalation_Rules', blank=True, null=True)
    Updated_Date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'TicketEscalationRule'
        ordering = ['-id']
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(Escalation_Type__in=['No_Allocation', 'No_Update', 'No_Resolution'], Escalation_Hours__isnull=False, Escalation_Hours__gte=1)
                    |
                    models.Q(Escalation_Type__in=['SLA_Breach', 'Manual_Request', 'Customer_Request'], Escalation_Hours__isnull=True)
                ),
                name='valid_ticket_escalation_hours'
            ),
            models.CheckConstraint(
                condition=(
                    ~models.Q(Escalation_Type__in=['Manual_Request', 'Customer_Request'])
                    |
                    models.Q(Escalation_Mode='Manual')
                ),
                name='valid_ticket_escalation_mode'
            )
        ]

    def __str__(self):
        return self.Rule_Name


# ---------------------------------------------------------------
# Global Feature Flags (Settings & Master Data -> Platform Configuration)
# ---------------------------------------------------------------
def GlobalFeatureFlag_I():
    return _generate_prefixed_code(GlobalFeatureFlag, 'Flag_Id', 'FLG', 9)


class GlobalFeatureFlag(models.Model):
    FLAG_TYPE_CHOICES = (
        ('boolean', 'Boolean (On/Off)'),
        ('release', 'Release (Versioned)'),
        ('configuration', 'Configuration (Values)'),
    )
    ROLLOUT_STRATEGY_CHOICES = (
        ('all_tenants', 'All Tenants (100%)'),
        ('percentage', 'Percentage Rollout'),
        ('selected_tenants', 'Selected Tenants / Tenant Groups'),
        ('by_plan', 'By Plan'),
    )
    STATUS_CHOICES = (
        ('Active', 'Active'),
        ('Inactive', 'Inactive'),
        ('Draft', 'Draft'),
        ('Archived', 'Archived'),
    )

    Flag_Id = models.CharField(max_length=50, unique=True, default=GlobalFeatureFlag_I)
    Tenant_Id = models.IntegerField(null=True, blank=True, db_index=True)
    Organization_Id = models.ForeignKey(
        Userorganizationmaster,
        on_delete=models.CASCADE,
        blank=True,
        null=True,
        related_name='global_feature_flags',
    )

    # Tab 1: General Details
    Flag_Name = models.CharField(max_length=150)
    Display_Name = models.CharField(max_length=200)
    Description = models.CharField(max_length=250, blank=True, default='')
    Category = models.CharField(max_length=100, default='General')
    Products = models.ManyToManyField(ProductMaster, blank=True, related_name='feature_flags')
    Modules = models.ManyToManyField(ModuleMaster, blank=True, related_name='feature_flags')
    Product_Names = models.JSONField(default=list, blank=True)
    Module_Names = models.JSONField(default=list, blank=True)

    # Tab 1: Flag Type & Default Behavior
    Flag_Type = models.CharField(max_length=30, choices=FLAG_TYPE_CHOICES, default='boolean')
    Default_Status = models.BooleanField(default=True)
    Default_Value = models.CharField(max_length=255, blank=True, default='On')
    Config_Value = models.JSONField(default=dict, blank=True, null=True)
    Flag_Key = models.CharField(max_length=150, db_index=True)

    # Tab 1: Environment Settings
    Environments = models.JSONField(default=list, blank=True)

    # Tab 1 & 2: Rollout Strategy & Targeting
    Rollout_Strategy = models.CharField(max_length=30, choices=ROLLOUT_STRATEGY_CHOICES, default='all_tenants')
    Rollout_Percentage = models.PositiveIntegerField(
        default=100,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    Target_Tenants = models.JSONField(default=list, blank=True)
    Target_Tenant_Groups = models.JSONField(default=list, blank=True)
    Target_Plans = models.ManyToManyField(Plan, blank=True, related_name='feature_flags')
    Target_Plan_Names = models.JSONField(default=list, blank=True)
    Target_Roles = models.JSONField(default=list, blank=True)
    Environment_Overrides = models.JSONField(default=dict, blank=True)

    # Tab 1: Advanced Options
    Allow_Tenant_Override = models.BooleanField(default=False)
    Audit_Log_Changes = models.BooleanField(default=True)
    Is_Time_Bound = models.BooleanField(default=False)
    Start_Date = models.DateTimeField(null=True, blank=True)
    End_Date = models.DateTimeField(null=True, blank=True)
    Notify_Owner = models.BooleanField(default=False)
    Owner_Name = models.CharField(max_length=150, blank=True, default='')
    Owner_Email = models.EmailField(blank=True, null=True)
    Notification_Channels = models.JSONField(default=list, blank=True)

    # Tab 3: Rules & Conditions
    Rules_Config = models.JSONField(default=list, blank=True)

    # Tab 4: Dependencies
    Dependent_Flags = models.ManyToManyField('self', symmetrical=False, blank=True, related_name='required_by_flags')
    Dependencies_Config = models.JSONField(default=list, blank=True)

    # Tab 5: Review & Status
    Status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Active')
    Is_Draft = models.BooleanField(default=False)
    Is_Active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False, db_index=True)

    Created_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_global_feature_flags',
    )
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='updated_global_feature_flags',
    )
    Updated_Date = models.DateTimeField(auto_now=True, blank=True, null=True)

    class Meta:
        db_table = 'GlobalFeatureFlag'
        ordering = ['-id']

    def save(self, *args, **kwargs):
        if not self.Flag_Id:
            self.Flag_Id = GlobalFeatureFlag_I()
        if not self.Flag_Key and self.Flag_Name:
            self.Flag_Key = self.Flag_Name.strip().lower().replace(' ', '.').replace('_', '.')
        if self.Is_Draft:
            self.Status = 'Draft'
            self.Is_Active = False
        elif self.Status in ('Inactive', 'Archived'):
            self.Is_Active = False
        elif self.Status == 'Active':
            self.Is_Active = True
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.Flag_Name} ({self.Flag_Key})"


class GlobalFeatureFlagTenantOverride(models.Model):
    Feature_Flag = models.ForeignKey(
        GlobalFeatureFlag,
        on_delete=models.CASCADE,
        related_name='tenant_overrides',
    )
    Tenant_Id = models.IntegerField(db_index=True)
    Tenant_Code = models.CharField(max_length=100, blank=True, default='')
    Tenant_Name = models.CharField(max_length=255, blank=True, default='')
    Is_Enabled = models.BooleanField(default=True)
    Override_Value = models.CharField(max_length=255, blank=True, default='')
    Config_Value = models.JSONField(default=dict, blank=True, null=True)
    Environments = models.JSONField(default=list, blank=True)
    Reason = models.TextField(blank=True, default='')
    Is_Active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False, db_index=True)
    Created_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_feature_flag_overrides',
    )
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='updated_feature_flag_overrides',
    )
    Updated_Date = models.DateTimeField(auto_now=True, blank=True, null=True)

    class Meta:
        db_table = 'GlobalFeatureFlagTenantOverride'
        ordering = ['-id']

    def __str__(self):
        return f"{self.Feature_Flag.Flag_Key} -> Tenant {self.Tenant_Id}"


class GlobalFeatureFlagAuditLog(models.Model):
    Feature_Flag = models.ForeignKey(
        GlobalFeatureFlag,
        on_delete=models.CASCADE,
        related_name='audit_logs',
    )
    Tenant_Id = models.IntegerField(null=True, blank=True, db_index=True)
    Action = models.CharField(max_length=50)
    Old_Data = models.JSONField(default=dict, blank=True)
    New_Data = models.JSONField(default=dict, blank=True)
    Remarks = models.TextField(blank=True, default='')
    Changed_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='feature_flag_audit_logs',
    )
    Changed_At = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'GlobalFeatureFlagAuditLog'
        ordering = ['-Changed_At', '-id']

    def __str__(self):
        return f"{self.Feature_Flag.Flag_Key} [{self.Action}]"


# ---------------------------------------------------------------
# Data Retention Policies (Settings & Master Data -> Data Retention)
# ---------------------------------------------------------------
def DataRetentionPolicy_I():
    return _generate_prefixed_code(DataRetentionPolicy, 'Policy_Id', 'DRP', 9)


class DataRetentionPolicy(models.Model):
    RETENTION_UNIT_CHOICES = (
        ('Days', 'Days'),
        ('Months', 'Months'),
        ('Years', 'Years'),
    )
    POST_ACTION_CHOICES = (
        ('delete_permanently', 'Delete Permanently'),
        ('archive_read_only', 'Archive (Read-Only)'),
        ('anonymize_pii', 'Anonymize (Mask PII)'),
        ('export_and_delete', 'Export & Then Delete'),
    )
    STATUS_CHOICES = (
        ('Active', 'Active'),
        ('Inactive', 'Inactive'),
        ('Draft', 'Draft'),
        ('Archived', 'Archived'),
    )

    Policy_Id = models.CharField(max_length=50, unique=True, default=DataRetentionPolicy_I)
    Tenant_Id = models.IntegerField(null=True, blank=True, db_index=True)
    Organization_Id = models.ForeignKey(
        Userorganizationmaster,
        on_delete=models.CASCADE,
        blank=True,
        null=True,
        related_name='data_retention_policies',
    )
    Parent_Policy = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tenant_overrides',
    )

    # Tab 1: Policy Details
    Policy_Name = models.CharField(max_length=200)
    Module_Name = models.CharField(max_length=120, default='Platform')
    Product_Id = models.ForeignKey(
        ProductMaster,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='retention_policies',
    )
    Module_Id = models.ForeignKey(
        ModuleMaster,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='retention_policies',
    )
    Data_Type = models.CharField(max_length=120, default='General')
    Description = models.CharField(max_length=250, blank=True, default='')

    # Tab 2: Scope & Data
    Scope_Items = models.JSONField(default=list, blank=True)
    Scope_Config = models.JSONField(default=dict, blank=True)

    # Tab 3: Retention Settings
    Retention_Period = models.PositiveIntegerField(default=3, validators=[MinValueValidator(1)])
    Retention_Unit = models.CharField(max_length=20, choices=RETENTION_UNIT_CHOICES, default='Years')
    Retention_Days = models.PositiveIntegerField(default=1095)
    Keep_Backup_After_Deletion = models.BooleanField(default=True)
    Backup_Period_Days = models.PositiveIntegerField(default=30, validators=[MinValueValidator(0)])

    # Tab 4: Post Action (After retention period)
    Post_Action = models.CharField(max_length=40, choices=POST_ACTION_CHOICES, default='archive_read_only')
    Post_Action_Config = models.JSONField(default=dict, blank=True)

    # Tab 5: Review, Tenant Override & Lifecycle Status
    Allow_Tenant_Override = models.BooleanField(default=True)
    Legal_Hold_Exempt = models.BooleanField(default=False)
    Status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Active')
    Is_Draft = models.BooleanField(default=False)
    Is_Active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False, db_index=True)

    Created_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_data_retention_policies',
    )
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='updated_data_retention_policies',
    )
    Updated_Date = models.DateTimeField(auto_now=True, blank=True, null=True)

    class Meta:
        db_table = 'DataRetentionPolicy'
        ordering = ['-id']

    @staticmethod
    def compute_retention_days(period, unit):
        p = max(1, int(period or 1))
        u = str(unit or 'Years').strip().lower()
        if u.startswith('day'):
            return p
        if u.startswith('month'):
            return p * 30
        return p * 365

    def save(self, *args, **kwargs):
        if not self.Policy_Id:
            self.Policy_Id = DataRetentionPolicy_I()
        self.Retention_Days = self.compute_retention_days(self.Retention_Period, self.Retention_Unit)
        if not self.Keep_Backup_After_Deletion:
            self.Backup_Period_Days = 0
        if self.Is_Draft:
            self.Status = 'Draft'
            self.Is_Active = False
        elif self.Status in ('Inactive', 'Archived'):
            self.Is_Active = False
        elif self.Status == 'Active':
            self.Is_Active = True
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.Policy_Name} ({self.Module_Name} / {self.Data_Type})"


class DataRetentionPolicyAuditLog(models.Model):
    Retention_Policy = models.ForeignKey(
        DataRetentionPolicy,
        on_delete=models.CASCADE,
        related_name='audit_logs',
    )
    Tenant_Id = models.IntegerField(null=True, blank=True, db_index=True)
    Action = models.CharField(max_length=50)
    Old_Data = models.JSONField(default=dict, blank=True)
    New_Data = models.JSONField(default=dict, blank=True)
    Remarks = models.TextField(blank=True, default='')
    Changed_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='retention_policy_audit_logs',
    )
    Changed_At = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'DataRetentionPolicyAuditLog'
        ordering = ['-Changed_At', '-id']

    def __str__(self):
        return f"{self.Retention_Policy.Policy_Id} [{self.Action}]"



# product_id = models.CharField(max_length=250, blank=True, default='')
# subscription_extended = models.BooleanField(default=False,blank=True,null=True)
# subscription_extended_id = models.CharField(max_length=250, blank=True, null=True, default='')


