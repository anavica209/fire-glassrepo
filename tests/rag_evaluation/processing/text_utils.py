import re
import unicodedata

from ..constants.constants import MAJOR_ARCANA, MINOR_CARD_PATTERN

def normalize_text(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(
        character
        for character in decomposed
        if not unicodedata.combining(character)
    )


def parse_keywords(raw_keywords: str) -> tuple[str, ...]:
    return tuple(
        keyword.strip()
        for keyword in re.split(r"[,;]", raw_keywords)
        if keyword.strip()
        and not normalize_text(keyword.strip()).startswith("n/a")
        and normalize_text(keyword.strip()) != "na"
    )


def keyword_coverage(
    expected_keywords: tuple[str, ...], answer: str
) -> tuple[list[str], float | None]:
    if not expected_keywords:
        return [], None

    normalized_answer = normalize_text(answer)
    covered = [
        keyword
        for keyword in expected_keywords
        if re.search(
            rf"(?<!\w){re.escape(normalize_text(keyword))}(?!\w)",
            normalized_answer,
        )
    ]
    return covered, len(covered) / len(expected_keywords) * 100


def extract_pages(passage: str) -> list[int]:
    return [
        int(page)
        for page in re.findall(r"\[\s*p[aá]gina\s+(\d+)\s*\]", passage, re.IGNORECASE)
    ]


def mentioned_cards(text: str) -> set[str]:
    normalized = normalize_text(text)
    cards = {
        normalize_text(card)
        for card in MAJOR_ARCANA
        if re.search(rf"(?<!\w){re.escape(normalize_text(card))}(?!\w)", normalized)
    }
    cards.update(MINOR_CARD_PATTERN.findall(normalized))
    return cards


def invented_cards(question: str, answer: str) -> list[str]:
    question_cards = mentioned_cards(question)
    answer_cards = mentioned_cards(answer)
    return sorted(answer_cards - question_cards)
