"""
Test form options are correctly passed to the LLM handler.
"""
import pytest
from unittest.mock import patch, MagicMock
from flask import url_for, session
import io
from liascript_generator.app import app

@pytest.fixture
def client():
    app.config['TESTING'] = True
    app.config['WTF_CSRF_ENABLED'] = False
    app.config['MAX_CONTENT_LENGTH'] = 1024 * 1024  # 1MB for testing
    
    with app.test_client() as client:
        with app.app_context():
            yield client

@patch('liascript_generator.app.uuid.uuid4')
@patch('liascript_generator.app.convert_to_markdown')
@patch('liascript_generator.app.generate_liascript_course')
@patch('liascript_generator.app.create_course_zip')
def test_form_checkboxes_affect_llm_prompt(mock_zip, mock_llm, mock_convert, mock_uuid, client, tmp_path):
    """Test that form checkboxes affect the LLM prompt construction."""
    # Setup mocks
    mock_uuid.return_value = "test-session-form-options"
    mock_convert.return_value = ("# Test Markdown", ["assets/image.png"])
    mock_llm.return_value = "# Generated Liascript Content"
    mock_zip.return_value = "liascript_course_test-session-form-options.zip"
    
    # Set test paths
    app.config['UPLOAD_FOLDER'] = str(tmp_path)
    app.config['SESSION_FILE_DIR'] = str(tmp_path / "sessions")
    app.config['GENERATED_COURSES_FOLDER'] = str(tmp_path / "courses")
    
    # Test with extended conversion and various options checked
    file_content = b"Test file content"
    data = {
        'file': (io.BytesIO(file_content), 'test.pptx'),
        'extended_conversion': 'true',
        'generate_quizzes': 'true', 
        'tts_effects': 'true',
        'interactive_code_blocks': 'true'
    }
    
    response = client.post('/upload', data=data, content_type='multipart/form-data', follow_redirects=True)
    
    # Verify response
    assert response.status_code == 200
    
    # Check that the LLM was called with the correct options
    mock_llm.assert_called_once()
    args, kwargs = mock_llm.call_args
    
    # Verify that prompt_options was properly passed
    prompt_options = kwargs.get('prompt_options', {})
    assert prompt_options.get('extended_conversion') is True
    assert prompt_options.get('generate_quizzes') is True
    assert prompt_options.get('tts_effects') is True
    assert prompt_options.get('interactive_code_blocks') is True
    assert prompt_options.get('data_visualization') is False  # Not checked
    
    # Verify that mode is set to 'full' when extended_conversion is True
    # Mode is passed as positional argument (3rd parameter)
    assert args[2] == 'full'

@patch('liascript_generator.app.uuid.uuid4')
@patch('liascript_generator.app.convert_to_markdown')
@patch('liascript_generator.app.generate_liascript_course')
@patch('liascript_generator.app.create_course_zip')
def test_basic_mode_when_extended_conversion_not_checked(mock_zip, mock_llm, mock_convert, mock_uuid, client, tmp_path):
    """Test that basic mode is used when extended_conversion is not checked."""
    # Setup mocks
    mock_uuid.return_value = "test-session-basic-mode"
    mock_convert.return_value = ("# Test Markdown", ["assets/image.png"])
    mock_llm.return_value = "# Generated Liascript Content"
    mock_zip.return_value = "liascript_course_test-session-basic-mode.zip"
    
    # Set test paths
    app.config['UPLOAD_FOLDER'] = str(tmp_path)
    app.config['SESSION_FILE_DIR'] = str(tmp_path / "sessions")
    app.config['GENERATED_COURSES_FOLDER'] = str(tmp_path / "courses")
    
    # Test with no options checked
    file_content = b"Test file content"
    data = {
        'file': (io.BytesIO(file_content), 'test.pptx'),
    }
    
    response = client.post('/upload', data=data, content_type='multipart/form-data', follow_redirects=True)
    
    # Verify response
    assert response.status_code == 200
    
    # Check that the LLM was called in basic mode
    mock_llm.assert_called_once()
    args, kwargs = mock_llm.call_args
    
    # Mode is passed as positional argument (3rd parameter)
    assert args[2] == 'basic'
    
    # Verify that prompt_options were all False
    prompt_options = kwargs.get('prompt_options', {})
    assert not prompt_options.get('extended_conversion')
    assert not prompt_options.get('generate_quizzes')
    assert not prompt_options.get('tts_effects')
    assert not prompt_options.get('interactive_code_blocks')
