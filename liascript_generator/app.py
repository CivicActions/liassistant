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

app.config['UPLOAD_FOLDER'] = os.path.abspath(os.getenv('UPLOAD_FOLDER', 'uploads/'))
app.config['GENERATED_COURSES_FOLDER'] = os.path.abspath(os.getenv('GENERATED_COURSES_FOLDER', 'generated_courses/'))
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16 MB
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'supersecretkey') # Added SECRET_KEY
app.config['SESSION_TYPE'] = 'filesystem'  # Store session data on filesystem instead of cookie
app.config['SESSION_FILE_DIR'] = os.getenv('SESSION_FILE_DIR', os.path.abspath('flask_sessions/'))
app.config['SESSION_PERMANENT'] = False
app.config['SESSION_USE_SIGNER'] = True

# Configure logging
logging.basicConfig(level=logging.DEBUG)
app.logger.setLevel(logging.DEBUG)
# Enable more verbose debug output for application components
logging.getLogger('liascript_generator').setLevel(logging.DEBUG)

ALLOWED_EXTENSIONS = {'pptx', 'pdf'}

# Create directories if they don't exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['GENERATED_COURSES_FOLDER'], exist_ok=True)
os.makedirs(app.config['SESSION_FILE_DIR'], exist_ok=True)
os.makedirs('liascript_generator/static', exist_ok=True)
os.makedirs('liascript_generator/templates', exist_ok=True)
os.makedirs('liascript_generator/utils', exist_ok=True)

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS
           
def save_content_to_file(session_id, content_type, content):
    """Save large content to a file instead of storing in session
    
    Args:
        session_id (str): The session ID
        content_type (str): Type of content (markdown, liascript)
        content (str): The content to save
        
    Returns:
        str: Path to the saved file
    """
    session_dir = os.path.join(app.config['SESSION_FILE_DIR'], session_id)
    os.makedirs(session_dir, exist_ok=True)
    
    filename = f"{content_type}.txt"
    filepath = os.path.join(session_dir, filename)
    
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content)
    
    app.logger.debug(f"Saved {content_type} content to file: {filepath}")
    return filepath

def load_content_from_file(session_id, content_type):
    """Load content from a file
    
    Args:
        session_id (str): The session ID
        content_type (str): Type of content (markdown, liascript)
        
    Returns:
        str: The loaded content or None if file doesn't exist
    """
    filepath = os.path.join(app.config['SESSION_FILE_DIR'], session_id, f"{content_type}.txt")
    
    if not os.path.exists(filepath):
        app.logger.warning(f"Content file not found: {filepath}")
        return None
        
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
        
    app.logger.debug(f"Loaded {content_type} content from file: {filepath}")
    return content

