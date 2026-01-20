"""LLM-based extractor implementation."""

import time
from typing import Any

from finstat.core.config import ExtractionSchemaConfig, Settings
from finstat.core.logging import get_logger
from finstat.pipeline.types import Evidence, ExtractionResult

from .base import BaseExtractor
from .llm_client import LLMClient

log = get_logger(__name__)


class LLMExtractor(BaseExtractor):
    """
    Extractor that uses Claude to extract structured data.

    Uses the configured extraction schema to build prompts
    and validate extracted data.
    """

    PROMPT_VERSION = "v1"

    def __init__(self, schema_config: ExtractionSchemaConfig, settings: Settings):
        self.schema_config = schema_config
        self.settings = settings
        self.client = LLMClient(
            api_key=settings.anthropic_api_key,
        )

    def extract(self, document_id: int, text: str) -> ExtractionResult:
        """
        Extract structured data from document text using LLM.

        Args:
            document_id: ID of the document.
            text: Document text to extract from.

        Returns:
            ExtractionResult with extracted data and evidence.
        """
        start_time = time.time()

        # Truncate text if needed
        if len(text) > self.schema_config.max_input_chars:
            log.warning(
                "Truncating document text",
                original_length=len(text),
                max_length=self.schema_config.max_input_chars,
            )
            text = text[: self.schema_config.max_input_chars]

        # Build system prompt with field definitions
        system_prompt = self._build_system_prompt()

        # Build JSON schema for output
        json_schema = self._build_json_schema()

        # Call LLM
        log.info(
            "Extracting with LLM",
            schema=self.schema_config.name,
            document_id=document_id,
        )

        extracted_data, input_tokens, output_tokens = self.client.extract_structured(
            system_prompt=system_prompt,
            document_text=text,
            json_schema=json_schema,
        )

        extraction_time_ms = int((time.time() - start_time) * 1000)

        # Extract evidence snippets
        evidence = self._extract_evidence(extracted_data, text)

        # Validate extracted data
        validation_errors = self._validate_extraction(extracted_data)

        log.info(
            "Extraction complete",
            document_id=document_id,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            time_ms=extraction_time_ms,
        )

        return ExtractionResult(
            document_id=document_id,
            schema_name=self.schema_config.name,
            schema_version=self.schema_config.version,
            llm_model=self.client.model,
            prompt_version=self.PROMPT_VERSION,
            data=extracted_data,
            evidence=evidence,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            extraction_time_ms=extraction_time_ms,
            validation_errors=validation_errors,
        )

    def _build_system_prompt(self) -> str:
        """Build the system prompt from schema configuration."""
        field_descriptions = []
        for field in self.schema_config.fields:
            required = "(required)" if field.required else "(optional)"
            field_descriptions.append(
                f"- {field.name} [{field.type}] {required}: {field.description}"
            )

        fields_text = "\n".join(field_descriptions)

        return f"""{self.schema_config.system_prompt}

Fields to extract:
{fields_text}

Return your response as a JSON object with these fields."""

    def _build_json_schema(self) -> dict[str, Any]:
        """Build a JSON schema for the extraction output."""
        properties: dict[str, Any] = {}
        required: list[str] = []

        type_map: dict[str, dict[str, Any]] = {
            "string": {"type": "string"},
            "number": {"type": "number"},
            "boolean": {"type": "boolean"},
            "date": {"type": "string", "format": "date"},
            "array": {"type": "array"},
            "object": {"type": "object"},
        }

        for field in self.schema_config.fields:
            field_schema: dict[str, Any] = type_map.get(field.type, {"type": "string"}).copy()

            if field.type == "array" and field.items:
                field_schema["items"] = field.items

            if field.type == "object" and field.properties:
                field_schema["properties"] = field.properties

            properties[field.name] = field_schema

            if field.required:
                required.append(field.name)

        return {
            "type": "object",
            "properties": properties,
            "required": required,
        }

    def _extract_evidence(self, extracted_data: dict[str, Any], text: str) -> list[Evidence]:
        """Extract evidence snippets for configured fields."""
        evidence = []

        for field_name in self.schema_config.evidence_fields:
            if field_name not in extracted_data:
                continue

            value = extracted_data[field_name]
            if value is None:
                continue

            # Try to find the value or related text in the document
            snippet = self._find_evidence_snippet(value, text)
            if snippet:
                evidence.append(
                    Evidence(
                        field_name=field_name,
                        snippet=snippet,
                    )
                )

        return evidence

    def _find_evidence_snippet(self, value: Any, text: str, context_chars: int = 200) -> str | None:
        """Find a text snippet that supports an extracted value."""
        if isinstance(value, str) and len(value) > 10:
            # Try to find the value in the text
            search_text = value[:50].lower()
            text_lower = text.lower()

            pos = text_lower.find(search_text)
            if pos >= 0:
                start = max(0, pos - context_chars)
                end = min(len(text), pos + len(value) + context_chars)
                return text[start:end].strip()

        return None

    def _validate_extraction(self, extracted_data: dict[str, Any]) -> list[str]:
        """Validate extracted data against schema."""
        errors = []

        for field in self.schema_config.fields:
            if field.required:
                value = extracted_data.get(field.name)
                if value is None:
                    errors.append(f"Required field '{field.name}' is missing")
                elif isinstance(value, str) and not value.strip():
                    errors.append(f"Required field '{field.name}' is empty")

        return errors
