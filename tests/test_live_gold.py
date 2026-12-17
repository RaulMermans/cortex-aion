import json
from datetime import date
from decimal import Decimal

import pyarrow as pa
import pytest
from deltalake import DeltaTable, write_deltalake
from fastapi.testclient import TestClient

from app.intelligence import live_gold
from app.main import app
from app.workspaces.models import RETAILSUR_ID, HORIZON_ID


def data(amount: str):
    return pa.table({
        "fecha": pa.array([date(2026, 10, 1)], type=pa.date32()),
        "facturacion_neta": pa.array([Decimal(amount)], type=pa.decimal128(12, 2)),
        "margen_bruto": pa.array([Decimal("2.50")], type=pa.decimal128(12, 2)),
    })


def test_snapshot_tracks_delta_overwrite_and_ignores_removed_files(tmp_path):
    path = str(tmp_path / "gold")
    write_deltalake(path, data("10.00"))
    first = live_gold.summarize_snapshot(DeltaTable(path))
    write_deltalake(path, data("25.75"), mode="overwrite")
    second = live_gold.summarize_snapshot(DeltaTable(path))
    assert first["delta_version"] == 0
    assert second["delta_version"] == 1
    assert Decimal(second["recorded_net_revenue"]) == Decimal("25.75")
    assert Decimal(second["recorded_gross_margin"]) == Decimal("2.50")
    assert second["row_count"] == 1


def test_snapshot_budget_and_path_traversal(tmp_path):
    path = str(tmp_path / "gold")
    write_deltalake(path, data("10.00"))
    with pytest.raises(live_gold.LiveGoldUnavailable):
        live_gold.summarize_snapshot(DeltaTable(path), max_rows=0)
    with pytest.raises(live_gold.LiveGoldUnavailable):
        live_gold._validate_paths(["../other.parquet"])
    with pytest.raises(live_gold.LiveGoldUnavailable):
        live_gold._validate_paths(["https://example.com/data.parquet"])


def test_route_disabled_and_workspace_scope(monkeypatch):
    monkeypatch.setenv("CORTEX_RETAILSUR_LIVE_ENABLED", "0")
    def unexpected(*args, **kwargs):
        pytest.fail("disabled or wrong workspace must not perform an Azure read")
    monkeypatch.setattr(live_gold, "read_azure_gold", unexpected)
    with TestClient(app) as client:
        route = f"/api/v1/workspaces/{RETAILSUR_ID}/intelligence/live-gold"
        assert client.get(route).json()["status"] == "not_configured"
        assert client.get(f"/api/v1/workspaces/{HORIZON_ID}/intelligence/live-gold").status_code == 403


def test_route_enabled_and_no_fallback(monkeypatch):
    monkeypatch.setenv("CORTEX_RETAILSUR_LIVE_ENABLED", "1")
    monkeypatch.setenv("CORTEX_RETAILSUR_STORAGE_ACCOUNT", "teststorage")
    monkeypatch.setenv("CORTEX_AUTH", "managed_identity")
    def mocked(account, *, max_rows):
        assert account == "teststorage"
        assert max_rows <= live_gold.MAX_ROWS
        return {"status": "ok", "delta_version": 7, "recorded_net_revenue": "42.00"}
    monkeypatch.setattr(live_gold, "read_azure_gold", mocked)
    with TestClient(app) as client:
        route = f"/api/v1/workspaces/{RETAILSUR_ID}/intelligence/live-gold"
        assert client.get(route).json()["delta_version"] == 7
        def fail(*args, **kwargs):
            raise RuntimeError("sensitive-token")
        monkeypatch.setattr(live_gold, "read_azure_gold", fail)
        response = client.get(route)
        assert response.json()["status"] == "unavailable"
        assert "sensitive-token" not in response.text
        assert "recorded_net_revenue" not in response.json()


def test_snapshot_applies_real_inline_deletion_vector(tmp_path):
    """Regression: physical Parquet contains 32 rows, only 26 are logically live."""
    path = tmp_path / "dv-gold"
    write_deltalake(str(path), pa.table({
        "fecha": pa.array([date(2026, 10, 1)] * 32, type=pa.date32()),
        "facturacion_neta": pa.array([Decimal(i) for i in range(32)], type=pa.decimal128(12, 2)),
        "margen_bruto": pa.array([Decimal("2.50")] * 32, type=pa.decimal128(12, 2)),
    }))
    # Construct a local-only Delta protocol fixture, not a production write.
    # Portable inline DV used by Delta Kernel's dv_inline/test_inline_read tests:
    # https://docs.rs/delta_kernel/latest/src/delta_kernel/actions/deletion_vector.rs.html
    # Deleted physical row indices: 3, 4, 7, 11, 18, 29.
    log = path / "_delta_log" / "00000000000000000000.json"
    actions = [json.loads(line) for line in log.read_text().splitlines()]
    assert len([a for a in actions if "add" in a]) == 1
    for action in actions:
        if "protocol" in action:
            action["protocol"] = {
                "minReaderVersion": 3, "minWriterVersion": 7,
                "readerFeatures": ["deletionVectors"], "writerFeatures": ["deletionVectors"],
            }
        if "metaData" in action:
            action["metaData"]["configuration"]["delta.enableDeletionVectors"] = "true"
        if "add" in action:
            add = action["add"]
            add["deletionVector"] = {
                "storageType": "i",
                "pathOrInlineDv": "^Bg9^0rr910000000000iXQKl0rr91000f55c8Xg0@@D72lkbi5=-{L",
                "sizeInBytes": 44,
                "cardinality": 6,
            }
            stats = json.loads(add["stats"])
            stats["tightBounds"] = False
            add["stats"] = json.dumps(stats)
    log.write_text("\n".join(json.dumps(a) for a in actions) + "\n")
    result = live_gold.summarize_snapshot(DeltaTable(str(path)))
    assert result["row_count"] == 26
    assert Decimal(result["recorded_net_revenue"]) == Decimal("424.00")
    assert Decimal(result["recorded_gross_margin"]) == Decimal("65.00")
