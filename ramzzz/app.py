from flask import Flask, render_template_string, request, jsonify, session, redirect, url_for, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime
import os
import json
import uuid
import time
import threading
import re

# Initialize Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///preproduction.db'
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['RESEARCH_UPLOAD_FOLDER'] = 'uploads/research'
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024  # 500MB max file size

# Initialize extensions
db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# Ensure upload folders exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['RESEARCH_UPLOAD_FOLDER'], exist_ok=True)


# ==================== DATABASE MODELS ====================

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    projects = db.relationship('Project', backref='owner', lazy=True)


class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    genre = db.Column(db.String(50))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    research_notes = db.relationship('ResearchNote', backref='project', lazy=True, cascade='all, delete-orphan')
    transcripts = db.relationship('Transcript', backref='project', lazy=True, cascade='all, delete-orphan')
    scripts = db.relationship('Script', backref='project', lazy=True, cascade='all, delete-orphan')
    storyboards = db.relationship('Storyboard', backref='project', lazy=True, cascade='all, delete-orphan')
    team_members = db.relationship('TeamMember', backref='project', lazy=True, cascade='all, delete-orphan')


class ResearchNote(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text)
    tags = db.Column(db.String(500))
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    files = db.relationship('ResearchFile', backref='research_note', lazy=True, cascade='all, delete-orphan')


class ResearchFile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    file_type = db.Column(db.String(50))
    file_size = db.Column(db.Integer)
    research_note_id = db.Column(db.Integer, db.ForeignKey('research_note.id'), nullable=False)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)


