from app.integrations.adapters.azure import AdlsGen2Adapter, DatabricksSqlAdapter, DataFactoryAdapter, FoundryRuntimeAdapter, UnityCatalogAdapter
from app.integrations.adapters.base import AdapterContext, AdapterResult, IntegrationAdapter
from app.integrations.adapters.gold import RetailSurGoldAdapter
from app.integrations.adapters.local import LocalFilesAdapter
from app.integrations.adapters.synthetic import SyntheticCatalogAdapter

ADAPTERS = {
    "local": LocalFilesAdapter(),
    "synthetic": SyntheticCatalogAdapter(),
    "databricks_sql": DatabricksSqlAdapter(),
    "unity_catalog": UnityCatalogAdapter(),
    "adls_gen2": AdlsGen2Adapter(),
    "azure_data_factory": DataFactoryAdapter(),
    "delta_gold": RetailSurGoldAdapter(),
    "foundry": FoundryRuntimeAdapter(),
}


def adapter_for(provider_type: str) -> IntegrationAdapter:
    adapter = ADAPTERS.get(provider_type)
    if adapter is None:
        from app.integrations.errors import CapabilityUnsupported

        raise CapabilityUnsupported(f"Provider {provider_type} is not implemented.")
    return adapter
