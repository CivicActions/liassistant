"""
LLM handler module for generating Liascript courses using LiteLLM.
Handles construction of prompts and interaction with the LLM API.
"""
import os
import logging
import litellm
from litellm.exceptions import APIError, RateLimitError, Timeout, APIConnectionError

logger = logging.getLogger(__name__)

class LLMError(Exception):
    """Custom exception for handling errors during LLM interaction."""
    pass


def generate_liascript_course(markdown_content, asset_filenames_list, mode, custom_instructions, app_config):
    """
    Generate a Liascript course from Markdown content using an LLM.
    
    Args:
        markdown_content (str): The Markdown content converted from the uploaded file.
        asset_filenames_list (list): List of asset filenames (relative paths like 'assets/image.png').
        mode (str): Generation mode - 'basic' or 'full'.
        custom_instructions (str): User provided custom instructions for the LLM.
        app_config (dict): Flask app configuration dictionary.
        
    Returns:
        str: The generated Liascript course content.
        
    Raises:
        LLMError: If there's an error with the LLM API or the generated content.
        ValueError: If required configuration is missing (e.g., API key).
    """
    try:
        # Get the model name from environment variable (fallback to app_config if set there)
        model_name = os.environ.get("LITELLM_MODEL", "") or app_config.get("LITELLM_MODEL_NAME", "gpt-3.5-turbo")
        
        # Format the list of asset filenames for the prompt
        asset_files_str = "\n".join(asset_filenames_list) if asset_filenames_list else "No asset files available."
        
        # Construct the common prompt header
        common_prompt = f"""You are an expert in creating educational courses using Liascript.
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

Generate ONLY the Liascript Markdown content. Do not include any explanatory text before or after the Liascript code.
The Liascript course should start with a title and can include a table of contents.
Use Liascript features to enhance readability and structure.
For images, use the Liascript format: ![alt text](assets/image_name.png)
"""
        
        # Add mode-specific instructions
        if mode.lower() == "basic":
            mode_prompt = """
Mode: Basic
Directly convert the provided Markdown into a Liascript course.
Focus on accurately representing the content structure (headings, paragraphs, lists, images, code blocks, etc.) using appropriate Liascript syntax.
Do not add any new content, quizzes, or interactive elements not present in the original Markdown.
Ensure all section breaks and content flow logically.
Example of basic Liascript elements:
# Course Title

## Section 1
Some text.

![An image](assets/image1.png)

### Subsection 1.1
More text.

```python
print("Hello Liascript!")
```
"""
        else:  # Full mode
            mode_prompt = """
Mode: Full
Transform the provided Markdown into an engaging and interactive Liascript course.
In addition to converting the content, you MUST enrich the course by adding:
1.  **Quiz Questions**: Create relevant multiple-choice, single-choice, or short answer quizzes for key sections. Use Liascript quiz syntax:
    `?[(Question Text)]([ ] Incorrect Answer)[(X)] Correct Answer ([ ] Another Incorrect)`
    `?{Type your answer here}`
2.  **Interactive Elements**: Where appropriate, suggest or include interactive elements. This could involve:
    * **Surveys**: `(!?Survey Title)[Option 1, Option 2, Option 3]`
    * **Polls**: Similar to surveys.
    * **Interactive Explanations**: Use text inputs `?{Placeholder for user input}` for reflection spots.
    * **Embeddable Content**: If the original content mentions videos or external tools, suggest placeholders or use Liascript's multimedia embedding features if direct links are available (e.g., `@[youtube](video_id)`).
3.  **Learning Objectives**: For each major section, define clear learning objectives.
4.  **Summaries**: Provide concise summaries for key sections.
5.  **Assessments**: If appropriate for the content, suggest or structure a small assessment section, possibly using a combination of quizzes or open questions.
6.  **Use of Liascript Features**: Make full use of Liascript features like ASCII art diagrams, voice output for text `{{speak: Your text}}`, different types of notes/admonitions (`!> Note`, `?-> Question`, `X-> Tip`, `O-> Objective`), QR codes `@[qr](text to encode)`, and potentially simple scripts if the content implies interactivity that can be scripted (e.g., simple calculations).
    Refer to the Liascript documentation for syntax: https://raw.githubusercontent.com/liaScript/docs/master/README.md
Structure the course logically with a clear narrative. Break down complex topics into smaller, digestible Liascript "slides" or sections.
Ensure all added elements are relevant to the original content and enhance the learning experience.
"""

        # Combine prompts and create LLM messages
        constructed_prompt = common_prompt + mode_prompt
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
