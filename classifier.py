from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass
class ClassificationResult:
    code: str
    title: str
    probability: float
    section: str
    group: str


SAMPLE_CODES = [
    ClassificationResult(
        code="0101210000",
        title="Лошади чистопородные племенные",
        probability=0.82,
        section="I",
        group="01",
    ),
    ClassificationResult(
        code="0808108002",
        title="Яблоки свежие, прочие",
        probability=0.78,
        section="II",
        group="08",
    ),
    ClassificationResult(
        code="1001990000",
        title="Пшеница, прочая",
        probability=0.74,
        section="II",
        group="10",
    ),
    ClassificationResult(
        code="4407999000",
        title="Пиломатериалы прочие, лиственных пород",
        probability=0.7,
        section="IX",
        group="44",
    ),
    ClassificationResult(
        code="4703210000",
        title="Целлюлоза древесная, небеленая",
        probability=0.68,
        section="X",
        group="47",
    ),
]


KEYWORDS = {
    "мыш": "8471602009",
    "аккумулятор": "8507208008",
    "яблок": "0808108002",
    "пшениц": "1001990000",
    "целлюлоз": "4703210000",
    "пиломатериал": "4407999000",
    "лошад": "0101210000",
}


def classify_description(description: str) -> Iterable[ClassificationResult]:
    lowered = description.lower()
    for key, code in KEYWORDS.items():
        if key in lowered:
            for item in SAMPLE_CODES:
                if item.code == code:
                    return [item]
    return SAMPLE_CODES[:3]


def risk_from_probability(probability: float, completeness: float) -> float:
    base_risk = 1.0 - probability
    adjustment = 0.2 * (1.0 - completeness)
    return max(0.0, min(1.0, base_risk + adjustment))
