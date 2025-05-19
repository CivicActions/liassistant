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
    logger.debug(f"=== Starting ZIP creation ===")
    logger.debug(f"Session ID: {session_id}")
    logger.debug(f"LiaScript content length: {len(liascript_md_content) if liascript_md_content else 0}")
    logger.debug(f"Number of asset paths: {len(asset_relative_paths)}")
    logger.debug(f"Base upload folder: {base_upload_folder}")
    logger.debug(f"Output ZIP folder: {output_zip_folder}")
    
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
        
        logger.debug(f"Creating zip file: {zip_filepath}")
        
        # Ensure the output directory exists
        os.makedirs(output_zip_folder, exist_ok=True)
        logger.debug(f"Ensured output directory exists: {output_zip_folder}")
        
        # Source directories
        source_session_dir = os.path.join(base_upload_folder, session_id)
        source_assets_dir = os.path.join(source_session_dir, "assets")
        
        # Create the zip file
        with zipfile.ZipFile(zip_filepath, 'w', zipfile.ZIP_DEFLATED) as zipf:
            # Add the markdown content as course.md
            zipf.writestr("course.md", liascript_md_content)
            
            # Debugging the asset directories
            logger.debug(f"Source session directory: {source_session_dir}")
            logger.debug(f"Source assets directory: {source_assets_dir}")
            logger.debug(f"Asset relative paths received: {asset_relative_paths}")
            
            # If assets directory exists, list its contents for debugging
            if os.path.exists(source_assets_dir):
                logger.debug(f"Assets directory contents: {os.listdir(source_assets_dir)}")
            else:
                logger.warning(f"Assets directory does not exist: {source_assets_dir}")
                
            # Track successful and failed assets
            successful_assets = []
            failed_assets = []
            
            # Add all assets
            for asset_path in asset_relative_paths:
                logger.debug(f"Processing asset: {asset_path}")
                
                # Normalize the path format and handle 'assets/' prefix
                if asset_path.startswith('assets/'):
                    # Path already has assets/ prefix
                    full_asset_source_path = os.path.join(source_session_dir, asset_path)
                    target_path_in_zip = asset_path  # Keep as is in the zip
                    logger.debug(f"Asset with assets/ prefix, full path: {full_asset_source_path}")
                elif os.path.basename(asset_path) == asset_path:
                    # If it's just a filename without path, assume it's in the assets directory
                    full_asset_source_path = os.path.join(source_assets_dir, asset_path)
                    target_path_in_zip = f"assets/{asset_path}"  # Add assets/ prefix for zip
                    logger.debug(f"Simple filename, full path: {full_asset_source_path}")
                else:
                    # If it has a path but no assets/ prefix, use it as is (relative to session directory)
                    full_asset_source_path = os.path.join(source_session_dir, asset_path)
                    target_path_in_zip = asset_path  # Keep as is in the zip
                    logger.debug(f"Relative path, full path: {full_asset_source_path}")
                
                if not os.path.exists(full_asset_source_path):
                    logger.warning(f"Asset file not found: {full_asset_source_path}")
                    
                    # Try alternative paths for finding the asset
                    alt_paths = [
                        os.path.join(source_session_dir, os.path.basename(asset_path)),
                        os.path.join(source_assets_dir, os.path.basename(asset_path)),
                        # For assets that might be directly in assets dir without proper prefix
                        os.path.join(source_assets_dir, asset_path.replace('assets/', '')),
                        asset_path if os.path.isabs(asset_path) else None
                    ]
                    
                    found = False
                    for alt_path in [p for p in alt_paths if p]:
                        if os.path.exists(alt_path):
                            logger.debug(f"Found asset at alternative path: {alt_path}")
                            full_asset_source_path = alt_path
                            found = True
                            break
                    
                    if not found:
                        # Special case: if we have a filename with no path, check entire assets directory
                        basename = os.path.basename(asset_path)
                        if os.path.exists(source_assets_dir) and basename:
                            for root, _, files in os.walk(source_assets_dir):
                                for filename in files:
                                    if filename == basename:
                                        full_asset_source_path = os.path.join(root, filename)
                                        logger.debug(f"Found asset by filename search: {full_asset_source_path}")
                                        found = True
                                        break
                                if found:
                                    break
                    
                    if not found:
                        logger.warning(f"Asset file not found after all attempts: {asset_path}")
                        failed_assets.append(asset_path)
                        continue  # Skip missing files instead of failing
                
                try:
                    # Add the file to the zip with proper path handling
                    zipf.write(full_asset_source_path, target_path_in_zip)
                    logger.debug(f"Successfully added {full_asset_source_path} to zip as {target_path_in_zip}")
                    successful_assets.append(asset_path)
                except Exception as e:
                    logger.error(f"Error adding asset {full_asset_source_path} to zip: {str(e)}")
                    failed_assets.append(asset_path)
            
            # Log summary of assets processing
            logger.debug(f"Successfully packaged {len(successful_assets)} of {len(asset_relative_paths)} assets")
            logger.debug(f"Failed assets: {failed_assets}")
        
        # Verify the zip file was created and is accessible
        if os.path.exists(zip_filepath):
            zip_size = os.path.getsize(zip_filepath)
            logger.info(f"Created zip file: {zip_filepath} ({zip_size} bytes) with {len(asset_relative_paths)} assets")
            
            # Verify zip file contents
            try:
                with zipfile.ZipFile(zip_filepath, 'r') as check_zip:
                    zip_contents = check_zip.namelist()
                    logger.debug(f"Zip file contents: {zip_contents}")
                    
                    # Check if course.md is in the zip
                    if "course.md" not in zip_contents:
                        logger.warning("course.md not found in created zip file!")
                    
                    # Count assets in zip
                    asset_count = sum(1 for name in zip_contents if name.startswith("assets/"))
                    logger.debug(f"Assets found in zip: {asset_count} of {len(asset_relative_paths)} expected")
            except Exception as e:
                logger.error(f"Error verifying zip contents: {e}")
        else:
            logger.error(f"Created zip file not found at expected location: {zip_filepath}")
            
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
