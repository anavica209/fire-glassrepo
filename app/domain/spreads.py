"""Polymorphic tarot spread definitions."""

from abc import ABC, abstractmethod
from enum import Enum

from app.core.constants import (
    POSITION_LABELS,
    SPREAD_ADVICE,
    SPREAD_DECISION,
    SPREAD_PAST_PRESENT_FUTURE,
    SPREAD_SITUATION_OBSTACLE_ADVICE,
    SPREAD_TEXT,
)
from app.domain.cards import CardPosition


class SpreadType(str, Enum):
    PAST_PRESENT_FUTURE = SPREAD_PAST_PRESENT_FUTURE
    ADVICE = SPREAD_ADVICE
    DECISION = SPREAD_DECISION
    SITUATION_OBSTACLE_ADVICE = SPREAD_SITUATION_OBSTACLE_ADVICE


class ReadingSpread(ABC):
    @property
    @abstractmethod
    def key(self) -> SpreadType:
        raise NotImplementedError

    @property
    @abstractmethod
    def label(self) -> str:
        raise NotImplementedError

    @property
    @abstractmethod
    def description(self) -> str:
        raise NotImplementedError

    @property
    @abstractmethod
    def positions(self) -> tuple[CardPosition, ...]:
        raise NotImplementedError

    @property
    def position_labels(self) -> dict[CardPosition, str]:
        return {
            position: POSITION_LABELS[position.value]
            for position in self.positions
        }


class PastPresentFutureSpread(ReadingSpread):
    key = SpreadType.PAST_PRESENT_FUTURE
    label, description = SPREAD_TEXT[key.value]
    positions = (
        CardPosition.PAST,
        CardPosition.PRESENT,
        CardPosition.FUTURE,
    )


class AdviceSpread(ReadingSpread):
    key = SpreadType.ADVICE
    label, description = SPREAD_TEXT[key.value]
    positions = (CardPosition.DO, CardPosition.AVOID)


class DecisionSpread(ReadingSpread):
    key = SpreadType.DECISION
    label, description = SPREAD_TEXT[key.value]
    positions = (
        CardPosition.CURRENT_SITUATION,
        CardPosition.OPTION_A,
        CardPosition.OPTION_B,
    )


class SituationObstacleAdviceSpread(ReadingSpread):
    key = SpreadType.SITUATION_OBSTACLE_ADVICE
    label, description = SPREAD_TEXT[key.value]
    positions = (
        CardPosition.SITUATION,
        CardPosition.OBSTACLE,
        CardPosition.ADVICE,
    )


SPREADS: dict[SpreadType, ReadingSpread] = {
    spread.key: spread
    for spread in (
        PastPresentFutureSpread(),
        AdviceSpread(),
        DecisionSpread(),
        SituationObstacleAdviceSpread(),
    )
}


def get_spread(spread_type: SpreadType) -> ReadingSpread:
    return SPREADS[spread_type]


def get_spread_options() -> tuple[ReadingSpread, ...]:
    return tuple(SPREADS.values())
