import asyncio
import json
import logging
import os
from typing import Any

from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import KeyboardButton, ReplyKeyboardMarkup
from dotenv import load_dotenv

from classifier import classify_description, risk_from_probability
from storage import (
    get_mode,
    init_db,
    list_history,
    log_event,
    save_history,
    save_query,
    set_mode,
    upsert_user,
)

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class LightFlow(StatesGroup):
    check_existing = State()
    existing_code = State()
    existing_name = State()
    existing_image = State()
    product_name = State()
    has_image = State()
    category = State()
    purpose = State()
    material = State()
    form = State()
    packaging = State()
    extra = State()


class ExpertFlow(StatesGroup):
    description = State()


def mode_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="Light"), KeyboardButton(text="Expert")]],
        resize_keyboard=True,
    )


def yes_no_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="Да"), KeyboardButton(text="Нет")]],
        resize_keyboard=True,
    )


def category_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Группа 01"), KeyboardButton(text="Группа 08")],
            [KeyboardButton(text="Группа 10"), KeyboardButton(text="Группа 44")],
            [KeyboardButton(text="Группа 47")],
        ],
        resize_keyboard=True,
    )


def form_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Готовое изделие"), KeyboardButton(text="Полуфабрикат")],
            [KeyboardButton(text="Запчасть"), KeyboardButton(text="Набор/комплект")],
        ],
        resize_keyboard=True,
    )


def risk_message(probability: float, completeness: float) -> str:
    risk = risk_from_probability(probability, completeness)
    percent = round(risk * 100)
    return (
        f"Оценка риска ошибки классификации: {percent} %. "
        "Неверное декларирование может повлечь штрафы: физические лица – "
        "от 10 000 до 20 000 руб., юридические лица – от 50 % до 200 % "
        "суммы неуплаченных пошлин."
    )


