import pytest
import io
import os
import uuid
from flask import url_for
from liascript_generator.app import app
from unittest.mock import MagicMock, patch

@pytest.fixture
def client():
    app.config['TESTING'] = True
    app.config['SECRET_KEY'] = 'testsecretkey'
    with app.test_client() as client:
        yield client

def test_index_route(client):
    """Test that the index route returns a 200 OK status."""
    response = client.get('/')
    assert response.status_code == 200

def test_upload_success(client, tmp_path, mocker):
    mock_uuid = mocker.patch('uuid.uuid4')
    expected_uuid_value = "test-uuid-123"
    mock_uuid.return_value = expected_uuid_value
    app.config['UPLOAD_FOLDER'] = str(tmp_path)

    data = {'file': (io.BytesIO(b"dummy pptx content"), 'test.pptx')}
    response = client.post('/upload', data=data, content_type='multipart/form-data')

    assert response.status_code == 302
    response = client.get(response.location) # Follow redirect
    assert b'File test.pptx uploaded successfully. Session: test-uuid-123' in response.data
    assert os.path.exists(os.path.join(tmp_path, expected_uuid_value, 'test.pptx'))

def test_upload_no_file(client):
    response = client.post('/upload', data={})
    assert response.status_code == 302
    response = client.get(response.location)
    assert b'No file part' in response.data

def test_upload_empty_filename(client):
    data = {'file': (io.BytesIO(b"dummy content"), '')}
    response = client.post('/upload', data=data, content_type='multipart/form-data')
    assert response.status_code == 302
    response = client.get(response.location)
    assert b'No selected file' in response.data

def test_upload_invalid_extension(client):
    data = {'file': (io.BytesIO(b"dummy text content"), 'test.txt')}
    response = client.post('/upload', data=data, content_type='multipart/form-data')
    assert response.status_code == 302
    response = client.get(response.location)
    assert b'Invalid file type. Allowed types are pptx, pdf.' in response.data

def test_upload_file_too_large(client):
    original_max_length = app.config.get('MAX_CONTENT_LENGTH')
    app.config['MAX_CONTENT_LENGTH'] = 10 # 10 bytes
    data = {'file': (io.BytesIO(b"this is way too much content for 10 bytes"), 'large.pptx')}
    response = client.post('/upload', data=data, content_type='multipart/form-data')
    assert response.status_code == 413 # Expect 413 first
    
    # Manually follow the redirect that the @app.errorhandler(413) should trigger
    # In a real browser, the redirect would happen. Here, we simulate GETting the index.
    # The flash message is set before the redirect by the error handler.
    # We need to use with client.session_transaction() to ensure flash messages are available
    with client.session_transaction() as session:
        # The flash message is actually set in the session by the errorhandler,
        # but the redirect response from the errorhandler itself doesn't carry it directly.
        # The next request to `index` will pick it up from the session.
        pass # Session is modified by the flash call in the error handler

    response = client.get(url_for('index')) # Get the index page where flash is displayed
    assert b'File too large. Maximum size is 16MB.' in response.data

    if original_max_length is not None:
        app.config['MAX_CONTENT_LENGTH'] = original_max_length
    else:
        # If it wasn't set before, delete it to restore original state as much as possible
        if 'MAX_CONTENT_LENGTH' in app.config: # Check if key exists before deleting
            del app.config['MAX_CONTENT_LENGTH']

def test_upload_and_convert_success(client, tmp_path, mocker):
    """Test that uploaded files are successfully converted to Markdown."""
    # Mock uuid to get a consistent session ID
    mocked_session_id = "test-session-123"
    mock_uuid = mocker.patch('uuid.uuid4')
    mock_uuid.return_value = mocked_session_id
    
    # Mock the convert_to_markdown function
    mock_converter = mocker.patch('liascript_generator.app.convert_to_markdown')
    mock_markdown = "# Test Markdown Content"
    mock_assets = ["assets/image1.png", "assets/image2.jpg"]
    mock_converter.return_value = (mock_markdown, mock_assets)
    
    # Set up test environment
    app.config['UPLOAD_FOLDER'] = str(tmp_path)
    
    # Create a test file and upload it
    test_file_content = b"Test PPTX content"
    data = {'file': (io.BytesIO(test_file_content), 'test.pptx')}
    
    # Submit the form
    response = client.post('/upload', data=data, content_type='multipart/form-data', follow_redirects=True)
    
    # Check response
    assert response.status_code == 200
    assert b'File converted' in response.data
    assert b'Markdown length: 23' in response.data  # Length of mock markdown content
    assert b'Assets: 2' in response.data  # Number of mock assets
    
    # Check that the converter was called with the right arguments
    expected_session_dir = os.path.join(str(tmp_path), mocked_session_id)
    expected_file_path = os.path.join(expected_session_dir, 'test.pptx')
    mock_converter.assert_called_once_with(expected_file_path, expected_session_dir, app.config)
    
    # Verify session has needed data
    with client.session_transaction() as sess:
        assert 'session_id' in sess
        
    # Verify the content was saved to a file
    expected_file_path = os.path.join(app.config['SESSION_FILE_DIR'], mocked_session_id, "markdown.txt")
    assert os.path.exists(expected_file_path)
    
    # Verify the content in the file matches
    with open(expected_file_path, 'r') as f:
        stored_content = f.read()
        assert stored_content == mock_markdown
        assert sess['asset_files_list'] == mock_assets
        assert sess['session_id'] == mocked_session_id
        assert sess['filename'] == 'test.pptx'

