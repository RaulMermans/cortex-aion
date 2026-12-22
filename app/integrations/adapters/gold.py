"""RetailSur Gold as a governed source: one approved Delta table, read with the container identity."""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from app.integrations.adapters.base import AdapterContext, AdapterResult, UnsupportedMixin, require_live
from app.integrations.errors import AssetNotFound, ProviderUnavailable
from app.integrations.schemas import AssetDetail, AssetSummary, SemanticQuerySpec
from app.intelligence import live_gold


@contextmanager
def _table(context: AdapterContext) -> Iterator[Any]:
    require_live(context)
    if context.auth != "managed_identity":
        raise ProviderUnavailable("Live Gold needs the application's managed identity.")
    try:
        with live_gold.azure_table(str(context.binding_config.get("account")), timeout=context.request_timeout()) as table:
            yield table
    except live_gold.LiveGoldUnavailable as exc:
        raise ProviderUnavailable(str(exc)) from exc


class RetailSurGoldAdapter(UnsupportedMixin):
    provider_type = "delta_gold"

    def capabilities(self) -> list[str]:
        return ["verify", "discover", "inspect", "semantic_query"]

    def verify(self, context: AdapterContext) -> AdapterResult:
        with _table(context) as table:
            live_gold.describe(table)
            return AdapterResult(
                ok=True,
                capability="verify",
                data={"source_version": str(table.version())},
                notes="Delta metadata and schema observed. No rows were read.",
            )

    def discover(self, context: AdapterContext) -> list[AssetSummary]:
        return [
            AssetSummary(
                id=item,
                kind="table",
                name=item.rsplit(".", 1)[-1],
                qualified_name=item,
                authorized=True,
                provenance="live_azure",
                notes="Approved by the operator. Azure was not contacted for this list.",
            )
            for item in context.authorized_resources
        ]

    def inspect(self, context: AdapterContext, asset_id: str) -> AssetDetail:
        _require_table(asset_id)
        with _table(context) as table:
            return AssetDetail(
                id=asset_id,
                kind="table",
                name=asset_id.rsplit(".", 1)[-1],
                qualified_name=asset_id,
                authorized=True,
                columns=live_gold.describe(table),
                metadata={"source_version": str(table.version())},
                provenance="live_azure",
                notes="One row is one day, store and category. These are daily totals, not transactions.",
            )

    def semantic_query(self, context: AdapterContext, asset_id: str, spec: SemanticQuerySpec) -> AdapterResult:
        """Returns the bounded rows; the semantic engine filters and aggregates them like any other dataset."""
        _require_table(asset_id)
        with _table(context) as table:
            data = live_gold.read_rows(table)
        return AdapterResult(ok=True, capability="semantic_query", data={**data, "provenance": "live_azure"})


def _require_table(asset_id: str) -> None:
    if asset_id != live_gold.TABLE:
        raise AssetNotFound("The provider does not have this resource.")