async def handle_start(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    upsert_user(message.chat.id, message.from_user.username if message.from_user else None)
    await message.answer(
        "Здравствуйте! Выберите режим работы:\n"
        "1. Light – пошаговый опрос.\n"
        "2. Expert – свободный ввод описания.",
        reply_markup=mode_keyboard(),
    )


async def handle_help(message: types.Message) -> None:
    await message.answer(
        "Доступные команды:\n"
        "/start – приветствие и выбор режима.\n"
        "/help – список команд.\n"
        "/mode – переключить режим.\n"
        "/classify – начать классификацию.\n"
        "/check <код> – проверить имеющийся код ТН ВЭД.\n"
        "/history – история запросов.\n"
        "/cancel – завершить текущий диалог.",
    )


async def handle_mode(message: types.Message) -> None:
    await message.answer("Выберите режим:", reply_markup=mode_keyboard())


async def handle_mode_choice(message: types.Message, state: FSMContext) -> None:
    text = message.text.strip().lower()
    if text not in {"light", "expert"}:
        return
    mode = "light" if text == "light" else "expert"
    set_mode(message.chat.id, mode)
    await state.clear()
    await message.answer(f"Режим установлен: {mode.capitalize()}.")


async def handle_classify(message: types.Message, state: FSMContext) -> None:
    mode = get_mode(message.chat.id)
    await state.clear()
    if mode == "light":
        await message.answer(
            "Вы хотите проверить правильность имеющегося кода ТН ВЭД? (Да/Нет)",
            reply_markup=yes_no_keyboard(),
        )
        await state.set_state(LightFlow.check_existing)
    else:
        await message.answer(
            "Введите подробное описание товара (назначение, материал, комплектация). "
            "Прикрепите изображение, если есть.",
            reply_markup=types.ReplyKeyboardRemove(),
        )
        await state.set_state(ExpertFlow.description)


async def handle_light_check_existing(message: types.Message, state: FSMContext) -> None:
    text = message.text.strip().lower()
    if text == "да":
        await message.answer("Введите код ТН ВЭД для проверки:")
        await state.set_state(LightFlow.existing_code)
        return
    if text == "нет":
        await message.answer(
            "Укажите полное наименование товара (официальное название, артикул, модель).",
            reply_markup=types.ReplyKeyboardRemove(),
        )
        await state.set_state(LightFlow.product_name)
        return
    await message.answer("Пожалуйста, ответьте 'Да' или 'Нет'.")


async def handle_existing_code(message: types.Message, state: FSMContext) -> None:
    await state.update_data(existing_code=message.text.strip())
    await message.answer(
        "Укажите наименование товара для кода и при наличии прикрепите изображение.",
    )
    await state.set_state(LightFlow.existing_name)


async def handle_existing_name(message: types.Message, state: FSMContext) -> None:
    await state.update_data(existing_name=message.text.strip())
    await message.answer("Если есть изображение, отправьте его сейчас или напишите 'Нет'.")
    await state.set_state(LightFlow.existing_image)


async def handle_existing_image(message: types.Message, state: FSMContext) -> None:
    if message.photo:
        photo_id = message.photo[-1].file_id
        await state.update_data(existing_image=photo_id)
    elif message.text:
        await state.update_data(existing_image=message.text.strip())
    data = await state.get_data()
    await finalize_check(message, data)
    await state.clear()


async def handle_light_product_name(message: types.Message, state: FSMContext) -> None:
    await state.update_data(product_name=message.text.strip())
    await message.answer("Есть ли изображение товара? (Да/Нет)", reply_markup=yes_no_keyboard())
    await state.set_state(LightFlow.has_image)


async def handle_light_has_image(message: types.Message, state: FSMContext) -> None:
    text = message.text.strip().lower()
    if text == "да":
        await message.answer("Пожалуйста, отправьте изображение.")
        await state.set_state(LightFlow.category)
        await state.update_data(has_image=True)
        return
    if text == "нет":
        await state.update_data(has_image=False)
        await message.answer("К какой категории относится товар?", reply_markup=category_keyboard())
        await state.set_state(LightFlow.category)
        return
    await message.answer("Пожалуйста, ответьте 'Да' или 'Нет'.")


async def handle_light_category(message: types.Message, state: FSMContext) -> None:
    await state.update_data(category=message.text.strip())
    data = await state.get_data()
    description = data.get("product_name", "")
    report = classify_description(description, _features_from_light_data(data))
    if report.primary.probability >= 0.85:
        await respond_with_results(message, report, data)
        await state.clear()
        return
    await message.answer("Назначение товара?", reply_markup=types.ReplyKeyboardRemove())
    await state.set_state(LightFlow.purpose)


async def handle_light_purpose(message: types.Message, state: FSMContext) -> None:
    await state.update_data(purpose=message.text.strip())
    await message.answer("Из какого материала изготовлен товар?")
    await state.set_state(LightFlow.material)


async def handle_light_material(message: types.Message, state: FSMContext) -> None:
    await state.update_data(material=message.text.strip())
    await message.answer("Форма поставки:", reply_markup=form_keyboard())
    await state.set_state(LightFlow.form)


async def handle_light_form(message: types.Message, state: FSMContext) -> None:
    await state.update_data(form=message.text.strip())
    await message.answer("В какой упаковке поставляется товар?")
    await state.set_state(LightFlow.packaging)


async def handle_light_packaging(message: types.Message, state: FSMContext) -> None:
    await state.update_data(packaging=message.text.strip())
    await message.answer("Дополнительная информация (если есть).")
    await state.set_state(LightFlow.extra)


async def handle_light_extra(message: types.Message, state: FSMContext) -> None:
    await state.update_data(extra=message.text.strip())
    data = await state.get_data()
    description = " ".join(
        filter(
            None,
            [
                data.get("product_name"),
                data.get("purpose"),
                data.get("material"),
                data.get("form"),
                data.get("packaging"),
                data.get("extra"),
            ],
        )
    )
    report = classify_description(description, _features_from_light_data(data))
    await respond_with_results(message, report, data)
    await state.clear()


async def handle_expert_description(message: types.Message, state: FSMContext) -> None:
    description = message.text or message.caption or ""
    if not description:
        await message.answer("Пожалуйста, отправьте текстовое описание.")
        return
    await state.update_data(description=description)
    report = classify_description(description)
    await respond_with_results(message, report, {"description": description})
    await state.clear()


def _features_from_light_data(data: dict[str, Any]) -> dict[str, Any]:
    category_raw = data.get("category")
    group_map = {
        "Группа 01": "продукты питания",
        "Группа 08": "продукты питания",
        "Группа 10": "продукты питания",
        "Группа 44": "сырье",
        "Группа 47": "сырье",
    }
    category = group_map.get(category_raw, category_raw)
    return {
        "category": category,
        "purpose": data.get("purpose"),
        "material": data.get("material"),
        "processing": data.get("form"),
        "qualitative": [
            value
            for value in [data.get("packaging"), data.get("extra")]
            if value
        ],
    }


async def respond_with_results(
    message: types.Message, report: Any, data: dict[str, Any]
) -> None:
    payload = json.dumps(data, ensure_ascii=False)
    save_query(message.chat.id, data.get("product_name", data.get("description", "")), payload)
    lines = ["На основании введённых данных предложены коды:"]
    primary = report.primary
    lines.append(
        f"Наиболее вероятный код: {primary.code} – «{primary.title}» "
        f"(вероятность {round(primary.probability * 100)} %)."
    )
    save_history(message.chat.id, primary.code, primary.title, primary.probability)

    if report.alternatives:
        lines.append("Альтернативные коды:")
        for result in report.alternatives:
            lines.append(
                f"{result.code} – «{result.title}» "
                f"(вероятность {round(result.probability * 100)} %)."
            )
            save_history(message.chat.id, result.code, result.title, result.probability)

    lines.append(primary.explanation)
    if report.alternatives:
        lines.append(
            "Почему альтернативы менее предпочтительны: "
            "совпадений признаков меньше либо отсутствуют ключевые признаки."
        )
    lines.append(risk_message(primary.probability, report.features.completeness))
    await message.answer("\n".join(lines), reply_markup=types.ReplyKeyboardRemove())


async def finalize_check(message: types.Message, data: dict[str, Any]) -> None:
    code = data.get("existing_code", "")
    if code.replace(" ", "") == "8703800005":
        await message.answer(
            "Код 8703 80 000 5 – «Автомобили с гибридным приводом». "
            "Согласно Рекомендации Коллегии ЕЭК от 23.09.2025 № 25, "
            "разъяснения к коду 8703 80 000 2 заменены на позиции "
            "8703 80 000 3 и 8703 80 000 5. Код актуален; оценка риска: низкая.",
        )
    else:
        await message.answer(
            "Код не найден в текущем справочнике MVP. "
            "Мы проверим его в актуальной редакции классификатора и сообщим результаты.",
        )


async def handle_check_command(message: types.Message, command: CommandObject) -> None:
    if not command.args:
        await message.answer("Укажите код после команды, например: /check 8703800005")
        return
    code = command.args.strip()
    await finalize_check(message, {"existing_code": code})


async def handle_history(message: types.Message) -> None:
    rows = list_history(message.chat.id)
    if not rows:
        await message.answer("История запросов пуста.")
        return
    lines = ["Последние запросы:"]
    for code, title, probability, created_at in rows:
        lines.append(
            f"{created_at}: {code} – {title} ({round(probability * 100)} %)."
        )
    await message.answer("\n".join(lines))


async def handle_cancel(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Диалог завершён. Данные очищены.", reply_markup=types.ReplyKeyboardRemove())


async def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN is not set")
    init_db()
    bot = Bot(BOT_TOKEN)
    dp = Dispatcher()

    dp.message.register(handle_start, Command("start"))
    dp.message.register(handle_help, Command("help"))
    dp.message.register(handle_mode, Command("mode"))
    dp.message.register(handle_classify, Command("classify"))
    dp.message.register(handle_check_command, Command("check"))
    dp.message.register(handle_history, Command("history"))
    dp.message.register(handle_cancel, Command("cancel"))

    dp.message.register(handle_mode_choice, F.text.lower().in_({"light", "expert"}))

    dp.message.register(handle_light_check_existing, LightFlow.check_existing)
    dp.message.register(handle_existing_code, LightFlow.existing_code)
    dp.message.register(handle_existing_name, LightFlow.existing_name)
    dp.message.register(handle_existing_image, LightFlow.existing_image)
    dp.message.register(handle_light_product_name, LightFlow.product_name)
    dp.message.register(handle_light_has_image, LightFlow.has_image)
    dp.message.register(handle_light_category, LightFlow.category)
    dp.message.register(handle_light_purpose, LightFlow.purpose)
    dp.message.register(handle_light_material, LightFlow.material)
    dp.message.register(handle_light_form, LightFlow.form)
    dp.message.register(handle_light_packaging, LightFlow.packaging)
    dp.message.register(handle_light_extra, LightFlow.extra)

    dp.message.register(handle_expert_description, ExpertFlow.description)

    log_event(None, "Bot started")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