def test_upload_and_convert_failure(client, tmp_path, mocker):
    """Test handling of conversion failures."""
    # Mock uuid
    mocked_session_id = "test-session-failure"
    mock_uuid = mocker.patch('uuid.uuid4')
    mock_uuid.return_value = mocked_session_id
    
    # Mock the converter to raise an exception
    mock_converter = mocker.patch('liascript_generator.app.convert_to_markdown')
    mock_converter.side_effect = Exception("Simulated conversion error")
    
    # Set up test environment
    app.config['UPLOAD_FOLDER'] = str(tmp_path)
    
    # Create a test file and upload it
    data = {'file': (io.BytesIO(b"Test PPTX content"), 'test.pptx')}
    
    # Submit the form
    response = client.post('/upload', data=data, content_type='multipart/form-data', follow_redirects=True)
    
    # Check response
    assert response.status_code == 200
    assert b'Error during file conversion: Simulated conversion error' in response.data
    
    # Verify the file was saved but conversion failed
    expected_session_dir = os.path.join(str(tmp_path), mocked_session_id)
    expected_file_path = os.path.join(expected_session_dir, 'test.pptx')
    assert os.path.exists(expected_file_path)
    mock_converter.assert_called_once_with(expected_file_path, expected_session_dir, app.config)

def test_upload_convert_and_llm_success(client, tmp_path, mocker):
    """Test the full flow of uploading, converting, and generating Liascript content."""
    # Mock UUID
    mocked_session_id = "test-session-llm"
    mock_uuid = mocker.patch('uuid.uuid4')
    mock_uuid.return_value = mocked_session_id
    
    # Set up test environment
    app.config['UPLOAD_FOLDER'] = str(tmp_path)
    
    # Mock the converter
    mock_markdown = "# Test Markdown Content"
    mock_assets = ["assets/image1.png", "assets/image2.jpg"]
    mock_converter = mocker.patch('liascript_generator.app.convert_to_markdown')
    mock_converter.return_value = (mock_markdown, mock_assets)
    
    # Mock the LLM handler
    mock_llm = mocker.patch('liascript_generator.app.generate_liascript_course')
    mock_llm.return_value = "Generated Liascript Content"
    
    # Prepare test data
    test_file_content = b"Test PPTX content"
    data = {
        'file': (io.BytesIO(test_file_content), 'test.pptx'),
        'extended_conversion': 'true', 
        'custom_instructions': 'Be awesome'
    }
    
    # Submit the form
    response = client.post('/upload', data=data, content_type='multipart/form-data', follow_redirects=True)
    
    # Check response
    assert response.status_code == 200
    assert b'Liascript course generated successfully! Mode: full' in response.data
    
    # Check that the LLM handler was called with the correct arguments
    mock_llm.assert_called_once()
    call_args = mock_llm.call_args[0]
    assert call_args[0] == mock_markdown  # markdown_content
    assert call_args[1] == mock_assets    # asset_files_list
    assert call_args[2] == 'full'         # mode
    assert call_args[3] == 'Be awesome'   # custom_instructions
    
    # Verify session has needed data
    with client.session_transaction() as sess:
        assert 'session_id' in sess
        
    # Verify the content was saved to a file
    expected_file_path = os.path.join(app.config['SESSION_FILE_DIR'], mocked_session_id, "liascript.txt")
    assert os.path.exists(expected_file_path)
    
    # Verify the content in the file matches
    with open(expected_file_path, 'r') as f:
        stored_content = f.read()
        assert stored_content == "Generated Liascript Content"

def test_upload_convert_and_llm_failure(client, tmp_path, mocker):
    """Test handling of LLM generation failures."""
    # Mock UUID
    mocked_session_id = "test-session-llm-failure"
    mock_uuid = mocker.patch('uuid.uuid4')
    mock_uuid.return_value = mocked_session_id
    
    # Set up test environment
    app.config['UPLOAD_FOLDER'] = str(tmp_path)
    
    # Mock the converter
    mock_markdown = "# Test Markdown Content"
    mock_assets = ["assets/image1.png"]
    mock_converter = mocker.patch('liascript_generator.app.convert_to_markdown')
    mock_converter.return_value = (mock_markdown, mock_assets)
    
    # Mock the LLM handler to raise an exception
    mock_llm = mocker.patch('liascript_generator.app.generate_liascript_course')
    mock_llm.side_effect = Exception("LLM Boom!")
    
    # Prepare test data
    data = {
        'file': (io.BytesIO(b"Test PPTX content"), 'test.pptx'),
        'mode': 'basic',
        'custom_instructions': ''
    }
    
    # Submit the form
    response = client.post('/upload', data=data, content_type='multipart/form-data', follow_redirects=True)
    
    # Check response
    assert response.status_code == 200
    assert b'Error during Liascript generation: LLM Boom!' in response.data

