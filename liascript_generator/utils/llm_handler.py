"""
LLM handler module for generating Liascript courses using LiteLLM.
Handles construction of prompts and interaction with the LLM API.
"""
import os
import logging
import litellm
from litellm.exceptions import APIError, RateLimitError, Timeout, APIConnectionError
from .. import prompts # Import the new prompts module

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
The course should be structured logically based on the input content.
Ensure all images and assets are correctly referenced. Asset files will be in an 'assets/' subdirectory relative to the main Liascript Markdown file.
The Markdown content is as follows:

--- BEGIN MARKDOWN ---
{markdown_content}
--- END MARKDOWN ---

The available asset files are:
{asset_files_str}

Custom instructions from the user:
{custom_instructions}
"""
        
        # Mode-specific instructions will now come from the prompts module
        mode_prompt_instructions = ""
        if mode.lower() == "basic":
            mode_description = "Mode: Basic\nYour goal is to create a functional Liascript course from the input Markdown with minimal changes other than essential Liascript syntax for document structure and basic Markdown extensions. Follow these instructions:"
            mode_prompt_instructions = f"{mode_description}\n{prompts.PROMPT_INSTRUCTIONS['BASIC']}"
        else:  # Full mode
            mode_description_full = "Mode: Full\nYour goal is to transform the provided Markdown into an engaging and interactive Liascript course. This involves applying Basic Mode rules first, and then enhancing the course with Extended Conversion rules. Follow these instructions carefully:"
            
            # Include the EXTENDED_CONVERSION section regardless of the prompt_options['extended_conversion'] value
            # because Full mode always includes extended conversion
            full_mode_details = (
                f"Basic Mode Rules:\n{prompts.PROMPT_INSTRUCTIONS['BASIC']}\n\n"
                f"Extended Conversion Rules (apply these IN ADDITION to Basic Mode):\n{prompts.PROMPT_INSTRUCTIONS['EXTENDED_CONVERSION']}"
            )
            if prompt_options.get('generate_quizzes'):
                full_mode_details += f"\n\nGenerate Quizzes:\n{prompts.PROMPT_INSTRUCTIONS['GENERATE_QUIZZES']}"
            if prompt_options.get('tts_effects'):
                full_mode_details += f"\n\nTTS & Effects:\n{prompts.PROMPT_INSTRUCTIONS['TTS_EFFECTS']}"
            if prompt_options.get('interactive_code_blocks'):
                full_mode_details += f"\n\nInteractive Code Blocks:\n{prompts.PROMPT_INSTRUCTIONS['INTERACTIVE_CODE_BLOCKS']}"
            if prompt_options.get('data_visualization'):
                full_mode_details += f"\n\nData Visualization:\n{prompts.PROMPT_INSTRUCTIONS['DATA_VISUALIZATION']}"
            if prompt_options.get('surveys'):
                full_mode_details += f"\n\nSurveys:\n{prompts.PROMPT_INSTRUCTIONS['SURVEYS']}"
            if prompt_options.get('math_formulas'):
                full_mode_details += f"\n\nMath Formulas:\n{prompts.PROMPT_INSTRUCTIONS['MATH_FORMULAS']}"
            if prompt_options.get('footnotes'):
                full_mode_details += f"\n\nFootnotes:\n{prompts.PROMPT_INSTRUCTIONS['FOOTNOTES']}"
            
            mode_prompt_instructions = f"{mode_description_full}\n{full_mode_details}"

        common_prompt_footer = """
Generate ONLY the Liascript Markdown content. Do not include any explanatory text before or after the Liascript code.
For images, use the Liascript format: ![alt text](assets/image_name.png)
"""
        # Combine prompts
        constructed_prompt = common_prompt_header + "\n\n" + mode_prompt_instructions + "\n\n" + common_prompt_footer
        messages = [{"role": "user", "content": constructed_prompt}]
        
        # Log prompt for debugging (but not in production)
        logger.debug(f"Sending prompt to LLM (model: {model_name}):\n{constructed_prompt}")
        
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
