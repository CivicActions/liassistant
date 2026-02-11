import os
from pathlib import Path
import logging
from typing import Tuple, List, Dict, Any
import re

from docling.backend.pypdfium2_backend import PyPdfiumDocumentBackend
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling_core.types.doc.document import ContentLayer
from docling.document_converter import (
    DocumentConverter,
    PdfFormatOption,
    WordFormatOption,
    PowerpointFormatOption,
    HTMLFormatOption,
    MarkdownFormatOption,
)
from docling.pipeline.simple_pipeline import SimplePipeline
from docling.pipeline.standard_pdf_pipeline import StandardPdfPipeline
from docling_core.types.doc import PictureItem, TableItem, CodeItem, TextItem, ImageRefMode

# Configure logger
logger = logging.getLogger(__name__)

class ConversionError(Exception):
    """Exception raised when conversion to markdown fails."""
    pass

def convert_to_markdown(
    uploaded_file_path: str, 
    unique_session_dir: str, 
    app_config: Dict[str, Any]
) -> Tuple[str, List[str]]:
    """
    Convert uploaded file to markdown and extract assets using docling library.
    
    Args:
        uploaded_file_path (str): Path to the source file
        unique_session_dir (str): Directory where generated files will be stored
        app_config (dict): Application configuration settings
        
    Returns:
        Tuple[str, List[str]]: A tuple containing:
            - markdown_content (str): Markdown representation of the converted document
            - asset_files_list (list): List of relative paths to extracted assets
            
    Raises:
        ConversionError: If conversion fails for any reason
    """
    try:
        # Create output directory if it doesn't exist
        output_dir = Path(unique_session_dir)
        assets_dir = output_dir / "assets"
        output_dir.mkdir(exist_ok=True, parents=True)
        assets_dir.mkdir(exist_ok=True)
        
        # Get file extension and validate it before proceeding
        input_path = Path(uploaded_file_path)
        file_extension = input_path.suffix.lower().lstrip('.')
        
        # Check if file extension is supported before attempting conversion
        supported_formats = {
            "pdf": InputFormat.PDF,
            "docx": InputFormat.DOCX,
            "pptx": InputFormat.PPTX,
            "html": InputFormat.HTML,
            "md": InputFormat.MD,
            "png": InputFormat.IMAGE,
            "jpg": InputFormat.IMAGE,
            "jpeg": InputFormat.IMAGE,
            "gif": InputFormat.IMAGE,
            "asciidoc": InputFormat.ASCIIDOC,
            "csv": InputFormat.CSV,
        }
        
        if file_extension not in supported_formats:
            raise ConversionError(f"Unsupported file format: {file_extension}")

        # Set up pipeline options for image generation and enrichment
        pdf_pipeline_options = PdfPipelineOptions()
        pdf_pipeline_options.images_scale = 2.0  # Higher resolution images
        pdf_pipeline_options.generate_page_images = True
        pdf_pipeline_options.generate_picture_images = True
        pdf_pipeline_options.generate_table_images = True  # Generate images for tables
        
        # Enable content enrichment (can be disabled via config for faster testing)
        enable_enrichment = app_config.get("enable_enrichment", True)
        pdf_pipeline_options.do_code_enrichment = enable_enrichment
        pdf_pipeline_options.do_formula_enrichment = enable_enrichment
        pdf_pipeline_options.do_picture_description = enable_enrichment
        
        # Configure the SmolVLM model for image captioning (only when enrichment is enabled)
        if enable_enrichment:
            from docling.datamodel.pipeline_options import smolvlm_picture_description
            pdf_pipeline_options.picture_description_options = smolvlm_picture_description
        
        # Create the document converter with configured formats and enrichment options
        doc_converter = DocumentConverter(
            allowed_formats=list(supported_formats.values()),
            format_options={
                InputFormat.PDF: PdfFormatOption(
                    pipeline_cls=StandardPdfPipeline, 
                    backend=PyPdfiumDocumentBackend,
                    pipeline_options=pdf_pipeline_options
                ),
                InputFormat.DOCX: WordFormatOption(
                    pipeline_cls=SimplePipeline,
                    pipeline_options=pdf_pipeline_options  # Use same options for DOCX
                ),
                InputFormat.PPTX: PowerpointFormatOption(
                    pipeline_options=pdf_pipeline_options  # Use same options for PPTX
                ),
                InputFormat.HTML: HTMLFormatOption(
                    pipeline_options=pdf_pipeline_options  # Use same options for HTML
                ),
                InputFormat.MD: MarkdownFormatOption(
                    pipeline_options=pdf_pipeline_options  # Use same options for MD
                ),
            },
        )
        
        logger.info(f"Converting file: {uploaded_file_path}")
        
        # Convert the file
        conv_result = doc_converter.convert(input_path)
        
        if not conv_result:
            raise ConversionError(f"Failed to convert {uploaded_file_path}. No conversion result returned.")
        
        # Get the base filename
        base_filename = input_path.stem
        
        # Extract and save assets (images, tables, etc.)
        asset_files_list = []
        
        # Extract pictures and tables
        picture_counter = 0

        # Content layers (BODY, FURNATURE) are used to include speakers notes for PowerPoint, but not for other formats
        included_content_layers = [ContentLayer.BODY]
        if conv_result.input.format == InputFormat.PPTX:
            included_content_layers.append(ContentLayer.FURNITURE)
        
        # First get the raw markdown content - this will have image placeholders
        raw_markdown_content = conv_result.document.export_to_markdown(image_mode=ImageRefMode.PLACEHOLDER, included_content_layers=included_content_layers)

        # Now process pictures, tables, code blocks and formulas from the document and replace placeholders
        picture_counter = 0
        table_counter = 0
        code_counter = 0
        formula_counter = 0
        image_placeholders = []
        code_blocks = []
        formulas = []
        
        # Iterate through all document elements
        for element, _ in conv_result.document.iterate_items():
            # Process images with enhanced captions
            if isinstance(element, PictureItem):
                picture_counter += 1
                # Generate image filename
                image_filename = f"{base_filename}_picture_{picture_counter}.png"
                image_path = assets_dir / image_filename
                rel_path = f"assets/{image_filename}"
                
                try:
                    # Get and save the image
                    image = element.get_image(conv_result.document)
                    if image:
                        with image_path.open('wb') as img_file:
                            image.save(img_file, "PNG")
                        
                        # Add to asset list
                        asset_files_list.append(rel_path)
                        
                        # Get AI-generated caption if available, or fallback to existing caption
                        ai_caption = element.description if hasattr(element, 'description') and element.description else None
                        manual_caption = element.caption_text(conv_result.document) if hasattr(element, 'caption_text') else None
                        
                        # Choose the best available caption
                        caption = ai_caption or manual_caption or "Image"
                        
                        # Store the placeholder and its replacement
                        image_placeholders.append((
                            "<!-- image -->", 
                            f"![{caption}]({rel_path})"
                        ))
                        
                        logger.debug(f"Extracted picture {picture_counter}: {caption}")
                except Exception as img_err:
                    logger.warning(f"Failed to extract picture {picture_counter}: {str(img_err)}")
            
            # Process code blocks with language detection
            elif isinstance(element, CodeItem):
                code_counter += 1
                code_text = element.text_content(conv_result.document)
                code_language = element.code_language if hasattr(element, 'code_language') and element.code_language else ""
                
                # Create markdown code block with language specification
                code_block = f"```{code_language}\n{code_text}\n```"
                
                # Add a unique identifier for this code block
                placeholder = f"<!-- code-block-{code_counter} -->"
                raw_markdown_content = raw_markdown_content.replace(element.text_content(conv_result.document), placeholder, 1)
                code_blocks.append((placeholder, code_block))
                
                logger.debug(f"Extracted code block {code_counter} with language: {code_language}")
            
            # Process formulas with LaTeX
            elif isinstance(element, TextItem) and hasattr(element, 'label') and element.label == "FORMULA":
                formula_counter += 1
                formula_text = element.text_content(conv_result.document)
                
                # Get LaTeX representation if available
                latex_formula = element.latex if hasattr(element, 'latex') and element.latex else formula_text
                
                # Create markdown LaTeX formula
                if "\n" in latex_formula:
                    # Display math mode for multi-line formulas
                    formula_md = f"$$\n{latex_formula}\n$$"
                else:
                    # Inline math mode for single-line formulas
                    formula_md = f"${latex_formula}$"
                
                # Add a unique identifier for this formula
                placeholder = f"<!-- formula-{formula_counter} -->"
                raw_markdown_content = raw_markdown_content.replace(formula_text, placeholder, 1)
                formulas.append((placeholder, formula_md))
                
                logger.debug(f"Extracted formula {formula_counter}: {latex_formula}")
        
        # Replace placeholders with proper content
        markdown_content = raw_markdown_content
        
        # Replace image placeholders with actual image references
        for placeholder, replacement in image_placeholders:
            markdown_content = markdown_content.replace(placeholder, replacement, 1)
            
        # Replace code block placeholders with formatted code blocks
        for placeholder, replacement in code_blocks:
            markdown_content = markdown_content.replace(placeholder, replacement, 1)
            
        # Replace formula placeholders with LaTeX formulas
        for placeholder, replacement in formulas:
            markdown_content = markdown_content.replace(placeholder, replacement, 1)
        
        # Save updated markdown to output directory
        md_output_path = output_dir / f"{base_filename}.md"
        with md_output_path.open("w", encoding="utf-8") as fp:
            fp.write(markdown_content)
        
        logger.info(f"Successfully converted {uploaded_file_path} with {len(asset_files_list)} assets")
        return markdown_content, asset_files_list
        
    except Exception as e:
        error_msg = f"Failed to convert {uploaded_file_path}: {str(e)}"
        logger.error(error_msg)
        raise ConversionError(error_msg) from e
