"""RetailSur historical source descriptors. Original files are not stored or served."""
from __future__ import annotations

from app.datasets.schemas import ExternalConfig, SourceCreateRequest

DOC_NOTE = (
    "Registered from the RetailSur Databricks notebook source. Original academic files are not "
    "stored in this application. Azure is not connected. Row counts from historical documentation "
    "are not treated as live availability."
)

LAKE_REF = ExternalConfig(
    kind="azure_data_lake",
    logical_name="retailsur-raw",
    relative_path="raw/",
    format="csv",
    provider_configuration_ref="azure/databricks/retailsur",
)


def lake_source(name: str, filename: str, description: str) -> SourceCreateRequest:
    return SourceCreateRequest(
        name=name,
        description=description,
        source_type="azure_data_lake",
        provider_kind="external_reference",
        configuration={"filename": filename, "delimiter_documented": None},
        external=ExternalConfig(
            kind="azure_data_lake",
            logical_name=filename,
            relative_path=f"raw/{filename}",
            format="csv" if filename.endswith(".csv") else "json",
            provider_configuration_ref="azure/databricks/retailsur",
        ),
    )


def databricks_source(table: str, description: str) -> SourceCreateRequest:
    return SourceCreateRequest(
        name=table,
        description=description,
        source_type="azure_databricks",
        provider_kind="external_reference",
        configuration={"layer_documented": table.split("_", 1)[0]},
        external=ExternalConfig(
            kind="azure_databricks",
            logical_name=table,
            schema_name="retailsur",
            table=table,
            provider_configuration_ref="azure/databricks/retailsur",
        ),
    )


