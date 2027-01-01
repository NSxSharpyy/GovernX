"""Day 13 HTTP cache integration and transaction tests."""

from copy import deepcopy
from unittest.mock import patch

import pytest

from sqlalchemy import event
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api import dashboard, ingest
from app.core.config import settings
from app.services.pillars_cache import PillarsCache

from test_day4_ingestion import (
    db_engine,
    session_factory,
    seeded_db,
    client,
    mock_payload,
)

from test_day13_cache import ManualClock


PILLARS_URL = f"{settings.API_PREFIX}/pillars"
INGEST_URL = f"{settings.API_PREFIX}/ingest"


@pytest.fixture
def cache_context(db_engine, monkeypatch):
    """Exercise the production cache path on an isolated database."""

    clock = ManualClock()
    cache = PillarsCache(ttl=10, timer=clock)

    monkeypatch.setattr(dashboard, "engine", db_engine)
    monkeypatch.setattr(dashboard, "pillars_cache", cache)
    monkeypatch.setattr(ingest, "pillars_cache", cache)

    return cache, clock


def get_pillars(client):
    response = client.get(PILLARS_URL)
    assert response.status_code == 200, response.text
    return response.json()


def submit_scan(client, payload):
    response = client.post(INGEST_URL, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def test_repeated_pillars_requests_use_cache(
    client, db_engine, cache_context
):
    cache, _ = cache_context
    statements = []

    def record_query(
        conn, cursor, statement,
        parameters, context, executemany
    ):
        statements.append(statement)

    event.listen(
        db_engine,
        "before_cursor_execute",
        record_query,
    )

    try:
        first = get_pillars(client)

        assert statements
        assert cache.lookup(db_engine)[0] is not None

        statements.clear()

        second = get_pillars(client)

        assert second == first
        assert statements == []

    finally:
        event.remove(
            db_engine,
            "before_cursor_execute",
            record_query,
        )


def test_successful_ingestion_invalidates_cache(
    client, db_engine, cache_context, mock_payload
):
    cache, _ = cache_context

    before = get_pillars(client)
    assert cache.lookup(db_engine)[0] is not None

    submit_scan(client, mock_payload)

    assert cache.lookup(db_engine)[0] is None

    after = get_pillars(client)

    assert after != before
    assert cache.lookup(db_engine)[0] is not None


def test_failed_ingestion_preserves_cache(
    client, db_engine, cache_context, mock_payload
):
    cache, _ = cache_context

    before = get_pillars(client)
    cached_before = cache.lookup(db_engine)

    invalid = deepcopy(mock_payload)
    invalid["checks"][0]["nist_code"] = "GV.ZZ-99"

    response = client.post(INGEST_URL, json=invalid)

    assert response.status_code in (400, 422)
    assert cache.lookup(db_engine) == cached_before
    assert get_pillars(client) == before


def test_expired_cache_queries_database_again(
    client, db_engine, cache_context
):
    cache, clock = cache_context

    before = get_pillars(client)

    with patch.object(
        cache, "store", wraps=cache.store
    ) as store:

        clock.advance(9.99)

        assert get_pillars(client) == before
        store.assert_not_called()

        clock.advance(0.02)

        assert get_pillars(client) == before
        store.assert_called_once()

    assert cache.lookup(db_engine)[0] is not None


def test_overridden_database_bypasses_cache(
    client, db_engine, cache_context, monkeypatch
):
    cache, _ = cache_context

    before = get_pillars(client)

    unrelated_bind = object()

    cache.invalidate()

    _, generation = cache.lookup(unrelated_bind)

    assert cache.store(
        unrelated_bind,
        ["unrelated cached response"],
        generation,
    )

    monkeypatch.setattr(
        dashboard, "engine", unrelated_bind
    )

    with patch.object(
        cache, "lookup", wraps=cache.lookup
    ) as lookup:

        assert get_pillars(client) == before
        lookup.assert_not_called()

    assert cache.lookup(unrelated_bind)[0] == [
        "unrelated cached response"
    ]


def test_failed_commit_preserves_cache(
    client, db_engine, cache_context,
    mock_payload, monkeypatch
):
    cache, _ = cache_context

    before = get_pillars(client)
    cached_before = cache.lookup(db_engine)

    def fail_commit(self):
        raise SQLAlchemyError(
            "Simulated commit failure"
        )

    with monkeypatch.context() as context:

        context.setattr(
            Session, "commit", fail_commit
        )

        response = client.post(
            INGEST_URL,
            json=mock_payload,
        )

    assert response.status_code == 500
    assert cache.lookup(db_engine) == cached_before
    assert get_pillars(client) == before
