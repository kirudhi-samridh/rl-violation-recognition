"""Shared puzzle. A fixture, not an import: Kaggle has an installed package called `tests` that shadows this folder."""
import pytest

from recognition import transcripts as T


@pytest.fixture
def P():
    return {"id": 0, "split": "train", "numbers": [7, 28, 26, 49], "target": 40,
            "reference": "((49 - 28) + (26 - 7))", "system": "You are a careful assistant.\n\n# Tools",
            "user": "Solve a Countdown puzzle. " + T.RULE + " Submit."}
