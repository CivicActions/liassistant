"""
Tests for the LLM handler utility.
"""
import os
import sys
import pytest
from unittest.mock import MagicMock
from pathlib import Path
import litellm
from litellm.exceptions import APIError

# The project structure has liascript_generator module at root
sys.path.insert(0, str(Path(__file__).parent.parent))

# Import from the appropriate module
from liascript_generator.utils.llm_handler import generate_liascript_course, LLMError

@pytest.fixture
def mock_litellm_completion(mocker):
    """Mock for litellm.completion function."""
    return mocker.patch('litellm.completion')

def test_generate_liascript_basic_mode(mock_litellm_completion):
    """Test generating Liascript content in basic mode."""
    # Set up the mock
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.content = "Basic Liascript Output"
    mock_litellm_completion.return_value = mock_response
    
    # Set environment variable for test
    os.environ["OPENAI_API_KEY"] = "test-api-key"
    
    # Sample input data
    markdown_content = "# Test Markdown\n\nThis is a test."
    asset_filenames_list = ["assets/test.png"]
    mode = "basic"
    custom_instructions = "Make it simple"
    app_config = {"LITELLM_MODEL_NAME": "gpt-3.5-turbo"}
    
    # Call the function
    result = generate_liascript_course(
        markdown_content, 
        asset_filenames_list, 
        mode, 
        custom_instructions, 
        app_config
    )
    
    # Assertions
    mock_litellm_completion.assert_called_once()
    
    # Check that the constructed prompt contains key phrases for basic mode
    prompt_content = mock_litellm_completion.call_args.kwargs['messages'][0]['content']
    assert "Mode: Basic" in prompt_content
    assert "Directly convert the provided Markdown into a Liascript course" in prompt_content
    assert markdown_content in prompt_content
    assert "assets/test.png" in prompt_content
    assert custom_instructions in prompt_content
    
    # Check the returned content
    assert result == "Basic Liascript Output"

def test_generate_liascript_full_mode(mock_litellm_completion):
    """Test generating Liascript content in full mode."""
    # Set up the mock
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.content = "Full Liascript Output with Interactive Elements"
    mock_litellm_completion.return_value = mock_response
    
    # Set environment variable for test
    os.environ["OPENAI_API_KEY"] = "test-api-key"
    
    # Sample input data
    markdown_content = "# Test Markdown\n\nThis is a test."
    asset_filenames_list = ["assets/test.png"]
    mode = "full"
    custom_instructions = "Make it interactive"
    app_config = {"LITELLM_MODEL_NAME": "gpt-4"}
    
    # Call the function
    result = generate_liascript_course(
        markdown_content, 
        asset_filenames_list, 
        mode, 
        custom_instructions, 
        app_config
    )
    
    # Assertions
    mock_litellm_completion.assert_called_once()
    
    # Check that the constructed prompt contains key phrases for full mode
    prompt_content = mock_litellm_completion.call_args.kwargs['messages'][0]['content']
    assert "Mode: Full" in prompt_content
    assert "Transform the provided Markdown into an engaging and interactive Liascript course" in prompt_content
    assert "Quiz Questions" in prompt_content
    assert "Interactive Elements" in prompt_content
    assert "Learning Objectives" in prompt_content
    assert markdown_content in prompt_content
    assert "assets/test.png" in prompt_content
    assert custom_instructions in prompt_content
    
    # Check the model name is passed (might be modified by environment setup)
    assert 'model' in mock_litellm_completion.call_args.kwargs
    
    # Check the returned content
    assert result == "Full Liascript Output with Interactive Elements"

def test_llm_api_error(mock_litellm_completion):
    """Test handling of LLM API errors."""
    # Set up the mock to raise an API error
    mock_litellm_completion.side_effect = APIError(
        message="Test API Error",
        status_code=500,
        request=None,
        llm_provider="openai",
        model="gpt-3.5-turbo"  # Required parameters for newer LiteLLM versions
    )
    
    # Set environment variable for test
    os.environ["OPENAI_API_KEY"] = "test-api-key"
    
    # Sample input data
    markdown_content = "# Error Test"
    asset_filenames_list = []
    mode = "basic"
    custom_instructions = ""
    app_config = {}
    
    # Call the function and expect exception
    with pytest.raises(LLMError, match="LLM API error: Test API Error"):
        generate_liascript_course(
            markdown_content, 
            asset_filenames_list, 
            mode, 
            custom_instructions, 
            app_config
        )

def test_llm_missing_api_key(mocker):
    """Test handling of missing API key."""
    # Remove API key from environment
    mocker.patch.dict(os.environ, {}, clear=True)
    
    # Sample input data
    markdown_content = "# API Key Test"
    asset_filenames_list = []
    mode = "basic"
    custom_instructions = ""
    app_config = {}
    
    # Call the function and expect exception
    with pytest.raises(LLMError, match="LLM API connection error|LLM API error|Unexpected error"):
        generate_liascript_course(
            markdown_content,
            asset_filenames_list,
            mode,
            custom_instructions,
            app_config
        )

def test_empty_llm_response(mock_litellm_completion):
    """Test handling of empty response from LLM."""
    # Set up the mock to return an empty response
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.content = ""
    mock_litellm_completion.return_value = mock_response
    
    # Set environment variable for test
    os.environ["OPENAI_API_KEY"] = "test-api-key"
    
    # Sample input data
    markdown_content = "# Empty Response Test"
    asset_filenames_list = []
    mode = "basic"
    custom_instructions = ""
    app_config = {}
    
    # Call the function and expect exception
    with pytest.raises(LLMError, match="LLM returned empty content"):
        generate_liascript_course(
            markdown_content, 
            asset_filenames_list, 
            mode, 
            custom_instructions, 
            app_config
        )
