## DESIGN.md

# Liascript Course Generator Flask App

## 1\. Overview

This document outlines the design for a Flask web application that allows users to upload a file (e.g., PPTX, PDF), specify a generation mode ("basic" or "full"), and provide custom instructions. The application will convert the uploaded file to Markdown, extract associated assets (images), and then use a Large Language Model (LLM) via LiteLLM to generate a complete Liascript course. The generated course, including the Markdown file and assets, will be made available for download as a Zip file.

## 2\. Goals

  * Provide an intuitive web interface for uploading files and specifying generation parameters.
  * Successfully convert common file types (PPTX, PDF) to Markdown and extract assets using the Markitdown Python library.
  * Integrate with an LLM via LiteLLM to generate Liascript courses.
  * Differentiate between "basic" (direct conversion) and "full" (enriched with interactive elements) course generation modes.
  * Allow users to provide custom prompts to guide the LLM.
  * Package the generated Liascript Markdown and assets into a downloadable Zip file.
  * Utilize `uv` for Python package management.

## 3\. Architecture

The application will consist of the following main components:

1.  **Flask Web Application**: Handles HTTP requests, user interface, file uploads, and orchestrates the overall workflow.
2.  **File Upload & Preprocessing**: Manages uploaded files, ensuring they are of supported types and storing them temporarily.
3.  **Markdown Conversion (Markitdown Python Library)**: Converts the uploaded files into Markdown format and extracts image assets.
4.  **LLM Interaction (LiteLLM)**: Constructs prompts based on user input and the converted Markdown, and communicates with a chosen LLM.
5.  **Liascript Course Generation**: The LLM, guided by specific prompts, generates the Liascript course content.
6.  **Packaging & Download**: Collects the generated Liascript Markdown and all associated assets, and packages them into a Zip file for the user to download.

### 3.1. Technology Stack

  * **Web Framework**: Flask
  * **Python Package Management**: `uv`
  * **File Conversion**: Markitdown Python library (`markitdown`)
  * **LLM API Access**: LiteLLM (`litellm` Python library)
  * **Frontend**: HTML, CSS, JavaScript (for basic interactivity)

## 4\. Detailed Design

### 4.1. User Interface (Frontend)

The UI will be a single-page application with the following elements:

  * **File Upload Field**:
      * Accepts `.pptx` and `.pdf` files.
      * Clear indication of accepted file types.
      * Maximum file size limit (to be determined, e.g., 50MB).
  * **Mode Toggle**:
      * Radio buttons or a toggle switch for selecting "Basic" or "Full" mode.
      * Defaults to "Basic".
  * **Custom Instructions Field**:
      * A text area for users to input custom instructions for the LLM.
      * This can be used to specify tone, target audience, particular focus areas, etc.
  * **Submit Button**:
      * Initiates the course generation process.
  * **Status/Progress Display**:
      * Provides feedback to the user during processing (e.g., "Uploading...", "Converting to Markdown...", "Generating Liascript course...", "Packaging Zip...").
      * Displays any errors encountered.
  * **Download Link**:
      * Appears upon successful generation, allowing the user to download the Zip file.

### 4.2. Backend (Flask Application)

#### 4.2.1. Endpoints

  * **`/` (GET)**: Serves the main HTML page with the upload form.
  * **`/upload` (POST)**:
      * Receives the uploaded file, mode selection, and custom prompt.
      * Validates the file type and size.
      * Saves the uploaded file to a unique temporary directory.
      * Initiates the conversion and generation process.
      * Returns a JSON response indicating success or failure, and eventually the download link or an error message.
  * **`/download/<filename>` (GET)**: Allows users to download the generated Zip file.

#### 4.2.2. File Handling and Temporary Storage

  * Uploaded files will be saved to a unique temporary directory (e.g., using `uuid` for directory names) within a designated `uploads` folder. This directory will also store extracted assets and the final Markdown.
  * The `uploads` folder and its contents should be periodically cleaned up to save server space. A scheduled task (e.g., using APScheduler or a simple cron job) could handle this.

#### 4.2.3. Project Structure (Illustrative)

