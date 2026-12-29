from __future__ import annotations

import io

from app.services.dataset_service import profile_dataframe, read_upload


CSV = b"id,product,amount,order_date,note\n1,Alpha,10.5,2025-01-01,ok\n2,Beta,20,2025-01-02,\n2,Beta,20,2025-01-02,\n3,Gamma,,2025-01-03,\n"


def test_profile_detects_types_duplicates_and_missing():
    df = read_upload("sample.csv", CSV)
    profile = profile_dataframe(df)
    assert profile["rows"] == 4
    assert profile["columns"] == 5
    assert profile["duplicate_rows"] == 1
    assert profile["missing_cells"] >= 1
    kinds = {c["name"]: c["kind"] for c in profile["column_profiles"]}
    assert kinds["amount"] == "numeric"
    assert kinds["order_date"] == "datetime"
    assert kinds["product"] == "categorical"
    assert profile["detected_date_column"] == "order_date"
    assert 0 <= profile["quality"]["score"] <= 100


def test_unsupported_extension_is_rejected():
    import pytest

    from app.core.errors import ValidationError

    with pytest.raises(ValidationError):
        read_upload("malware.exe", b"MZ")


def test_empty_file_is_rejected():
    import pytest

    from app.core.errors import ValidationError

    with pytest.raises(ValidationError):
        read_upload("empty.csv", b"")


def test_json_and_excel_like_inputs_parse():
    df = read_upload("rows.json", b'[{"a": 1, "b": "x"}, {"a": 2, "b": "y"}]')
    assert list(df.columns) == ["a", "b"]
    assert len(df) == 2


def test_upload_endpoint_roundtrip(client):
    files = {"file": ("upload.csv", io.BytesIO(CSV), "text/csv")}
    res = client.post("/api/datasets/upload", files=files)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["dataset"]["rows"] == 4
    ds_id = body["dataset"]["id"]
    prev = client.get(f"/api/datasets/{ds_id}/preview?limit=2").json()
    assert len(prev["rows"]) == 2
    assert prev["columns"][0] == "id"


def test_upload_rejects_bad_type(client):
    files = {"file": ("bad.exe", io.BytesIO(b"binary"), "application/octet-stream")}
    res = client.post("/api/datasets/upload", files=files)
    assert res.status_code == 422
    assert "Unsupported file type" in res.json()["detail"]
