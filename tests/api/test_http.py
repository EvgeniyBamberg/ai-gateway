"""HTTP contract: status codes, error format, money as strings. Business logic is tested below."""

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager

import pytest
from fastapi.testclient import TestClient

from ai_gateway.api.app import create_app
from ai_gateway.api.container import Container
from tests.application.world import TARIFF, World
from tests.domain.factories import PROMPT

MISSING = "00000000-0000-0000-0000-000000000000"


@pytest.fixture
def client(world: World) -> Iterator[TestClient]:
    async def ok() -> None:
        return None

    async def broken() -> None:
        raise ConnectionError("down")

    @asynccontextmanager
    async def build() -> AsyncIterator[Container]:
        yield Container(
            orders=world.service,
            tariffs=world.tariffs,
            health_checks={"mysql": ok, "redis": broken},
        )

    with TestClient(create_app(build)) as c:
        yield c


def create(client: TestClient) -> str:
    response = client.post(
        "/api/orders", json={"customer": "agency-1", "tariff_code": TARIFF.code, "prompt": PROMPT}
    )
    assert response.status_code == 201
    order_id: str = response.json()["id"]
    return order_id


def assert_error(response_status: int, body: dict[str, str], status: int, error: str) -> None:
    assert (response_status, body["error"]) == (status, error)


def test_tariffs_list_prices_as_strings(client: TestClient) -> None:
    [t] = client.get("/api/tariffs").json()
    assert t["code"] == TARIFF.code
    assert t["price_usd"] == "24.000000"


def test_order_flow_over_http(client: TestClient) -> None:
    order_id = create(client)
    ticket = client.post(f"/api/orders/{order_id}/attempts")
    assert ticket.status_code == 201
    assert ticket.json()["model"] == "google/veo-3.1-lite"

    result = client.post(
        f"/api/orders/{order_id}/attempts/current/result", json={"outcome": "accepted"}
    )
    body = result.json()
    assert body["status"] == "accepted"
    assert body["amount_due_usd"] == "24.000000"
    assert body["attempts"][0]["status"] == "accepted"


def test_missing_order_is_404(client: TestClient) -> None:
    r = client.get(f"/api/orders/{MISSING}")
    assert_error(r.status_code, r.json(), 404, "OrderNotFound")


def test_unknown_tariff_is_422(client: TestClient) -> None:
    r = client.post(
        "/api/orders", json={"customer": "agency-1", "tariff_code": "8k-ultra", "prompt": PROMPT}
    )
    assert_error(r.status_code, r.json(), 422, "UnknownTariff")


def test_result_without_running_attempt_is_409(client: TestClient) -> None:
    r = client.post(
        f"/api/orders/{create(client)}/attempts/current/result", json={"outcome": "accepted"}
    )
    assert_error(r.status_code, r.json(), 409, "InvalidOrderState")


def test_second_parallel_attempt_is_409(client: TestClient) -> None:
    order_id = create(client)
    client.post(f"/api/orders/{order_id}/attempts")
    r = client.post(f"/api/orders/{order_id}/attempts")
    assert_error(r.status_code, r.json(), 409, "InvalidOrderState")


def test_invalid_outcome_is_a_validation_error(client: TestClient) -> None:
    order_id = create(client)
    response = client.post(
        f"/api/orders/{order_id}/attempts/current/result", json={"outcome": "meh"}
    )
    assert response.status_code == 422


def test_health_reports_each_dependency(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json() == {"mysql": "ok", "redis": "fail: ConnectionError"}