```
liascript_generator/
├── app.py                 # Main Flask application
├── design.md              # This document
├── requirements.txt       # For uv (uv pip compile requirements.in -o requirements.txt)
├── requirements.in        # High-level dependencies (Flask, litellm, 'markitdown[all]')
├── static/                # CSS, JS files
│   └── style.css
├── templates/             # HTML templates
│   └── index.html
├── uploads/               # Temporary storage for uploaded files and assets (gitignore this)
├── generated_courses/     # Temporary storage for zipped courses (gitignore this)
└── utils/                 # Helper functions
    ├── converter.py       # Markdown conversion logic using Markitdown library
    ├── llm_handler.py     # LiteLLM interaction logic
    └── packager.py        # Zip file creation logic
```

### 4.3. Markdown Conversion (Markitdown Python Library)

  * The `utils/converter.py` module will contain functions to interact with the Markitdown Python library.
  * **Input**: Path to the uploaded file (PPTX or PDF).
  * **Process**:
    1.  Initialize `MarkItDown` class from the `markitdown` library. Configuration options such as `enable_plugins`, `docintel_endpoint` (for PDF), `llm_client`, and `llm_model` (for image descriptions) will be set based on application configuration and requirements.
    2.  Call the `convert()` method with the input file path.
    3.  The `MarkItDown.convert()` method returns a result object. The `result.text_content` will provide the Markdown string.
    4.  The Markitdown library is expected to handle the extraction of images and other assets. It needs to be configured (if options are available) or its default behavior understood to save these assets to a specific subdirectory within the unique temporary upload directory (e.g., `uploads/<uuid>/assets/`). The `converter.py` module will need to manage these asset files.
    5.  The function will need to identify the paths of these extracted assets (which Markitdown should place in a predictable location or provide paths to) and ensure they are correctly referenced in the generated Markdown or collected for packaging.
  * **Output**:
    1.  The main Markdown content as a string.
    2.  A list of filenames/paths of the extracted asset files (relative to the Markdown file within the zip).

### 4.4. LLM Interaction (LiteLLM)

  * The `utils/llm_handler.py` module will manage communication with the LLM via LiteLLM.
  * **Configuration**:
      * LLM provider (e.g., OpenAI, Anthropic, Cohere, a local model). This should be configurable, potentially via environment variables (e.g., `LITELLM_MODEL_NAME`, `OPENAI_API_KEY`).
      * LiteLLM allows for a consistent API across different model providers.
  * **Input**:
    1.  Converted Markdown content.
    2.  List of asset filenames (for context, if needed by the LLM, or to ensure they are referenced correctly in the Liascript output).
    3.  Selected mode ("basic" or "full").
    4.  User's custom instructions.

#### 4.4.1. Prompt Engineering

The core of the Liascript generation lies in the prompts sent to the LLM.

**Common Prompt Header (Included in both modes):**

```
You are an expert in creating educational courses using Liascript.
Your task is to convert the following Markdown content into a complete and valid Liascript course.
The course should be structured logically based on the input content.
Ensure all images and assets are correctly referenced. Asset files will be in an 'assets/' subdirectory relative to the main Liascript Markdown file.
The Markdown content is as follows:

--- BEGIN MARKDOWN ---
{{markdown_content}}
--- END MARKDOWN ---

The available asset files are:
{{asset_filenames_list}}

Custom instructions from the user:
{{custom_instructions}}

Generate ONLY the Liascript Markdown content. Do not include any explanatory text before or after the Liascript code.
The Liascript course should start with a title and can include a table of contents.
Use Liascript features to enhance readability and structure.
For images, use the Liascript format: ![alt text](assets/image_name.png)
```

**Mode-Specific Instructions:**

1.  **Basic Mode Prompt Addendum:**

    ````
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
    ````

    ```
    
    ```

2.  **Full Mode Prompt Addendum:**

    ```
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
    ```

