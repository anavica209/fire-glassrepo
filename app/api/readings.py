"""Readings module logic"""
import secrets
import textwrap
from html import escape
from io import BytesIO
from string import Template
from typing import Annotated
from zipfile import ZIP_DEFLATED, ZipFile

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse, Response

from app.core.constants import (
    FIELD_CARDS,
    FIELD_CATEGORY,
    FIELD_CATEGORY_FOCUS,
    FIELD_CATEGORY_LABEL,
    FIELD_INTERPRETATION,
    FIELD_KEYWORDS,
    FIELD_NAME,
    FIELD_POSITION,
    FIELD_POSITION_LABEL,
    FIELD_QUESTION,
    FIELD_SPREAD,
    FIELD_SPREAD_LABEL,
    READING_COPY,
)
from app.domain.cards import CARDS, MAJOR_ARCANA, ReadingCard
from app.domain.categories import CATEGORIES, CategoryKey
from app.domain.core import (
    DownloadReadingRequest,
    ReadingRequest,
    require_user,
)
from app.domain.spreads import get_spread

router = APIRouter()

ROMAN_NUMERALS = ("I", "II", "III")

_CARD_IMAGE_TEMPLATE = Template(
    """<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="1600" viewBox="0 0 1200 1600" role="img" aria-labelledby="title">
  <title id="title">$title</title>
  <defs>
    <linearGradient id="card" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#1d2c37"/>
      <stop offset="1" stop-color="#0a1520"/>
    </linearGradient>
    <radialGradient id="glow">
      <stop stop-color="#ae7b42" stop-opacity=".3"/>
      <stop offset="1" stop-color="#ae7b42" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <rect width="1200" height="1600" fill="#0b131b"/>
  <rect x="34" y="34" width="1132" height="1532" rx="8" fill="none" stroke="#30414c"/>
  <text x="84" y="94" fill="#f0d7ae" font-family="Georgia,serif" font-size="29" letter-spacing="5">$svg_brand</text>
  <text x="1116" y="94" fill="#8d99a9" font-family="Arial,sans-serif" font-size="21" letter-spacing="3" text-anchor="end">$svg_header</text>
  <path d="M 100 680 V 310 Q 100 150 260 150 H 940 Q 1100 150 1100 310 V 680 Z" fill="url(#card)" stroke="#ae7b42" stroke-opacity=".8" stroke-width="2"/>
  <path d="M 122 658 V 310 Q 122 172 260 172 H 940 Q 1078 172 1078 310 V 658 Z" fill="url(#glow)" stroke="#c1ced6" stroke-opacity=".2"/>
  <text x="600" y="238" fill="#cfbe9f" font-family="Georgia,serif" font-size="30" text-anchor="middle">$roman_numeral</text>
  <text x="600" y="416" fill="#e1a95e" font-family="Georgia,serif" font-size="103" text-anchor="middle">✳</text>
  <text x="600" y="500" fill="#8d99a9" font-family="Arial,sans-serif" font-size="23" letter-spacing="5" text-anchor="middle">$position</text>
  $card_name_text
  <text x="84" y="770" fill="#9db8c6" font-family="Arial,sans-serif" font-size="22" letter-spacing="3">$position_label</text>
  <text x="84" y="830" fill="#f0d7ae" font-family="Georgia,serif" font-size="37">$svg_interpretation</text>
  $interpretation_text
  <text x="84" y="1098" fill="#cfbe9f" font-family="Arial,sans-serif" font-size="21" letter-spacing="3">$svg_keywords</text>
  $keywords_text
  <text x="84" y="1230" fill="#cfbe9f" font-family="Arial,sans-serif" font-size="21" letter-spacing="3">$svg_focus</text>
  $category_focus_text
  <text x="600" y="1510" fill="#7e8d98" font-family="Georgia,serif" font-size="23" font-style="italic" text-anchor="middle">$svg_footer</text>
</svg>"""
)


