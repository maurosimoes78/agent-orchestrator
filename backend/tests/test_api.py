import json

import httpx

from orchestrator.container import Container


def parse_sse(body: str) -> list[dict]:
    return [
        json.loads(line.removeprefix("data: "))
        for line in body.splitlines()
        if line.startswith("data: ")
    ]


async def test_health_and_config(client: httpx.AsyncClient) -> None:
    assert (await client.get("/api/health")).json()["status"] == "ok"
    config = (await client.get("/api/config")).json()
    assert config["architect"] == config["worker"] == "fake:deterministic"


async def test_create_run_then_read_its_final_state(
    client: httpx.AsyncClient, container: Container
) -> None:
    created = await client.post("/api/runs", json={"task": "Write a CLI. Add tests"})
    assert created.status_code == 202
    run_id = created.json()["id"]

    await container.orchestrator.wait_idle()
    run = (await client.get(f"/api/runs/{run_id}")).json()

    assert run["status"] == "completed"
    assert [t["title"] for t in run["tickets"]] == ["Write a CLI", "Add tests"]
    assert {t["column"] for t in run["tickets"]} == {"done"}
    assert [r["id"] for r in (await client.get("/api/runs")).json()] == [run_id]


async def test_event_stream_starts_with_snapshot_and_ends_when_run_finishes(
    client: httpx.AsyncClient,
) -> None:
    run_id = (await client.post("/api/runs", json={"task": "Ship it"})).json()["id"]

    response = await client.get(f"/api/runs/{run_id}/events")
    assert response.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(response.text)

    assert events[0]["type"] == "run.snapshot"
    assert events[-1] == {
        "type": "run.updated",
        "run_id": run_id,
        "data": {"id": run_id, "task": "Ship it", "status": "completed", "error": None},
    }
    moves = [e["data"]["column"] for e in events if e["type"] == "ticket.updated"]
    assert "review" in moves and moves.count("done") == 4


async def test_unknown_run_is_404(client: httpx.AsyncClient) -> None:
    assert (await client.get("/api/runs/nope")).status_code == 404
    assert (await client.get("/api/runs/nope/events")).status_code == 404


async def test_task_is_validated(client: httpx.AsyncClient) -> None:
    assert (await client.post("/api/runs", json={"task": ""})).status_code == 422
    assert (await client.post("/api/runs", json={})).status_code == 422