**Liascript Specifics to Emphasize to LLM:**

  * **Slides/Sections**: Liascript courses are typically divided by `---` (horizontal rule in Markdown) for slide breaks or new sections.
  * **Speaker Notes**: `Your notes here.`
  * **Effects/Animations**: \`\` (though might be too complex for initial LLM generation without very specific instructions).
  * **Code Blocks**: Liascript uses standard Markdown code blocks. The LLM should be instructed to preserve language identifiers for syntax highlighting.
  * **Tables**: Standard Markdown tables.
  * **Mathematical Formulas**: Use LaTeX: `$$E=mc^2$$` or `$E=mc^2$`.

#### 4.4.2. LLM API Call

  * The `llm_handler.py` will use `litellm.completion()` to send the constructed prompt to the chosen LLM.
  * Error handling (API errors, timeouts, content filtering) from LiteLLM needs to be implemented.
  * The response from the LLM (the Liascript Markdown string) will be captured.

### 4.5. Liascript Course Generation

This is primarily the output of the LLM. The quality of the generated Liascript course will heavily depend on:

1.  The quality of the Markdown conversion.
2.  The effectiveness of the prompts.
3.  The capabilities of the chosen LLM.

The generated Liascript Markdown will be a single `.md` file (e.g., `course.md`).

### 4.6. Packaging and Download (`utils/packager.py`)

  * **Input**:
    1.  Generated Liascript Markdown string.
    2.  The list of asset filenames and their actual files from the temporary directory (e.g., `uploads/<uuid>/assets/`).
  * **Process**:
    1.  Create a new temporary directory for packaging (e.g., `generated_courses/<uuid>/`).
    2.  Save the Liascript Markdown string as `README.md` (or `course.md` - Liascript typically uses `README.md` as the entry point if served from a directory) within this packaging directory.
    3.  Create an `assets` subdirectory within the packaging directory.
    4.  Copy all extracted asset files from `uploads/<uuid>/assets/` into `generated_courses/<uuid>/assets/`.
    5.  Create a Zip archive of the packaging directory (`generated_courses/<uuid>/`). The Zip file should contain `README.md` (or `course.md`) at its root, and an `assets/` folder containing all images.
        Example Zip structure:
        ```
        course.zip/
        ├── README.md  (or course.md)
        └── assets/
            ├── image1.png
            ├── image2.jpg
            └── ...
        ```
  * **Output**: Path to the generated Zip file.
  * The Flask app will then provide this Zip file for download using `send_file` or `send_from_directory`.

### 4.7. `uv` for Package Management

  * A `requirements.in` file will list direct dependencies:
    ```
    flask
    litellm
    markitdown[all]
    # any other direct dependencies e.g. openai, anthropic if used directly with litellm
    python-dotenv # (for managing API keys locally)
    ```
  * `uv pip compile requirements.in -o requirements.txt` will generate the `requirements.txt` lock file.
  * `uv venv` can be used to create a virtual environment.
  * `uv pip sync requirements.txt` will install packages into the virtual environment.

### 4.8. Markitdown Integration Details

  * **Installation**: The Markitdown library is installed via pip: `pip install 'markitdown[all]'`. This command should be included in the `requirements.in` file.

  * **Python API Usage**: The `utils/converter.py` module will use the Markitdown Python API.

    ```python
    # utils/converter.py (conceptual)
    from markitdown import MarkItDown
    # Potentially: from openai import OpenAI # If using Markitdown's LLM features for image descriptions
    import os
    import shutil # For copying assets if Markitdown saves them to a different temp location first

    def convert_to_markdown(file_path, unique_upload_dir, app_config):
        """
        Converts the uploaded file to Markdown using the Markitdown Python library
        and manages associated assets.

        Args:
            file_path (str): Path to the uploaded file.
            unique_upload_dir (str): Path to the unique directory for this upload.
            app_config (dict): Application configuration (e.g., for DocIntel endpoint).

        Returns:
            tuple: (markdown_content_string, list_of_relative_asset_paths)
        """
        assets_output_dir = os.path.join(unique_upload_dir, "assets")
        os.makedirs(assets_output_dir, exist_ok=True)

        # Initialize MarkItDown
        # Configuration for MarkItDown can be passed here based on app_config or file type
        # For example, for PDFs, a Document Intelligence endpoint might be needed.
        # For image description features, llm_client and llm_model would be needed.
        md_converter_args = {"enable_plugins": False} # Default, can be configurable
        if file_path.lower().endswith(".pdf") and app_config.get("DOCINTEL_ENDPOINT"):
            md_converter_args["docintel_endpoint"] = app_config["DOCINTEL_ENDPOINT"]

        # Example: if app needs image descriptions via Markitdown's LLM feature
        # if app_config.get("USE_MARKITDOWN_LLM_IMG_DESC") and app_config.get("OPENAI_API_KEY"):
        #     from openai import OpenAI
        #     client = OpenAI() # API key typically picked from env
        #     md_converter_args["llm_client"] = client
        #     md_converter_args["llm_model"] = app_config.get("MARKITDOWN_LLM_MODEL", "gpt-4o")

        md = MarkItDown(**md_converter_args)

        try:
            # Markitdown is expected to save assets relative to a location or
            # provide information about them. We need to ensure they end up in 'assets_output_dir'
            # and that their paths are correctly captured.
            # The library's behavior regarding asset output paths needs to be confirmed.
            # If it saves assets to the CWD or a specific output dir, we might need to
            # tell it to use `assets_output_dir` or move files after conversion.
            # For this design, we assume Markitdown can be influenced or its output
            # can be managed to place assets into `assets_output_dir`.

            # Let's assume Markitdown, when converting a file, might create an assets folder
            # in the same directory as the input file or in its working directory.
            # The key is that `result.text_content` should reference assets with paths
            # that we can make consistent for the zip file (e.g., "assets/image.png").

            # Placeholder for actual asset path management with Markitdown:
            # Some libraries allow specifying an output directory for assets directly.
            # If markitdown.convert itself handles placing assets in a subfolder (e.g. 'assets')
            # relative to the output markdown, or if 'result' contains asset info:
            result = md.convert(file_path) # This might create assets in CWD/assets or similar
            markdown_content = result.text_content

            # After conversion, we need to collect all assets.
            # Markitdown might save assets in a default location (e.g., ./assets_output relative to where it's run)
            # or the `result` object might contain information about generated assets.
            # This part is crucial and depends on Markitdown's detailed API behavior.
            # For now, let's assume we need to find them and move them to our desired `assets_output_dir`.

            # Example logic (highly dependent on actual Markitdown behavior):
            # If Markitdown creates assets in a folder like `source_file_location/assets_output/`
            # source_dir = os.path.dirname(file_path)
            # markitdown_assets_temp_dir = os.path.join(source_dir, "assets_output") # Hypothetical
            #
            # asset_files = []
            # if os.path.exists(markitdown_assets_temp_dir):
            #     for item in os.listdir(markitdown_assets_temp_dir):
            #         shutil.move(os.path.join(markitdown_assets_temp_dir, item), os.path.join(assets_output_dir, item))
            #         asset_files.append(os.path.join("assets", item)) # Relative path for zip
            #     shutil.rmtree(markitdown_assets_temp_dir) # Clean up Markitdown's temp asset dir

            # A more ideal scenario: Markitdown provides asset paths in `result` or has an option
            # to specify asset output directory.
            # For now, we'll assume assets are somehow collected into `assets_output_dir`
            # and `markdown_content` uses relative paths like `assets/image.png`.

            # Scan `assets_output_dir` to list the assets for packaging.
            # This assumes Markitdown (or our wrapper logic) places assets there.
            collected_asset_files = []
            if os.path.exists(assets_output_dir):
                for item in os.listdir(assets_output_dir):
                    collected_asset_files.append(os.path.join("assets", item))

            # It's critical that the paths in `markdown_content` match these `collected_asset_files` paths.
            # Markitdown might need to be configured for this, or post-processing of
            # markdown_content might be required to adjust paths if they are absolute or different.
            # For example, if Markitdown produces "![alt](./image.png)" and image is moved to "assets/image.png",
            # the path in markdown needs to become "![alt](assets/image.png)".
            # This path adjustment logic will be vital.

            return markdown_content, collected_asset_files

        except Exception as e:
            # Handle errors from Markitdown conversion
            raise Exception(f"Markitdown conversion failed: {str(e)}")

    ```

    The precise handling of assets (where Markitdown saves them, how it references them in the Markdown, and how `converter.py` collects them and ensures consistent relative paths for the final Zip archive) is the most critical part of this integration and will require experimentation with the `markitdown` library. The goal is to have `markdown_content` that correctly refers to assets stored in an `assets/` subfolder within the final Zip file.

### 4.9. Error Handling and User Feedback

  * **File Upload Errors**: Invalid file type, file too large.
  * **Conversion Errors**: Markitdown library fails to convert the file or extract assets correctly.
  * **LLM Errors**: API key issues, model not available, content moderation flags, rate limits, LLM produces invalid/empty output.
  * **Packaging Errors**: Issues creating the Zip file.
  * Clear messages should be displayed to the user on the frontend. Logging on the backend is crucial for debugging.
  * A `try...except` block structure should be used for all major operations (file processing, conversion, LLM call, packaging).

### 4.10. Configuration

  * **`config.py` or Environment Variables**:
      * `FLASK_SECRET_KEY`
      * `UPLOAD_FOLDER`
      * `GENERATED_COURSES_FOLDER`
      * `MAX_CONTENT_LENGTH` (for file uploads)
      * `LITELLM_MODEL_NAME` (e.g., `gpt-3.5-turbo`, `claude-2`)
      * API keys for the respective LLM provider (e.g., `OPENAI_API_KEY`). LiteLLM can pick these up from environment variables.
      * `DOCINTEL_ENDPOINT` (optional, for Markitdown PDF conversion with Document Intelligence)
      * `USE_MARKITDOWN_LLM_IMG_DESC` (boolean, optional, to enable Markitdown's image description feature)
      * `MARKITDOWN_LLM_MODEL` (optional, model for Markitdown's image description, e.g., `gpt-4o`)

## 5\. Liascript Structure and Features

The LLM prompts will instruct the model on how to structure the Liascript course. Key Liascript features to leverage (especially in "Full" mode):

  * **Metadata Header**:
    ```yaml
    ---
    title: Course Title from LLM
    version: 1.0.0
    author: Generated by AI
    description: A brief description of the course.
    lang: en
    mode: Presentation | Book
    licence: CC-BY-SA
    logo: assets/logo.png (optional, if a logo is an asset)
    ---
    ```
    (The LLM might need to be explicitly told to generate this or a simpler version).
  * **Sections/Slides**: Separated by `---`.
  * **Speaker Notes**: \`\`
  * **Quizzes**:
      * Single Choice: `?[(Question)]( ) Opt1 [(X)] Opt2 ( ) Opt3`
      * Multiple Choice: `?[X(Question)]([X]) Opt1 ([X]) Opt2 ([ ]) Opt3`
      * Text Input: `?{Enter your answer}`
  * **Interactive Elements**:
      * Surveys/Polls: `(!?Survey Title)[Option1, Option2]`
      * Code Execution (if relevant to content, Python by default):
        ````liascript
        ```python
        print("Hello from Liascript")
        ````
        \<button\>Run\</button\>
        ```
        ```
      * Embeds: `@youtube(video_id)`, `@vimeo(video_id)`, `@wikipedia(Article_Name)`
  * **Formatting/Blocks**:
      * Notes: `!> This is an important note.`
      * Warnings: `X> Be careful with this.`
      * Questions: `?-> What do you think about...?`
      * Objectives: `O-> By the end of this section, you will be able to...`
  * **Voice Output**: `{{speak: This text will be read aloud.}}` - LLM could be instructed to use this for key definitions or summaries.
  * **ASCII Art & Diagrams**: Liascript supports various diagram types via `@[ কাত ]`. The LLM could be prompted to generate these if the content is suitable (e.g., flowcharts, simple diagrams).
    ```liascript
    @[ditaa]
    +--------+   +-------+    +-------+
    |        | --+ ditaa +--> |       |
    |  Text  |   +-------+    |diagram|
    |Document|   |!magic!|    |       |
    |     {d}|   |       |    |       |
    +---+----+   +-------+    +-------+
        :                         ^
        |       Lots of work      |
        +-------------------------+
    ```
  * **Table of Contents**: Can be automatically generated by Liascript using `@[toc]` or `@[toc](max-depth)`. The LLM can be instructed to place this at the beginning.

