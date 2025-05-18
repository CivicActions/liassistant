"""
Tests for the packager utility
"""
import os
import sys
import pytest
import zipfile
from pathlib import Path

# Add the project root to the path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Import the module to test
from liascript_generator.utils.packager import create_course_zip


def test_create_course_zip_success(tmp_path):
    """Test creating a zip file for a Liascript course."""
    # Setup test data
    session_id = "testsession"
    liascript_content = "# Test Course\n\nThis is a test Liascript course."
    asset_relative_paths = ["assets/img1.png", "assets/data/info.txt"]
    
    # Create temp directories and files
    base_upload_folder = tmp_path / "uploads"
    output_zip_folder = tmp_path / "zips"
    
    # Create the directory structure
    session_assets_path = base_upload_folder / session_id / "assets" / "data"
    os.makedirs(session_assets_path, exist_ok=True)
    
    # Create sample asset files
    (base_upload_folder / session_id / "assets" / "img1.png").touch()
    (base_upload_folder / session_id / "assets" / "data" / "info.txt").write_text("Sample info text")
    
    # Call the function
    zip_filename = create_course_zip(
        session_id, 
        liascript_content, 
        asset_relative_paths, 
        str(base_upload_folder), 
        str(output_zip_folder)
    )
    
    # Check zip filename format
    assert zip_filename == f"liascript_course_{session_id}.zip"
    
    # Check zip file exists
    zip_filepath = output_zip_folder / zip_filename
    assert zip_filepath.exists()
    
    # Check the content of the zip
    with zipfile.ZipFile(zip_filepath, 'r') as zipf:
        # Check all expected files are present
        assert set(zipf.namelist()) == {"course.md", "assets/img1.png", "assets/data/info.txt"}
        
        # Check course.md content
        assert zipf.read("course.md").decode('utf-8') == liascript_content
        
        # Check asset content
        assert zipf.read("assets/data/info.txt").decode('utf-8') == "Sample info text"


def test_create_course_zip_with_missing_assets(tmp_path):
    """Test creating a zip file when some assets are missing."""
    # Setup test data
    session_id = "missingassets"
    liascript_content = "# Test Course with Missing Assets"
    asset_relative_paths = ["assets/exists.png", "assets/missing.jpg"]
    
    # Create temp directories and files
    base_upload_folder = tmp_path / "uploads"
    output_zip_folder = tmp_path / "zips"
    
    # Create the directory structure and only one asset
    session_assets_path = base_upload_folder / session_id / "assets"
    os.makedirs(session_assets_path, exist_ok=True)
    (base_upload_folder / session_id / "assets" / "exists.png").touch()
    
    # Call the function - it should not raise an exception for missing assets
    zip_filename = create_course_zip(
        session_id, 
        liascript_content, 
        asset_relative_paths, 
        str(base_upload_folder), 
        str(output_zip_folder)
    )
    
    # Check the content of the zip - only the existing file should be included
    zip_filepath = output_zip_folder / zip_filename
    with zipfile.ZipFile(zip_filepath, 'r') as zipf:
        assert set(zipf.namelist()) == {"course.md", "assets/exists.png"}


def test_create_course_zip_empty_content(tmp_path):
    """Test validation for empty content."""
    with pytest.raises(ValueError, match="Liascript content is empty"):
        create_course_zip(
            "emptysession", 
            "", 
            ["assets/img.png"], 
            str(tmp_path / "uploads"), 
            str(tmp_path / "zips")
        )


def test_create_course_zip_invalid_session(tmp_path):
    """Test validation for invalid session ID."""
    with pytest.raises(ValueError, match="Invalid session ID"):
        create_course_zip(
            None, 
            "Some content", 
            ["assets/img.png"], 
            str(tmp_path / "uploads"), 
            str(tmp_path / "zips")
        )
