"""
OCR Engine Service

Multi-language OCR using EasyOCR with support for:
- Urdu (ur)
- English (en)
- Mixed documents
"""

import logging
import io
from typing import List, Dict, Any, Optional, Tuple
from PIL import Image

_logger = logging.getLogger(__name__)

# Lazy load EasyOCR (heavy import)
_reader = None


def get_reader(languages: List[str] = None):
    """Get or create EasyOCR reader instance."""
    global _reader

    if languages is None:
        languages = ['ur', 'en']  # Default: Urdu + English

    if _reader is None:
        try:
            import easyocr
            _logger.info(f"Initializing EasyOCR with languages: {languages}")
            _reader = easyocr.Reader(
                languages,
                gpu=True,  # Use GPU if available
                model_storage_directory='/tmp/easyocr_models',
                download_enabled=True,
            )
            _logger.info("EasyOCR initialized successfully")
        except Exception as e:
            _logger.error(f"Failed to initialize EasyOCR: {e}")
            raise

    return _reader


class OCREngine:
    """OCR Engine with multi-language support."""

    def __init__(self, languages: List[str] = None, config: Dict = None):
        """
        Initialize OCR Engine.

        Args:
            languages: List of language codes (e.g., ['ur', 'en'])
            config: Additional configuration
        """
        self.languages = languages or ['ur', 'en']
        self.config = config or {}
        self.min_confidence = self.config.get('min_confidence', 0.3)
        self.paragraph_mode = self.config.get('paragraph_mode', True)
        self._reader = None

    @property
    def reader(self):
        """Lazy load reader."""
        if self._reader is None:
            self._reader = get_reader(self.languages)
        return self._reader

    def extract_text(self, image_data: bytes) -> Dict[str, Any]:
        """
        Extract text from image.

        Args:
            image_data: Image bytes

        Returns:
            Dict with:
                - text: Full extracted text
                - blocks: List of text blocks with positions
                - confidence: Average confidence score
        """
        try:
            # Convert bytes to PIL Image
            image = Image.open(io.BytesIO(image_data))

            # Run OCR
            results = self.reader.readtext(
                image_data,
                paragraph=self.paragraph_mode,
                detail=1,  # Return detailed results
            )

            # Process results
            blocks = []
            all_text = []
            total_confidence = 0

            for result in results:
                bbox, text, confidence = result

                if confidence < self.min_confidence:
                    continue

                # Convert bbox to simple format
                # EasyOCR returns: [[x1,y1], [x2,y1], [x2,y2], [x1,y2]]
                x_coords = [p[0] for p in bbox]
                y_coords = [p[1] for p in bbox]

                block = {
                    'text': text,
                    'confidence': confidence,
                    'bbox': {
                        'x': min(x_coords),
                        'y': min(y_coords),
                        'width': max(x_coords) - min(x_coords),
                        'height': max(y_coords) - min(y_coords),
                    },
                    'raw_bbox': bbox,
                }
                blocks.append(block)
                all_text.append(text)
                total_confidence += confidence

            # Calculate average confidence
            avg_confidence = total_confidence / len(blocks) if blocks else 0

            return {
                'text': '\n'.join(all_text),
                'blocks': blocks,
                'confidence': avg_confidence,
                'block_count': len(blocks),
            }

        except Exception as e:
            _logger.error(f"OCR extraction failed: {e}")
            return {
                'text': '',
                'blocks': [],
                'confidence': 0,
                'error': str(e),
            }

    def extract_text_simple(self, image_data: bytes) -> str:
        """
        Simple text extraction - returns just the text.

        Args:
            image_data: Image bytes

        Returns:
            Extracted text as string
        """
        result = self.extract_text(image_data)
        return result.get('text', '')

    def extract_with_layout(self, image_data: bytes) -> List[Dict]:
        """
        Extract text with layout information.

        Attempts to preserve document structure by analyzing
        text block positions.

        Args:
            image_data: Image bytes

        Returns:
            List of text blocks organized by position
        """
        result = self.extract_text(image_data)
        blocks = result.get('blocks', [])

        if not blocks:
            return []

        # Sort by vertical position (top to bottom), then horizontal (left to right)
        # For Urdu (RTL), we might need right to left
        sorted_blocks = sorted(
            blocks,
            key=lambda b: (b['bbox']['y'], b['bbox']['x'])
        )

        # Group into lines (blocks with similar y coordinates)
        lines = []
        current_line = []
        current_y = None
        y_threshold = 20  # pixels

        for block in sorted_blocks:
            block_y = block['bbox']['y']

            if current_y is None:
                current_y = block_y
                current_line = [block]
            elif abs(block_y - current_y) <= y_threshold:
                current_line.append(block)
            else:
                lines.append(current_line)
                current_line = [block]
                current_y = block_y

        if current_line:
            lines.append(current_line)

        return lines


class OCRResult:
    """Structured OCR result."""

    def __init__(self, data: Dict[str, Any]):
        self.text = data.get('text', '')
        self.blocks = data.get('blocks', [])
        self.confidence = data.get('confidence', 0)
        self.error = data.get('error')

    @property
    def is_success(self) -> bool:
        return self.error is None and bool(self.text)

    def get_text_in_region(
        self,
        x: int,
        y: int,
        width: int,
        height: int
    ) -> List[str]:
        """Get text blocks within a specific region."""
        texts = []
        for block in self.blocks:
            bbox = block['bbox']
            # Check if block overlaps with region
            if (bbox['x'] < x + width and
                bbox['x'] + bbox['width'] > x and
                bbox['y'] < y + height and
                bbox['y'] + bbox['height'] > y):
                texts.append(block['text'])
        return texts

    def to_dict(self) -> Dict[str, Any]:
        return {
            'text': self.text,
            'blocks': self.blocks,
            'confidence': self.confidence,
            'error': self.error,
        }