The LLM should be prompted to make decisions about *where* to place these elements in "Full" mode to make the course pedagogically sound.

## 6\. Security Considerations

  * **File Uploads**:
      * Sanitize filenames.
      * Validate file types (check magic numbers, not just extension).
      * Limit file size.
      * Store uploaded files in a non-executable location outside the web root if possible, or with restricted permissions.
      * Use a library like `Werkzeug`'s `secure_filename`.
  * **LLM Interaction**:
      * Be mindful of prompt injection if user input is directly used in critical parts of the prompt. The custom instructions field is a potential vector. While less critical for this application's output (Markdown), it's good practice to be aware.
      * Cost control: LLM calls can be expensive. Implement safeguards if this were a public-facing, high-traffic app (e.g., rate limiting, user quotas). For this project, direct cost from API keys is the main concern.
  * **Dependencies**: Keep all dependencies, including `uv`, Flask, LiteLLM, and Markitdown, up to date to patch security vulnerabilities.
  * **Temporary Files**: Ensure temporary files and directories are securely created (e.g., `tempfile` module in Python) and cleaned up promptly.
  * **Output Sanitization**: While the output is a Zip of Markdown and assets, ensure that filenames within the Zip are also sanitized to prevent path traversal issues if unzipped on vulnerable systems (though standard Zip libraries usually handle this).

