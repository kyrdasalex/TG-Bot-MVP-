from __future__ import annotations

from typing import Dict, List

from classification.tnved_classifier import classify
from handlers.feature_extractor import build_missing_questions, extract_features
from models.user_state import PendingQuestion, UserState

MODE_LIGHT = "Light"
MODE_EXPERT = "Expert"


def _detect_mode(text: str) -> str | None:
    lower_text = text.lower()
    if "light" in lower_text or "лайт" in lower_text:
        return MODE_LIGHT
    if "expert" in lower_text or "эксперт" in lower_text:
        return MODE_EXPERT
    return None


def _apply_answer(state: UserState, question: PendingQuestion, text: str) -> None:
    if question.key == "parameters":
        state.features.parameters["уточнение"] = text
    else:
        setattr(state.features, question.key, text)
    state.answers[question.key] = text


def _format_questions(questions: List[PendingQuestion]) -> str:
    if not questions:
        return ""
    prompts = [f"{idx + 1}. {question.prompt}" for idx, question in enumerate(questions)]
    return "\n".join(prompts)


def _format_classification(state: UserState) -> str:
    result = classify(state.features)
    alternatives = [
        f"- {alt.code} — {alt.relevance}% ({alt.reason})"
        for alt in result.alternatives
    ]
    if not alternatives:
        alternatives = ["- Нет альтернатив."]

    explanation_lines = [
        "Ключевые признаки:",
        *[f"- {feature}" for feature in result.key_features],
    ]

    if result.alternatives:
        explanation_lines.append("Причины отклонения альтернатив:")
        explanation_lines.extend(
            [
                f"- {alt.code}: {alt.reason} (релевантность {alt.relevance}%)"
                for alt in result.alternatives
            ]
        )

    response = [
        f"Основной код ТН ВЭД: {result.main_code.code} — {result.main_code.relevance}%",
        "Альтернативы:",
        *alternatives,
        "",
        *explanation_lines,
    ]
    return "\n".join(response)


def handle_message(user_id: str, text: str, store: Dict[str, UserState]) -> str:
    state = store.get(user_id)
    if not state:
        state = UserState(user_id=user_id)
        store[user_id] = state

    if state.mode is None:
        mode = _detect_mode(text)
        if mode:
            state.mode = mode
            return (
                f"Режим установлен: {mode}.\n"
                "Опишите товар для классификации по ТН ВЭД."
            )
        return (
            "Шаг 0: выберите режим работы (Light/Expert).\n"
            "Введите 'Light' для уточняющих вопросов или 'Expert' для режима без вопросов."
        )

    if state.mode == MODE_LIGHT and state.pending_questions:
        current_question = state.pending_questions[0]
        if "пропустить" in text.lower():
            state.skipped.append(current_question.key)
        else:
            _apply_answer(state, current_question, text)
        state.pending_questions.pop(0)
        if state.pending_questions:
            return (
                "Спасибо! Следующий уточняющий вопрос:\n"
                f"{state.pending_questions[0].prompt}"
            )
        return _format_classification(state)

    state.features = extract_features(text, state.features)

    if state.mode == MODE_LIGHT:
        questions = build_missing_questions(state.features)
        critical_questions = [q for q in questions if q.is_critical]
        if critical_questions:
            state.pending_questions = critical_questions
            return (
                "Нужны уточнения по критичным признакам:\n"
                f"{_format_questions(state.pending_questions)}\n"
                "Можно ответить или написать 'пропустить'."
            )

    return _format_classification(state)
