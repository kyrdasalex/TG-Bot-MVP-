from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

from .schema import AlternativeCode, ClassificationResult

CRITICAL_FEATURES = ("category", "material", "purpose")


@dataclass(frozen=True)
class FeatureExtraction:
    category: str
    functionality: str
    manufacturing: str
    material: str
    purpose: str
    quantitative_params: str
    qualitative_params: str

    def as_dict(self) -> Dict[str, str]:
        return {
            "category": self.category,
            "functionality": self.functionality,
            "manufacturing": self.manufacturing,
            "material": self.material,
            "purpose": self.purpose,
            "quantitative_params": self.quantitative_params,
            "qualitative_params": self.qualitative_params,
        }


def _normalize(text: str) -> str:
    return " ".join(text.lower().strip().split())


def _find_keyword(text: str, keywords: Dict[str, List[str]]) -> str:
    for value, options in keywords.items():
        if any(option in text for option in options):
            return value
    return ""


def select_mode(mode: str) -> str:
    normalized = (mode or "").strip().lower()
    if normalized in {"light", "lite", "легкий", "лёгкий"}:
        return "light"
    if normalized in {"expert", "эксперт"}:
        return "expert"
    return "light"


def extract_features(description: str) -> FeatureExtraction:
    text = _normalize(description)
    category = _find_keyword(
        text,
        {
            "electronics": ["электр", "электрон", "chip", "плата", "sensor"],
            "textile": ["ткан", "текстил", "хлопок", "лен"],
            "plastic": ["пластик", "полимер", "polymer", "полиэт"],
            "metal": ["металл", "сталь", "алюминий", "желез"],
            "food": ["пищ", "еда", "сыр", "мяс", "сахар"],
        },
    )
    functionality = _find_keyword(
        text,
        {
            "measurement": ["датчик", "измер", "sensor"],
            "storage": ["хранен", "контейнер", "box"],
            "processing": ["обработк", "фильтр", "очист"],
            "display": ["экран", "display", "монитор"],
        },
    )
    manufacturing = _find_keyword(
        text,
        {
            "assembled": ["сбор", "assembled", "комплект"],
            "processed": ["обработ", "переработ", "шлиф"],
            "raw": ["сырь", "raw"],
        },
    )
    material = _find_keyword(
        text,
        {
            "plastic": ["пластик", "полимер", "polymer", "полиэт"],
            "metal": ["металл", "сталь", "алюминий", "желез"],
            "textile": ["ткан", "текстил", "хлопок", "лен"],
            "glass": ["стекл", "glass"],
            "wood": ["дерев", "wood"],
        },
    )
    purpose = _find_keyword(
        text,
        {
            "industrial": ["промышлен", "станок", "завод"],
            "consumer": ["быт", "дом", "consumer"],
            "medical": ["мед", "апт", "clinic"],
            "construction": ["строит", "construction"],
        },
    )
    quantitative_params = _find_keyword(
        text,
        {
            "dimensions": ["мм", "см", "м ", "размер", "диаметр"],
            "weight": ["кг", "г ", "вес"],
            "volume": ["литр", "л ", "объем"],
        },
    )
    qualitative_params = _find_keyword(
        text,
        {
            "high_precision": ["точн", "high-precision", "precise"],
            "heat_resistant": ["термо", "heat", "жаропр"],
            "eco": ["эко", "bio", "organic"],
        },
    )

    return FeatureExtraction(
        category=category,
        functionality=functionality,
        manufacturing=manufacturing,
        material=material,
        purpose=purpose,
        quantitative_params=quantitative_params,
        qualitative_params=qualitative_params,
    )


def _missing_critical(features: FeatureExtraction) -> List[str]:
    missing = []
    if not features.category:
        missing.append("категория")
    if not features.material:
        missing.append("материал")
    if not features.purpose:
        missing.append("назначение")
    return missing


def _score_relevance(features: FeatureExtraction) -> float:
    score = 60.0
    for name in CRITICAL_FEATURES:
        if getattr(features, name):
            score += 10.0
    if features.functionality:
        score += 5.0
    if features.manufacturing:
        score += 5.0
    if features.quantitative_params or features.qualitative_params:
        score += 5.0
    return min(score, 95.0)


def _select_code(features: FeatureExtraction) -> Tuple[str, str]:
    if features.category == "electronics":
        if features.functionality == "measurement":
            return "9031", "Электронные измерительные приборы."
        return "8543", "Электронные аппараты, не включенные в другие группы."
    if features.material == "plastic":
        return "3926", "Изделия из пластмасс общего назначения."
    if features.material == "metal":
        return "7326", "Прочие изделия из черных металлов."
    if features.category == "textile":
        return "6307", "Готовые текстильные изделия."
    if features.category == "food":
        return "2106", "Пищевые продукты прочие."
    return "9999", "Требуется ручная проверка, категория не определена."


def _select_alternatives(features: FeatureExtraction, main_code: str) -> List[AlternativeCode]:
    alternatives = []
    if main_code != "3926" and features.material == "plastic":
        alternatives.append(
            AlternativeCode(
                code="3917",
                relevance_percent=42.0,
                explanation="Вариант для изделий из пластмасс с упором на трубки/профили.",
            )
        )
    if main_code != "9031" and features.functionality == "measurement":
        alternatives.append(
            AlternativeCode(
                code="9027",
                relevance_percent=38.0,
                explanation="Аналитические/измерительные приборы, близкие по назначению.",
            )
        )
    if not alternatives:
        alternatives.append(
            AlternativeCode(
                code="0000",
                relevance_percent=30.0,
                explanation="Требуется дополнительная детализация для альтернатив.",
            )
        )
    return alternatives


def classify(description: str, mode: str) -> ClassificationResult:
    selected_mode = select_mode(mode)
    features = extract_features(description)
    missing = _missing_critical(features)

    main_code, main_explanation = _select_code(features)
    relevance = _score_relevance(features)
    alternatives = _select_alternatives(features, main_code)

    explanation_parts = [
        "Пайплайн: категория → функционал → изготовление/переработка → материал → назначение → параметры.",
        f"Определено: {', '.join(f'{k}={v}' for k, v in features.as_dict().items() if v) or 'нет явных признаков'}.",
        main_explanation,
    ]
    if missing:
        explanation_parts.append(
            "Недостаточно критичных признаков: " + ", ".join(missing) + "."
        )

    return ClassificationResult(
        mode=selected_mode,
        main_code=main_code,
        main_relevance_percent=relevance,
        alternatives=alternatives,
        explanation=" ".join(explanation_parts),
        key_features=features.as_dict(),
        missing_features=missing,
    )
