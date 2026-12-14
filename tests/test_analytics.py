"""Tests for analytics tracking and admin reporting."""

# pylint: disable=redefined-outer-name  # Pytest injects fixtures as test parameters.

import asyncio
import re
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request
from starlette.responses import Response

from app.core.constants import (
    DEMO_DISPLAY_NAME,
    DEMO_EMAIL,
    DEMO_PASSWORD,
    DEMO_USERNAME,
    FIELD_PASSWORD,
    FIELD_SECTION,
    FIELD_SECTION_TRACKING,
    FIELD_SESSION_ID,
    FIELD_STARTED_AT,
    FIELD_USERNAME,
    FIELD_USER_KEY,
    READING_FLOW_SECTION_COUNT,
    READING_FLOW_SECTION_LABELS,
    SAMPLE_ANALYTICS_USERNAME,
)
import app.main as main
import app.api.analytics as analytics
from app.domain.core import active_section_sessions


@pytest.fixture(name="client")
def client_fixture():
    "Return a client"
    active_section_sessions.clear()
    with TestClient(main.app) as test_client:
        yield test_client
    active_section_sessions.clear()


def sign_in_as_admin(client):
    "Login as admin and redirect (required for authorized operations)"
    response = client.post(
        "/auth/login",
        data={
            FIELD_USERNAME: DEMO_USERNAME,
            FIELD_PASSWORD: DEMO_PASSWORD,
        },
        follow_redirects=False,
    )
    assert response.status_code == 303


def mock_analytics_records(monkeypatch, records):
    """Provide report rows as ordinary Python objects."""
    records_mock = AsyncMock(return_value=records)
    monkeypatch.setattr(analytics, "_load_analytics_records", records_mock)
    return records_mock


def test_chatbot_analytics_tab_shows_turn_metrics_and_logs(client, monkeypatch):
    records_mock = AsyncMock(
        return_value=(
            {
                "turn_count": 1,
                "context_turn_count": 1,
                "context_precision": 0.75,
                "input_tokens": 320,
                "output_tokens": 42,
            },
            [
                {
                    "recorded_at": datetime(2026, 12, 14, 12, 30, tzinfo=timezone.utc),
                    "prompt": "¿Qué representa el pasado?",
                    "answer": "El pasado señala experiencias previas.",
                    "context_found": True,
                    "context_passage_count": 1,
                    "context_precision": 0.75,
                    "context_passage_metrics": [
                        {
                            "passage_number": 1,
                            "matched_terms": 3,
                            "query_terms": 4,
                            "precision_estimate": 0.75,
                        }
                    ],
                    "input_tokens": 320,
                    "output_tokens": 42,
                }
            ],
        )
    )
    monkeypatch.setattr(analytics, "_load_chatbot_analytics_records", records_mock)
    sign_in_as_admin(client)

    response = client.get("/analytics/chatbot")

    assert response.status_code == 200
    assert "Métricas del <em>chatbot.</em>" in response.text
    assert "¿Qué representa el pasado?" in response.text
    assert "El pasado señala experiencias previas." in response.text
    assert "75.0%" in response.text
    assert "320 / 42" in response.text
    assert 'href="/analytics/chatbot" aria-current="page"' in response.text
    records_mock.assert_awaited_once_with()


def test_section_tracking_requires_a_signed_in_user(client):
    "Fail to access the resource if the user is not signed in"
    response = client.post(
        "/api/analytics/section",
        json={FIELD_SESSION_ID: str(uuid4()), FIELD_SECTION: 1},
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "flow_step",
    range(1, READING_FLOW_SECTION_COUNT + 1),
    ids=[f"step-{step}" for step in range(1, READING_FLOW_SECTION_COUNT + 1)],
)
def test_flow_step_tracking_persists_duration_when_step_ends(
    client, monkeypatch, flow_step
):
    "Simulate steps calls and validate time tracking between flow steps"
    record = MagicMock(
        user_key=None,
        username=None,
        section=None,
        duration_seconds=None,
    )

    def save_duration(user_key, username, section, duration_seconds):
        "save the values in the record once the call is intercepted"
        record.user_key = user_key
        record.username = username
        record.section = section
        record.duration_seconds = duration_seconds

    save_duration_mock = AsyncMock(side_effect=save_duration)
    monkeypatch.setattr(main, "save_section_duration", save_duration_mock)
    sign_in_as_admin(client)
    session_id = str(uuid4())

    # init the timer 
    started = client.post(
        "/api/analytics/section",
        json={FIELD_SESSION_ID: session_id, FIELD_SECTION: flow_step},
    )
    # makes the middleware to calculate how much time has passed
    ended = client.post(
        "/api/analytics/section",
        json={FIELD_SESSION_ID: session_id, FIELD_SECTION: None},
    )

    assert started.status_code == 204
    assert ended.status_code == 204
    save_duration_mock.assert_awaited_once_with(
        record.user_key,
        record.username,
        record.section,
        record.duration_seconds,
    )
    assert record.user_key != DEMO_EMAIL
    assert record.username == DEMO_DISPLAY_NAME
    assert record.section == flow_step
    assert record.duration_seconds > 0


