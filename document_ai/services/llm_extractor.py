"""
LLM Entity Extractor Service

Uses Ollama for intelligent entity extraction from OCR text.
Supports structured output for reliable field mapping.
"""

import logging
import json
import re
from typing import Dict, Any, List, Optional
import requests

_logger = logging.getLogger(__name__)


class LLMExtractor:
    """LLM-based entity extraction using Ollama."""

    def __init__(self, config: Dict = None):
        """
        Initialize LLM Extractor.

        Args:
            config: Configuration dict with:
                - ollama_url: Ollama API URL (default: http://localhost:11434)
                - model: Model name (default: mistral:7b-instruct-v0.2-q4_K_M)
                - timeout: Request timeout in seconds
        """
        self.config = config or {}
        # Use host.docker.internal when running in Docker, localhost otherwise
        default_url = 'http://host.docker.internal:11434'
        self.ollama_url = self.config.get('ollama_url', default_url)
        self.model = self.config.get('model', 'mistral:7b-instruct-v0.2-q4_K_M')
        self.timeout = self.config.get('timeout', 60)

    def extract_entities(
        self,
        text: str,
        document_type: str,
        fields: List[Dict],
        context: str = None
    ) -> Dict[str, Any]:
        """
        Extract entities from text using LLM.

        Args:
            text: OCR extracted text
            document_type: Type of document (cnic, sale_agreement, receipt)
            fields: List of field definitions to extract
            context: Additional context for extraction

        Returns:
            Dict of extracted field values
        """
        try:
            prompt = self._build_extraction_prompt(text, document_type, fields, context)
            response = self._query_ollama(prompt)
            extracted = self._parse_response(response, fields)
            return {
                'success': True,
                'fields': extracted,
                'raw_response': response,
            }
        except Exception as e:
            _logger.error(f"LLM extraction failed: {e}")
            return {
                'success': False,
                'error': str(e),
                'fields': {},
            }

    def _build_extraction_prompt(
        self,
        text: str,
        document_type: str,
        fields: List[Dict],
        context: str = None
    ) -> str:
        """Build the extraction prompt."""

        # Build field descriptions
        field_specs = []
        for field in fields:
            spec = f"- {field['name']}: {field.get('description', 'Extract this field')}"
            if field.get('format'):
                spec += f" (Format: {field['format']})"
            if field.get('required'):
                spec += " [REQUIRED]"
            field_specs.append(spec)

        fields_text = '\n'.join(field_specs)

        # Document type specific instructions
        type_instructions = self._get_type_instructions(document_type)

        prompt = f"""You are a document parsing assistant specialized in extracting structured data from {document_type} documents.

DOCUMENT TYPE: {document_type}
{type_instructions}

FIELDS TO EXTRACT:
{fields_text}

DOCUMENT TEXT (from OCR):
---
{text}
---

INSTRUCTIONS:
1. Extract ONLY the fields listed above from the document text
2. Return a valid JSON object with field names as keys
3. If a field is not found, set its value to null
4. For dates, use ISO format (YYYY-MM-DD)
5. For numbers, extract digits only (remove formatting)
6. For Urdu text, keep the original script
7. Handle OCR errors intelligently (common misreads)

{f"ADDITIONAL CONTEXT: {context}" if context else ""}

Return ONLY a valid JSON object, no explanations:
"""
        return prompt

    def _get_type_instructions(self, document_type: str) -> str:
        """Get document type specific instructions."""

        instructions = {
            'cnic': """
This is a Pakistani CNIC (Computerized National Identity Card).
Key characteristics:
- CNIC numbers are 13 digits in format: XXXXX-XXXXXXX-X
- Names are in both Urdu and English
- Address is typically in Urdu
- Date of Birth format varies
- "ولدیت" means "Son/Daughter of" (Father's name)
""",
            'sale_agreement': """
This is a property sale agreement (بیع نامہ) typically in Urdu.
Key characteristics:
- Contains buyer (خریدار) and seller (فروخت کنندہ) information
- Property details including plot number, block, area
- Sale amount in Pakistani Rupees
- Witnesses (گواہان) section
- Date may be in Islamic or Gregorian calendar
""",
            'payment_receipt': """
This is a payment receipt/voucher.
Key characteristics:
- Amount in Pakistani Rupees (may have Rs. or PKR prefix)
- Date of payment
- Customer/payer name
- Payment mode (cash, cheque, bank transfer)
- Reference numbers
""",
        }

        return instructions.get(document_type, "Extract all relevant fields from this document.")

    def _query_ollama(self, prompt: str) -> str:
        """Query Ollama API."""

        url = f"{self.ollama_url}/api/generate"

        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0.1,  # Low temperature for consistent extraction
                "num_predict": 1000,
            }
        }

        try:
            response = requests.post(
                url,
                json=payload,
                timeout=self.timeout
            )
            response.raise_for_status()

            result = response.json()
            return result.get('response', '')

        except requests.exceptions.ConnectionError:
            raise Exception(f"Cannot connect to Ollama at {self.ollama_url}. Is it running?")
        except requests.exceptions.Timeout:
            raise Exception(f"Ollama request timed out after {self.timeout}s")
        except Exception as e:
            raise Exception(f"Ollama API error: {str(e)}")

    def _parse_response(self, response: str, fields: List[Dict]) -> Dict[str, Any]:
        """Parse LLM response into structured data."""

        # Try to extract JSON from response
        json_match = re.search(r'\{[^{}]*\}', response, re.DOTALL)

        if json_match:
            try:
                extracted = json.loads(json_match.group())

                # Validate and clean extracted fields
                cleaned = {}
                field_names = {f['name'] for f in fields}

                for key, value in extracted.items():
                    # Normalize key names
                    normalized_key = key.lower().replace(' ', '_')
                    if normalized_key in field_names or key in field_names:
                        cleaned[key] = self._clean_value(value)

                return cleaned

            except json.JSONDecodeError:
                _logger.warning(f"Failed to parse JSON from response: {response[:200]}")

        # Fallback: Try to extract key-value pairs
        return self._fallback_extraction(response, fields)

    def _clean_value(self, value: Any) -> Any:
        """Clean extracted value."""
        if value is None:
            return None

        if isinstance(value, str):
            # Remove extra whitespace
            value = ' '.join(value.split())

            # Handle "null" string
            if value.lower() in ('null', 'none', 'n/a', ''):
                return None

        return value

    def _fallback_extraction(self, response: str, fields: List[Dict]) -> Dict[str, Any]:
        """Fallback extraction using regex patterns."""
        extracted = {}

        for field in fields:
            name = field['name']
            pattern = field.get('pattern')

            if pattern:
                match = re.search(pattern, response, re.IGNORECASE)
                if match:
                    extracted[name] = match.group(1) if match.groups() else match.group()

        return extracted

    def classify_document(self, text: str) -> Dict[str, Any]:
        """
        Classify document type from text.

        Args:
            text: OCR extracted text

        Returns:
            Dict with document_type and confidence
        """
        prompt = f"""Classify this document into one of these categories:
- cnic: Pakistani National ID Card (CNIC/NICOP)
- sale_agreement: Property sale agreement or deed
- payment_receipt: Payment receipt or voucher
- other: None of the above

DOCUMENT TEXT:
---
{text[:1500]}
---

Return ONLY a JSON object with:
- document_type: one of the categories above
- confidence: number between 0 and 1
- reasoning: brief explanation

JSON:"""

        try:
            response = self._query_ollama(prompt)
            json_match = re.search(r'\{[^{}]*\}', response, re.DOTALL)

            if json_match:
                result = json.loads(json_match.group())
                return {
                    'success': True,
                    'document_type': result.get('document_type', 'other'),
                    'confidence': float(result.get('confidence', 0.5)),
                    'reasoning': result.get('reasoning', ''),
                }

        except Exception as e:
            _logger.error(f"Document classification failed: {e}")

        return {
            'success': False,
            'document_type': 'other',
            'confidence': 0,
        }

    def health_check(self) -> bool:
        """Check if Ollama is running and model is available."""
        try:
            response = requests.get(
                f"{self.ollama_url}/api/tags",
                timeout=5
            )
            return response.status_code == 200
        except Exception:
            return False
