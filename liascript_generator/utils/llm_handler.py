"""
LLM handler module for generating Liascript courses using LiteLLM.
Handles construction of prompts and interaction with the LLM API.
"""
import os
import logging
import litellm
from litellm.exceptions import APIError, RateLimitError, Timeout, APIConnectionError
from . import prompts

logger = logging.getLogger(__name__)

class LLMError(Exception):
    """Custom exception for handling errors during LLM interaction."""
    pass


def generate_liascript_course(
    markdown_content,
    asset_filenames_list,
    mode,
    custom_instructions,
    app_config,
    prompt_options=None
):
    """
    Generate a Liascript course from Markdown content using an LLM.
    
    Args:
        markdown_content (str): The Markdown content converted from the uploaded file.
        asset_filenames_list (list): List of asset filenames (relative paths like 'assets/image.png').
        mode (str): Generation mode - 'basic' or 'full'.
        custom_instructions (str): User provided custom instructions for the LLM.
        app_config (dict): Flask app configuration dictionary.
        prompt_options (dict, optional): Additional options for prompt customization (e.g., features to include).
        
    Returns:
        str: The generated Liascript course content.
        
    Raises:
        LLMError: If there's an error with the LLM API or the generated content.
        ValueError: If required configuration is missing (e.g., API key).
    """
    if prompt_options is None:
        prompt_options = {}
        
    try:
        # Get the model name from environment variable (fallback to app_config if set there)
        model_name = os.environ.get("LITELLM_MODEL", "") or app_config.get("LITELLM_MODEL_NAME", "gpt-3.5-turbo")
        
        # Format the list of asset filenames for the prompt
        asset_files_str = "\n".join(asset_filenames_list) if asset_filenames_list else "No asset files available."
        
        # Construct the common prompt header
        # This part remains, setting the overall context and providing the inputs.
        common_prompt_header = f"""You are an expert in creating educational courses using Liascript.
Your task is to convert the following Markdown content into a complete and valid Liascript course.
Ensure all images and assets are correctly referenced. Asset files will be in an 'assets/' subdirectory relative to the main Liascript Markdown file.
The Markdown content is as follows:

--- BEGIN MARKDOWN ---
{markdown_content}
--- END MARKDOWN ---

The available asset files are:
{asset_files_str}

"""
        
        # Mode-specific instructions will now come from the prompts module
        mode_prompt_instructions = prompts.PROMPT_INSTRUCTIONS["GENERAL_CONTEXT"]
        if mode.lower() == "basic":
            mode_prompt_instructions += f"\n\n{prompts.PROMPT_INSTRUCTIONS['BASIC']}"
        else:  # Full mode
            # Full mode includes both Basic and Extended Conversion instructions
            mode_prompt_instructions += f"\n\n{prompts.PROMPT_INSTRUCTIONS['BASIC']}\n\n{prompts.PROMPT_INSTRUCTIONS['EXTENDED_CONVERSION']}"
            
            # Add feature-specific instructions based on prompt_options
            if prompt_options.get('generate_quizzes'):
                mode_prompt_instructions += f"\n\n{prompts.PROMPT_INSTRUCTIONS['GENERATE_QUIZZES']}"
            if prompt_options.get('tts_effects'):
                mode_prompt_instructions += f"\n\n{prompts.PROMPT_INSTRUCTIONS['TTS_EFFECTS']}"
            if prompt_options.get('interactive_code_blocks'):
                mode_prompt_instructions += f"\n\n{prompts.PROMPT_INSTRUCTIONS['INTERACTIVE_CODE_BLOCKS']}"
            if prompt_options.get('data_visualization'):
                mode_prompt_instructions += f"\n\n{prompts.PROMPT_INSTRUCTIONS['DATA_VISUALIZATION']}"
            if prompt_options.get('surveys'):
                mode_prompt_instructions += f"\n\n{prompts.PROMPT_INSTRUCTIONS['SURVEYS']}"
            if prompt_options.get('math_formulas'):
                mode_prompt_instructions += f"\n\n{prompts.PROMPT_INSTRUCTIONS['MATH_FORMULAS']}"
            if prompt_options.get('footnotes'):
                mode_prompt_instructions += f"\n\n{prompts.PROMPT_INSTRUCTIONS['FOOTNOTES']}"
        
        user_custom_prompt = ""
        if custom_instructions:
            user_custom_prompt = f"""
**User's Custom Prompt:**
The user provided additional instructions that should be prioritized. Always consider and integrate the user's custom prompt into your generation process, ensuring your output aligns with their specific needs. If the user's instructions conflict with any earlier guidelines, prioritize the user's explicit instructions.

--- BEGIN USER CUSTOM INSTRUCTIONS ---
{custom_instructions}
--- END USER CUSTOM INSTRUCTIONS ---
"""

        common_prompt_footer = """
Generate ONLY the Liascript Markdown content. Do not include any explanatory text before or after the Liascript code.
"""
        # Combine prompts
        constructed_prompt = common_prompt_header + "\n\n" + mode_prompt_instructions + "\n\n" + user_custom_prompt + "\n\n" + common_prompt_footer
        messages = [{"role": "user", "content": constructed_prompt}]
        
        # Log prompt for debugging (but not in production)
        logger.debug(f"Sending prompt to LLM (model: {model_name}):\n{constructed_prompt}")

        exit(1)
        
        # Enable litellm debug mode
        litellm.debug = True
        
        # Make the LLM API call
        response = litellm.completion(
            model=model_name,
            messages=messages,
            temperature=0.7,  # Can be adjusted or made configurable
            max_tokens=8192,  # Can be adjusted based on expected response size
            verbose=True      # Enable verbose output for detailed token info
        )
        
        # Extract and return the generated content
        liascript_content = response.choices[0].message.content
        
        # Validate the generated content is not empty
        if not liascript_content:
            raise LLMError("LLM returned empty content. Please try again.")
        
        # Log detailed response information
        logger.debug(f"=== BEGIN LLM RESPONSE CONTENT ===\n{liascript_content}\n=== END LLM RESPONSE CONTENT ===")
        logger.debug(f"LLM response metadata: {response}")
        
        logger.info(f"Successfully generated Liascript content for mode '{mode}' ({len(liascript_content)} characters)")
        return liascript_content
        
    except ValueError as e:
        # Re-raise ValueError directly (e.g., for missing API keys)
        raise e
    except (APIError, RateLimitError) as e:
        # Extract just the error message without the class prefix
        error_message = getattr(e, 'message', str(e))
        if not error_message or isinstance(error_message, str) and error_message.startswith('litellm'):
            error_message = str(e).split(": ", 1)[-1] if ": " in str(e) else str(e)
        error_msg = f"LLM API error: {error_message}"
        logger.error(error_msg)
        raise LLMError(error_msg)
    except Timeout as e:
        error_msg = f"LLM request timed out: {str(e)}"
        logger.error(error_msg)
        raise LLMError(error_msg)
    except APIConnectionError as e:
        error_msg = f"LLM API connection error: {str(e)}"
        logger.error(error_msg)
        raise LLMError(error_msg)
    except Exception as e:
        error_msg = f"Unexpected error during LLM interaction: {str(e)}"
        logger.error(error_msg)
        raise LLMError(error_msg)
