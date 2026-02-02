# Custom Odoo image with Document AI dependencies
FROM odoo:17.0

USER root

# Install system dependencies for OpenCV and PDF processing
RUN apt-get update && apt-get install -y \
    libgl1-mesa-glx \
    libglib2.0-0 \
    poppler-utils \
    tesseract-ocr \
    tesseract-ocr-urd \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
RUN pip3 install --no-cache-dir \
    easyocr>=1.7.0 \
    opencv-python-headless>=4.8.0 \
    Pillow>=10.0.0 \
    pdf2image>=1.16.0 \
    PyMuPDF>=1.23.0 \
    requests>=2.31.0

# Pre-download EasyOCR models for Urdu and English
# This makes first document processing faster
RUN python3 -c "import easyocr; reader = easyocr.Reader(['ur', 'en'], gpu=False, download_enabled=True)"

USER odoo
