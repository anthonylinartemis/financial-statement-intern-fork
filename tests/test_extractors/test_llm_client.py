"""Tests for LLM client."""

from unittest.mock import Mock, patch

import pytest

from finstat.core.exceptions import LLMError
from finstat.extractors.llm_client import LLMClient


class TestLLMClient:
    """Tests for LLMClient."""

    def test_parse_json_response_direct(self):
        """Test parsing direct JSON response."""
        client = LLMClient(api_key="test")
        response = '{"title": "Test Document", "date": "2024-01-15"}'

        result = client._parse_json_response(response)

        assert result["title"] == "Test Document"
        assert result["date"] == "2024-01-15"

    def test_parse_json_response_code_block(self):
        """Test parsing JSON from code block."""
        client = LLMClient(api_key="test")
        response = """Here is the extracted data:

```json
{"title": "Test Document", "date": "2024-01-15"}
```

That's the result."""

        result = client._parse_json_response(response)

        assert result["title"] == "Test Document"

    def test_parse_json_response_embedded(self):
        """Test parsing embedded JSON object."""
        client = LLMClient(api_key="test")
        response = """I found the following information:
{"title": "Test Document", "date": "2024-01-15"}
Let me know if you need more."""

        result = client._parse_json_response(response)

        assert result["title"] == "Test Document"

    def test_parse_json_response_invalid(self):
        """Test parsing invalid JSON raises error."""
        client = LLMClient(api_key="test")
        response = "This is not JSON at all"

        with pytest.raises(LLMError):
            client._parse_json_response(response)

    @patch("finstat.extractors.llm_client.anthropic.Anthropic")
    def test_extract_structured(self, mock_anthropic_class):
        """Test structured extraction with mocked API."""
        # Setup mock
        mock_client = Mock()
        mock_anthropic_class.return_value = mock_client

        mock_response = Mock()
        mock_response.content = [Mock(text='{"title": "Test"}')]
        mock_response.usage.input_tokens = 100
        mock_response.usage.output_tokens = 50
        mock_client.messages.create.return_value = mock_response

        # Test
        client = LLMClient(api_key="test")
        result, input_tokens, output_tokens = client.extract_structured(
            system_prompt="Extract data",
            document_text="Sample document text",
            json_schema={"type": "object"},
        )

        assert result == {"title": "Test"}
        assert input_tokens == 100
        assert output_tokens == 50
