import asyncio
import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from mcp_use import MCPAgent, MCPClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = Path(__file__).resolve().parent / ".env"

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

os.environ.setdefault("MCP_USE_ANONYMIZED_TELEMETRY", "false")
logging.getLogger("mcp_use").setLevel(logging.WARNING)


async def run_memory_chat():
    """Run a chat using MCPAgent's built-in conversation memory."""
    load_dotenv(ENV_FILE)

    if not os.getenv("GROQ_API_KEY"):
        raise SystemExit("GROQ_API_KEY is missing. Add it to server/.env")

    config = {
        "mcpServers": {
            "weather": {
                "command": "uv",
                "args": [
                    "--directory",
                    str(PROJECT_ROOT),
                    "run",
                    "python",
                    "server/weather.py",
                ],
            }
        }
    }

    print("Initializing chat...")

    client = MCPClient(config)
    llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0)

    agent = MCPAgent(
        llm=llm,
        client=client,
        max_steps=10,
        memory_enabled=True,
        verbose=False,
        additional_instructions=(
            "Use weather MCP tools when asked about weather or alerts. "
            "Summarize tool results briefly in plain language."
        ),
    )

    print("\n===== Interactive MCP Chat =====")
    print("Type 'exit' or 'quit' to end the conversation")
    print("Type 'clear' to clear conversation history")
    print("==================================\n")

    try:
        while True:
            user_input = input("\nYou: ").strip()

            if not user_input:
                continue

            if user_input.lower() in ["exit", "quit"]:
                print("Ending conversation...")
                break

            if user_input.lower() == "clear":
                agent.clear_conversation_history()
                print("Conversation history cleared.")
                continue

            print("\nAssistant: ", end="", flush=True)

            try:
                response = await agent.run(user_input)
                print(response)
            except Exception as e:
                print(f"\nError: {e}")

    finally:
        if client.sessions:
            await client.close_all_sessions()


if __name__ == "__main__":
    asyncio.run(run_memory_chat())
