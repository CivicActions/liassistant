"""
Converter module for transforming uploaded files to Markdown using the MarkItDown library.
Handles file conversion and asset management for Liascript course generation.
"""
import os
import re
import shutil
import logging
from markitdown import MarkItDown

logger = logging.getLogger(__name__)

class ConversionError(Exception):
    """Custom exception for handling errors during file conversion."""
    pass

def convert_to_markdown(uploaded_file_path, unique_session_dir, app_config):
    """
    Convert an uploaded file to Markdown and handle asset files.
    
    Args:
        uploaded_file_path (str): Path to the uploaded file.
        unique_session_dir (str): Directory for storing generated files and assets.
        app_config (dict): Flask app configuration dictionary.
        
    Returns:
        tuple: (markdown_content, collected_asset_files)
            - markdown_content (str): The generated markdown content.
            - collected_asset_files (list): List of relative asset file paths.
            
    Raises:
        ConversionError: If conversion fails.
    """
    try:
        # Create assets directory
        assets_output_dir = os.path.join(unique_session_dir, "assets")
        os.makedirs(assets_output_dir, exist_ok=True)
        
        # Configure MarkItDown based on app_config
        md_converter_args = {"enable_plugins": False}
        
        # Add any additional configuration from app_config
        if app_config.get('DOCINTEL_ENDPOINT'):
            md_converter_args['docintel_endpoint'] = app_config.get('DOCINTEL_ENDPOINT')
        
        # Initialize converter and convert file
        md = MarkItDown(**md_converter_args)
        result = md.convert(uploaded_file_path)
        markdown_content = result.text_content
        
        # Handle assets
        collected_asset_files = []
        
        # Process images from result
        if hasattr(result, 'images') and result.images:
            for i, image_data in enumerate(result.images):
                # Generate a unique filename
                image_filename = f"image_{i+1}.png"
                asset_path = os.path.join(assets_output_dir, image_filename)
                
                # Save image data to file
                with open(asset_path, 'wb') as f:
                    f.write(image_data)
                
                # Track the asset
                relative_path = f"assets/{image_filename}"
                collected_asset_files.append(relative_path)
        
        # Process files from result (if available)
        if hasattr(result, 'files') and result.files:
            for i, (file_name, file_data) in enumerate(result.files.items()):
                # Determine file extension
                file_ext = os.path.splitext(file_name)[1]
                if not file_ext:
                    file_ext = '.bin'  # Default extension if none is provided
                    
                # Create a unique filename
                asset_filename = f"asset_{i+1}{file_ext}"
                asset_path = os.path.join(assets_output_dir, asset_filename)
                
                # Save file data
                with open(asset_path, 'wb') as f:
                    f.write(file_data)
                
                # Track the asset
                relative_path = f"assets/{asset_filename}"
                collected_asset_files.append(relative_path)
                
                # Replace references in markdown
                if file_name in markdown_content:
                    markdown_content = markdown_content.replace(file_name, relative_path)
        
        # Process media files that might be saved by markitdown to a temp location
        # This is a fallback mechanism if result.images or result.files don't contain all assets
        if hasattr(result, 'media_dir') and result.media_dir:
            media_dir = result.media_dir
            if os.path.exists(media_dir):
                for filename in os.listdir(media_dir):
                    src_path = os.path.join(media_dir, filename)
                    if os.path.isfile(src_path):
                        dest_path = os.path.join(assets_output_dir, filename)
                        shutil.copy2(src_path, dest_path)
                        relative_path = f"assets/{filename}"
                        collected_asset_files.append(relative_path)
                        
                        # Replace any absolute paths in markdown content with relative ones
                        absolute_path_pattern = re.escape(src_path)
                        markdown_content = re.sub(absolute_path_pattern, relative_path, markdown_content)
        
        # Update image links in markdown to ensure they use the correct relative path format
        # Look for image markdown patterns like ![alt text](path/to/image.jpg)
        image_pattern = r'!\[([^\]]*)\]\((?!assets/)([^)]+)\)'
        
        def replace_image_path(match):
            alt_text = match.group(1)
            path = match.group(2)
            filename = os.path.basename(path)
            # Check if the file exists in our assets directory
            if os.path.exists(os.path.join(assets_output_dir, filename)):
                return f"![{alt_text}](assets/{filename})"
            return match.group(0)  # Return unchanged if not found
        
        markdown_content = re.sub(image_pattern, replace_image_path, markdown_content)
        
        # Debug output: log the complete markdown content and asset files
        logger.debug(f"=== BEGIN CONVERTED MARKDOWN CONTENT ===\n{markdown_content}\n=== END CONVERTED MARKDOWN CONTENT ===")
        logger.debug(f"=== LIST OF COLLECTED ASSET FILES ===\n{collected_asset_files}\n=== END ASSET FILES LIST ===")
        
        # Return processed markdown and asset list
        return markdown_content, collected_asset_files
        
    except Exception as e:
        logger.error(f"Error converting file {uploaded_file_path}: {str(e)}")
        raise ConversionError(f"Failed to convert {os.path.basename(uploaded_file_path)}: {str(e)}")
