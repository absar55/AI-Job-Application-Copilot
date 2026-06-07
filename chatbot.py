"""Simple CLI chatbot wrapper for local testing."""

from __future__ import annotations

import logging
import sys

from dotenv import load_dotenv

from agent import chat
from config.settings import get_settings

logging.basicConfig(level=get_settings().log_level)
logger = logging.getLogger(__name__)


def main() -> None:
    load_dotenv()
    if not get_settings().api_key_set:
        print("Set GOOGLE_API_KEY in .env before running the chatbot.")
        sys.exit(1)

    print("Career Copilot CLI — type 'exit' to quit.")
    session_id: str | None = None
    user_id = "default"

    while True:
        try:
            user_input = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break
        if user_input.lower() in {"exit", "quit"}:
            print("Goodbye.")
            break
        if not user_input:
            continue
        try:
            reply, session_id, tools = chat(user_input, user_id=user_id, session_id=session_id)
            print(f"\nCopilot: {reply}")
            if tools:
                print(f"[tools: {', '.join(tools)}]")
        except Exception as exc:
            logger.exception("chat error")
            print(f"Error: {exc}")


if __name__ == "__main__":
    main()
