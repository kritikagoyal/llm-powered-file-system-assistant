import logging
import os

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

from fs_tools import list_files, read_file, search_in_file, write_file

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
FALLBACK_MODELS = list(
    dict.fromkeys([
        MODEL,
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-3.8-flash",
        "gemini-3.7-flash",
        "gemini-3.6-flash",
        "gemini-3.5-flash",
    ])
)
_FALLBACK_STATUS_CODES = {404, 429, 500, 502, 503, 504}

SYSTEM_PROMPT = (
    "You are an HR & Recruiting File Assistant. Always inspect the 'resumes' directory "
    "with list_files before assuming filenames. When asked to create a summary file for "
    "a candidate, save it under 'output/' as Markdown unless the user specifies another path."
)


def _build_config() -> types.GenerateContentConfig:
    """Build shared Gemini generation and tool-calling configuration."""
    return types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        tools=[read_file, list_files, write_file, search_in_file],
        automatic_function_calling=types.AutomaticFunctionCallingConfig(
            maximum_remote_calls=30
        ),
        temperature=0.1,
    )


def create_client() -> genai.Client:
    """Initialize the Gemini API client with bounded timeouts and retries."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set in the environment or .env file.")
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=30_000,
            retry_options=types.HttpRetryOptions(attempts=2),
        ),
    )


def create_chat(
    client: genai.Client,
    model: str = MODEL,
    history: list[types.Content] | None = None,
) -> genai.chats.Chat:
    """Create a tool-enabled Gemini chat session."""
    return client.chats.create(
        model=model,
        config=_build_config(),
        history=history,
    )


class AssistantSession:
    """Stateful chat session with automatic fallback across available Gemini models."""

    def __init__(self, client: genai.Client, models: list[str] | None = None) -> None:
        self._client = client
        self._models = models or FALLBACK_MODELS
        self._model_index = 0
        self._chat = create_chat(client, model=self._models[0])

    @property
    def active_model(self) -> str:
        """Return the model name currently used by this session."""
        return self._models[self._model_index]

    def send(self, query: str) -> str:
        """Send a user query, falling back to alternative models on transient/model errors."""
        prior_history = list(self._chat.get_history())
        last_error: Exception | None = None

        for idx in range(self._model_index, len(self._models)):
            model_name = self._models[idx]
            if idx != self._model_index:
                logger.warning("Falling back to Gemini model: %s", model_name)
                self._model_index = idx
                self._chat = create_chat(
                    self._client, model=model_name, history=prior_history
                )

            try:
                response = self._chat.send_message(query)
                return response.text or ""
            except errors.APIError as exc:
                last_error = exc
                if exc.code not in _FALLBACK_STATUS_CODES:
                    raise
                logger.warning(
                    "Model %s failed with HTTP %s; trying next fallback.",
                    model_name,
                    exc.code,
                )

        raise RuntimeError(
            "All configured Gemini models are currently unavailable. Try again shortly."
        ) from last_error


def send_with_retry(client: genai.Client, query: str) -> str:
    """Send a single stateless query with automatic model fallback."""
    return AssistantSession(client).send(query)


def main() -> None:
    """Run the interactive assistant, prompting the user for queries."""
    client = create_client()
    session = AssistantSession(client)
    print(
        f"Resume File Assistant using {session.active_model} "
        "(enter a query, or type 'exit' to quit)"
    )
    while True:
        try:
            user_input = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not user_input:
            continue
        if user_input.lower() in {"exit", "quit"}:
            break
        try:
            reply = session.send(user_input)
            print(f"\nAssistant:\n{reply}")
        except Exception as exc:
            print(f"\nError: {exc}")


if __name__ == "__main__":
    main()
