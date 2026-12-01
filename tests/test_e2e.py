"""End-to-end tests for complete user journeys through the application."""

import html
import json
import re
from io import BytesIO
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient

from app.core.constants import (
    API_FIELDS,
    DEMO_PASSWORD,
    DEMO_USERNAME,
    DEFAULT_CATEGORY,
    FIELD_ACCESS_TOKEN,
    FIELD_CARDS,
    FIELD_CATEGORY,
    FIELD_NAME,
    FIELD_PASSWORD,
    FIELD_POSITION,
    FIELD_QUESTION,
    FIELD_SPREAD,
    FIELD_USERNAME,
    READING_COPY,
    SAMPLE_QUESTION,
)
from app.domain.categories import CategoryKey
from app.domain.spreads import SpreadType, get_spread
from app.main import app


def _login(client):
    login_page = client.get("/login")
    assert login_page.status_code == 200
    assert 'action="/auth/login"' in login_page.text
    response = client.post(
        "/auth/login",
        data={FIELD_USERNAME: DEMO_USERNAME, FIELD_PASSWORD: DEMO_PASSWORD},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/"
    token_response = client.post("/auth/session-token")
    assert token_response.status_code == 200
    access_token = token_response.json()[FIELD_ACCESS_TOKEN]
    return {"Authorization": f"Bearer {access_token}"}


def _assert_dashboard_and_assets(client):
    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert 'data-screen="0"' in dashboard.text
    assert 'data-screen="5"' in dashboard.text
    assert all(f'data-step-dot="{step}"' in dashboard.text for step in range(6))
    assert all(
        f'data-spread="{spread.value}"' in dashboard.text for spread in SpreadType
    )
    assert READING_COPY["category_prompt"] in dashboard.text
    assert f'data-default-category="{DEFAULT_CATEGORY}"' in dashboard.text
    api_fields = re.search(r'data-api-fields="([^"]+)"', dashboard.text)
    assert api_fields is not None
    assert json.loads(html.unescape(api_fields.group(1))) == API_FIELDS
    reading_copy = re.search(r'data-reading-copy="([^"]+)"', dashboard.text)
    assert reading_copy is not None
    assert json.loads(html.unescape(reading_copy.group(1))) == READING_COPY
    assert READING_COPY["welcome_start"] in dashboard.text
    assert READING_COPY["shuffle_button"] in dashboard.text
    assert READING_COPY["download_reading"] in dashboard.text
    frontend = client.get("/static/app.js")
    assert frontend.status_code == 200
    assert 'fetch("/auth/session-token"' in frontend.text
    assert '"/api/reading"' in frontend.text
    assert '"/api/reading/download"' in frontend.text


def _draw_reading(client, headers, spread, category):
    response = client.post(
        "/api/reading",
        headers=headers,
        json={
            FIELD_SPREAD: spread.value,
            FIELD_CATEGORY: category.value,
            FIELD_QUESTION: SAMPLE_QUESTION,
        },
    )
    assert response.status_code == 200
    reading = response.json()
    assert reading[FIELD_SPREAD] == spread.value
    assert reading[FIELD_CATEGORY] == category.value
    assert reading[FIELD_QUESTION] == SAMPLE_QUESTION
    assert len(reading[FIELD_CARDS]) == len(get_spread(spread).positions)
    return reading


def _download_cards(client, headers, reading, spread, category):
    response = client.post(
        "/api/reading/download",
        headers=headers,
        json={
            FIELD_SPREAD: spread.value,
            FIELD_CATEGORY: category.value,
            FIELD_CARDS: [
                {FIELD_POSITION: card[FIELD_POSITION], FIELD_NAME: card[FIELD_NAME]}
                for card in reading[FIELD_CARDS]
            ],
        },
    )
    assert response.status_code == 200
    with ZipFile(BytesIO(response.content)) as archive:
        assert len(archive.namelist()) == len(get_spread(spread).positions)
        assert all(archive.read(name).startswith(b"<svg ") for name in archive.namelist())


@pytest.mark.parametrize(
    "spread", list(SpreadType), ids=lambda spread: spread.value
)
@pytest.mark.parametrize(
    "category", list(CategoryKey), ids=lambda category: category.value
)
def test_user_completes_a_reading_and_downloads_the_cards(spread, category):
    with TestClient(app) as client:
        headers = _login(client)
        _assert_dashboard_and_assets(client)
        reading = _draw_reading(client, headers, spread, category)
        _download_cards(client, headers, reading, spread, category)
        logout = client.post("/auth/logout", follow_redirects=False)
        assert logout.status_code == 303
        assert client.get("/", follow_redirects=False).headers["location"] == "/login"
