"""
Document Processing Pipeline

Orchestrates the full document processing workflow:
Upload → Preprocess → OCR → LLM Extract → Validate → Save
"""

import logging
import base64
from typing import Dict, Any, Optional, List
from datetime import datetime

from .preprocessor import ImagePreprocessor
from .ocr_engine import OCREngine
from .llm_extractor import LLMExtractor

_logger = logging.getLogger(__name__)


class ProcessingPipeline:
    """Orchestrates document processing workflow."""

    def __init__(self, config: Dict = None):
        """
        Initialize processing pipeline.

        Args:
            config: Configuration dict with:
                - ollama_url: Ollama API URL
                - model: LLM model name
                - languages: OCR languages
                - preprocessing: Preprocessing options
        """
        self.config = config or {}

        # Initialize services
        self.preprocessor = ImagePreprocessor(
            self.config.get('preprocessing', {})
        )
        self.ocr_engine = OCREngine(
            languages=self.config.get('languages', ['ur', 'en']),
            config=self.config.get('ocr', {})
        )
        self.llm_extractor = LLMExtractor(
            config={
                'ollama_url': self.config.get('ollama_url', 'http://localhost:11434'),
                'model': self.config.get('model', 'mistral:7b-instruct-v0.2-q4_K_M'),
            }
        )

    def process_document(
        self,
        image_data: bytes,
        document_type: str = None,
        fields: List[Dict] = None,
        auto_classify: bool = True
    ) -> Dict[str, Any]:
        """
        Process a document through the full pipeline.

        Args:
            image_data: Raw image bytes
            document_type: Document type (if known)
            fields: Fields to extract (optional, uses defaults for type)
            auto_classify: Auto-detect document type if not provided

        Returns:
            Processing result with extracted fields
        """
        result = {
            'success': False,
            'stages': {},
            'extracted_fields': {},
            'document_type': document_type,
            'processing_time': {},
        }

        start_time = datetime.now()

        try:
            # Stage 1: Preprocessing
            _logger.info("Stage 1: Preprocessing image")
            stage_start = datetime.now()

            processed_image = self.preprocessor.process(image_data)

            result['stages']['preprocessing'] = {
                'success': True,
                'original_size': len(image_data),
                'processed_size': len(processed_image),
            }
            result['processing_time']['preprocessing'] = (
                datetime.now() - stage_start
            ).total_seconds()

            # Stage 2: OCR
            _logger.info("Stage 2: Running OCR")
            stage_start = datetime.now()

            ocr_result = self.ocr_engine.extract_text(processed_image)

            result['stages']['ocr'] = {
                'success': bool(ocr_result.get('text')),
                'text_length': len(ocr_result.get('text', '')),
                'confidence': ocr_result.get('confidence', 0),
                'block_count': ocr_result.get('block_count', 0),
            }
            result['ocr_text'] = ocr_result.get('text', '')
            result['ocr_blocks'] = ocr_result.get('blocks', [])
            result['processing_time']['ocr'] = (
                datetime.now() - stage_start
            ).total_seconds()

            if not ocr_result.get('text'):
                result['error'] = 'OCR failed to extract text'
                return result

            # Stage 3: Document Classification (if needed)
            if not document_type and auto_classify:
                _logger.info("Stage 3: Classifying document")
                stage_start = datetime.now()

                classification = self.llm_extractor.classify_document(
                    ocr_result['text']
                )

                if classification.get('success'):
                    document_type = classification['document_type']
                    result['document_type'] = document_type
                    result['classification_confidence'] = classification['confidence']

                result['stages']['classification'] = classification
                result['processing_time']['classification'] = (
                    datetime.now() - stage_start
                ).total_seconds()

            # Stage 4: Entity Extraction
            if document_type and document_type != 'other':
                _logger.info(f"Stage 4: Extracting entities for {document_type}")
                stage_start = datetime.now()

                # Get fields for document type if not provided
                if not fields:
                    fields = self._get_default_fields(document_type)

                extraction = self.llm_extractor.extract_entities(
                    text=ocr_result['text'],
                    document_type=document_type,
                    fields=fields,
                )

                result['stages']['extraction'] = {
                    'success': extraction.get('success', False),
                    'field_count': len(extraction.get('fields', {})),
                }
                result['extracted_fields'] = extraction.get('fields', {})
                result['processing_time']['extraction'] = (
                    datetime.now() - stage_start
                ).total_seconds()

            # Calculate total time
            result['processing_time']['total'] = (
                datetime.now() - start_time
            ).total_seconds()

            result['success'] = True
            _logger.info(
                f"Document processed successfully in "
                f"{result['processing_time']['total']:.2f}s"
            )

        except Exception as e:
            _logger.error(f"Pipeline processing failed: {e}")
            result['error'] = str(e)
            result['processing_time']['total'] = (
                datetime.now() - start_time
            ).total_seconds()

        return result

    def _get_default_fields(self, document_type: str) -> List[Dict]:
        """Get default fields for a document type."""

        field_definitions = {
            'cnic': [
                {'name': 'name_english', 'description': 'Full name in English', 'required': True},
                {'name': 'name_urdu', 'description': 'Full name in Urdu', 'required': True},
                {'name': 'father_name', 'description': 'Father name (ولدیت)', 'required': True},
                {'name': 'cnic_number', 'description': 'CNIC number (13 digits)', 'required': True, 'format': 'XXXXX-XXXXXXX-X'},
                {'name': 'date_of_birth', 'description': 'Date of birth', 'format': 'YYYY-MM-DD'},
                {'name': 'gender', 'description': 'Gender (Male/Female)'},
                {'name': 'address', 'description': 'Permanent address'},
                {'name': 'issue_date', 'description': 'Card issue date'},
                {'name': 'expiry_date', 'description': 'Card expiry date'},
            ],
            'sale_agreement': [
                {'name': 'buyer_name', 'description': 'Buyer name (خریدار)', 'required': True},
                {'name': 'buyer_cnic', 'description': 'Buyer CNIC number'},
                {'name': 'seller_name', 'description': 'Seller name (فروخت کنندہ)', 'required': True},
                {'name': 'seller_cnic', 'description': 'Seller CNIC number'},
                {'name': 'property_type', 'description': 'Type of property (plot, house, etc.)'},
                {'name': 'plot_number', 'description': 'Plot/unit number'},
                {'name': 'block', 'description': 'Block/sector name'},
                {'name': 'area', 'description': 'Area (marla, kanal, sqft)'},
                {'name': 'project_name', 'description': 'Project/society name'},
                {'name': 'sale_amount', 'description': 'Total sale amount in PKR', 'required': True},
                {'name': 'advance_paid', 'description': 'Advance amount paid'},
                {'name': 'agreement_date', 'description': 'Date of agreement', 'format': 'YYYY-MM-DD'},
                {'name': 'witness_1', 'description': 'First witness name'},
                {'name': 'witness_2', 'description': 'Second witness name'},
            ],
            'payment_receipt': [
                {'name': 'receipt_number', 'description': 'Receipt/voucher number'},
                {'name': 'customer_name', 'description': 'Customer/payer name', 'required': True},
                {'name': 'amount', 'description': 'Payment amount in PKR', 'required': True},
                {'name': 'amount_words', 'description': 'Amount in words'},
                {'name': 'payment_date', 'description': 'Date of payment', 'format': 'YYYY-MM-DD'},
                {'name': 'payment_mode', 'description': 'Payment mode (cash/cheque/transfer)'},
                {'name': 'cheque_number', 'description': 'Cheque number if applicable'},
                {'name': 'bank_name', 'description': 'Bank name if applicable'},
                {'name': 'plot_number', 'description': 'Related plot number'},
                {'name': 'project_name', 'description': 'Related project name'},
                {'name': 'purpose', 'description': 'Payment purpose/description'},
            ],
        }

        return field_definitions.get(document_type, [])

    def validate_extraction(
        self,
        extracted: Dict[str, Any],
        document_type: str
    ) -> Dict[str, Any]:
        """
        Validate extracted fields.

        Args:
            extracted: Extracted field values
            document_type: Document type

        Returns:
            Validation result with errors/warnings
        """
        errors = []
        warnings = []

        fields = self._get_default_fields(document_type)

        for field in fields:
            name = field['name']
            value = extracted.get(name)

            # Check required fields
            if field.get('required') and not value:
                errors.append(f"Required field '{name}' is missing")
                continue

            if not value:
                continue

            # Validate format
            if name == 'cnic_number':
                if not self._validate_cnic(value):
                    warnings.append(f"CNIC number format may be incorrect: {value}")

            elif 'date' in name.lower():
                if not self._validate_date(value):
                    warnings.append(f"Date format may be incorrect for '{name}': {value}")

            elif 'amount' in name.lower() and name != 'amount_words':
                if not self._validate_amount(value):
                    warnings.append(f"Amount format may be incorrect for '{name}': {value}")

        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings,
        }

    @staticmethod
    def _validate_cnic(value: str) -> bool:
        """Validate CNIC format."""
        import re
        # Remove any formatting
        clean = re.sub(r'[^0-9]', '', str(value))
        return len(clean) == 13

    @staticmethod
    def _validate_date(value: str) -> bool:
        """Validate date format."""
        import re
        # Accept various formats
        patterns = [
            r'\d{4}-\d{2}-\d{2}',  # ISO
            r'\d{2}/\d{2}/\d{4}',  # DD/MM/YYYY
            r'\d{2}-\d{2}-\d{4}',  # DD-MM-YYYY
        ]
        return any(re.match(p, str(value)) for p in patterns)

    @staticmethod
    def _validate_amount(value: str) -> bool:
        """Validate amount format."""
        import re
        # Remove formatting and check if numeric
        clean = re.sub(r'[^0-9.]', '', str(value))
        try:
            float(clean)
            return True
        except ValueError:
            return False
