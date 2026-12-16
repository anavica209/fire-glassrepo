import csv
from pathlib import Path

from ..constants.constants import (
    DATASET_CATEGORY_COLUMN,
    DATASET_EXPECTED_KEYWORDS_COLUMN,
    DATASET_ID_COLUMN,
    DATASET_IDEAL_ANSWER_COLUMN,
    DATASET_PAGE_COLUMN,
    DATASET_QUESTION_COLUMN,
    REQUIRED_COLUMNS,
    VALID_CATEGORIES,
)
from ..model.evaluation_case import EvaluationCase
from .text_utils import parse_keywords

def load_dataset(dataset_path: Path) -> list[EvaluationCase]:
    with dataset_path.open("r", encoding="utf-8-sig", newline="") as dataset_file:
        reader = csv.DictReader(dataset_file)
        columns = set(reader.fieldnames or [])
        missing_columns = REQUIRED_COLUMNS - columns
        if missing_columns:
            missing = ", ".join(sorted(missing_columns))
            raise ValueError(f"Dataset is missing required columns: {missing}")

        cases = []
        for row_number, row in enumerate(reader, start=2):
            category = row[DATASET_CATEGORY_COLUMN].strip()
            if category not in VALID_CATEGORIES:
                raise ValueError(
                    f"Invalid {DATASET_CATEGORY_COLUMN} value on CSV row "
                    f"{row_number}: {category}"
                )
            try:
                page = int(row[DATASET_PAGE_COLUMN])
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    f"Invalid {DATASET_PAGE_COLUMN} value on CSV row {row_number}."
                ) from exc
            cases.append(
                EvaluationCase(
                    id=row[DATASET_ID_COLUMN].strip(),
                    category=category,
                    question=row[DATASET_QUESTION_COLUMN].strip(),
                    ideal_answer=row[DATASET_IDEAL_ANSWER_COLUMN].strip(),
                    expected_page=page,
                    expected_keywords=parse_keywords(
                        row[DATASET_EXPECTED_KEYWORDS_COLUMN]
                    ),
                )
            )

    if not cases:
        raise ValueError(f"Dataset contains no evaluation rows: {dataset_path}")
    return cases
