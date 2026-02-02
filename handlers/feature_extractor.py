from __future__ import annotations

import re
from typing import Dict, List, Optional

from models.user_state import FeatureExtraction, PendingQuestion

CATEGORY_KEYWORDS = {
    "обув": "обувь",
    "текстил": "текстиль",
    "мебел": "мебель",
    "пластик": "пластмассы",
    "электрон": "электроника",
}

FUNCTIONALITY_KEYWORDS = {
    "одежд": "одежда",
    "упаков": "упаковка",
    "строит": "строительство",
    "транспорт": "транспортировка",
    "медицин": "медицинское изделие",
}

MANUFACTURING_KEYWORDS = {
    "лить": "литье",
    "шить": "шитье",
    "сборк": "сборка",
    "переработ": "переработка",
    "изготов": "изготовление",
}

MATERIAL_KEYWORDS = {
    "кож": "кожа",
    "полиэстер": "полиэстер",
    "хлоп": "хлопок",
    "сталь": "сталь",
    "алюмин": "алюминий",
    "дерев": "дерево",
}

PURPOSE_KEYWORDS = {
    "дет": "для детей",
    "промышлен": "промышленное",
    "быт": "бытовое",
    "медицин": "медицинское",
}

QUALITY_KEYWORDS = {
    "нов": "новый",
    "б/у": "бывший в употреблении",
    "премиум": "премиальное качество",
}

CRITICAL_KEYS = ["category", "material", "purpose"]

QUESTION_MAP = {
    "category": "Уточните категорию товара (например, одежда, обувь, мебель).",
    "functionality": "Какова основная функция/функционал товара?",
    "manufacturing": "Как изготовлен товар (литье, шитье, сборка и т.д.)?",
    "material": "Из какого основного материала изготовлен товар?",
    "purpose": "Каково основное назначение товара?",
    "parameters": "Есть ли количественные/качественные параметры (размер, масса, качество)?",
}


def _find_by_keywords(text: str, mapping: Dict[str, str]) -> Optional[str]:
    for key, value in mapping.items():
        if key in text:
            return value
    return None


def _extract_parameters(text: str) -> Dict[str, str]:
    parameters: Dict[str, str] = {}
    numbers = re.findall(r"\b\d+[\.,]?\d*\s*(кг|г|м|см|мм|л|шт)?\b", text)
    if numbers:
        parameters["количество"] = ", ".join([n.strip() for n in numbers])

    for key, value in QUALITY_KEYWORDS.items():
        if key in text:
            parameters["качество"] = value
            break

    return parameters


def extract_features(text: str, features: FeatureExtraction) -> FeatureExtraction:
    lower_text = text.lower()
    if not features.category:
        features.category = _find_by_keywords(lower_text, CATEGORY_KEYWORDS)
    if not features.functionality:
        features.functionality = _find_by_keywords(lower_text, FUNCTIONALITY_KEYWORDS)
    if not features.manufacturing:
        features.manufacturing = _find_by_keywords(lower_text, MANUFACTURING_KEYWORDS)
    if not features.material:
        features.material = _find_by_keywords(lower_text, MATERIAL_KEYWORDS)
    if not features.purpose:
        features.purpose = _find_by_keywords(lower_text, PURPOSE_KEYWORDS)

    extracted_parameters = _extract_parameters(lower_text)
    for key, value in extracted_parameters.items():
        features.parameters.setdefault(key, value)

    features.input_text = text
    return features


def build_missing_questions(features: FeatureExtraction) -> List[PendingQuestion]:
    questions: List[PendingQuestion] = []
    for key in [
        "category",
        "functionality",
        "manufacturing",
        "material",
        "purpose",
        "parameters",
    ]:
        if key == "parameters" and features.parameters:
            continue
        if getattr(features, key, None) is None:
            questions.append(
                PendingQuestion(
                    key=key,
                    prompt=QUESTION_MAP[key],
                    is_critical=key in CRITICAL_KEYS,
                )
            )
    return questions
