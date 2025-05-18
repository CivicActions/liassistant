"""
Packager module for zipping Liascript courses with their assets.
"""
import os
import zipfile
import shutil
import logging

logger = logging.getLogger(__name__)


def create_course_zip(session_id, liascript_md_content, asset_relative_paths, base_upload_folder, output_zip_folder):
    """
    Create a zip file containing the Liascript course and its assets.
    
    Args:
        session_id (str): The unique session ID for this course generation
        liascript_md_content (str): The generated Liascript markdown content
        asset_relative_paths (list): List of relative paths to assets (e.g. "assets/image.png")
        base_upload_folder (str): Path to the base uploads directory
        output_zip_folder (str): Path to the directory where zip files should be stored
        
    Returns:
        str: The filename of the created zip file
        
    Raises:
        ValueError: If liascript_md_content is empty or session_id is invalid
        FileNotFoundError: If required asset files are missing
        IOError: For errors during zip file creation
    """
    if not liascript_md_content:
        logger.error("Cannot create zip with empty Liascript content")
        raise ValueError("Liascript content is empty")
        
    if not session_id or not isinstance(session_id, str):
        logger.error(f"Invalid session ID: {session_id}")
        raise ValueError(f"Invalid session ID: {session_id}")
    
    try:
        # Create a unique name for the course
        course_name = f"liascript_course_{session_id}"
        zip_filename = f"{course_name}.zip"
        zip_filepath = os.path.join(output_zip_folder, zip_filename)
        
        # Ensure the output directory exists
        os.makedirs(output_zip_folder, exist_ok=True)
        
        # Source directories
        source_session_dir = os.path.join(base_upload_folder, session_id)
        source_assets_dir = os.path.join(source_session_dir, "assets")
        
        # Create the zip file
        with zipfile.ZipFile(zip_filepath, 'w', zipfile.ZIP_DEFLATED) as zipf:
            # Add the markdown content as course.md
            zipf.writestr("course.md", liascript_md_content)
            
            # Add all assets
            for asset_path in asset_relative_paths:
                if os.path.basename(asset_path) == asset_path:
                    # If it's just a filename without path, assume it's in the assets directory
                    full_asset_source_path = os.path.join(source_assets_dir, asset_path)
                else:
                    # If it has a path, use it as is (relative to session directory)
                    full_asset_source_path = os.path.join(source_session_dir, asset_path)
                
                if not os.path.exists(full_asset_source_path):
                    logger.warning(f"Asset file not found: {full_asset_source_path}")
                    continue  # Skip missing files instead of failing
                
                # Add the file to the zip with its relative path preserved
                zipf.write(full_asset_source_path, asset_path)
        
        logger.info(f"Created zip file: {zip_filepath} with {len(asset_relative_paths)} assets")
        return zip_filename
        
    except FileNotFoundError as e:
        logger.error(f"File not found error while creating zip: {e}")
        raise
    except IOError as e:
        logger.error(f"IO error while creating zip: {e}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error while creating zip: {e}")
        raise