@app.route('/')
def index():
    app.logger.debug(f"Session at index: {dict(session) if session else 'No session'}")
    if 'download_zip_filename' in session:
        app.logger.debug(f"Download filename in session: {session['download_zip_filename']}")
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
    
    # Get custom instructions from form
    custom_instructions = request.form.get('custom_instructions', '')
    
    # Get checkboxes - note the value is 'true' in the HTML form
    extended_conversion = request.form.get('extended_conversion') == 'true'
    generate_quizzes = request.form.get('generate_quizzes') == 'true'
    tts_effects = request.form.get('tts_effects') == 'true'
    interactive_code_blocks = request.form.get('interactive_code_blocks') == 'true'
    data_visualization = request.form.get('data_visualization') == 'true'
    surveys = request.form.get('surveys') == 'true'
    math_formulas = request.form.get('math_formulas') == 'true'
    footnotes = request.form.get('footnotes') == 'true'
    
    # Set mode based on extended_conversion
    mode = 'full' if extended_conversion else 'basic'
    
    app.logger.debug(f"Extended conversion: {extended_conversion}, Mode: {mode}")
    app.logger.debug(f"Checkbox values: quizzes={generate_quizzes}, tts={tts_effects}, code={interactive_code_blocks}, " +
                    f"viz={data_visualization}, surveys={surveys}, math={math_formulas}, footnotes={footnotes}")

    prompt_options = {
        'extended_conversion': extended_conversion,
        'generate_quizzes': generate_quizzes,
        'tts_effects': tts_effects,
        'interactive_code_blocks': interactive_code_blocks,
        'data_visualization': data_visualization,
        'surveys': surveys,
        'math_formulas': math_formulas,
        'footnotes': footnotes
    }
    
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
            
            # Save content to file instead of session
            markdown_path = save_content_to_file(session_id, 'markdown', markdown_content)
            
            flash(f"File converted. Markdown length: {len(markdown_content)}. Assets: {len(asset_files_list)}")
            session['asset_files_list'] = asset_files_list  # This is usually small enough for the session
            session['session_id'] = session_id
            session['filename'] = filename
            
            # Step 2: Generate Liascript course using LLM
            try:
                app.logger.debug(f"Starting LLM generation with mode: {mode}")
                app.logger.debug(f"Custom instructions: {custom_instructions}")
                
                # Load the markdown from file since it's not in the session anymore
                markdown_content = load_content_from_file(session_id, 'markdown')
                if markdown_content is None:
                    app.logger.error(f"Failed to load markdown content for session {session_id}")
                    flash("Error: Could not load markdown content", "danger")
                    return redirect(url_for('index'))
                
                liascript_content = generate_liascript_course(
                    markdown_content,
                    asset_files_list,
                    mode,
                    custom_instructions,
                    app.config,
                    prompt_options=prompt_options
                )
                
                app.logger.debug(f"LLM generation successful. Generated content length: {len(liascript_content)} characters")
                
                # Save liascript content to file instead of session
                save_content_to_file(session_id, 'liascript', liascript_content)
                
                # Test if session storage is working
                app.logger.debug(f"Session contents after generating liascript: {dict(session)}")
                
                flash(f"Liascript course generated successfully! Mode: {mode}.")
                
                # Step 3: Package the course into a ZIP file
                try:
                    app.logger.debug(f"Starting course packaging for session {session_id}")
                    app.logger.debug(f"Asset files count before packaging: {len(asset_files_list)}")
                    app.logger.debug(f"Asset files before packaging: {asset_files_list}")
                    
                    # Load the liascript content from file
                    liascript_content = load_content_from_file(session_id, 'liascript')
                    if liascript_content is None:
                        app.logger.error(f"Failed to load liascript content for session {session_id}")
                        flash("Error: Could not load liascript content", "danger")
                        return redirect(url_for('index'))
                    
                    zip_filename = create_course_zip(
                        session_id,
                        liascript_content,
                        asset_files_list,
                        app.config['UPLOAD_FOLDER'],
                        app.config['GENERATED_COURSES_FOLDER']
                    )
                    
                    app.logger.debug(f"Zip file created successfully: {zip_filename}")
                    
                    # Store in session and create flash message with download link
                    session['download_zip_filename'] = zip_filename
                    download_link = f"<a href='{url_for('download_course', filename=zip_filename)}'>Download here</a>"
                    flash_message = f"Course packaged: {zip_filename}. {download_link}"
                    
                    app.logger.debug(f"Created flash message with download link: {flash_message}")
                    flash(flash_message, 'success')
                    
                    # Verify session contents after setting
                    app.logger.debug(f"Session contents after packaging: {dict(session)}")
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
    
    # Log final session state before redirect
    app.logger.debug(f"Final session state before redirect: {dict(session)}")
    app.logger.debug(f"Flash messages: {session.get('_flashes', [])}")
    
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
        # Use the configured path for generated courses
        directory = app.config['GENERATED_COURSES_FOLDER']
        file_path = os.path.join(directory, filename)
        app.logger.debug(f"Current working directory: {os.getcwd()}")
        app.logger.debug(f"Serving download for file: {file_path}")
        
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
