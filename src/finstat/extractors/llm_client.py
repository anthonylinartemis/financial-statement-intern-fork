"""LLM client for Claude API interactions."""

import json
from typing import Any

import anthropic
from tenacity import retry, stop_after_attempt, wait_exponential

from finstat.core.exceptions import LLMError, LLMRateLimitError, LLMTimeoutError
from finstat.core.logging import get_logger

log = get_logger(__name__)


class LLMClient:
    """
    Client for interacting with Claude API.

    Handles API calls, retries, and error handling.
    """

    DEFAULT_MODEL = "claude-sonnet-4-20250514"
    DEFAULT_MAX_TOKENS = 4096

    def __init__(self, api_key: str, model: str | None = None):
        self.client = anthropic.Anthropic(api_key=api_key)
        self.model = model or self.DEFAULT_MODEL

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        reraise=True,
    )
    def extract_structured(
        self,
        system_prompt: str,
        document_text: str,
        json_schema: dict[str, Any],
        max_tokens: int | None = None,
    ) -> tuple[dict[str, Any], int, int]:
        """
        Extract structured data from document text.

        Args:
            system_prompt: System prompt describing the extraction task.
            document_text: The document text to extract from.
            json_schema: JSON schema for the expected output.
            max_tokens: Maximum tokens for the response.

        Returns:
            Tuple of (extracted_data, input_tokens, output_tokens)
        """
        max_tokens = max_tokens or self.DEFAULT_MAX_TOKENS

        user_message = f"""Extract the requested information from this document.

<document>
{document_text}
</document>

Return your response as valid JSON matching the provided schema. Extract only information
that is explicitly stated in the document. Use null for fields where the information
is not found."""

        try:
            log.debug("Calling LLM", model=self.model, text_length=len(document_text))

            response = self.client.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                system=system_prompt,
                messages=[
                    {"role": "user", "content": user_message},
                ],
            )

            # Extract text from response
            content_block = response.content[0]
            if not hasattr(content_block, "text"):
                raise LLMError("Unexpected response type from LLM")
            response_text = content_block.text

            # Parse JSON from response
            extracted_data = self._parse_json_response(response_text)

            log.debug(
                "LLM extraction complete",
                input_tokens=response.usage.input_tokens,
                output_tokens=response.usage.output_tokens,
            )

            return (
                extracted_data,
                response.usage.input_tokens,
                response.usage.output_tokens,
            )

        except anthropic.RateLimitError as e:
            log.warning("LLM rate limit hit", error=str(e))
            raise LLMRateLimitError(str(e)) from e

        except anthropic.APITimeoutError as e:
            log.warning("LLM timeout", error=str(e))
            raise LLMTimeoutError(str(e)) from e

        except anthropic.APIError as e:
            log.error("LLM API error", error=str(e))
            raise LLMError(str(e)) from e

    def _parse_json_response(self, response_text: str) -> dict[str, Any]:
        """Parse JSON from LLM response, handling various formats."""
        result: dict[str, Any]

        # Try direct parse first
        try:
            result = json.loads(response_text)
            return result
        except json.JSONDecodeError:
            pass

        # Try extracting from code block
        if "```json" in response_text:
            start = response_text.find("```json") + 7
            end = response_text.find("```", start)
            if end > start:
                try:
                    result = json.loads(response_text[start:end].strip())
                    return result
                except json.JSONDecodeError:
                    pass

        # Try extracting from any code block
        if "```" in response_text:
            start = response_text.find("```") + 3
            # Skip language identifier if present
            newline = response_text.find("\n", start)
            if newline > start:
                start = newline + 1
            end = response_text.find("```", start)
            if end > start:
                try:
                    result = json.loads(response_text[start:end].strip())
                    return result
                except json.JSONDecodeError:
                    pass

        # Try finding JSON object
        start = response_text.find("{")
        end = response_text.rfind("}") + 1
        if start >= 0 and end > start:
            try:
                result = json.loads(response_text[start:end])
                return result
            except json.JSONDecodeError:
                pass

        raise LLMError(f"Could not parse JSON from response: {response_text[:200]}...")
