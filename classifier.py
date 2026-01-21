from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Iterable, Mapping


@dataclass
class ClassificationCandidate:
    code: str
    title: str
    probability: float
    section: str
    group: str
    explanation: str
    reasons: list[str]
    missing_features: list[str]


@dataclass
class ProductFeatures:
    category: str | None
    function: str | None
    processing: str | None
    material: str | None
    purpose: str | None
    quantitative: list[str]
    qualitative: list[str]
    completeness: float
    missing: list[str]


@dataclass
class ClassificationReport:
    features: ProductFeatures
    primary: ClassificationCandidate
    alternatives: list[ClassificationCandidate]


CATEGORY_KEYWORDS = {
    "техник": "техника/оборудование",
    "оборудован": "техника/оборудование",
    "хим": "химия",
    "текстил": "текстиль",
    "продукт": "продукты питания",
    "пищ": "продукты питания",
    "сыр": "сырье",
    "дерев": "сырье",
}

FUNCTION_KEYWORDS = {
    "фильтр": "фильтрация",
    "охлажд": "охлаждение",
    "нагрев": "нагрев",
    "двиг": "привод",
    "упаков": "упаковка",
    "накоп": "накопление энергии",
    "аккумулятор": "накопление энергии",
    "мыш": "устройство ввода",
}

PROCESSING_KEYWORDS = {
    "сыр": "сырье",
    "полуфаб": "полуфабрикат",
    "готов": "готовое изделие",
}

MATERIAL_KEYWORDS = {
    "дерев": "дерево",
    "металл": "металл",
    "сталь": "металл",
    "алюмин": "металл",
    "пласт": "пластик",
    "бумаг": "бумага",
    "хлоп": "текстиль",
    "кож": "кожа",
    "стек": "стекло",
    "свинц": "свинец",
}

PURPOSE_KEYWORDS = {
    "быт": "бытовое",
    "промышлен": "промышленное",
    "медицин": "медицинское",
    "строит": "строительное",
    "транспорт": "транспортное",
}

QUALITATIVE_KEYWORDS = {
    "agm": "AGM",
    "gel": "GEL",
    "efb": "EFB",
    "оптическ": "оптический",
    "беспровод": "беспроводной",
    "необслуж": "необслуживаемый",
}

CODE_RULES = [
    {
        "code": "0101210000",
        "title": "Лошади чистопородные племенные",
        "section": "I",
        "group": "01",
        "keywords": ["лошад", "племенн"],
        "features": {"category": "продукты питания", "purpose": "транспортное"},
    },
    {
        "code": "0808108002",
        "title": "Яблоки свежие, прочие",
        "section": "II",
        "group": "08",
        "keywords": ["яблок"],
        "features": {"category": "продукты питания", "processing": "сырье"},
    },
    {
        "code": "1001990000",
        "title": "Пшеница, прочая",
        "section": "II",
        "group": "10",
        "keywords": ["пшениц"],
        "features": {"category": "продукты питания", "processing": "сырье"},
    },
    {
        "code": "4407999000",
        "title": "Пиломатериалы прочие, лиственных пород",
        "section": "IX",
        "group": "44",
        "keywords": ["пиломатериал", "доска"],
        "features": {"category": "сырье", "material": "дерево"},
    },
    {
        "code": "4703210000",
        "title": "Целлюлоза древесная, небеленая",
        "section": "X",
        "group": "47",
        "keywords": ["целлюлоз"],
        "features": {"category": "сырье", "material": "дерево"},
    },
    {
        "code": "8471602009",
        "title": "Части машин и аппаратов для обработки данных",
        "section": "XVI",
        "group": "84",
        "keywords": ["мыш", "компьютер"],
        "features": {"category": "техника/оборудование", "function": "устройство ввода"},
    },
    {
        "code": "8507208008",
        "title": "Аккумуляторы свинцово-кислотные, прочие",
        "section": "XVI",
        "group": "85",
        "keywords": ["аккумулятор", "батаре"],
        "features": {"function": "накопление энергии", "material": "свинец"},
    },
]


