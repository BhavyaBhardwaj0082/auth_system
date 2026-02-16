from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from flask import send_from_directory
import sqlite3
import os

# ------------------- APP CONFIG ------------------- #

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here-change-this'
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# ------------------- DATABASE SETUP ------------------- #

def init_db():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS documents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        filename TEXT NOT NULL,
        user_id INTEGER,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )
    """)

    conn.commit()
    conn.close()

init_db()

# ------------------- USER CLASS ------------------- #

class User(UserMixin):
    def __init__(self, id, username, password_hash):
        self.id = id
        self.username = username
        self.password_hash = password_hash

@login_manager.user_loader
def load_user(user_id):
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute("SELECT id, username, password FROM users WHERE id = ?", (user_id,))
    user = cursor.fetchone()
    conn.close()

    if user:
        return User(user[0], user[1], user[2])
    return None

# ------------------- ROUTES ------------------- #

@app.route('/')
def index():
    return render_template('base.html')

# ------------------- REGISTER ------------------- #

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = generate_password_hash(request.form['password'])

        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()

        try:
            cursor.execute("INSERT INTO users (username, password) VALUES (?, ?)",
                           (username, password))
            conn.commit()
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Username already exists!', 'error')
        finally:
            conn.close()

    return render_template('register.html')

# ------------------- LOGIN ------------------- #

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        cursor.execute("SELECT id, username, password FROM users WHERE username = ?", (username,))
        user = cursor.fetchone()
        conn.close()

        if user and check_password_hash(user[2], password):
            login_user(User(user[0], user[1], user[2]))
            flash('Logged in successfully!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password!', 'error')

    return render_template('login.html')

# ------------------- DASHBOARD ------------------- #
@app.route('/dashboard')
@login_required
def dashboard():
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row   # ⭐ IMPORTANT LINE
    cursor = conn.cursor()

    cursor.execute("SELECT id, filename FROM documents WHERE user_id = ?", (current_user.id,))
    docs = cursor.fetchall()

    conn.close()
    return render_template('dashboard.html', documents=docs)


# ------------------- UPLOAD ------------------- #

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

        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)

        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        cursor.execute("INSERT INTO documents (filename, user_id) VALUES (?, ?)",
                       (filename, current_user.id))
        conn.commit()
        conn.close()

        flash('File uploaded successfully!', 'success')
        return redirect(url_for('dashboard'))

    return render_template('upload.html')

# ------------------- DOWNLOAD ------------------- #

@app.route('/download/<int:doc_id>')
@login_required
def download(doc_id):

    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("SELECT filename FROM documents WHERE id = ? AND user_id = ?",
                   (doc_id, current_user.id))
    doc = cursor.fetchone()
    conn.close()

    if doc:
        return send_from_directory(
            app.config['UPLOAD_FOLDER'],
            doc['filename'],
            as_attachment=True
        )
    else:
        flash("Unauthorized or file not found!", "error")
        return redirect(url_for('dashboard'))


# ------------------- DELETE ------------------- #

@app.route('/delete/<int:doc_id>')
@login_required
def delete(doc_id):

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    cursor.execute("SELECT filename FROM documents WHERE id = ? AND user_id = ?",
                   (doc_id, current_user.id))
    doc = cursor.fetchone()

    if doc:
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], doc[0])
        if os.path.exists(filepath):
            os.remove(filepath)

        cursor.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
        conn.commit()
        flash('Document deleted!', 'success')
    else:
        flash('Unauthorized or document not found!', 'error')

    conn.close()
    return redirect(url_for('dashboard'))

# ------------------- LOGOUT ------------------- #

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out successfully!', 'success')
    return redirect(url_for('index'))

# ------------------- RUN ------------------- #

if __name__ == '__main__':
    if not os.path.exists('uploads'):
        os.makedirs('uploads')

    app.run(debug=True)