## 7\. Development and Deployment Plan (High-Level)

1.  **Setup**:
      * Initialize `uv` project, set up virtual environment.
      * Install Flask, LiteLLM, and `markitdown[all]`.
2.  **Core Flask App**:
      * Basic HTML template for upload.
      * File upload endpoint and saving logic.
3.  **Markdown Conversion**:
      * Integrate Markitdown Python library in `utils/converter.py`.
      * Test with sample PPTX and PDF files.
      * Crucially, figure out asset extraction paths and ensure they are correctly managed and referenced in the output Markdown (for later packaging).
4.  **LLM Integration**:
      * Set up LiteLLM with an initial LLM provider (e.g., OpenAI).
      * Develop the prompt engineering logic for "basic" and "full" modes.
      * Implement `llm_handler.py`.
5.  **Liascript Generation**:
      * Connect Markdown output to LLM input.
      * Refine prompts based on LLM output quality.
6.  **Packaging**:
      * Implement `packager.py` to create the Zip file, ensuring assets are correctly placed in an `assets/` subfolder.
      * Add download functionality to Flask.
7.  **Frontend Polish**:
      * Improve UI/UX, add status updates, error messages.
8.  **Testing**:
      * Unit tests for utility functions (converter, packager, parts of llm\_handler).
      * Integration tests for the upload-to-download flow.
