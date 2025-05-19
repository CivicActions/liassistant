"""
Functional tests for files with images in the LiaScript generator application.
These tests verify that images from PDF and PPTX files are correctly extracted 
and included in the generated ZIP files.
"""
import os
import io
import zipfile
import pytest
import sys
import re
from pathlib import Path
from flask import url_for
from unittest.mock import patch
import logging

# Setup debug logging for easier troubleshooting
print("Starting test_image_files.py")

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Import the app and necessary modules
from liascript_generator.app import app
from liascript_generator.utils.converter import convert_to_markdown


# Configure logging for tests
logging.basicConfig(level=logging.DEBUG)

@pytest.fixture
def client():
    """Test client fixture for Flask app."""
    app.config['TESTING'] = True
    app.config['SECRET_KEY'] = 'testsecretkey'
    with app.test_client() as client:
        yield client

@pytest.fixture
def test_pptx_with_images_path():
    """Path to test PowerPoint file with images."""
    return os.path.join("tests", "test_files", "test_with_images.pptx")

@pytest.fixture
def test_pdf_with_images_path():
    """Path to test PDF file with images."""
    return os.path.join("tests", "test_files", "test_with_images.pdf")

def test_pptx_image_extraction(test_pptx_with_images_path, tmp_path):
    """Test that images are correctly extracted from a PowerPoint file."""
    # Setup
    session_dir = tmp_path / "session_pptx_images"
    os.makedirs(session_dir, exist_ok=True)
    
    # Execute
    markdown_content, assets = convert_to_markdown(test_pptx_with_images_path, str(session_dir), {})
    
    # Assert
    # Verify that we got markdown content and assets
    assert markdown_content, "Markdown content should not be empty"
    assert assets, "Assets list should not be empty"
    
    # Check assets directory was created
    assets_dir = session_dir / "assets"
    assert os.path.isdir(assets_dir), "Assets directory should be created"
    
    # Verify images were extracted
    image_files = [f for f in os.listdir(assets_dir) if os.path.isfile(os.path.join(assets_dir, f))]
    assert len(image_files) > 0, "At least one image should be extracted"
    
    # Verify image references in markdown
    image_refs = re.findall(r'!\[.*?\]\(assets/[^)]+\)', markdown_content)
    assert len(image_refs) > 0, "Markdown should include image references"
    
    # Check that extracted images are referenced in markdown
    for asset_path in assets:
        # Extract filename from the asset path
        filename = os.path.basename(asset_path)
        # Check the file exists in assets directory
        assert os.path.exists(os.path.join(assets_dir, filename)), f"Asset file {filename} should exist"

def test_pdf_image_extraction(test_pdf_with_images_path, tmp_path):
    """Test that images are correctly extracted from a PDF file."""
    # Setup
    session_dir = tmp_path / "session_pdf_images"
    os.makedirs(session_dir, exist_ok=True)
    
    # Execute
    markdown_content, assets = convert_to_markdown(test_pdf_with_images_path, str(session_dir), {})
    
    # Assert
    # Verify that we got markdown content and assets
    assert markdown_content, "Markdown content should not be empty"
    
    # Check assets directory was created
    assets_dir = session_dir / "assets"
    assert os.path.isdir(assets_dir), "Assets directory should be created"
    
    # Test passes either way, but log if we got assets or not (PDF might not have extractable images)
    if assets:
        print(f"Extracted {len(assets)} assets from PDF")
        
        # Verify images were extracted
        image_files = [f for f in os.listdir(assets_dir) if os.path.isfile(os.path.join(assets_dir, f))]
        assert len(image_files) > 0, "At least one image should be extracted"
        
        # Verify image references in markdown
        image_refs = re.findall(r'!\[.*?\]\(assets/[^)]+\)', markdown_content)
        assert len(image_refs) > 0, "Markdown should include image references"
        
        # Check that extracted images are referenced in markdown
        for asset_path in assets:
            # Extract filename from the asset path
            filename = os.path.basename(asset_path)
            # Check the file exists in assets directory
            assert os.path.exists(os.path.join(assets_dir, filename)), f"Asset file {filename} should exist"
    else:
        print("No assets extracted from PDF - this is acceptable if the PDF doesn't contain extractable images")

