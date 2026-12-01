from io import BytesIO
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient

from app.core.constants import (
    CATEGORY_GENERAL,
    CATEGORY_LOVE,
    CATEGORY_TEXT,
    DEMO_PASSWORD,
    DEMO_USERNAME,
    FIELD_ACCESS_TOKEN,
    FIELD_CARDS,
    FIELD_CATEGORY,
    FIELD_CATEGORY_LABEL,
    FIELD_DETAIL,
    FIELD_GRANT_TYPE,
    FIELD_INTERPRETATION,
    FIELD_KEYWORDS,
    FIELD_NAME,
    FIELD_PASSWORD,
    FIELD_POSITION,
    FIELD_QUESTION,
    FIELD_SPREAD,
    FIELD_USERNAME,
    GRANT_TYPE_PASSWORD,
    GENERAL_QUESTION,
    INVALID_CATEGORY,
    INVALID_PASSWORD,
    POSITION_PRESENT,
    POSITIONS,
    READING_COPY,
    SAMPLE_CARDS,
    SAMPLE_QUESTION,
)
from app.domain.spreads import SpreadType
from app.main import app


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def auth_headers(client):
    response = client.post(
        "/auth/token",
        data={
            FIELD_USERNAME: DEMO_USERNAME,
            FIELD_PASSWORD: DEMO_PASSWORD,
            FIELD_GRANT_TYPE: GRANT_TYPE_PASSWORD,
        },
    )
    assert response.status_code == 200
    return {
        "Authorization": f"Bearer {response.json()[FIELD_ACCESS_TOKEN]}"
    }


