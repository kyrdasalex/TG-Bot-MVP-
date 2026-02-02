from __future__ import annotations

from dataclasses import dataclass
from typing import List

from models.user_state import FeatureExtraction


@dataclass
class AlternativeCode:
    code: str
    relevance: int
    reason: str


@dataclass
class ClassificationResult:
    main_code: AlternativeCode
    alternatives: List[AlternativeCode]
    key_features: List[str]


def _score(features: FeatureExtraction, category: str, material: str | None, purpose: str | None) -> int:
    score = 0
    if features.category == category:
        score += 40
    if material and features.material == material:
        score += 25
    if purpose and features.purpose == purpose:
        score += 20
    if features.functionality:
        score += 10
    if features.manufacturing:
        score += 5
    return min(score, 100)


def classify(features: FeatureExtraction) -> ClassificationResult:
    candidates: List[AlternativeCode] = []

    if features.category == "обувь":
        candidates.append(
            AlternativeCode(
                code="6403910000",
                relevance=_score(features, "обувь", "кожа", None),
                reason="Кожа в составе и категория обуви.",
            )
        )
        candidates.append(
            AlternativeCode(
                code="6402995000",
                relevance=_score(features, "обувь", None, None) - 10,
                reason="Обувь без указания кожи.",
            )
        )
    if features.category == "текстиль":
        candidates.append(
            AlternativeCode(
                code="6109100000",
                relevance=_score(features, "текстиль", "хлопок", None),
                reason="Текстильная продукция, возможно трикотаж.",
            )
        )
        candidates.append(
            AlternativeCode(
                code="6203423100",
                relevance=_score(features, "текстиль", None, None) - 5,
                reason="Текстильная одежда из прочих материалов.",
            )
        )
    if features.category == "мебель":
        candidates.append(
            AlternativeCode(
                code="9403601000",
                relevance=_score(features, "мебель", "дерево", None),
                reason="Деревянная мебель.",
            )
        )
        candidates.append(
            AlternativeCode(
                code="9403208000",
                relevance=_score(features, "мебель", "сталь", None) - 5,
                reason="Металлическая мебель.",
            )
        )
    if features.category == "пластмассы":
        candidates.append(
            AlternativeCode(
                code="3926909709",
                relevance=_score(features, "пластмассы", "полиэстер", None),
                reason="Изделия из пластмасс.",
            )
        )
    if not candidates:
        candidates.append(
            AlternativeCode(
                code="9999999999",
                relevance=_score(features, "прочее", None, None),
                reason="Недостаточно признаков для точной классификации.",
            )
        )

    candidates = [
        AlternativeCode(
            code=c.code,
            relevance=max(5, min(c.relevance, 100)),
            reason=c.reason,
        )
        for c in candidates
    ]
    candidates.sort(key=lambda c: c.relevance, reverse=True)

    main_code = candidates[0]
    alternatives = candidates[1:]
    key_features = [
        f"Категория: {features.category or 'не определена'}",
        f"Функционал: {features.functionality or 'не определен'}",
        f"Изготовление: {features.manufacturing or 'не определено'}",
        f"Материал: {features.material or 'не определен'}",
        f"Назначение: {features.purpose or 'не определено'}",
        f"Параметры: {features.parameters or 'не указаны'}",
    ]

    return ClassificationResult(
        main_code=main_code,
        alternatives=alternatives,
        key_features=key_features,
    )