9.  **Documentation**:
      * README for setup and usage.
10. **Deployment (Optional - for local use, `flask run` might be sufficient)**:
      * Consider Gunicorn or Waitress for a more robust WSGI server if deploying.
      * Containerization with Docker could be an option.

## 8\. Future Enhancements (Out of Scope for Initial Version)

  * Support for more input file types (e.g., DOCX, plain text, other Markdown flavors).
  * More sophisticated asset handling (e.g., optimizing images).
  * User accounts and saved history of generated courses.
  * Direct Liascript preview within the app.
  * Choice of different LLM models/providers directly from the UI.
  * Advanced Liascript feature toggles (e.g., "add voiceovers," "generate diagrams").
  * Batch processing of multiple files.
  * More robust error recovery and retry mechanisms.
  * Post-processing of Markitdown output to ensure asset paths are relative and correct for Liascript (e.g., all point to `assets/filename.ext`).

## 9\. Key Challenges & Unknowns

  * **Markitdown Asset Handling**: The primary challenge will be understanding and correctly managing how the Markitdown Python library outputs assets (images, etc.). Specifically:
      * Where are assets saved by default or by configuration?
      * How are assets referenced in the `result.text_content`? (Are paths absolute, relative to source, relative to CWD?)
      * How to reliably collect all assets and place them into the `assets/` subdirectory for the final Zip package.
      * How to ensure the Markdown content correctly uses relative paths (e.g., `assets/image.png`) that will work within the Liascript Zip structure. This might require post-processing of the Markdown text from Markitdown.
  * **LLM Prompt Engineering**: Achieving consistent, high-quality Liascript output, especially for "Full" mode, will require iterative prompt refinement. The LLM's ability to understand and correctly apply Liascript syntax for various features (quizzes, interactive elements) based on the documentation needs to be tested.
  * **LLM Output Validity**: Ensuring the LLM generates syntactically correct Liascript that doesn't break Liascript renderers. Some post-processing or validation might be needed, though this is complex.
  * **Handling Large Files/Long Content**: Performance of Markitdown and LLM token limits for very large input files. Chunking or summarizing content before sending to LLM might be necessary for extremely large inputs, but this adds complexity.

This design provides a comprehensive plan for developing the Liascript Course Generator application. The next steps involve setting up the project structure and beginning implementation of the core components, with a strong focus on understanding Markitdown's asset handling behavior.
