#!/usr/bin/env python
"""
Pre-download Docling models to speed up tests.

This script downloads all required ML models used by docling for document conversion.
Models are cached in ~/.cache/docling/models and reused across test runs.

Usage:
    python scripts/download_docling_models.py
"""
import sys
import logging
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s"
)
logger = logging.getLogger(__name__)

try:
    from docling.utils.model_downloader import download_models
    from docling.datamodel.settings import settings
    
    logger.info(f"Downloading Docling models to {settings.cache_dir / 'models'}...")
    logger.info("This may take several minutes depending on network speed...")
    
    # Download all models needed for full enrichment
    download_models(
        with_layout=True,
        with_tableformer=True,
        with_code_formula=True,
        with_picture_classifier=True,
        with_smolvlm=True,
        with_easyocr=True,
        progress=True
    )
    
    logger.info("✓ All models downloaded successfully!")
    logger.info(f"Models cached in: {settings.cache_dir / 'models'}")
    sys.exit(0)
    
except Exception as e:
    logger.error(f"Failed to download models: {str(e)}", exc_info=True)
    sys.exit(1)
