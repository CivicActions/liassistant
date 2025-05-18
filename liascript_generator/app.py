import os
import os
import uuid
import logging
import re
from flask import Flask, render_template, request, redirect, url_for, flash, session, send_from_directory
from werkzeug.utils import secure_filename
from dotenv import load_dotenv
from liascript_generator.utils.converter import convert_to_markdown, ConversionError
from liascript_generator.utils.llm_handler import generate_liascript_course, LLMError
from liascript_generator.utils.packager import create_course_zip

load_dotenv()

app = Flask(__name__)

app.config['UPLOAD_FOLDER'] = os.getenv('UPLOAD_FOLDER', os.path.abspath('uploads/'))
app.config['GENERATED_COURSES_FOLDER'] = os.getenv('GENERATED_COURSES_FOLDER', os.path.abspath('generated_courses/'))
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16 MB
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'supersecretkey') # Added SECRET_KEY

# Configure logging
logging.basicConfig(level=logging.DEBUG)
app.logger.setLevel(logging.DEBUG)
# Enable more verbose debug output for application components
logging.getLogger('liascript_generator').setLevel(logging.DEBUG)

ALLOWED_EXTENSIONS = {'pptx', 'pdf'}

# Create directories if they don't exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['GENERATED_COURSES_FOLDER'], exist_ok=True)
os.makedirs('liascript_generator/static', exist_ok=True)
os.makedirs('liascript_generator/templates', exist_ok=True)
os.makedirs('liascript_generator/utils', exist_ok=True)

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def upload():
    if 'file' not in request.files:
        flash('No file part')
        return redirect(url_for('index'))
    
    file = request.files['file']
    if file.filename == '':
        flash('No selected file')
        return redirect(url_for('index'))
    
    # Get mode and custom instructions from form
    mode = request.form.get('mode', 'basic')
    custom_instructions = request.form.get('custom_instructions', '')
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        session_id = str(uuid.uuid4())
        session_dir = os.path.join(app.config['UPLOAD_FOLDER'], session_id)
        os.makedirs(session_dir, exist_ok=True)
        saved_file_path = os.path.join(session_dir, filename)
        file.save(saved_file_path)
        
        # Step 1: Convert file to Markdown
        try:
            app.logger.debug(f"Starting file conversion for: {saved_file_path}")
            markdown_content, asset_files_list = convert_to_markdown(saved_file_path, session_dir, app.config)
            
            # Detailed debug output in app.py as well
            app.logger.debug(f"Converted markdown length: {len(markdown_content)} characters")
            app.logger.debug(f"Asset files ({len(asset_files_list)}): {asset_files_list}")
            
            flash(f"File converted. Markdown length: {len(markdown_content)}. Assets: {len(asset_files_list)}")
            session['markdown_content'] = markdown_content
            session['asset_files_list'] = asset_files_list
            session['session_id'] = session_id
            session['filename'] = filename
            
            # Step 2: Generate Liascript course using LLM
            try:
                app.logger.debug(f"Starting LLM generation with mode: {mode}")
                app.logger.debug(f"Custom instructions: {custom_instructions}")
                
                liascript_content = generate_liascript_course(
                    markdown_content,
                    asset_files_list,
                    mode,
                    custom_instructions,
                    app.config
                )
                
                app.logger.debug(f"LLM generation successful. Generated content length: {len(liascript_content)} characters")
                session['liascript_content'] = liascript_content
                flash(f"Liascript course generated successfully! Mode: {mode}.")
                
                # Step 3: Package the course into a ZIP file
                try:
                    zip_filename = create_course_zip(
                        session_id,
                        liascript_content,
                        asset_files_list,
                        app.config['UPLOAD_FOLDER'],
                        app.config['GENERATED_COURSES_FOLDER']
                    )
                    session['download_zip_filename'] = zip_filename
                    flash(f"Course packaged: {zip_filename}. <a href='{url_for('download_course', filename=zip_filename)}'>Download here</a>", 'success')
                except Exception as e:
                    app.logger.error(f"Packaging failed: {e}")
                    flash(f"Error packaging course: {e}", "danger")
            except ValueError as ve:
                app.logger.error(f"LLM input error: {ve}")
                flash(f"Error during Liascript generation (config): {ve}", "danger")
            except LLMError as le:
                app.logger.error(f"LLM generation failed: {le}")
                flash(f"Error during Liascript generation: {le}", "danger")
            except Exception as e:
                app.logger.error(f"Unexpected error during LLM generation: {e}")
                flash(f"Error during Liascript generation: {e}", "danger")
                
        except Exception as e:
            app.logger.error(f"Conversion failed for {saved_file_path}: {e}")
            flash(f"Error during file conversion: {str(e)}", "danger")
            
        flash(f"File {filename} uploaded successfully. Session: {session_id}")
    else:
        flash('Invalid file type. Allowed types are pptx, pdf.')
    return redirect(url_for('index'))

@app.route('/download/<filename>')
def download_course(filename):
    """
    Handle the downloading of the generated course zip file.
    
    Args:
        filename (str): The filename of the zip file to download
    
    Returns:
        Flask response with file attachment
    """
    # Security check: ensure filename doesn't contain path traversal
    if not re.match(r'^liascript_course_[a-zA-Z0-9_-]+\.zip$', filename):
        app.logger.warning(f"Rejected suspicious download filename: {filename}")
        flash("Invalid download filename", "danger")
        return redirect(url_for('index'))
    
    # Direct file serving from the correct location
    try:
        # Use the absolute path to the liascript_generator/generated_courses directory
        directory = os.path.abspath(os.path.join("liascript_generator", "generated_courses"))
        file_path = os.path.join(directory, filename)
        
        # Check if file exists before attempting to serve
        if not os.path.exists(file_path):
            app.logger.warning(f"File not found: {file_path}")
            flash("Download file not found", "danger")
            return redirect(url_for('index'))
            
        return send_from_directory(
            directory,
            filename,
            as_attachment=True
        )
    except Exception as e:
        app.logger.error(f"Error serving download: {str(e)}")
        flash(f"Error downloading file", "danger")
        return redirect(url_for('index'))

@app.errorhandler(413)
def request_entity_too_large(error):
    flash('File too large. Maximum size is 16MB.')
    return redirect(url_for('index')), 413

if __name__ == '__main__':
    app.run(debug=True)