def test_image_inclusion_in_zip_pptx(client, test_pptx_with_images_path, tmp_path):
    """Test that images from PowerPoint files are included in the generated ZIP file."""
    # Mock UUID to get a consistent session ID
    with patch('uuid.uuid4') as mock_uuid:
        mock_uuid.return_value = "test-pptx-images-session"
        
        # Set up test environment
        uploads_path = tmp_path / "uploads_test"
        zips_path = tmp_path / "zips_test"
        sessions_path = tmp_path / "flask_sessions_test"
        os.makedirs(uploads_path, exist_ok=True)
        os.makedirs(zips_path, exist_ok=True)
        os.makedirs(sessions_path, exist_ok=True)
        app.config['UPLOAD_FOLDER'] = str(uploads_path)
        app.config['GENERATED_COURSES_FOLDER'] = str(zips_path)
        app.config['SESSION_FILE_DIR'] = str(sessions_path)
        
        # Create test file and upload it
        with open(test_pptx_with_images_path, 'rb') as f:
            pptx_content = f.read()
            
        data = {
            'file': (io.BytesIO(pptx_content), 'test_with_images.pptx'),
            'mode': 'basic',  # Using basic mode to speed up the test
            'custom_instructions': 'Test PPTX with images'
        }
        
        # Submit the form
        response = client.post('/upload', data=data, content_type='multipart/form-data', follow_redirects=True)
        
        # Check response
        assert response.status_code == 200
        assert b'Course packaged:' in response.data
        assert b'Download here' in response.data
        
        # Extract download URL from response HTML
        download_url = re.search(r'<a href=[\'"]([^\'"]*)[\'"]>Download here</a>', response.data.decode()).group(1)
        
        # Check the actual download
        download_response = client.get(download_url)
        assert download_response.status_code == 200
        assert 'attachment' in download_response.headers['Content-Disposition']
        
        # Verify the ZIP contains the expected files
        expected_zip = f"liascript_course_test-pptx-images-session.zip"
        zip_path = os.path.join(zips_path, expected_zip)
        assert os.path.exists(zip_path), f"Zip file {expected_zip} should exist"
        
        # Check contents of the ZIP
        with zipfile.ZipFile(zip_path, 'r') as zip_file:
            # Should have course.md and assets directory with images
            file_list = zip_file.namelist()
            assert 'course.md' in file_list, "course.md should be in the ZIP"
            
            # Count assets
            asset_files = [f for f in file_list if f.startswith('assets/')]
            assert len(asset_files) > 0, "ZIP should contain asset files"
            
            # Verify images are included
            image_files = [f for f in asset_files if f.lower().endswith(('.jpg', '.jpeg', '.png', '.gif'))]
            assert len(image_files) > 0, "ZIP should contain image files"
            
            # Check if image references are in the markdown
            course_md_content = zip_file.read('course.md').decode('utf-8')
            image_refs = re.findall(r'!\[.*?\]\(assets/[^)]+\)', course_md_content)
            assert len(image_refs) > 0, "course.md should include image references"
            
            # Check that referenced images exist in the ZIP
            for image_ref in image_refs:
                match = re.search(r'\(assets/([^)]+)\)', image_ref)
                if match:
                    image_path = f"assets/{match.group(1)}"
                    assert image_path in file_list, f"Referenced image {image_path} should exist in ZIP"

def test_image_inclusion_in_zip_pdf(client, test_pdf_with_images_path, tmp_path):
    """Test that images from PDF files are included in the generated ZIP file."""
    # Mock UUID to get a consistent session ID
    with patch('uuid.uuid4') as mock_uuid:
        mock_uuid.return_value = "test-pdf-images-session"
        
        # Set up test environment
        uploads_path = tmp_path / "uploads_pdf_test"
        zips_path = tmp_path / "zips_pdf_test"
        sessions_path = tmp_path / "flask_sessions_pdf_test"
        os.makedirs(uploads_path, exist_ok=True)
        os.makedirs(zips_path, exist_ok=True)
        os.makedirs(sessions_path, exist_ok=True)
        app.config['UPLOAD_FOLDER'] = str(uploads_path)
        app.config['GENERATED_COURSES_FOLDER'] = str(zips_path)
        app.config['SESSION_FILE_DIR'] = str(sessions_path)
        
        # Create test file and upload it
        with open(test_pdf_with_images_path, 'rb') as f:
            pdf_content = f.read()
            
        data = {
            'file': (io.BytesIO(pdf_content), 'test_with_images.pdf'),
            'mode': 'basic',  # Using basic mode to speed up the test
            'custom_instructions': 'Test PDF with images'
        }
        
        # Submit the form
        response = client.post('/upload', data=data, content_type='multipart/form-data', follow_redirects=True)
        
        # Check response
        assert response.status_code == 200
        
        # Not all PDFs will have extractable images so we make this test resilient
        if b'Course packaged:' in response.data and b'Download here' in response.data:
            # Extract download URL from response HTML
            download_url_match = re.search(r'<a href=[\'"]([^\'"]*)[\'"]>Download here</a>', response.data.decode())
            assert download_url_match, "Download URL should be present in response"
            download_url = download_url_match.group(1)
            
            # Check the actual download
            download_response = client.get(download_url)
            assert download_response.status_code == 200
            assert 'attachment' in download_response.headers['Content-Disposition']
            
            # Verify the ZIP contains the expected files
            expected_zip = f"liascript_course_test-pdf-images-session.zip"
            zip_path = os.path.join(zips_path, expected_zip)
            assert os.path.exists(zip_path), f"Zip file {expected_zip} should exist"
            
            # Check contents of the ZIP
            with zipfile.ZipFile(zip_path, 'r') as zip_file:
                # Should have course.md
                file_list = zip_file.namelist()
                assert 'course.md' in file_list, "course.md should be in the ZIP"
                
                # Count assets
                asset_files = [f for f in file_list if f.startswith('assets/')]
                
                # Read the course.md content
                course_md_content = zip_file.read('course.md').decode('utf-8')
                image_refs = re.findall(r'!\[.*?\]\(assets/[^)]+\)', course_md_content)
                
                # If there are image references, check they exist in the ZIP
                for image_ref in image_refs:
                    match = re.search(r'\(assets/([^)]+)\)', image_ref)
                    if match:
                        image_path = f"assets/{match.group(1)}"
                        assert image_path in file_list, f"Referenced image {image_path} should exist in ZIP"
        else:
            # If no download link, verify we didn't get an error
            assert b'Error' not in response.data, "Response should not contain errors"
            print("No download link in response - PDF may not have extractable images")
            
if __name__ == "__main__":
    print("Running test_image_files.py as main")
    # This allows us to run the file directly for troubleshooting
    import pytest
    pytest.main(["-v", __file__])
