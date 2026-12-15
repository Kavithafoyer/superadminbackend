from django.test import SimpleTestCase
from django.urls import resolve, reverse

from CRMSuperAdmin.models import (
    Country,
    CountryCurrencyMapping,
    CountryCurrencyMapping_I,
    CountryCurrencySettings,
    CountryCurrencySettings_I,
    Country_I,
    Currency,
    Currency_I,
    ExchangeRate,
    ExchangeRate_I,
)
from CRMSuperAdmin.serializer import (
    CountryCurrencyMappingSerializer,
    CountryCurrencyMappingSerializers,
    CountryCurrencySettingsSerializer,
    CountryCurrencySettingsSerializers,
    CountrySerializer,
    CountrySerializers,
    CurrencySerializer,
    CurrencySerializers,
    ExchangeRateSerializer,
    ExchangeRateSerializers,
)
from CRMSuperAdmin.views import (
    CountryCRUD,
    CountryCurrencyMappingCRUD,
    CountryCurrencyMappingExportAPI,
    CountryCurrencyMappingFilter,
    CountryCurrencyMappingListwithPagination,
    CountryCurrencyMappingSearch,
    CountryCurrencyMappinglistwithoutpaginaton,
    CountryCurrencySettingsCRUD,
    CountryCurrencySettingsExportAPI,
    CountryCurrencySettingsFilter,
    CountryCurrencySettingsListwithPagination,
    CountryCurrencySettingsSearch,
    CountryCurrencySettingslistwithoutpaginaton,
    CountryExportAPI,
    CountryFilter,
    CountryListwithPagination,
    CountrySearch,
    Countrylistwithoutpaginaton,
    CurrencyCRUD,
    CurrencyExportAPI,
    CurrencyFilter,
    CurrencyListwithPagination,
    CurrencySearch,
    Currencylistwithoutpaginaton,
    ExchangeRateCRUD,
    ExchangeRateExportAPI,
    ExchangeRateFilter,
    ExchangeRateListwithPagination,
    ExchangeRateSearch,
    ExchangeRatelistwithoutpaginaton,
)


class CountryCurrencyUnitTests(SimpleTestCase):
    """Pre-migration schema, serializer pair, and URL routing tests for Country & Currency."""

    def test_models_tables_ids_and_standard_fields(self):
        expected = [
            (Country, 'Country', 'Country_Id', Country_I),
            (Currency, 'Currency', 'Currency_Id', Currency_I),
            (ExchangeRate, 'ExchangeRate', 'ExchangeRate_Id', ExchangeRate_I),
            (CountryCurrencyMapping, 'CountryCurrencyMapping', 'Mapping_Id', CountryCurrencyMapping_I),
            (CountryCurrencySettings, 'CountryCurrencySettings', 'Settings_Id', CountryCurrencySettings_I),
        ]
        for model_cls, table_name, id_field, gen_fn in expected:
            self.assertEqual(model_cls._meta.db_table, table_name)
            self.assertEqual(model_cls._meta.ordering, ['-id'])
            self.assertEqual(model_cls._meta.get_field(id_field).default, gen_fn)
            for std_field in ('Organization_Id', 'Is_Active', 'Is_Deleted', 'Created_By', 'Created_Date', 'Updated_By', 'Updated_Date'):
                self.assertIsNotNone(model_cls._meta.get_field(std_field))

    def test_serializer_pair_conventions(self):
        pairs = [
            (CountrySerializer, CountrySerializers, Country),
            (CurrencySerializer, CurrencySerializers, Currency),
            (ExchangeRateSerializer, ExchangeRateSerializers, ExchangeRate),
            (CountryCurrencyMappingSerializer, CountryCurrencyMappingSerializers, CountryCurrencyMapping),
            (CountryCurrencySettingsSerializer, CountryCurrencySettingsSerializers, CountryCurrencySettings),
        ]
        for ser_cls, depth_ser_cls, model_cls in pairs:
            self.assertEqual(ser_cls.Meta.model, model_cls)
            self.assertEqual(ser_cls.Meta.fields, '__all__')
            self.assertIsNone(getattr(ser_cls.Meta, 'depth', None))
            self.assertEqual(depth_ser_cls.Meta.model, model_cls)
            self.assertEqual(depth_ser_cls.Meta.fields, '__all__')
            self.assertEqual(depth_ser_cls.Meta.depth, 1)

    def test_all_thirty_urls_resolve_properly(self):
        expected_urls = [
            ('country-crud', CountryCRUD),
            ('country-list-paginated', CountryListwithPagination),
            ('country-search', CountrySearch),
            ('country-list-without-pagination', Countrylistwithoutpaginaton),
            ('country-filter', CountryFilter),
            ('country-export', CountryExportAPI),
            ('currency-crud', CurrencyCRUD),
            ('currency-list-paginated', CurrencyListwithPagination),
            ('currency-search', CurrencySearch),
            ('currency-list-without-pagination', Currencylistwithoutpaginaton),
            ('currency-filter', CurrencyFilter),
            ('currency-export', CurrencyExportAPI),
            ('exchange-rate-crud', ExchangeRateCRUD),
            ('exchange-rate-list-paginated', ExchangeRateListwithPagination),
            ('exchange-rate-search', ExchangeRateSearch),
            ('exchange-rate-list-without-pagination', ExchangeRatelistwithoutpaginaton),
            ('exchange-rate-filter', ExchangeRateFilter),
            ('exchange-rate-export', ExchangeRateExportAPI),
            ('country-currency-mapping-crud', CountryCurrencyMappingCRUD),
            ('country-currency-mapping-list-paginated', CountryCurrencyMappingListwithPagination),
            ('country-currency-mapping-search', CountryCurrencyMappingSearch),
            ('country-currency-mapping-list-without-pagination', CountryCurrencyMappinglistwithoutpaginaton),
            ('country-currency-mapping-filter', CountryCurrencyMappingFilter),
            ('country-currency-mapping-export', CountryCurrencyMappingExportAPI),
            ('country-currency-settings-crud', CountryCurrencySettingsCRUD),
            ('country-currency-settings-list-paginated', CountryCurrencySettingsListwithPagination),
            ('country-currency-settings-search', CountryCurrencySettingsSearch),
            ('country-currency-settings-list-without-pagination', CountryCurrencySettingslistwithoutpaginaton),
            ('country-currency-settings-filter', CountryCurrencySettingsFilter),
            ('country-currency-settings-export', CountryCurrencySettingsExportAPI),
        ]
        for url_name, view_cls in expected_urls:
            url = reverse(url_name, kwargs={'tenant_name': 'default'})
            self.assertEqual(resolve(url).func.view_class, view_cls)