def test_concurrent_section_updates_do_not_delete_session_twice(monkeypatch):
    async def exercise_concurrent_updates():
        async def save_duration(*_args):
            await asyncio.sleep(0)

        save_duration_mock = AsyncMock(side_effect=save_duration)
        monkeypatch.setattr(main, "save_section_duration", save_duration_mock)
        user_key = "user-key"
        session_id = str(uuid4())
        tracking_key = (user_key, session_id)
        active_section_sessions[tracking_key] = {
            FIELD_USER_KEY: user_key,
            FIELD_USERNAME: DEMO_DISPLAY_NAME,
            FIELD_SECTION: 1,
            FIELD_STARTED_AT: 0.0,
        }

        def make_request():
            request = Request(
                {
                    "type": "http",
                    "asgi": {"version": "3.0"},
                    "http_version": "1.1",
                    "method": "POST",
                    "scheme": "http",
                    "path": "/api/analytics/section",
                    "raw_path": b"/api/analytics/section",
                    "query_string": b"",
                    "headers": [],
                    "client": ("test", 123),
                    "server": ("test", 80),
                }
            )
            setattr(
                request.state,
                FIELD_SECTION_TRACKING,
                {
                    FIELD_USER_KEY: user_key,
                    FIELD_USERNAME: DEMO_DISPLAY_NAME,
                    FIELD_SESSION_ID: session_id,
                    FIELD_SECTION: 2,
                },
            )
            return request

        async def call_next(_request):
            return Response(status_code=204)

        await asyncio.gather(
            main.record_section_time(make_request(), call_next),
            main.record_section_time(make_request(), call_next),
        )

        save_duration_mock.assert_awaited_once()
        assert active_section_sessions[tracking_key][FIELD_SECTION] == 2

    active_section_sessions.clear()
    try:
        asyncio.run(exercise_concurrent_updates())
    finally:
        active_section_sessions.clear()


@pytest.mark.parametrize(
    ("step_number", "flow_step_label", "formatted_duration"),
    [
        pytest.param(1, "Bienvenida", "1 min 5 s", id="step-1"),
        pytest.param(2, "Tu tirada", "2 min 3 s", id="step-2"),
        pytest.param(3, "Tu tema", "3 min 0 s", id="step-3"),
        pytest.param(4, "El encuentro", "4 min 5 s", id="step-4"),
        pytest.param(5, "Tu lectura", "5 min 5 s", id="step-5"),
        pytest.param(6, "Integrar", "6 min 6 s", id="step-6"),
    ],
)
def test_analytics_page_shows_aggregated_times_to_admin(
    client, monkeypatch, step_number, flow_step_label, formatted_duration
):
    "Verifies that the admin report shows accumulated time for each flow step"
    records_mock = mock_analytics_records(
        monkeypatch,
        [
            {
                FIELD_USERNAME: SAMPLE_ANALYTICS_USERNAME,
                "section_1": 65.6,
                "section_2": 123.4,
                "section_3": 180,
                "section_4": 245,
                "section_5": 305,
                "section_6": 366,
            }
        ],
    )
    sign_in_as_admin(client)

    response = client.get("/analytics")

    assert response.status_code == 200
    assert SAMPLE_ANALYTICS_USERNAME in response.text
    assert READING_FLOW_SECTION_LABELS[step_number - 1] == flow_step_label
    assert re.search(
        rf'<td data-label="Paso {step_number} · {flow_step_label}">\s*'
        rf"<strong>{re.escape(formatted_duration)}</strong>",
        response.text,
    )
    records_mock.assert_awaited_once_with()


def test_section_tracking_rejects_step_above_the_six_step_flow(client):
    sign_in_as_admin(client)
    response = client.post(
        "/api/analytics/section",
        json={
            FIELD_SESSION_ID: str(uuid4()),
            FIELD_SECTION: READING_FLOW_SECTION_COUNT + 1,
        },
    )

    assert response.status_code == 422


def test_analytics_page_does_not_track_time_for_the_admin_page(client, monkeypatch):
    "Confirms viewing the admin report does not start flow-step time tracking"
    records_mock = mock_analytics_records(monkeypatch, [])
    sign_in_as_admin(client)

    response = client.get("/analytics")

    assert response.status_code == 200
    assert not active_section_sessions
    records_mock.assert_awaited_once_with()


def test_analytics_page_requires_a_signed_in_user(client):
    "Only access analytics if logged in"
    response = client.get("/analytics")

    assert response.status_code == 401


def test_chatbot_analytics_page_requires_a_signed_in_user(client):
    response = client.get("/analytics/chatbot")

    assert response.status_code == 401
