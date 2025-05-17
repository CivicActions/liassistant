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
    
    # Verify session data was stored correctly
    with client.session_transaction() as sess:
        assert sess['markdown_content'] == mock_markdown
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