def test_home_redirects_to_login_when_signed_out(client):
    response = client.get("/", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/login"


def test_web_login_creates_session(client):
    response = client.post(
        "/auth/login",
        data={
            FIELD_USERNAME: DEMO_USERNAME,
            FIELD_PASSWORD: DEMO_PASSWORD,
        },
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/"
    assert client.get("/").status_code == 200


def test_token_endpoint_rejects_invalid_credentials(client):
    response = client.post(
        "/auth/token",
        data={
            FIELD_USERNAME: DEMO_USERNAME,
            FIELD_PASSWORD: INVALID_PASSWORD,
            FIELD_GRANT_TYPE: GRANT_TYPE_PASSWORD,
        },
    )

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_reading_requires_authentication(client):
    response = client.post(
        "/api/reading",
        json={
            FIELD_CATEGORY: CATEGORY_GENERAL,
            FIELD_QUESTION: GENERAL_QUESTION,
        },
    )

    assert response.status_code == 401


def test_reading_returns_three_distinct_cards_and_normalizes_question(
    client, auth_headers
):
    response = client.post(
        "/api/reading",
        headers=auth_headers,
        json={
            FIELD_CATEGORY: CATEGORY_LOVE,
            FIELD_QUESTION: f"  {SAMPLE_QUESTION}  ",
        },
    )

    assert response.status_code == 200
    reading = response.json()
    assert reading[FIELD_CATEGORY] == CATEGORY_LOVE
    assert reading[FIELD_CATEGORY_LABEL] == CATEGORY_TEXT[CATEGORY_LOVE][0]
    assert reading[FIELD_QUESTION] == SAMPLE_QUESTION
    assert [
        card[FIELD_POSITION] for card in reading[FIELD_CARDS]
    ] == list(POSITIONS)
    assert len({card[FIELD_NAME] for card in reading[FIELD_CARDS]}) == 3
    assert all(
        card[FIELD_KEYWORDS] and card[FIELD_INTERPRETATION]
        for card in reading[FIELD_CARDS]
    )


@pytest.mark.parametrize(
    ("spread", "expected_positions"),
    [
        ("advice", ["Lo que debes hacer", "Lo que debes evitar"]),
        ("decision", ["Situación actual", "Opción A", "Opción B"]),
        (
            "situation_obstacle_advice",
            ["Situación", "Obstáculo", "Consejo"],
        ),
    ],
)
def test_reading_returns_cards_for_selected_spread(
    client, auth_headers, spread, expected_positions
):
    response = client.post(
        "/api/reading",
        headers=auth_headers,
        json={FIELD_CATEGORY: CATEGORY_GENERAL, FIELD_SPREAD: spread},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["spread"] == spread
    assert len(result[FIELD_CARDS]) == len(expected_positions)
    assert [card[FIELD_POSITION] for card in result[FIELD_CARDS]] == expected_positions


def test_download_accepts_two_card_advice_spread(client, auth_headers):
    response = client.post(
        "/api/reading/download",
        headers=auth_headers,
        json={
            FIELD_CATEGORY: CATEGORY_GENERAL,
            FIELD_SPREAD: SpreadType.ADVICE.value,
            FIELD_CARDS: [
                {FIELD_POSITION: "Lo que debes hacer", FIELD_NAME: "El Mago"},
                {FIELD_POSITION: "Lo que debes evitar", FIELD_NAME: "La Luna"},
            ],
        },
    )

    assert response.status_code == 200
    with ZipFile(BytesIO(response.content)) as archive:
        assert len(archive.namelist()) == 2
        assert "LO QUE DEBES HACER" in archive.read(archive.namelist()[0]).decode()


def test_download_rejects_cards_from_a_different_spread(client, auth_headers):
    response = client.post(
        "/api/reading/download",
        headers=auth_headers,
        json={
            FIELD_CATEGORY: CATEGORY_GENERAL,
            FIELD_SPREAD: SpreadType.ADVICE.value,
            FIELD_CARDS: SAMPLE_CARDS[:2],
        },
    )

    assert response.status_code == 422
    assert any(
        READING_COPY["download_positions_error"] in error["msg"]
        for error in response.json()[FIELD_DETAIL]
    )


def test_reading_rejects_unknown_category(client, auth_headers):
    response = client.post(
        "/api/reading",
        headers=auth_headers,
        json={FIELD_CATEGORY: INVALID_CATEGORY, FIELD_QUESTION: ""},
    )

    assert response.status_code == 422


def test_download_rejects_repeated_cards(client, auth_headers):
    response = client.post(
        "/api/reading/download",
        headers=auth_headers,
        json={
            FIELD_CATEGORY: CATEGORY_GENERAL,
            FIELD_CARDS: [
                SAMPLE_CARDS[0],
                {
                    FIELD_POSITION: POSITION_PRESENT,
                    FIELD_NAME: SAMPLE_CARDS[0][FIELD_NAME],
                },
                SAMPLE_CARDS[2],
            ],
        },
    )

    assert response.status_code == 422
    assert any(
        READING_COPY["duplicate_cards_error"] in error["msg"]
        for error in response.json()[FIELD_DETAIL]
    )


def test_download_rejects_unrecognized_cards_with_centralized_message(
    client, auth_headers
):
    response = client.post(
        "/api/reading/download",
        headers=auth_headers,
        json={
            FIELD_CATEGORY: CATEGORY_GENERAL,
            FIELD_SPREAD: SpreadType.ADVICE.value,
            FIELD_CARDS: [
                {FIELD_POSITION: "Lo que debes hacer", FIELD_NAME: "Carta desconocida"},
                {FIELD_POSITION: "Lo que debes evitar", FIELD_NAME: "La Luna"},
            ],
        },
    )

    assert response.status_code == 422
    assert any(
        READING_COPY["unknown_card_error"] in error["msg"]
        for error in response.json()[FIELD_DETAIL]
    )


def test_download_returns_zip_with_one_svg_per_card(client, auth_headers):
    response = client.post(
        "/api/reading/download",
        headers=auth_headers,
        json={
            FIELD_CATEGORY: CATEGORY_GENERAL,
            FIELD_CARDS: SAMPLE_CARDS,
        },
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"
    assert 'filename="lectura-fire-glass.zip"' in response.headers["content-disposition"]
    with ZipFile(BytesIO(response.content)) as archive:
        assert archive.namelist() == [
            f"carta-{index}-{card[FIELD_POSITION].lower().replace(' ', '-')}.svg"
            for index, card in enumerate(SAMPLE_CARDS, start=1)
        ]
        assert all(archive.read(name).startswith(b"<svg ") for name in archive.namelist())
