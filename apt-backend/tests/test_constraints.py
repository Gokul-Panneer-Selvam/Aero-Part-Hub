"""Every constraint named in a module's CONSTRAINT_ERRORS exists in the models, and a clash on one answers with its own error."""
from __future__ import annotations

from sqlalchemy import Index, UniqueConstraint


def _model_unique_names():
    import schemas  # noqa: F401
    from schemas.base_schema import Base

    names = set()
    for table in Base.metadata.tables.values():
        for c in table.constraints:
            if isinstance(c, UniqueConstraint) and c.name:
                names.add(c.name)
        for i in table.indexes:
            if isinstance(i, Index) and i.unique:
                names.add(i.name)
        for col in table.columns:
            if col.unique:
                names.add(f"uq_{table.name}_{col.name}")
    return names


def test_every_mapped_constraint_exists():
    from utils import exception_handlers as h

    h._constraints.clear()
    h.collect_module_constraints()
    known = _model_unique_names()
    assert h._constraints, "no constraint errors were registered"
    missing = sorted(set(h._constraints) - known)
    assert not missing, f"CONSTRAINT_ERRORS names that match no unique constraint: {missing}"


def test_a_duplicate_sku_names_the_field(client, admin):
    from helpers import API, batteries_id, make_product, new_brand

    p = make_product(client, admin, start=False)
    body = dict(name="Another", sku=p["sku"], brandId=new_brand(client, admin)["id"], categoryId=batteries_id(client, admin), sellingPaise=200000, mrpPaise=250000,
                gstRatePercent=18, hsn="8507", description="Test product", specs={"capacity": "3000mAh", "voltage": "11.1V", "connector": "XT90"},
                openingStock=1, stockThreshold=1, weightGrams=300, images=[{"url": "static/images/aeroparthub-battery-4s.webp"}])
    r = client.post(f"{API}/admin/products", json=body, headers=admin)
    assert r.status_code == 409 and r.json()["error"]["code"] == "SKU_TAKEN", r.text
