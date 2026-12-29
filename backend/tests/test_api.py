from __future__ import annotations

import json

OTHER_SESSION = "othersession0002"


def test_health_and_config(client):
    assert client.get("/api/health").json()["status"] == "ok"
    cfg = client.get("/api/config").json()
    assert cfg["provider"]["mode"] == "local"
    assert len(cfg["tools"]) >= 10
    assert "hashing" in cfg["embeddings"]


def test_agent_run_endpoint_persists_conversation(client, dataset_id):
    res = client.post("/api/agent/run", json={"request": "Which category has the highest revenue?", "dataset_id": dataset_id})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["answer"]
    assert body["tool_calls"]
    conv = client.get(f"/api/conversations/{body['conversation_id']}").json()
    roles = [m["role"] for m in conv["messages"]]
    assert roles == ["user", "assistant"]
    assert conv["messages"][1]["payload"]["tool_calls"]


def test_second_turn_appends_to_the_same_conversation(client, dataset_id):
    first = client.post("/api/agent/run", json={"request": "Show revenue by product", "dataset_id": dataset_id}).json()
    conv_id = first["conversation_id"]
    second = client.post("/api/agent/run", json={"request": "Now show the trend over time", "dataset_id": dataset_id, "conversation_id": conv_id}).json()
    assert second["conversation_id"] == conv_id
    conv = client.get(f"/api/conversations/{conv_id}").json()
    assert len(conv["messages"]) == 4
    assert len(conv["runs"]) == 2


def test_report_generation_and_download(client, dataset_id):
    res = client.post("/api/agent/run", json={"request": "Analyze revenue by category and generate a report", "dataset_id": dataset_id})
    body = res.json()
    reports = client.get("/api/reports").json()["reports"]
    assert reports, body
    report = reports[0]
    assert "html" in report["formats"]
    html = client.get(f"/api/reports/{report['id']}/download?format=html")
    assert html.status_code == 200
    assert b"DataMind AI" in html.content
    csv = client.get(f"/api/reports/{report['id']}/download?format=csv")
    assert csv.status_code == 200
    md = client.get(f"/api/reports/{report['id']}/download?format=md")
    assert md.status_code == 200


def test_report_contains_the_findings(client, dataset_id):
    """The report is written after synthesis, so the downloaded files carry the
    findings instead of an empty section and a header-only CSV."""
    res = client.post("/api/agent/run", json={"request": "Analyze revenue by category and generate a report", "dataset_id": dataset_id})
    assert res.status_code == 200, res.text
    assert res.json()["findings"], "the run produced no findings"
    report = client.get("/api/reports").json()["reports"][0]
    csv = client.get(f"/api/reports/{report['id']}/download?format=csv").text
    rows = [row for row in csv.splitlines() if row.strip()]
    assert len(rows) > 1, "the report CSV has no findings rows"
    md = client.get(f"/api/reports/{report['id']}/download?format=md").text
    assert "## Key findings" in md
    section = md.split("## Key findings", 1)[1].split("\n## ", 1)[0].strip()
    assert section, "the report has an empty findings section"


def test_session_isolation(client, dataset_id):
    res = client.get(f"/api/datasets/{dataset_id}", headers={"X-Session-Id": OTHER_SESSION})
    assert res.status_code == 404
    listing = client.get("/api/datasets", headers={"X-Session-Id": OTHER_SESSION}).json()
    assert listing["datasets"] == []


def test_missing_session_header_is_rejected(client):
    res = client.get("/api/datasets", headers={"X-Session-Id": ""})
    assert res.status_code == 400


def test_unknown_dataset_is_404(client):
    res = client.post("/api/agent/run", json={"request": "hello", "dataset_id": "doesnotexist"})
    assert res.status_code == 404


def test_streaming_endpoint_emits_real_events(client, dataset_id):
    with client.stream("POST", "/api/agent/stream", json={"request": "Which region leads revenue?", "dataset_id": dataset_id}) as response:
        assert response.status_code == 200
        events = []
        for line in response.iter_lines():
            if line and line.startswith("data: "):
                payload = line[6:]
                if payload == "[DONE]":
                    break
                events.append(json.loads(payload))
    types = [e["type"] for e in events]
    assert "start" in types
    assert "node" in types
    assert "result" in types
    node_events = [e for e in events if e["type"] == "node"]
    assert any(e.get("tool") for e in node_events)
