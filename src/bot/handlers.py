from __future__ import annotations

from typing import List

from tnved.classifier import classify, select_mode

MODE_PROMPT = (
    "Выберите режим классификации: Light (задает вопросы) или Expert (без вопросов)."
)


def _format_questions(missing: List[str]) -> str:
    questions = []
    if "категория" in missing:
        questions.append("К какой категории относится товар (электроника, металл, пищевые и т.д.)?")
    if "материал" in missing:
        questions.append("Из какого материала изготовлен товар?")
    if "назначение" in missing:
        questions.append("Какое основное назначение товара?")
    questions_text = "\n".join(f"- {item}" for item in questions)
    return (
        "Нужны уточнения для повышения точности:\n"
        f"{questions_text}"
    )


def handle_description(description: str, mode_choice: str) -> str:
    mode = select_mode(mode_choice)
    result = classify(description, mode)

    if mode == "light" and result.missing_features:
        return (
            f"Режим: Light.\n"
            f"{_format_questions(result.missing_features)}"
        )

    alternatives_text = "\n".join(
        f"- {alt.code}: {alt.relevance_percent:.0f}% — {alt.explanation}"
        for alt in result.alternatives
    )
    features_text = ", ".join(
        f"{key}={value}"
        for key, value in result.key_features.items()
        if value
    ) or "нет явных признаков"

    return (
        f"Режим: {result.mode.capitalize()}.\n"
        f"Основной код: {result.main_code} ({result.main_relevance_percent:.0f}%).\n"
        f"Альтернативы:\n{alternatives_text}\n"
        f"Ключевые признаки: {features_text}.\n"
        f"Пояснение: {result.explanation}"
    )