RAW_SOURCES = (
    {
        "seed_key": "retailsur:source:ventas",
        "source_id": "a1e0c0de-0003-4000-8000-000000000001",
        "dataset_id": "a1e0c0de-0003-4000-8000-000000000101",
        "name": "Ventas 2026-10",
        "slug": "ventas-2026-10",
        "filename": "ventas_2026_10.csv",
        "format": "csv",
        "source": lake_source(
            "ventas_2026_10.csv",
            "ventas_2026_10.csv",
            "Historical sales extract. Notebook reads UTF-8 CSV with header and semicolon delimiter.",
        ),
        "columns": [
            {"name": "id_tique", "inferred_type": "string", "potential_identifier": True, "description": "Ticket identifier used in the notebook."},
            {"name": "tipo", "inferred_type": "string", "description": "Line type referenced during quality profiling."},
            {"name": "unidades", "inferred_type": "string", "description": "Units field before numeric normalization."},
            {"name": "precio_unitario", "inferred_type": "string", "description": "Unit price as sourced; decimal comma observed in notebook."},
            {"name": "id_producto", "inferred_type": "string", "description": "Product identifier."},
            {"name": "id_tienda", "inferred_type": "string", "description": "Store identifier."},
            {"name": "id_cliente_erp", "inferred_type": "string", "description": "ERP customer identifier on the ticket."},
        ],
        "notes": DOC_NOTE + " Documented semicolon-delimited CSV. Additional columns may exist in the original file.",
    },
    {
        "seed_key": "retailsur:source:productos",
        "source_id": "a1e0c0de-0003-4000-8000-000000000002",
        "dataset_id": "a1e0c0de-0003-4000-8000-000000000102",
        "name": "Productos",
        "slug": "productos",
        "filename": "productos.json",
        "format": "json",
        "source": lake_source(
            "productos.json",
            "productos.json",
            "Historical product catalog. Notebook reads JSON then interprets tabular product attributes.",
        ),
        "columns": [
            {"name": "id_producto", "inferred_type": "string", "potential_identifier": True},
            {"name": "nombre", "inferred_type": "string"},
            {"name": "categoria", "inferred_type": "string"},
            {"name": "coste", "inferred_type": "unknown", "description": "Present in notebook joins; native JSON type not verified here."},
            {"name": "precio_venta", "inferred_type": "unknown"},
        ],
        "notes": DOC_NOTE,
    },
    {
        "seed_key": "retailsur:source:tiendas",
        "source_id": "a1e0c0de-0003-4000-8000-000000000003",
        "dataset_id": "a1e0c0de-0003-4000-8000-000000000103",
        "name": "Tiendas",
        "slug": "tiendas",
        "filename": "tiendas.csv",
        "format": "csv",
        "source": lake_source(
            "tiendas.csv",
            "tiendas.csv",
            "Historical store master. Notebook reads headered CSV.",
        ),
        "columns": [
            {"name": "id_tienda", "inferred_type": "string", "potential_identifier": True},
            {"name": "nombre", "inferred_type": "string"},
            {"name": "provincia", "inferred_type": "string"},
            {"name": "m2", "inferred_type": "unknown"},
        ],
        "notes": DOC_NOTE,
    },
    {
        "seed_key": "retailsur:source:clientes-crm",
        "source_id": "a1e0c0de-0003-4000-8000-000000000004",
        "dataset_id": "a1e0c0de-0003-4000-8000-000000000104",
        "name": "Clientes CRM",
        "slug": "clientes-crm",
        "filename": "clientes_crm.csv",
        "format": "csv",
        "source": lake_source(
            "clientes_crm.csv",
            "clientes_crm.csv",
            "Historical CRM customer extract. Comma-delimited per notebook loader.",
        ),
        "columns": [
            {"name": "id_cliente_crm", "inferred_type": "string", "potential_identifier": True},
            {"name": "email", "inferred_type": "string", "description": "Referenced during CRM normalization. Not previewed."},
        ],
        "notes": DOC_NOTE + " Additional CRM attributes exist in the original file and are not listed because they were not verified from notebook source alone.",
    },
    {
        "seed_key": "retailsur:source:clientes-erp",
        "source_id": "a1e0c0de-0003-4000-8000-000000000005",
        "dataset_id": "a1e0c0de-0003-4000-8000-000000000105",
        "name": "Clientes ERP",
        "slug": "clientes-erp",
        "filename": "clientes_erp.csv",
        "format": "csv",
        "source": lake_source(
            "clientes_erp.csv",
            "clientes_erp.csv",
            "Historical ERP customer extract. Comma-delimited per notebook loader.",
        ),
        "columns": [
            {"name": "id_cliente_erp", "inferred_type": "string", "potential_identifier": True},
        ],
        "notes": DOC_NOTE + " Further ERP columns are unknown from the checked notebook source.",
    },
    {
        "seed_key": "retailsur:source:correspondencia",
        "source_id": "a1e0c0de-0003-4000-8000-000000000006",
        "dataset_id": "a1e0c0de-0003-4000-8000-000000000106",
        "name": "Correspondencia clientes",
        "slug": "correspondencia-clientes",
        "filename": "correspondencia_clientes.csv",
        "format": "csv",
        "source": lake_source(
            "correspondencia_clientes.csv",
            "correspondencia_clientes.csv",
            "Historical CRM–ERP identity correspondence. Comma-delimited per notebook loader.",
        ),
        "columns": [
            {"name": "id_cliente_crm", "inferred_type": "string"},
            {"name": "id_cliente_erp", "inferred_type": "string"},
        ],
        "notes": DOC_NOTE,
    },
)

LAKEHOUSE_TABLES = (
    ("bronze_ventas", "Documented Bronze sales table. Not connected."),
    ("bronze_productos", "Documented Bronze products table. Not connected."),
    ("bronze_tiendas", "Documented Bronze stores table. Not connected."),
    ("bronze_clientes_crm", "Documented Bronze CRM table. Not connected."),
    ("bronze_clientes_erp", "Documented Bronze ERP table. Not connected."),
    ("bronze_correspondencia", "Documented Bronze correspondence table. Not connected."),
    ("silver_ventas", "Documented Silver sales table. Not connected."),
    ("silver_clientes", "Documented Silver customer table. Not connected."),
    ("gold_facturacion_diaria", "Documented Gold daily billing table. Metrics are not served by this app."),
    ("gold_top_productos", "Documented Gold product ranking table. Metrics are not served by this app."),
    ("gold_tique_medio", "Documented Gold average ticket table. Metrics are not served by this app."),
)
