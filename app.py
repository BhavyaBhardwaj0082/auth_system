from flask import Flask, render_template, request, redirect, url_for, flash, send_from_directory
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os

# Initialize Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here-change-this'
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Initialize login manager
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Fake database (in real apps, use a real database)
users = {}
documents = []

# User class
class User(UserMixin):
    def __init__(self, id, username, password_hash):
        self.id = id
        self.username = username
        self.password_hash = password_hash

@login_manager.user_loader
def load_user(user_id):
    return users.get(user_id)

# Home page
@app.route('/')
def index():
    return render_template('base.html')

# Registration page
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        # Check if username already exists
        if any(user.username == username for user in users.values()):
            flash('Username already exists!', 'error')
            return redirect(url_for('register'))
        
        # Create new user
        user_id = str(len(users) + 1)
        password_hash = generate_password_hash(password)
        new_user = User(user_id, username, password_hash)
        users[user_id] = new_user
        
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

# Login page
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        # Find user
        user = next((u for u in users.values() if u.username == username), None)
        
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            flash('Logged in successfully!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password!', 'error')
    
    return render_template('login.html')

# Dashboard (protected page)
@app.route('/dashboard')
@login_required
def dashboard():
    # Get only current user's documents
    user_docs = [doc for doc in documents if doc['user_id'] == current_user.id]
    return render_template('dashboard.html', documents=user_docs)

# Upload page
@app.route('/upload', methods=['GET', 'POST'])
@login_required
def upload():
    if request.method == 'POST':
        if 'file' not in request.files:
            flash('No file selected!', 'error')
            return redirect(request.url)
        
        file = request.files['file']
        
        if file.filename == '':
            flash('No file selected!', 'error')
            return redirect(request.url)
        
        if file:
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            
            # Save document info
            documents.append({
                'id': len(documents) + 1,
                'filename': filename,
                'user_id': current_user.id,
                'username': current_user.username
            })
            
            flash('File uploaded successfully!', 'success')
            return redirect(url_for('dashboard'))
    
    return render_template('upload.html')

# Delete document
@app.route('/delete/<int:doc_id>')
@login_required
def delete(doc_id):
    doc = next((d for d in documents if d['id'] == doc_id), None)
    
    if doc and doc['user_id'] == current_user.id:
        # Delete file from disk
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], doc['filename'])
        if os.path.exists(filepath):
            os.remove(filepath)
        
        # Remove from list
        documents.remove(doc)
        flash('Document deleted!', 'success')
    else:
        flash('Document not found or unauthorized!', 'error')
    
    return redirect(url_for('dashboard'))

# Logout
@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out successfully!', 'success')
    return redirect(url_for('index'))

# Run the app
if __name__ == '__main__':
    # Create uploads folder if it doesn't exist
    if not os.path.exists('uploads'):
        os.makedirs('uploads')
    
    app.run(debug=True)