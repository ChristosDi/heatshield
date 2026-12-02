"""The real AI: any chat-completions service in the OpenAI format. The team uses the Gemini API free tier.

The API key is kept in this object only. It is never put in an error message or a log.
"""
import http.client
import json
import urllib.error
import urllib.request

from .base import AiConfigError, AiUnavailable, parse_suggestion
from .prompt import RESPONSE_SCHEMA, SYSTEM_PROMPT, mark_description

# Seconds to wait for an answer. If the AI is slower, staff carry on by hand.
TIME_LIMIT = 10

# The most of a reply we read, in bytes (100 KB). A real reply is about 1 KB, so anything bigger
# is broken or hostile, and reading all of it could use up the server's memory.
REPLY_LIMIT = 100_000


class RealAdapter:
    """Sends a request description to the real AI service and checks its answer."""

    def __init__(self, base_url, model, api_key):
        # Plain http:// would send the API key unencrypted.
        if not base_url.startswith("https://"):
            raise AiConfigError("AI_BASE_URL must start with https://")

        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key

    def suggest(self, description):
        """Ask the AI for a suggestion. Any problem becomes AiUnavailable, so staff can carry on by hand."""
        reply = self.send(description)
        answer = read_answer(reply)
        return parse_suggestion(answer, source="real")

    def send(self, description):
        """Send the instructions and the description to the service and return its reply."""
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": mark_description(description)},
            ],
            "response_format": {"type": "json_schema", "json_schema": RESPONSE_SCHEMA},
        }
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        # urllib copies normal headers onto a redirect, even to another server. This kind stays behind.
        request.add_unredirected_header("Authorization", f"Bearer {self.api_key}")

        try:
            with urllib.request.urlopen(request, timeout=TIME_LIMIT) as response:
                # One byte more than the limit, so we can tell when a reply is too large.
                reply = response.read(REPLY_LIMIT + 1)
        except urllib.error.HTTPError as error:
            raise AiUnavailable(f"The AI service answered with HTTP {error.code}") from error
        except TimeoutError as error:
            raise AiUnavailable(f"The AI service took longer than {TIME_LIMIT} seconds") from error
        except OSError as error:
            raise AiUnavailable("The AI service could not be reached") from error
        except http.client.HTTPException as error:
            raise AiUnavailable("The AI service's reply was cut off or broken") from error

        if len(reply) > REPLY_LIMIT:
            raise AiUnavailable(f"The AI service's reply was too large (over {REPLY_LIMIT // 1000} KB)")
        try:
            return json.loads(reply)
        except ValueError as error:
            raise AiUnavailable("The AI service did not reply with JSON") from error


def read_answer(reply):
    """Take the AI's answer out of the service's reply. The answer is JSON text in choices[0].message.content."""
    try:
        content = reply["choices"][0]["message"]["content"]
        return json.loads(content)
    except (KeyError, IndexError, TypeError, ValueError) as error:
        raise AiUnavailable("The AI answer was not in the expected format") from error