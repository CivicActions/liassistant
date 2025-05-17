import os
import uuid
import logging
from flask import Flask, render_template, request, redirect, url_for, flash, session
from werkzeug.utils import secure_filename
from dotenv import load_dotenv
from liascript_generator.utils.converter import convert_to_markdown, ConversionError

load_dotenv()

app = Flask(__name__)

app.config['UPLOAD_FOLDER'] = os.getenv('UPLOAD_FOLDER', 'uploads/')
app.config['GENERATED_COURSES_FOLDER'] = os.getenv('GENERATED_COURSES_FOLDER', 'generated_courses/')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16 MB
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'supersecretkey') # Added SECRET_KEY

# Configure logging
logging.basicConfig(level=logging.INFO)
app.logger.setLevel(logging.INFO)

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
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        session_id = str(uuid.uuid4())
        session_dir = os.path.join(app.config['UPLOAD_FOLDER'], session_id)
        os.makedirs(session_dir, exist_ok=True)
        saved_file_path = os.path.join(session_dir, filename)
        file.save(saved_file_path)
        
        try:
            markdown_content, asset_files_list = convert_to_markdown(saved_file_path, session_dir, app.config)
            flash(f"File converted. Markdown length: {len(markdown_content)}. Assets: {len(asset_files_list)}")
            session['markdown_content'] = markdown_content
            session['asset_files_list'] = asset_files_list
            session['session_id'] = session_id
            session['filename'] = filename
        except Exception as e:
            app.logger.error(f"Conversion failed for {saved_file_path}: {e}")
            flash(f"Error during file conversion: {str(e)}", "danger")
            
        flash(f"File {filename} uploaded successfully. Session: {session_id}")
    else:
        flash('Invalid file type. Allowed types are pptx, pdf.')
    return redirect(url_for('index'))

@app.errorhandler(413)
def request_entity_too_large(error):
    flash('File too large. Maximum size is 16MB.')
    return redirect(url_for('index')), 413

if __name__ == '__main__':
    app.run(debug=True)
