from __future__ import annotations

from handlers.message_handler import handle_message
from models.user_state import UserState


def main() -> None:
    store: dict[str, UserState] = {}
    user_id = "local-user"
    print("Запуск локального режима. Для выхода напишите 'exit'.")
    while True:
        message = input("Вы: ").strip()
        if message.lower() in {"exit", "quit"}:
            print("Бот: До свидания!")
            break
        reply = handle_message(user_id, message, store)
        print(f"Бот: {reply}")


if __name__ == "__main__":
    main()