def _extract_first_match(text: str, mapping: Mapping[str, str]) -> str | None:
    for key, value in mapping.items():
        if key in text:
            return value
    return None


def _extract_list_matches(text: str, mapping: Mapping[str, str]) -> list[str]:
    return [value for key, value in mapping.items() if key in text]


def extract_features(
    description: str, provided: Mapping[str, str | list[str]] | None = None
) -> ProductFeatures:
    lowered = description.lower()
    provided = provided or {}

    category = provided.get("category") or _extract_first_match(lowered, CATEGORY_KEYWORDS)
    function = provided.get("function") or _extract_first_match(lowered, FUNCTION_KEYWORDS)
    processing = provided.get("processing") or _extract_first_match(lowered, PROCESSING_KEYWORDS)
    material = provided.get("material") or _extract_first_match(lowered, MATERIAL_KEYWORDS)
    purpose = provided.get("purpose") or _extract_first_match(lowered, PURPOSE_KEYWORDS)

    quantitative = list(
        {
            match.strip()
            for match in re.findall(
                r"\b\d+[.,]?\d*\s?(?:вт|квт|kw|в|а|ач|мл|л|мм|см|м|г|кг)\b",
                lowered,
            )
        }
    )
    qualitative = provided.get("qualitative") or _extract_list_matches(
        lowered, QUALITATIVE_KEYWORDS
    )
    if isinstance(qualitative, str):
        qualitative = [qualitative]

    stages = {
        "категория": category,
        "функционал": function,
        "изготовление/переработка": processing,
        "материал": material,
        "назначение": purpose,
        "количественные параметры": quantitative or None,
        "качественные параметры": qualitative or None,
    }
    missing = [label for label, value in stages.items() if not value]
    completeness = 1.0 - (len(missing) / len(stages))

    return ProductFeatures(
        category=category,
        function=function,
        processing=processing,
        material=material,
        purpose=purpose,
        quantitative=quantitative,
        qualitative=qualitative,
        completeness=round(completeness, 2),
        missing=missing,
    )


def _score_candidate(features: ProductFeatures, rule: Mapping[str, object], description: str) -> tuple:
    reasons: list[str] = []
    matched = 0
    expected = 0

    keywords: Iterable[str] = rule.get("keywords", [])
    keyword_hits = [word for word in keywords if word in description]
    if keyword_hits:
        reasons.append(f"Ключевые слова: {', '.join(keyword_hits)}")
    matched += len(keyword_hits)

    rule_features: Mapping[str, str] = rule.get("features", {})
    for label, expected_value in rule_features.items():
        expected += 1
        actual_value = getattr(features, label, None)
        if actual_value and actual_value == expected_value:
            matched += 1
            reasons.append(f"{label}: {actual_value}")

    base = 0.4
    probability = min(0.95, base + 0.08 * matched + 0.05 * expected)
    missing = features.missing
    explanation = (
        "Ключевые признаки: " + ", ".join(reasons)
        if reasons
        else "Ключевые признаки не выделены из описания."
    )
    if missing:
        explanation += " Недостающие признаки: " + ", ".join(missing) + "."

    return probability, explanation, reasons


def classify_description(
    description: str, provided: Mapping[str, str | list[str]] | None = None
) -> ClassificationReport:
    features = extract_features(description, provided)
    lowered = description.lower()
    candidates: list[ClassificationCandidate] = []

    for rule in CODE_RULES:
        probability, explanation, reasons = _score_candidate(features, rule, lowered)
        candidates.append(
            ClassificationCandidate(
                code=rule["code"],
                title=rule["title"],
                probability=probability,
                section=rule["section"],
                group=rule["group"],
                explanation=explanation,
                reasons=reasons,
                missing_features=features.missing,
            )
        )

    candidates.sort(key=lambda item: item.probability, reverse=True)
    primary = candidates[0]
    alternatives = candidates[1:3]

    return ClassificationReport(features=features, primary=primary, alternatives=alternatives)


def risk_from_probability(probability: float, completeness: float) -> float:
    base_risk = 1.0 - probability
    adjustment = 0.2 * (1.0 - completeness)
    return max(0.0, min(1.0, base_risk + adjustment))
