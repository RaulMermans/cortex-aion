from __future__ import annotations

from app.integrations.adapters.base import AdapterContext, AdapterResult, UnsupportedMixin
from app.integrations.schemas import AssetDetail, AssetSummary, SemanticQuerySpec


class LocalFilesAdapter(UnsupportedMixin):
    provider_type = "local"

    def capabilities(self) -> list[str]:
        return ["verify", "discover"]

    def verify(self, context: AdapterContext) -> AdapterResult:
        path = context.binding_config.get("storage_path")
        ok = bool(path)
        return AdapterResult(
            ok=ok,
            capability="verify",
            data={"storage_path_configured": ok},
            notes="Local application file storage. Not enterprise lakehouse storage.",
            failure_category=None if ok else "not_configured",
        )

    def discover(self, context: AdapterContext) -> list[AssetSummary]:
        return [
            AssetSummary(
                id="local-files",
                kind="path",
                name="Application dataset files",
                qualified_name="local-files",
                authorized=True,
                notes="Existing Data Hub uploads. Discovery does not enumerate file bytes.",
                provenance="n/a",
            )
        ]

    def inspect(self, context: AdapterContext, asset_id: str) -> AssetDetail:
        if asset_id != "local-files":
            from app.integrations.errors import AssetNotFound

            raise AssetNotFound("Local adapter only exposes the application storage collection.")
        return AssetDetail(
            id="local-files",
            kind="path",
            name="Application dataset files",
            qualified_name="local-files",
            authorized=True,
            columns=[],
            metadata={"bounded": True},
            provenance="n/a",
        )

    def semantic_query(self, context: AdapterContext, asset_id: str, spec: SemanticQuerySpec) -> AdapterResult:
        return AdapterResult(
            ok=False,
            capability="semantic_query",
            failure_category="capability_unsupported",
            notes="Local semantic queries continue to use the bounded Intelligence engine.",
        )
