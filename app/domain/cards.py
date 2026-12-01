"""Card catalog and card-related request models."""

from enum import Enum
from typing import NamedTuple

from pydantic import BaseModel, Field, model_validator

from app.core.constants import (
    FIELD_NAME,
    FIELD_POSITION,
    POSITION_ADVICE,
    POSITION_AVOID,
    POSITION_CURRENT_SITUATION,
    POSITION_DO,
    POSITION_FUTURE,
    POSITION_OBSTACLE,
    POSITION_OPTION_A,
    POSITION_OPTION_B,
    POSITION_PAST,
    POSITION_PRESENT,
    POSITION_SITUATION,
    READING_COPY,
)
from app.core.constants import CARD_TEXT


class CardPosition(str, Enum):
    PAST = POSITION_PAST
    PRESENT = POSITION_PRESENT
    FUTURE = POSITION_FUTURE
    DO = POSITION_DO
    AVOID = POSITION_AVOID
    CURRENT_SITUATION = POSITION_CURRENT_SITUATION
    OPTION_A = POSITION_OPTION_A
    OPTION_B = POSITION_OPTION_B
    SITUATION = POSITION_SITUATION
    OBSTACLE = POSITION_OBSTACLE
    ADVICE = POSITION_ADVICE


class Card(NamedTuple):
    name: str
    keywords: tuple[str, ...]
    interpretation: str


CARDS = {
    name: Card(name, keywords, interpretation)
    for name, (keywords, interpretation) in CARD_TEXT.items()
}
MAJOR_ARCANA = tuple(CARDS)


class ReadingCard(BaseModel):
    position: CardPosition = Field(alias=FIELD_POSITION)
    name: str = Field(alias=FIELD_NAME)

    @model_validator(mode="after")
    def validate_card_name(self):
        if self.name not in CARDS:
            raise ValueError(READING_COPY["unknown_card_error"])
        return self
