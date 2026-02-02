"""
Image Preprocessing Service

Handles image enhancement for better OCR results:
- Deskewing
- Noise removal
- Contrast enhancement
- Binarization
"""

import logging
import io
import base64
from PIL import Image, ImageEnhance, ImageFilter

_logger = logging.getLogger(__name__)

# Optional: OpenCV for advanced preprocessing
try:
    import cv2
    import numpy as np
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False
    _logger.warning("OpenCV not available. Using basic preprocessing only.")


class ImagePreprocessor:
    """Image preprocessing pipeline for OCR optimization."""

    def __init__(self, config=None):
        self.config = config or {}
        self.deskew = self.config.get('deskew', True)
        self.denoise = self.config.get('denoise', True)
        self.enhance_contrast = self.config.get('enhance_contrast', True)
        self.binarize = self.config.get('binarize', False)
        self.scale_factor = self.config.get('scale_factor', 2.0)

    def process(self, image_data: bytes) -> bytes:
        """
        Process image through the preprocessing pipeline.

        Args:
            image_data: Raw image bytes

        Returns:
            Processed image bytes
        """
        try:
            # Load image
            image = Image.open(io.BytesIO(image_data))

            # Convert to RGB if necessary
            if image.mode != 'RGB':
                image = image.convert('RGB')

            # Scale up for better OCR
            if self.scale_factor != 1.0:
                new_size = (
                    int(image.width * self.scale_factor),
                    int(image.height * self.scale_factor)
                )
                image = image.resize(new_size, Image.Resampling.LANCZOS)

            # Apply preprocessing steps
            if CV2_AVAILABLE:
                image = self._process_with_cv2(image)
            else:
                image = self._process_with_pil(image)

            # Convert back to bytes
            output = io.BytesIO()
            image.save(output, format='PNG', optimize=True)
            return output.getvalue()

        except Exception as e:
            _logger.error(f"Preprocessing failed: {e}")
            return image_data  # Return original on failure

    def _process_with_pil(self, image: Image.Image) -> Image.Image:
        """Basic preprocessing using PIL only."""

        # Enhance contrast
        if self.enhance_contrast:
            enhancer = ImageEnhance.Contrast(image)
            image = enhancer.enhance(1.5)

            # Also enhance sharpness
            enhancer = ImageEnhance.Sharpness(image)
            image = enhancer.enhance(1.5)

        # Denoise using median filter
        if self.denoise:
            image = image.filter(ImageFilter.MedianFilter(size=3))

        # Binarize (convert to black/white)
        if self.binarize:
            image = image.convert('L')  # Grayscale
            image = image.point(lambda x: 0 if x < 128 else 255, '1')
            image = image.convert('RGB')

        return image

    def _process_with_cv2(self, image: Image.Image) -> Image.Image:
        """Advanced preprocessing using OpenCV."""

        # Convert PIL to CV2
        cv_image = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)

        # Deskew
        if self.deskew:
            cv_image = self._deskew_image(cv_image)

        # Denoise
        if self.denoise:
            cv_image = cv2.fastNlMeansDenoisingColored(cv_image, None, 10, 10, 7, 21)

        # Enhance contrast using CLAHE
        if self.enhance_contrast:
            lab = cv2.cvtColor(cv_image, cv2.COLOR_BGR2LAB)
            l, a, b = cv2.split(lab)
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            l = clahe.apply(l)
            lab = cv2.merge([l, a, b])
            cv_image = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)

        # Binarize using adaptive thresholding
        if self.binarize:
            gray = cv2.cvtColor(cv_image, cv2.COLOR_BGR2GRAY)
            cv_image = cv2.adaptiveThreshold(
                gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2
            )
            cv_image = cv2.cvtColor(cv_image, cv2.COLOR_GRAY2BGR)

        # Convert back to PIL
        return Image.fromarray(cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB))

    def _deskew_image(self, image):
        """Deskew image using Hough line detection."""
        try:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            edges = cv2.Canny(gray, 50, 150, apertureSize=3)

            lines = cv2.HoughLines(edges, 1, np.pi / 180, 200)

            if lines is not None:
                angles = []
                for line in lines[:20]:  # Use first 20 lines
                    rho, theta = line[0]
                    angle = (theta * 180 / np.pi) - 90
                    if abs(angle) < 45:  # Filter reasonable angles
                        angles.append(angle)

                if angles:
                    median_angle = np.median(angles)
                    if abs(median_angle) > 0.5:  # Only deskew if needed
                        (h, w) = image.shape[:2]
                        center = (w // 2, h // 2)
                        M = cv2.getRotationMatrix2D(center, median_angle, 1.0)
                        image = cv2.warpAffine(
                            image, M, (w, h),
                            flags=cv2.INTER_CUBIC,
                            borderMode=cv2.BORDER_REPLICATE
                        )

            return image

        except Exception as e:
            _logger.warning(f"Deskew failed: {e}")
            return image

    @staticmethod
    def base64_to_bytes(base64_data: str) -> bytes:
        """Convert base64 string to bytes."""
        return base64.b64decode(base64_data)

    @staticmethod
    def bytes_to_base64(image_bytes: bytes) -> str:
        """Convert bytes to base64 string."""
        return base64.b64encode(image_bytes).decode('utf-8')
