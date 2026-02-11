import os
import pytest
import shutil
from pathlib import Path

from liassistant.utils.converter import convert_to_markdown, ConversionError

# Define test file paths
TEST_FILES_DIR = Path(__file__).parent / "test_files"
TEST_PDF = TEST_FILES_DIR / "test_with_images.pdf"
TEST_PPTX = TEST_FILES_DIR / "test_with_images.pptx"

@pytest.fixture
def temp_output_dir():
    """Fixture to create and clean up a temporary output directory."""
    temp_dir = Path(__file__).parent / "temp_test_output"
    # Create the directory if it doesn't exist
    os.makedirs(temp_dir, exist_ok=True)
    yield temp_dir
    # Clean up after the test
    if temp_dir.exists():
        shutil.rmtree(temp_dir)

@pytest.fixture
def app_config():
    """Fixture to provide a basic app configuration."""
    return {
        "force_ocr": False,
        "debug": False,
        "enable_enrichment": False  # Disabled for tests (models too slow); use enrichment in production
    }

def test_pdf_conversion(temp_output_dir, app_config):
    """Test PDF to markdown conversion with asset extraction."""
    # Skip if test file doesn't exist
    if not TEST_PDF.exists():
        pytest.skip(f"Test file {TEST_PDF} not found")
    
    # Convert the PDF file
    markdown_content, asset_files = convert_to_markdown(
        str(TEST_PDF),
        str(temp_output_dir),
        app_config
    )
    
    print(markdown_content)
    # Assert that markdown content was generated
    assert markdown_content, "Markdown content should not be empty"
    
    # Assert that assets were extracted
    assert len(asset_files) > 0, "Should have extracted at least one asset"
    
    # Check that all referenced assets exist
    for asset_path in asset_files:
        full_asset_path = temp_output_dir / asset_path
        assert full_asset_path.exists(), f"Asset file {asset_path} should exist"
    
    # Verify that asset references in markdown are correct
    for asset_path in asset_files:
        # Check for properly formatted markdown image reference with full asset path
        assert f"]({asset_path})" in markdown_content, f"Markdown should include proper reference to {asset_path}"

def test_pptx_conversion(temp_output_dir, app_config):
    """Test PPTX to markdown conversion with asset extraction."""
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
    
    # Assert that assets were extracted
    assert len(asset_files) > 0, "Should have extracted at least one asset"
    
    # Check that all referenced assets exist
    for asset_path in asset_files:
        full_asset_path = temp_output_dir / asset_path
        assert full_asset_path.exists(), f"Asset file {asset_path} should exist"
    
    # Verify that asset references in markdown are correct
    for asset_path in asset_files:
        # Check for properly formatted markdown image reference with full asset path
        assert f"]({asset_path})" in markdown_content, f"Markdown should include proper reference to {asset_path}"

def test_invalid_file_conversion(temp_output_dir, app_config):
    """Test error handling for invalid file conversion."""
    non_existent_file = TEST_FILES_DIR / "non_existent.pdf"
    
    # Attempt to convert a non-existent file should raise ConversionError
    with pytest.raises(ConversionError):
        convert_to_markdown(
            str(non_existent_file),
            str(temp_output_dir),
            app_config
        )

def test_unsupported_file_conversion(temp_output_dir, app_config):
    """Test error handling for unsupported file types."""
    # Create a temporary file with unsupported extension
    unsupported_file = temp_output_dir / "test.xyz"
    with open(unsupported_file, 'w') as f:
        f.write("This is not a supported file format")
    
    # Attempt to convert an unsupported file should raise ConversionError
    with pytest.raises(ConversionError):
        convert_to_markdown(
            str(unsupported_file),
            str(temp_output_dir),
            app_config
        )