def test_upload_convert_and_llm_api_config_error(client, tmp_path, mocker):
    """Test handling of LLM API configuration errors (e.g. missing API key)."""
    # Mock UUID
    mocked_session_id = "test-session-api-error"
    mock_uuid = mocker.patch('uuid.uuid4')
    mock_uuid.return_value = mocked_session_id
    
    # Set up test environment
    app.config['UPLOAD_FOLDER'] = str(tmp_path)
    
    # Mock the converter
    mock_converter = mocker.patch('liascript_generator.app.convert_to_markdown')
    mock_converter.return_value = ("# Test Content", ["assets/image.png"])
    
    # Mock the LLM handler to raise a ValueError (API key missing)
    mock_llm = mocker.patch('liascript_generator.app.generate_liascript_course')
    mock_llm.side_effect = ValueError("API key not found")
    
    # Prepare test data
    data = {
        'file': (io.BytesIO(b"Test PPTX content"), 'test.pptx'),
        'mode': 'basic',
        'custom_instructions': ''
    }
    
    # Submit the form
    response = client.post('/upload', data=data, content_type='multipart/form-data', follow_redirects=True)
    
    # Check response
    assert response.status_code == 200
    assert b'Error during Liascript generation (config): API key not found' in response.data

def test_full_flow_with_download_link(client, tmp_path, mocker):
    """Test the full flow from upload to download."""
    # Mock UUID
    mocked_session_id = "test-session-download"
    mock_uuid = mocker.patch('uuid.uuid4')
    mock_uuid.return_value = mocked_session_id
    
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
    
    # Mock the converter
    mock_markdown = "# Test Markdown Content for Download Flow"
    mock_assets = ["assets/image1.png"]
    mock_converter = mocker.patch('liascript_generator.app.convert_to_markdown')
    mock_converter.return_value = (mock_markdown, mock_assets)
    
    # Mock the LLM handler
    mock_liascript_content = "# Final Liascript Content\n\nGenerated content here."
    mock_llm = mocker.patch('liascript_generator.app.generate_liascript_course')
    mock_llm.return_value = mock_liascript_content
    
    # Create test session asset directory and dummy asset
    os.makedirs(uploads_path / mocked_session_id / "assets", exist_ok=True)
    with open(uploads_path / mocked_session_id / "assets" / "image1.png", 'wb') as f:
        f.write(b'dummy image data')
    
    # Prepare test data
    data = {
        'file': (io.BytesIO(b"Test PPTX content"), 'test.pptx'),
        'mode': 'full', 
        'custom_instructions': 'For download test'
    }
    
    # Submit the form
    response = client.post('/upload', data=data, content_type='multipart/form-data', follow_redirects=True)
    
    # Check response
    assert response.status_code == 200
    assert b'Course packaged:' in response.data
    assert b'Download here' in response.data
    
    # Extract download URL from response HTML
    import re
    download_url = re.search(r'<a href=[\'"]([^\'"]*)[\'"]>Download here</a>', response.data.decode()).group(1)
    assert download_url.startswith('/download/')
    
    # Fix the generated_courses directory path to match what we're using in the test
    app.config['GENERATED_COURSES_FOLDER'] = str(zips_path)
    
    # Check the actual download works
    download_response = client.get(download_url)
    assert download_response.status_code == 200
    assert 'attachment' in download_response.headers['Content-Disposition']
    assert f'liascript_course_{mocked_session_id}.zip' in download_response.headers['Content-Disposition']
    
    # Verify session data was stored correctly
    with client.session_transaction() as sess:
        # Check that filename is stored in session
        assert sess['download_zip_filename'] == f"liascript_course_{mocked_session_id}.zip"
    
    # Verify liascript content was saved to file correctly
    liascript_file_path = os.path.join(sessions_path, mocked_session_id, "liascript.txt")
    assert os.path.exists(liascript_file_path), f"Liascript file not found at {liascript_file_path}"
    with open(liascript_file_path, 'r', encoding='utf-8') as f:
        saved_content = f.read()
        assert saved_content == mock_liascript_content

def test_download_course_security(client):
    """Test security checks in the download route."""
    # Test with suspicious filenames that should be rejected
    suspicious_filenames = [
        '../config.txt',  # Path traversal
        'liascript_course_../../passwd',  # Path traversal within allowed prefix
        'malicious.php',  # Wrong format entirely
        'liascript_course_<script>.zip'  # Attempt at XSS
    ]
    
    for filename in suspicious_filenames:
        # Check if we get a redirect from the download route
        response = client.get(f'/download/{filename}')
        # Either we get a redirect to index or a 404
        assert response.status_code in [302, 404]
        
        # If we got a redirect (302), follow it and check for the flash message
        if response.status_code == 302:
            redirect_response = client.get(response.location)
            assert redirect_response.status_code == 200
            assert b'Invalid download filename' in redirect_response.data
