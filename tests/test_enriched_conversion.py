import os
import pytest
import shutil
from pathlib import Path

from liassistant.utils.converter import convert_to_markdown, ConversionError

# These tests require ML model enrichment which is slow. Skip by default.
# To run with enrichment:
#   1. Pre-download models: python scripts/download_docling_models.py
#   2. Set enable_enrichment=True in app_config fixture below
#   3. Run: pytest tests/test_enriched_conversion.py -v
pytestmark = pytest.mark.skip(reason="Enrichment tests disabled by default (slow ML models). See README for setup.")

# Define test file paths
TEST_FILES_DIR = Path(__file__).parent / "test_files"
TEST_PDF = TEST_FILES_DIR / "test_with_images.pdf"
TEST_PPTX = TEST_FILES_DIR / "test_with_images.pptx"

@pytest.fixture
def temp_output_dir():
    """Fixture to create and clean up a temporary output directory."""
    temp_dir = Path(__file__).parent / "test_output"
    # Create the directory if it doesn't exist
    os.makedirs(temp_dir, exist_ok=True)
    yield temp_dir
    # Clean up after the test
    # if temp_dir.exists():
    #     shutil.rmtree(temp_dir)

@pytest.fixture
def app_config():
    """Fixture to provide a basic app configuration."""
    return {
        "force_ocr": False,
        "debug": False,
        "enable_enrichment": False  # Disabled for tests (models too slow); use enrichment in production
    }

def test_enriched_pdf_conversion(temp_output_dir, app_config):
    """Test PDF to markdown conversion with enriched content."""
    # Skip if test file doesn't exist
    if not TEST_PDF.exists():
        pytest.skip(f"Test file {TEST_PDF} not found")
    
    # Convert the PDF file
    markdown_content, asset_files = convert_to_markdown(
        str(TEST_PDF),
        str(temp_output_dir),
        app_config
    )
    
    # Assert that markdown content was generated
    assert markdown_content, "Markdown content should not be empty"
    
    # Check for enriched content in the markdown
    check_enriched_content(markdown_content)
    
    # Assert that assets were extracted
    assert len(asset_files) > 0, "Should have extracted at least one asset"

def test_enriched_pptx_conversion(temp_output_dir, app_config):
    """Test PPTX to markdown conversion with enriched content."""
    # Skip if test file doesn't exist
    if not TEST_PPTX.exists():
        pytest.skip(f"Test file {TEST_PPTX} not found")
    
    # Convert the PPTX file
    markdown_content, asset_files = convert_to_markdown(
        str(TEST_PPTX),
        str(temp_output_dir),
        app_config
    )
    
    # Assert that markdown content was generated
    assert markdown_content, "Markdown content should not be empty"
    
    # Check for enriched content in the markdown
    check_enriched_content(markdown_content)
    
    # Assert that assets were extracted
    assert len(asset_files) > 0, "Should have extracted at least one asset"

def check_enriched_content(markdown_content):
    """Helper function to check for enriched content in the markdown."""
    # Check for proper image captions (detect AI-generated captions)
    image_refs = markdown_content.count("![")
    assert image_refs > 0, "Should have found at least one image reference"
    
    # Check for code blocks with language specification
    # Regex pattern to detect markdown code blocks with language specification
    import re
    code_blocks = re.findall(r"```([a-zA-Z0-9+#]+)\n", markdown_content)
    
    # Not all documents will have code blocks, so we just log instead of asserting
    if code_blocks:
        print(f"Found {len(code_blocks)} code blocks with languages: {', '.join(code_blocks)}")
    
    # Check for LaTeX formulas
    # This looks for both inline ($...$) and display math ($$...$$) formulas
    latex_formulas = re.findall(r"\$(.*?)\$", markdown_content) + re.findall(r"\$\$(.*?)\$\$", markdown_content, re.DOTALL)
    
    # Not all documents will have formulas, so we just log instead of asserting
    if latex_formulas:
        print(f"Found {len(latex_formulas)} LaTeX formulas")