def _svg_text(
    text: str,
    x: int,
    y: int,
    max_characters: int,
    font_size: int,
    line_height: int,
    color: str,
    *,
    text_anchor: str = "start",
) -> str:
    lines = textwrap.wrap(text, width=max_characters) or [""]
    spans = "".join(
        f'<tspan x="{x}" dy="{0 if index == 0 else line_height}">'
        f'{escape(line)}{" " if index < len(lines) - 1 else ""}</tspan>'
        for index, line in enumerate(lines)
    )
    return (
        f'<text xml:space="preserve" x="{x}" y="{y}" fill="{color}" font-size="{font_size}" '
        f'text-anchor="{text_anchor}">{spans}</text>'
    )


def build_card_image(
    card: ReadingCard,
    index: int,
    category: CategoryKey,
    spread_position_label: str,
) -> str:
    card_content = CARDS[card.name]
    category_focus = CATEGORIES[category].focus
    card_name = escape(card.name)
    return _CARD_IMAGE_TEMPLATE.substitute(
        title=(
            f"{escape(card.position)}: {card_name}"
            f"{escape(READING_COPY['svg_title_suffix'])}"
        ),
        svg_brand=escape(READING_COPY["svg_brand"]),
        svg_header=escape(READING_COPY["svg_header"]),
        roman_numeral=ROMAN_NUMERALS[index],
        position=escape(card.position.upper()),
        svg_interpretation=escape(READING_COPY["svg_interpretation"]),
        card_name_text=_svg_text(card.name, 600, 570, 26, 45, 50, "#f0d7ae", text_anchor="middle"),
        position_label=escape(spread_position_label.upper()),
        svg_keywords=escape(READING_COPY["svg_keywords"]),
        svg_focus=escape(READING_COPY["svg_focus"]),
        svg_footer=escape(READING_COPY["svg_footer"]),
        interpretation_text=_svg_text(
            card_content.interpretation, 84, 894, 62, 30, 40, "#c4cbd0"
        ),
        keywords_text=_svg_text(
            " · ".join(card_content.keywords), 84, 1140, 62, 26, 34, "#d5bd98"
        ),
        category_focus_text=_svg_text(category_focus, 84, 1274, 62, 27, 38, "#d3b98e"),
    )


@router.post("/api/reading")
async def draw_reading(
    reading: ReadingRequest,
    _user: Annotated[dict[str, str], Depends(require_user)],
):
    spread = get_spread(reading.spread)
    cards = secrets.SystemRandom().sample(MAJOR_ARCANA, k=len(spread.positions))
    category = CATEGORIES[reading.category]
    return JSONResponse(
        {
            FIELD_CATEGORY: reading.category.value,
            FIELD_CATEGORY_LABEL: category.label,
            FIELD_CATEGORY_FOCUS: category.focus,
            FIELD_SPREAD: spread.key.value,
            FIELD_SPREAD_LABEL: spread.label,
            FIELD_QUESTION: reading.question.strip(),
            FIELD_CARDS: [
                {
                    FIELD_POSITION: position,
                    FIELD_POSITION_LABEL: spread.position_labels[position],
                    FIELD_NAME: card,
                    FIELD_KEYWORDS: CARDS[card].keywords,
                    FIELD_INTERPRETATION: CARDS[card].interpretation,
                }
                for position, card in zip(spread.positions, cards, strict=True)
            ]
        }
    )


@router.post("/api/reading/download")
async def download_reading_images(
    reading: DownloadReadingRequest,
    _user: Annotated[dict[str, str], Depends(require_user)],
):
    archive = BytesIO()
    spread = get_spread(reading.spread)
    with ZipFile(archive, "w", compression=ZIP_DEFLATED) as zip_file:
        for index, card in enumerate(reading.cards):
            position_slug = card.position.lower().replace(" ", "-")
            zip_file.writestr(
                f"carta-{index + 1}-{position_slug}.svg",
                build_card_image(
                    card,
                    index,
                    reading.category,
                    spread.position_labels[card.position],
                ),
            )
    return Response(
        content=archive.getvalue(),
        media_type="application/zip",
        headers={
            "Content-Disposition": READING_COPY["download_content_disposition"].format(
                filename=READING_COPY["download_filename"]
            )
        },
    )