class Transcript(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    filename = db.Column(db.String(200))
    content = db.Column(db.Text)
    timestamps = db.Column(db.Text)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    status = db.Column(db.String(50), default='pending')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Script(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text)
    version = db.Column(db.Integer, default=1)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Storyboard(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    scenes = db.Column(db.Text)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class TeamMember(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(50))
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    added_at = db.Column(db.DateTime, default=datetime.utcnow)


class Comment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    item_type = db.Column(db.String(50))
    item_id = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user = db.relationship('User', backref='comments')


# ==================== LOGIN MANAGER ====================

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# ==================== HELPER FUNCTIONS ====================

def simulate_ai_transcript(audio_file_path):
    mock_transcript = [
        {"timestamp": "00:00:00", "text": "Welcome to the interview. Can you introduce yourself?"},
        {"timestamp": "00:00:15", "text": "Sure, my name is John and I've been working in film for 10 years."},
    ]
    return mock_transcript


def generate_ai_script_suggestions(script_content):
    suggestions = []
    if len(script_content) < 100:
        suggestions.append({"type": "structure", "message": "Consider expanding your script.", "severity": "info"})
    if "INT." not in script_content and "EXT." not in script_content:
        suggestions.append({"type": "formatting", "message": "Use standard screenplay format: INT. or EXT.", "severity": "warning"})
    return suggestions


def generate_scene_suggestions(genre):
    templates = {
        "documentary": ["Opening interview", "B-roll footage", "Historical context", "Key turning point", "Expert interviews", "Closing reflection"],
        "short_film": ["Opening scene", "Inciting incident", "Character development", "Rising action", "Climax", "Resolution"],
        "podcast": ["Intro music", "Topic introduction", "Main segment 1", "Transition", "Main segment 2", "Closing thoughts"]
    }
    return templates.get(genre, templates["short_film"])


def get_file_type(filename):
    ext = filename.lower().split('.')[-1]
    if ext in ['pdf', 'doc', 'docx', 'txt']: return 'document'
    if ext in ['jpg', 'jpeg', 'png', 'gif']: return 'image'
    if ext in ['mp3', 'wav', 'm4a']: return 'audio'
    if ext in ['mp4', 'mov', 'avi']: return 'video'
    return 'other'


# ==================== HTML TEMPLATES ====================

# <!-- TEMPLATE MODIFIED: "Glassmorphism" effect applied -->
LOGIN_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AI Pre-Production Studio - Login</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #1d2b64 0%, #2c3e50 50%, #483270 100%);
            background-size: cover;
            background-position: center;
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
        }
        .container {
            background: rgba(255, 255, 255, 0.15);
            backdrop-filter: blur(12px);
            border: 1px solid rgba(255, 255, 255, 0.2);
            padding: 60px 70px;
            border-radius: 16px;
            box-shadow: 0 25px 50px -12px rgba(0,0,0,0.5);
            width: 100%;
            max-width: 550px;
            text-align: center;
        }
        h1 {
            color: #ffffff;
            margin-bottom: 15px;
            font-size: 36px;
            font-weight: 700;
        }
        .subtitle {
            color: #e0e0e0;
            margin-bottom: 40px;
            font-size: 16px;
        }
        .form-group {
            margin-bottom: 25px;
            position: relative;
        }
        .input-icon {
            position: absolute;
            left: 15px;
            top: 50%;
            transform: translateY(-50%);
            color: #ccc;
        }
        input {
            width: 100%;
            padding: 15px 15px 15px 45px;
            font-size: 16px;
            transition: all 0.3s;
            background: rgba(255, 255, 255, 0.1);
            border: 1px solid rgba(255, 255, 255, 0.3);
            border-radius: 8px;
            color: #ffffff;
        }
        input::placeholder { color: #bbbbbb; }
        input:focus {
            outline: none;
            border-color: #ffffff;
            background: rgba(255, 255, 255, 0.2);
        }
        .btn {
            width: 100%;
            padding: 15px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border: none;
            border-radius: 8px;
            font-size: 18px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.3s;
            box-shadow: 0 4px 15px rgba(0,0,0,0.2);
        }
        .btn:hover {
            transform: translateY(-3px);
            box-shadow: 0 7px 20px rgba(0,0,0,0.3);
        }
        .toggle {
            text-align: center;
            margin-top: 30px;
            color: #e0e0e0;
            font-size: 14px;
        }
        .toggle a {
            color: #ffffff;
            text-decoration: none;
            font-weight: 600;
        }
        .alert {
            padding: 15px;
            margin-bottom: 25px;
            border-radius: 8px;
            background: rgba(248, 215, 218, 0.8);
            color: #721c24;
            border: 1px solid rgba(245, 198, 203, 0.8);
            text-align: left;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>🎬 Welcome Back</h1>
        <p class="subtitle">Sign in to your Pre-Production Studio</p>
        {% if error %}
        <div class="alert">{{ error }}</div>
        {% endif %}
        <form method="POST" action="{{ url_for('login') }}">
            <div class="form-group">
                <span class="input-icon">📧</span>
                <input type="email" name="email" required placeholder="Email Address">
            </div>
            <div class="form-group">
                <span class="input-icon">🔒</span>
                <input type="password" name="password" required placeholder="Password">
            </div>
            <button type="submit" class="btn">Sign In</button>
        </form>
        <div class="toggle">
            Don't have an account? <a href="{{ url_for('register') }}">Register here</a>
        </div>
    </div>
</body>
</html>
"""

# <!-- TEMPLATE MODIFIED: "Glassmorphism" effect applied -->
REGISTER_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Register - AI Pre-Production Studio</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #1d2b64 0%, #2c3e50 50%, #483270 100%);
            background-size: cover;
            background-position: center;
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
        }
        .container {
            background: rgba(255, 255, 255, 0.15);
            backdrop-filter: blur(12px);
            border: 1px solid rgba(255, 255, 255, 0.2);
            padding: 60px 70px;
            border-radius: 16px;
            box-shadow: 0 25px 50px -12px rgba(0,0,0,0.5);
            width: 100%;
            max-width: 550px;
            text-align: center;
        }
        h1 {
            color: #ffffff;
            margin-bottom: 15px;
            font-size: 36px;
            font-weight: 700;
        }
        .subtitle {
            color: #e0e0e0;
            margin-bottom: 40px;
            font-size: 16px;
        }
        .form-group {
            margin-bottom: 25px;
            position: relative;
        }
        .input-icon {
            position: absolute;
            left: 15px;
            top: 50%;
            transform: translateY(-50%);
            color: #ccc;
        }
        input {
            width: 100%;
            padding: 15px 15px 15px 45px;
            font-size: 16px;
            transition: all 0.3s;
            background: rgba(255, 255, 255, 0.1);
            border: 1px solid rgba(255, 255, 255, 0.3);
            border-radius: 8px;
            color: #ffffff;
        }
        input::placeholder { color: #bbbbbb; }
        input:focus {
            outline: none;
            border-color: #ffffff;
            background: rgba(255, 255, 255, 0.2);
        }
        .btn {
            width: 100%;
            padding: 15px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border: none;
            border-radius: 8px;
            font-size: 18px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.3s;
            box-shadow: 0 4px 15px rgba(0,0,0,0.2);
        }
        .btn:hover {
            transform: translateY(-3px);
            box-shadow: 0 7px 20px rgba(0,0,0,0.3);
        }
        .toggle {
            text-align: center;
            margin-top: 30px;
            color: #e0e0e0;
            font-size: 14px;
        }
        .toggle a {
            color: #ffffff;
            text-decoration: none;
            font-weight: 600;
        }
        .alert {
            padding: 15px;
            margin-bottom: 25px;
            border-radius: 8px;
            background: rgba(248, 215, 218, 0.8);
            color: #721c24;
            border: 1px solid rgba(245, 198, 203, 0.8);
            text-align: left;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>🎬 Create Your Account</h1>
        <p class="subtitle">Join the AI Pre-Production Studio</p>
        {% if error %}
        <div class="alert">{{ error }}</div>
        {% endif %}
        <form method="POST" action="{{ url_for('register') }}">
            <div class="form-group">
                <span class="input-icon">👤</span>
                <input type="text" name="username" required placeholder="Choose a username">
            </div>
            <div class="form-group">
                <span class="input-icon">📧</span>
                <input type="email" name="email" required placeholder="Your Email Address">
            </div>
            <div class="form-group">
                <span class="input-icon">🔒</span>
                <input type="password" name="password" required placeholder="Create a strong password">
            </div>
            <button type="submit" class="btn">Create Account</button>
        </form>
        <div class="toggle">
            Already have an account? <a href="{{ url_for('login') }}">Sign in here</a>
        </div>
    </div>
</body>
</html>
"""

# <!-- TEMPLATE MODIFIED: "E-commerce" style effects and visuals applied -->
DASHBOARD_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Dashboard - AI Pre-Production Studio</title>
    <style>
        @keyframes fadeIn {
            from { opacity: 0; transform: scale(0.95); }
            to { opacity: 1; transform: scale(1); }
        }
        @keyframes bob {
            0%, 100% { transform: translateY(0); }
            50% { transform: translateY(-10px); }
        }
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: #f8f9fa;
        }
        .header {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 20px 40px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            box-shadow: 0 4px 15px rgba(0,0,0,0.1);
            position: sticky;
            top: 0;
            z-index: 100;
        }
        .header h1 { font-size: 24px; }
        .user-info { display: flex; align-items: center; gap: 20px; }
        .logout-btn {
            background: rgba(255,255,255,0.2);
            color: white;
            border: 1px solid white;
            padding: 8px 16px;
            border-radius: 5px;
            cursor: pointer;
            text-decoration: none;
            transition: background 0.3s, transform 0.2s;
        }
        .logout-btn:hover { background: rgba(255,255,255,0.4); transform: translateY(-2px); }
        .container {
            max-width: 1400px;
            margin: 0 auto;
            padding: 40px 20px;
        }
        .stats {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 25px;
            margin-bottom: 40px;
        }
        .stat-card {
            background: white;
            padding: 25px;
            border-radius: 12px;
            box-shadow: 0 5px 15px rgba(0,0,0,0.04);
            display: flex;
            align-items: center;
            gap: 20px;
            border: 1px solid #eef2f7;
            transition: all 0.3s cubic-bezier(0.25, 0.8, 0.25, 1);
        }
        .stat-card:hover {
            transform: translateY(-5px) scale(1.02);
            box-shadow: 0 12px 25px rgba(0,0,0,0.08);
        }
        .stat-icon {
            font-size: 28px;
            width: 60px;
            height: 60px;
            display: flex;
            align-items: center;
            justify-content: center;
            border-radius: 50%;
            background: linear-gradient(135deg, #eef2ff, #f3e8ff);
            color: #667eea;
        }
        .stat-info h3 { color: #555; font-size: 14px; text-transform: uppercase; margin-bottom: 5px; }
        .stat-info .number { font-size: 32px; font-weight: 700; color: #333; }
        .section {
            background: transparent;
            padding: 0;
            border-radius: 10px;
            box-shadow: none;
            margin-bottom: 30px;
        }
        .section-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 25px;
        }
        .section h2 { color: #333; font-size: 28px; font-weight: 700; }
        .btn {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border: none;
            padding: 12px 24px;
            border-radius: 8px;
            cursor: pointer;
            font-size: 16px;
            font-weight: 600;
            transition: all 0.3s;
            box-shadow: 0 4px 15px rgba(102, 126, 234, 0.3);
        }
        .btn:hover {
            transform: translateY(-3px);
            box-shadow: 0 7px 20px rgba(102, 126, 234, 0.4);
        }
        .btn-secondary { background: #e0e7ff; color: #667eea; box-shadow: none; }
        .projects-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
            gap: 30px;
        }
        .project-card {
            background: white;
            border: 1px solid #eef2f7;
            border-radius: 12px;
            overflow: hidden;
            transition: all 0.4s cubic-bezier(0.25, 0.8, 0.25, 1);
            box-shadow: 0 5px 15px rgba(0,0,0,0.04);
            position: relative;
        }
        .project-card:hover {
            transform: translateY(-8px);
            box-shadow: 0 15px 30px rgba(0,0,0,0.08);
        }
        .project-card-content { padding: 25px; }
        .project-card h3 { color: #333; margin-bottom: 12px; font-size: 20px; }
        .project-card .genre {
            display: inline-block;
            background: #eef2ff; color: #667eea;
            padding: 5px 15px; border-radius: 15px;
            font-size: 12px; font-weight: 600; margin-bottom: 15px;
        }
        .project-card .description {
            color: #666; font-size: 14px; line-height: 1.6;
            height: 45px; overflow: hidden; margin-bottom: 20px;
        }
        .project-card-footer {
            background: #f8f9fa;
            padding: 15px 25px;
            border-top: 1px solid #eef2f7;
            color: #999; font-size: 13px;
        }
        .view-project-btn {
            position: absolute;
            bottom: 80px;
            right: 25px;
            opacity: 0;
            transform: translateY(10px);
            transition: all 0.3s ease-in-out;
            padding: 8px 16px;
            font-size: 14px;
            pointer-events: none;
        }
        .project-card:hover .view-project-btn {
            opacity: 1;
            transform: translateY(0);
            pointer-events: auto;
        }
        .modal {
            display: none; position: fixed; top: 0; left: 0;
            width: 100%; height: 100%;
            background: rgba(0,0,0,0.6);
            justify-content: center; align-items: center;
            z-index: 1000;
        }
        .modal.active { display: flex; }
        .modal-content {
            background: white; padding: 40px; border-radius: 10px;
            width: 90%; max-width: 550px;
            animation: fadeIn 0.4s ease-out;
        }
        .form-group { margin-bottom: 20px; }
        .form-group label { display: block; margin-bottom: 8px; color: #333; font-weight: 600; }
        .form-group input, .form-group textarea, .form-group select {
            width: 100%; padding: 12px;
            border: 1px solid #ddd; border-radius: 8px;
            font-size: 14px;
        }
        textarea { min-height: 120px; resize: vertical; }
        .button-group { display: flex; gap: 15px; justify-content: flex-end; margin-top: 20px; }
        .empty-state {
            text-align: center;
            padding: 80px 40px;
            background: white;
            border: 1px solid #eef2f7;
            border-radius: 12px;
        }
        .empty-state svg {
            width: 100px; height: 100px; margin-bottom: 25px;
            color: #c3daff;
            animation: bob 3s ease-in-out infinite;
        }
        .empty-state h3 { font-size: 22px; color: #555; margin-bottom: 10px; }
        .empty-state p { color: #888; margin-bottom: 30px; }
    </style>
</head>
<body>
    <div class="header">
        <h1>🎬 AI Pre-Production Studio</h1>
        <div class="user-info">
            <span>Welcome, {{ current_user.username }}</span>
            <a href="{{ url_for('logout') }}" class="logout-btn">Logout</a>
        </div>
    </div>
    <div class="container">
        <div class="stats">
            <div class="stat-card"><div class="stat-icon">📁</div><div class="stat-info"><h3>Total Projects</h3><div class="number">{{ projects|length }}</div></div></div>
            <div class="stat-card"><div class="stat-icon">👥</div><div class="stat-info"><h3>Collaborators</h3><div class="number">{{ total_team_members }}</div></div></div>
            <div class="stat-card"><div class="stat-icon">🎙️</div><div class="stat-info"><h3>Transcripts</h3><div class="number">{{ total_transcripts }}</div></div></div>
            <div class="stat-card"><div class="stat-icon">📝</div><div class="stat-info"><h3>Scripts</h3><div class="number">{{ total_scripts }}</div></div></div>
        </div>
        <div class="section">
            <div class="section-header">
                <h2>My Projects</h2>
                <button class="btn" onclick="showModal('newProjectModal')">+ New Project</button>
            </div>
            {% if projects %}
            <div class="projects-grid">
                {% for project in projects %}
                <div class="project-card" onclick="location.href='{{ url_for('project_detail', project_id=project.id) }}'">
                    <div class="project-card-content">
                        <h3>{{ project.title }}</h3>
                        <span class="genre">{{ project.genre or 'Unspecified' }}</span>
                        <p class="description">{{ project.description or 'No description provided.' }}</p>
                        <a href="{{ url_for('project_detail', project_id=project.id) }}" class="btn view-project-btn">View Project</a>
                    </div>
                    <div class="project-card-footer">
                        Updated {{ project.updated_at.strftime('%B %d, %Y') }}
                    </div>
                </div>
                {% endfor %}
            </div>
            {% else %}
            <div class="empty-state">
                <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" d="M19.5 14.25v-2.625a3.375 3.375 0 00-3.375-3.375h-1.5A1.125 1.125 0 0113.5 7.125v-1.5a3.375 3.375 0 00-3.375-3.375H8.25m.75 12l3 3m0 0l3-3m-3 3v-6m-1.5-9H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 00-9-9z" /></svg>
                <h3>Your studio is empty!</h3>
                <p>Create your first project to bring your ideas to life.</p>
                <button class="btn" onclick="showModal('newProjectModal')">Start a New Project</button>
            </div>
            {% endif %}
        </div>
    </div>
    <div class="modal" id="newProjectModal">
        <div class="modal-content">
            <h2>Create New Project</h2>
            <form method="POST" action="{{ url_for('create_project') }}">
                <div class="form-group"><label>Project Title *</label><input type="text" name="title" required></div>
                <div class="form-group"><label>Genre</label><select name="genre"><option value="documentary">Documentary</option><option value="short_film">Short Film</option><option value="podcast">Podcast Series</option></select></div>
                <div class="form-group"><label>Description</label><textarea name="description"></textarea></div>
                <div class="button-group"><button type="button" class="btn btn-secondary" onclick="hideModal('newProjectModal')">Cancel</button><button type="submit" class="btn">Create Project</button></div>
            </form>
        </div>
    </div>
    <script>
        function showModal(id) { document.getElementById(id).classList.add('active'); }
        function hideModal(id) { document.getElementById(id).classList.remove('active'); }
        window.onclick = function(event) { if (event.target.classList.contains('modal')) { event.target.classList.remove('active'); } }
    </script>
</body>
</html>
"""

# <!-- TEMPLATE MODIFIED: "E-commerce" style effects and visuals applied -->
PROJECT_DETAIL_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ project.title }} - AI Pre-Production Studio</title>
    <style>
        @keyframes fadeIn {
            from { opacity: 0; transform: translateY(10px); }
            to { opacity: 1; transform: translateY(0); }
        }
        @keyframes marching-ants { to { background-position: 40px 0; } }
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: #f8f9fa; }
        .header { background: #fff; color: #333; padding: 20px 40px; box-shadow: 0 2px 10px rgba(0,0,0,0.05); border-bottom: 1px solid #eef2f7; }
        .header-content { max-width: 1400px; margin: 0 auto; display: flex; justify-content: space-between; align-items: center; }
        .back-link { color: #667eea; text-decoration: none; display: flex; align-items: center; gap: 8px; font-size: 16px; font-weight: 500; transition: opacity 0.3s; }
        .back-link:hover { opacity: 0.8; }
        .container { max-width: 1400px; margin: 0 auto; padding: 40px 20px; }
        .tabs { display: flex; gap: 10px; margin-bottom: 30px; border-bottom: 1px solid #e5e7eb; }
        .tab { padding: 14px 28px; cursor: pointer; border: none; background: none; color: #666; font-size: 16px; font-weight: 600; position: relative; transition: color 0.3s; display: flex; align-items: center; gap: 8px; border-bottom: 3px solid transparent; transform: translateY(1px); }
        .tab:hover { color: #4338ca; }
        .tab.active { color: #667eea; border-color: #667eea; }
        .tab-content { display: none; }
        .tab-content.active { display: block; animation: fadeIn 0.5s ease-out; }
        .section { background: white; padding: 30px; border-radius: 12px; box-shadow: 0 5px 15px rgba(0,0,0,0.04); border: 1px solid #eef2f7; margin-bottom: 20px; }
        .section-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 25px; }
        .section-header h2 { font-size: 22px; }
        .btn { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; border: none; padding: 12px 24px; border-radius: 8px; cursor: pointer; font-size: 14px; font-weight: 600; transition: all 0.3s; box-shadow: 0 4px 15px rgba(102, 126, 234, 0.3); }
        .btn:hover { transform: translateY(-3px); box-shadow: 0 7px 20px rgba(102, 126, 234, 0.4); }
        .btn-secondary { background: #eef2ff; color: #667eea; box-shadow: none; }
        .btn-secondary:hover { background: #e0e7ff; transform: translateY(-2px); }
        .item-list { display: flex; flex-direction: column; gap: 20px; }
        .item { border: 1px solid #eef2f7; border-radius: 10px; padding: 25px; transition: all 0.3s; display: flex; gap: 20px; background: #fafbff; }
        .item:hover { box-shadow: 0 8px 25px rgba(0,0,0,0.06); border-color: #cdd3f3; background: #fff; }
        .item-icon { font-size: 24px; padding-top: 5px; color: #667eea; }
        .item-content h3 { color: #333; margin-bottom: 10px; }
        .item-content .meta { color: #999; font-size: 13px; margin-top: 15px; }
        .modal { display: none; position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.6); justify-content: center; align-items: center; z-index: 1000; overflow-y: auto; }
        .modal.active { display: flex; }
        .modal-content { background: white; padding: 40px; border-radius: 10px; width: 90%; max-width: 800px; max-height: 90vh; overflow-y: auto; animation: fadeIn 0.4s ease-out forwards; }
        .form-group { margin-bottom: 20px; }
        .form-group label { display: block; margin-bottom: 8px; color: #333; font-weight: 600; }
        .form-group input, .form-group textarea, .form-group select { width: 100%; padding: 12px; border: 1px solid #ddd; border-radius: 8px; font-size: 14px; }
        textarea { min-height: 150px; resize: vertical; }
        .button-group { display: flex; gap: 15px; justify-content: flex-end; margin-top: 20px;}
        .storyboard-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 20px; }
        .scene-card { border: 1px solid #e5e7eb; border-radius: 8px; background: #fff; overflow: hidden; transition: all 0.3s ease; }
        .scene-card:hover { transform: translateY(-5px); box-shadow: 0 10px 20px rgba(0,0,0,0.08); }
        .scene-header { background: #f9fafb; color: #4f46e5; padding: 10px 15px; font-weight: 600; border-bottom: 1px solid #e5e7eb; }
        .scene-content { padding: 15px; color: #555; font-size: 14px; background: #fff; }
        .ai-suggestions { background: #f0f9ff; border-left: 4px solid #3b82f6; padding: 20px; margin-top: 20px; border-radius: 8px; animation: fadeIn 0.5s; }
        .ai-suggestions h4 { margin-bottom: 15px; color: #1e40af; }
        .suggestion { padding: 10px; margin-bottom: 10px; background: white; border-radius: 5px; border: 1px solid #e0f2fe; }
        .upload-area { border: 2px dashed #ddd; border-radius: 12px; padding: 50px; text-align: center; cursor: pointer; transition: all 0.3s; background: #fafbff; }
        .upload-area.dragover { border-color: #667eea; background-image: repeating-linear-gradient(-45deg, #f5f7ff, #f5f7ff 10px, #eef2ff 10px, #eef2ff 20px); animation: marching-ants 1s linear infinite; }
        .upload-area:hover { border-color: #667eea; background: #f5f7ff; }
        .transcript-line { display: flex; gap: 15px; padding: 12px; border-bottom: 1px solid #f0f0f0; }
        .timestamp { color: #667eea; font-weight: 600; min-width: 80px; }
        .team-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 20px; }
        .team-card { background: #fff; border: 1px solid #eef2f7; border-radius: 10px; padding: 20px; text-align: center; transition: all 0.3s; }
        .team-card:hover { transform: translateY(-4px) scale(1.03); box-shadow: 0 8px 20px rgba(0,0,0,0.07); }
        .team-avatar { width: 80px; height: 80px; border-radius: 50%; background: linear-gradient(135deg, #eef2ff, #f3e8ff); color: #667eea; display: flex; align-items: center; justify-content: center; margin: 0 auto 15px; font-size: 32px; font-weight: bold; }
        .team-card h4 { color: #333; margin-bottom: 5px; }
        .team-card .role { color: #667eea; font-size: 14px; margin-bottom: 10px; }
        .team-card .email { color: #888; font-size: 12px; }
        .empty-state { text-align: center; padding: 80px 40px; color: #999; border: 2px dashed #e0e7ff; border-radius: 10px; }
        .files-list { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 15px; margin-top: 20px; }
        .file-card { border: 1px solid #e5e7eb; border-radius: 8px; padding: 15px; text-align: center; transition: all 0.3s; }
        .file-card:hover { box-shadow: 0 4px 12px rgba(0,0,0,0.08); transform: translateY(-2px); }
        .file-icon { font-size: 40px; margin-bottom: 10px; }
        .file-name { font-size: 13px; font-weight: 500; word-break: break-all; margin-bottom: 5px; }
        .file-type { font-size: 11px; color: #999; text-transform: uppercase; }
        .file-actions { margin-top: 15px; display: flex; gap: 8px; justify-content: center; }
        .file-btn { padding: 6px 12px; border: none; border-radius: 5px; font-size: 12px; cursor: pointer; transition: all 0.2s; }
        .file-btn:hover { transform: scale(1.05); }
        .file-btn.view { background: #eef2ff; color: #667eea; }
        .file-btn.delete { background: #fef2f2; color: #ef4444; }
        .file-upload-list { margin-top: 15px; }
        .file-upload-item { display: flex; justify-content: space-between; align-items: center; padding: 10px; background: #f9f9f9; border-radius: 6px; margin-bottom: 8px; }
        .file-upload-name { font-size: 13px; }
        .file-upload-remove { background: #fef2f2; color: #ef4444; border: none; border-radius: 4px; padding: 4px 8px; cursor: pointer; font-size: 11px; }
        .chat-window { height: 300px; background: #f9f9f9; border: 1px solid #d1d5db; border-radius: 8px; padding: 15px; overflow-y: auto; margin-bottom: 15px; }
        .chat-message { margin-bottom: 10px; padding: 8px 12px; border-radius: 10px; max-width: 80%; }
        .chat-message.user { background: #eef2ff; color: #4338ca; margin-left: auto; border-bottom-right-radius: 0; }
        .chat-message.bot { background: #f1f5f9; color: #334155; margin-right: auto; border-bottom-left-radius: 0; }
        #chatForm { display: flex; gap: 10px; }
        #chatQuery { flex-grow: 1; }
    </style>
</head>
<body>
    <div class="header">
        <div class="header-content">
            <a href="{{ url_for('dashboard') }}" class="back-link">← Back to Dashboard</a>
            <h2>{{ project.title }}</h2>
        </div>
    </div>
    <div class="container">
        <div class="tabs">
            <button class="tab active" onclick="switchTab('research')">📚 Research</button>
            <button class="tab" onclick="switchTab('transcripts')">🎙️ Transcripts</button>
            <button class="tab" onclick="switchTab('scripts')">📝 Scripts</button>
            <button class="tab" onclick="switchTab('storyboards')">🎬 Storyboards</button>
            <button class="tab" onclick="switchTab('team')">👥 Team</button>
        </div>
        <div class="tab-content active" id="research-content">
            <div class="section">
                <div class="section-header"><h2>Research Notes</h2><button class="btn" onclick="showModal('researchModal')">+ Add Note</button></div>
                {% if research_notes %}
                <div class="item-list">
                    {% for note in research_notes %}
                    <div class="item"><div class="item-icon">📚</div><div class="item-content" style="width:100%;">
                        <h3>{{ note.title }}</h3><p>{{ note.content }}</p>
                        {% if note.files %}<div class="files-list">
                            {% for file in note.files %}
                            <div class="file-card">
                                <div class="file-icon">{% if file.file_type == 'document' %}📄{% elif file.file_type == 'image' %}🖼️{% elif file.file_type == 'audio' %}🎵{% elif file.file_type == 'video' %}🎬{% else %}📎{% endif %}</div>
                                <div class="file-name">{{ file.original_filename }}</div><div class="file-type">{{ file.file_type }}</div>
                                <div class="file-actions"><a href="{{ url_for('download_research_file', file_id=file.id) }}" class="file-btn view">View</a><button class="file-btn delete" onclick="deleteFile({{ file.id }})">Delete</button></div>
                            </div>
                            {% endfor %}
                        </div>{% endif %}
                        <div class="meta">{{ note.created_at.strftime('%B %d, %Y at %I:%M %p') }}{% if note.tags %} | Tags: {{ note.tags }}{% endif %}</div>
                    </div></div>
                    {% endfor %}
                </div>
                {% else %}<div class="empty-state"><p>No research notes yet. Add your first note to organize your ideas!</p></div>{% endif %}
            </div>
        </div>
        <div class="tab-content" id="transcripts-content">
            <div class="section">
                <div class="section-header"><h2>Audio/Video Transcripts</h2><button class="btn" onclick="showModal('transcriptModal')">+ Upload Media</button></div>
                {% if transcripts %}<div class="item-list">
                    {% for transcript in transcripts %}
                    <div class="item" data-transcript-id="{{ transcript.id }}" data-status="{{ transcript.status }}"><div class="item-icon">🎙️</div><div class="item-content" style="width:100%;">
                        <h3>{{ transcript.title }}</h3><div class="meta">Status: {{ transcript.status }} | {{ transcript.created_at.strftime('%B %d, %Y') }}</div>
                        {% if transcript.status == 'completed' %}
                            <div style="margin-top: 15px; border: 1px solid #eee; border-radius: 8px; max-height: 200px; overflow-y: auto;">
                                {% set lines = transcript.timestamps|from_json if transcript.timestamps else [] %}
                                {% for line in lines %}<div class="transcript-line"><span class="timestamp">{{ line.timestamp }}</span><span>{{ line.text }}</span></div>{% endfor %}
                            </div>
                            <button class="btn btn-secondary" onclick="openChat({{ transcript.id }}, 'transcript', '{{ transcript.title }}')" style="margin-top: 15px;">🤖 Chat with Transcript</button>
                        {% elif transcript.status == 'processing' %}<p style="margin-top: 15px;">⚙️ Your transcript is being processed. This page will update automatically when it's ready.</p>{% endif %}
                    </div></div>
                    {% endfor %}
                </div>{% else %}<div class="empty-state"><p>No transcripts yet. Upload audio or video files to auto-generate transcripts!</p></div>{% endif %}
            </div>
        </div>
        <div class="tab-content" id="scripts-content">
            <div class="section">
                <div class="section-header"><h2>Scripts</h2><button class="btn" onclick="showModal('scriptModal')">+ New Script</button></div>
                {% if scripts %}<div class="item-list">
                    {% for script in scripts %}
                    <div class="item"><div class="item-icon">📝</div><div class="item-content" style="width:100%;">
                        <h3>{{ script.title }} <span style="color: #999; font-size: 14px; font-weight: 400;">v{{ script.version }}</span></h3>
                        <pre style="background: #f9f9f9; padding: 15px; border-radius: 5px; overflow-x: auto; max-height: 250px;">{{ script.content }}</pre>
                        <div class="meta">Last updated {{ script.updated_at.strftime('%B %d, %Y at %I:%M %p') }}</div>
                        <button class="btn btn-secondary" onclick="analyzeScript({{ script.id }})" style="margin-top: 15px;">🤖 Get AI Suggestions</button>
                        <div id="suggestions-{{ script.id }}"></div>
                    </div></div>
                    {% endfor %}
                </div>{% else %}<div class="empty-state"><p>No scripts yet. Create your first script with AI-powered suggestions!</p></div>{% endif %}
            </div>
        </div>
        <div class="tab-content" id="storyboards-content">
            <div class="section">
                <div class="section-header"><h2>Storyboards</h2><button class="btn" onclick="showModal('storyboardModal')">+ New Storyboard</button></div>
                {% if storyboards %}<div class="item-list">
                    {% for storyboard in storyboards %}
                    <div class="item"><div class="item-icon">🎬</div><div class="item-content" style="width:100%;">
                        <h3>{{ storyboard.title }}</h3>
                        <div class="storyboard-grid">
                            {% set scenes = storyboard.scenes|from_json if storyboard.scenes else [] %}
                            {% for scene in scenes %}<div class="scene-card"><div class="scene-header">Scene {{ loop.index }}</div><div class="scene-content">{{ scene.description }}</div></div>{% endfor %}
                        </div>
                        <div class="meta">{{ storyboard.updated_at.strftime('%B %d, %Y') }}</div>
                    </div></div>
                    {% endfor %}
                </div>{% else %}<div class="empty-state"><p>No storyboards yet. Visualize your narrative flow with storyboards!</p></div>{% endif %}
            </div>
        </div>
        <div class="tab-content" id="team-content">
            <div class="section">
                <div class="section-header"><h2>Team Members</h2><button class="btn" onclick="showModal('teamModal')">+ Add Member</button></div>
                {% if team_members %}<div class="team-grid">
                    {% for member in team_members %}
                    <div class="team-card"><div class="team-avatar">{{ member.name[0] }}</div><h4>{{ member.name }}</h4><div class="role">{{ member.role }}</div><div class="email">{{ member.email }}</div></div>
                    {% endfor %}
                </div>{% else %}<div class="empty-state"><p>No team members yet. Collaborate by adding team members!</p></div>{% endif %}
            </div>
        </div>
    </div>
    <div class="modal" id="researchModal"><div class="modal-content"><h2>Add Research Note</h2><form method="POST" action="{{ url_for('add_research', project_id=project.id) }}" enctype="multipart/form-data"><div class="form-group"><label>Title *</label><input type="text" name="title" required></div><div class="form-group"><label>Description</label><textarea name="content"></textarea></div><div class="form-group"><label>Tags (comma-separated)</label><input type="text" name="tags"></div><div class="form-group"><label>Upload Files</label><div class="upload-area" onclick="document.getElementById('researchFiles').click()"><p style="font-size: 24px;">📁</p><p>Click to upload or drag files</p></div><input type="file" id="researchFiles" name="research_files" multiple style="display: none;" onchange="updateFileList()"><div id="fileList" class="file-upload-list"></div></div><div class="button-group"><button type="button" class="btn btn-secondary" onclick="hideModal('researchModal')">Cancel</button><button type="submit" class="btn">Save Note</button></div></form></div></div>
    <div class="modal" id="transcriptModal"><div class="modal-content"><h2>Upload Media for Transcription</h2><form method="POST" action="{{ url_for('add_transcript', project_id=project.id) }}" enctype="multipart/form-data"><div class="form-group"><label>Title *</label><input type="text" name="title" required></div><div class="form-group"><label>Upload Audio/Video File</label><div class="upload-area" onclick="document.getElementById('mediaFile').click()"><p style="font-size: 24px;">🎙️</p><p>Click to upload or drag file</p></div><input type="file" id="mediaFile" name="media_file" accept="audio/*,video/*" style="display: none;"></div><div class="button-group"><button type="button" class="btn btn-secondary" onclick="hideModal('transcriptModal')">Cancel</button><button type="submit" class="btn">Upload & Transcribe</button></div></form></div></div>
    <div class="modal" id="scriptModal"><div class="modal-content"><h2>Create New Script</h2><form method="POST" action="{{ url_for('add_script', project_id=project.id) }}"><div class="form-group"><label>Script Title *</label><input type="text" name="title" required></div><div class="form-group"><label>Script Content</label><textarea name="content" placeholder="INT. COFFEE SHOP - DAY..."></textarea></div><div class="button-group"><button type="button" class="btn btn-secondary" onclick="hideModal('scriptModal')">Cancel</button><button type="submit" class="btn">Create Script</button></div></form></div></div>
    <div class="modal" id="storyboardModal"><div class="modal-content"><h2>Create Storyboard</h2><form method="POST" action="{{ url_for('add_storyboard', project_id=project.id) }}"><div class="form-group"><label>Storyboard Title *</label><input type="text" name="title" required></div><div class="form-group"><label>Number of Scenes</label><input type="number" name="scene_count" value="6" min="1" max="20"></div><p>AI will generate scene suggestions based on your project's genre!</p><div class="button-group"><button type="button" class="btn btn-secondary" onclick="hideModal('storyboardModal')">Cancel</button><button type="submit" class="btn">Generate</button></div></form></div></div>
    <div class="modal" id="teamModal"><div class="modal-content"><h2>Add Team Member</h2><form method="POST" action="{{ url_for('add_team_member', project_id=project.id) }}"><div class="form-group"><label>Name *</label><input type="text" name="name" required></div><div class="form-group"><label>Email *</label><input type="email" name="email" required></div><div class="form-group"><label>Role</label><select name="role"><option value="Director">Director</option><option value="Producer">Producer</option></select></div><div class="button-group"><button type="button" class="btn btn-secondary" onclick="hideModal('teamModal')">Cancel</button><button type="submit" class="btn">Add Member</button></div></form></div></div>
    <div class="modal" id="chatModal"><div class="modal-content"><h2 id="chatModalTitle">Chat</h2><div id="chatWindow" class="chat-window"></div><form id="chatForm"><input type="text" id="chatQuery" class="form-group" placeholder="Ask something..." required><button type="submit" class="btn">Send</button></form></div></div>
    <script>
        let currentItemId = null, currentItemType = null;
        function switchTab(tabName){document.querySelectorAll('.tab').forEach(t=>t.classList.remove('active'));document.querySelectorAll('.tab-content').forEach(c=>c.classList.remove('active'));event.target.closest('.tab').classList.add('active');document.getElementById(tabName+'-content').classList.add('active')}
        function showModal(id){document.getElementById(id).classList.add('active')}
        function hideModal(id){document.getElementById(id).classList.remove('active')}
        async function analyzeScript(id){const c=document.getElementById('suggestions-'+id);c.innerHTML='<p>🤖 Analyzing...</p>';const r=await fetch(`/api/analyze-script/${id}`);const d=await r.json();let h='<div class="ai-suggestions"><h4>AI Suggestions</h4>';d.suggestions.forEach(s=>{h+=`<div class="suggestion ${s.severity}"><strong>${s.type.toUpperCase()}:</strong> ${s.message}</div>`});h+='</div>';c.innerHTML=h}
        function openChat(id,type,title){currentItemId=id;currentItemType=type;document.getElementById('chatModalTitle').innerText=`Chat with ${type}: "${title}"`;document.getElementById('chatWindow').innerHTML='';showModal('chatModal')}
        document.getElementById('chatForm').addEventListener('submit',async function(e){e.preventDefault();const i=document.getElementById('chatQuery');const q=i.value;if(!q||!currentItemId||!currentItemType)return;const w=document.getElementById('chatWindow');w.innerHTML+=`<div class="chat-message user">${q}</div>`;w.scrollTop=w.scrollHeight;i.value='';const r=await fetch(`/api/chat-with-${currentItemType}/${currentItemId}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({query:q})});const d=await r.json();w.innerHTML+=`<div class="chat-message bot">${d.answer}</div>`;w.scrollTop=w.scrollHeight});
        function updateFileList(){const i=document.getElementById('researchFiles');const l=document.getElementById('fileList');l.innerHTML='';Array.from(i.files).forEach((f,x)=>{const e=document.createElement('div');e.className='file-upload-item';e.innerHTML=`<span class="file-upload-name">${f.name}</span><button type="button" class="file-upload-remove" onclick="removeFile(${x})">Remove</button>`;l.appendChild(e)})}
        function removeFile(idx){const i=document.getElementById('researchFiles');const dt=new DataTransfer();const f=Array.from(i.files);f.splice(idx,1);f.forEach(file=>dt.items.add(file));i.files=dt.files;updateFileList()}
        async function deleteFile(id){if(confirm('Delete this file?')){const r=await fetch(`/api/delete-research-file/${id}`,{method:'DELETE'});if(r.ok){location.reload()}else{alert('Error deleting file')}}}
        async function checkTranscriptStatuses(){const p=document.querySelectorAll('.item[data-status="processing"]');if(p.length===0)return;let r=false;for(const item of p){const id=item.dataset.transcriptId;const res=await fetch(`/api/transcript/status/${id}`);const d=await res.json();if(d.status==='completed'){r=true;break}}if(r){location.reload()}}
        setInterval(checkTranscriptStatuses,5000);
        window.onclick=function(e){if(e.target.classList.contains('modal')){e.target.classList.remove('active')}}
        document.querySelectorAll('.upload-area').forEach(uploadArea=>{const fileInput=uploadArea.nextElementSibling;uploadArea.addEventListener('dragover',e=>{e.preventDefault();uploadArea.classList.add('dragover')});uploadArea.addEventListener('dragleave',()=>{uploadArea.classList.remove('dragover')});uploadArea.addEventListener('drop',e=>{e.preventDefault();uploadArea.classList.remove('dragover');if(fileInput){fileInput.files=e.dataTransfer.files;if(fileInput.id==='researchFiles'){updateFileList()}}})});
    </script>
</body>
</html>
"""


# ==================== ROUTES ====================

@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for('dashboard'))
        return render_template_string(LOGIN_TEMPLATE, error='Invalid credentials')
    return render_template_string(LOGIN_TEMPLATE)


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        if User.query.filter_by(email=email).first():
            return render_template_string(REGISTER_TEMPLATE, error='Email already exists')
        user = User(username=username, email=email, password_hash=generate_password_hash(password))
        db.session.add(user)
        db.session.commit()
        login_user(user)
        return redirect(url_for('dashboard'))
    return render_template_string(REGISTER_TEMPLATE)


@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))


@app.route('/dashboard')
@login_required
def dashboard():
    projects = Project.query.filter_by(user_id=current_user.id).all()
    total_team_members = sum(len(p.team_members) for p in projects)
    total_transcripts = sum(len(p.transcripts) for p in projects)
    total_scripts = sum(len(p.scripts) for p in projects)
    return render_template_string(DASHBOARD_TEMPLATE, projects=projects, total_team_members=total_team_members, total_transcripts=total_transcripts, total_scripts=total_scripts)


@app.route('/project/create', methods=['POST'])
@login_required
def create_project():
    project = Project(title=request.form.get('title'), description=request.form.get('description'), genre=request.form.get('genre'), user_id=current_user.id)
    db.session.add(project)
    db.session.commit()
    return redirect(url_for('project_detail', project_id=project.id))


@app.route('/project/<int:project_id>')
@login_required
def project_detail(project_id):
    project = Project.query.get_or_404(project_id)
    if project.user_id != current_user.id:
        return "Unauthorized", 403
    return render_template_string(PROJECT_DETAIL_TEMPLATE, project=project, research_notes=project.research_notes, transcripts=project.transcripts, scripts=project.scripts, storyboards=project.storyboards, team_members=project.team_members)


@app.route('/project/<int:project_id>/research/add', methods=['POST'])
@login_required
def add_research(project_id):
    project = Project.query.get_or_404(project_id)
    note = ResearchNote(title=request.form.get('title'), content=request.form.get('content'), tags=request.form.get('tags'), project_id=project_id)
    db.session.add(note)
    db.session.flush()
    files = request.files.getlist('research_files')
    for file in files:
        if file and file.filename:
            original_filename = secure_filename(file.filename)
            file_extension = original_filename.rsplit('.', 1)[1].lower() if '.' in original_filename else ''
            unique_filename = f"{uuid.uuid4().hex}.{file_extension}"
            file_path = os.path.join(app.config['RESEARCH_UPLOAD_FOLDER'], unique_filename)
            file.save(file_path)
            file_size = os.path.getsize(file_path)
            file_type = get_file_type(original_filename)
            research_file = ResearchFile(filename=unique_filename, original_filename=original_filename, file_type=file_type, file_size=file_size, research_note_id=note.id)
            db.session.add(research_file)
    db.session.commit()
    return redirect(url_for('project_detail', project_id=project_id))


@app.route('/project/<int:project_id>/transcript/add', methods=['POST'])
@login_required
def add_transcript(project_id):
    file = request.files.get('media_file')
    filename = secure_filename(file.filename) if file else None
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename) if filename else None
    if filepath: file.save(filepath)
    transcript_data = simulate_ai_transcript(filepath)
    transcript = Transcript(title=request.form.get('title'), filename=filename, content=" ".join(d['text'] for d in transcript_data), timestamps=json.dumps(transcript_data), project_id=project_id, status='completed')
    db.session.add(transcript)
    db.session.commit()
    return redirect(url_for('project_detail', project_id=project_id))


@app.route('/project/<int:project_id>/script/add', methods=['POST'])
@login_required
def add_script(project_id):
    script = Script(title=request.form.get('title'), content=request.form.get('content'), project_id=project_id)
    db.session.add(script)
    db.session.commit()
    return redirect(url_for('project_detail', project_id=project_id))


@app.route('/project/<int:project_id>/storyboard/add', methods=['POST'])
@login_required
def add_storyboard(project_id):
    project = Project.query.get_or_404(project_id)
    scene_count = int(request.form.get('scene_count', 6))
    scenes = [{"number": i+1, "description": t, "notes": ""} for i, t in enumerate(generate_scene_suggestions(project.genre)[:scene_count])]
    storyboard = Storyboard(title=request.form.get('title'), scenes=json.dumps(scenes), project_id=project_id)
    db.session.add(storyboard)
    db.session.commit()
    return redirect(url_for('project_detail', project_id=project_id))


@app.route('/project/<int:project_id>/team/add', methods=['POST'])
@login_required
def add_team_member(project_id):
    member = TeamMember(name=request.form.get('name'), email=request.form.get('email'), role=request.form.get('role'), project_id=project_id)
    db.session.add(member)
    db.session.commit()
    return redirect(url_for('project_detail', project_id=project_id))


@app.route('/api/analyze-script/<int:script_id>')
@login_required
def analyze_script_api(script_id):
    script = Script.query.get_or_404(script_id)
    return jsonify({"suggestions": generate_ai_script_suggestions(script.content)})


@app.route('/download/research-file/<int:file_id>')
@login_required
def download_research_file(file_id):
    r_file = ResearchFile.query.get_or_404(file_id)
    if r_file.research_note.project.user_id != current_user.id: return "Unauthorized", 403
    return send_from_directory(app.config['RESEARCH_UPLOAD_FOLDER'], r_file.filename, as_attachment=True, download_name=r_file.original_filename)


@app.route('/api/delete-research-file/<int:file_id>', methods=['DELETE'])
@login_required
def delete_research_file(file_id):
    r_file = ResearchFile.query.get_or_404(file_id)
    if r_file.research_note.project.user_id != current_user.id: return jsonify({"error": "Unauthorized"}), 403
    try:
        os.remove(os.path.join(app.config['RESEARCH_UPLOAD_FOLDER'], r_file.filename))
        db.session.delete(r_file)
        db.session.commit()
        return jsonify({"message": "File deleted"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/chat-with-transcript/<int:transcript_id>', methods=['POST'])
@login_required
def chat_with_transcript(transcript_id):
    # This is a mock response. In a real app, you would use an LLM.
    query = request.json.get('query', '')
    return jsonify({"answer": f"Based on the transcript, here's a simulated AI answer to: '{query}'"})


@app.route('/api/transcript/status/<int:transcript_id>')
@login_required
def transcript_status(transcript_id):
    transcript = Transcript.query.get_or_404(transcript_id)
    return jsonify({"status": transcript.status})


@app.template_filter('from_json')
def from_json_filter(value):
    try: return json.loads(value) if value else []
    except: return []


# ==================== INITIALIZE DATABASE ====================

def init_db():
    with app.app_context():
        db.create_all()
        print("Database initialized.")
        if not User.query.filter_by(email='demo@filmmaker.com').first():
            demo_user = User(username='Demo User', email='demo@filmmaker.com', password_hash=generate_password_hash('demo123'))
            db.session.add(demo_user)
            db.session.commit()
            print("✓ Demo user created")

if __name__ == '__main__':
    init_db()
    print("="*60 + "\n🎬 AI Pre-Production Studio\n" + "="*60)
    print("Server starting at: http://localhost:5000")
    print("Demo: demo@filmmaker.com / demo123\n" + "="*60)
    app.run(debug=True, port=5000)
