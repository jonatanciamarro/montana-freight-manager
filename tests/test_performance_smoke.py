from __future__ import annotations

import time

from fastapi.testclient import TestClient


def percentile(samples: list[float], fraction: float) -> float:
    ordered = sorted(samples)
    index = max(0, min(len(ordered) - 1, int(len(ordered) * fraction) - 1))
    return ordered[index]


def test_health_p95_under_budget(client: TestClient) -> None:
    samples: list[float] = []
    for _ in range(50):
        started = time.perf_counter()
        response = client.get("/health")
        samples.append((time.perf_counter() - started) * 1000)
        assert response.status_code == 200
    p95 = percentile(samples, 0.95)
    assert p95 < 250, f"p95={p95:.1f}ms acima do orcamento de 250ms"
