from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify
from app.models import db, User, Profile, QuestionCredit
from functools import wraps
from datetime import datetime

auth_bp = Blueprint('auth', __name__)

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            if request.path.startswith('/api/'):
                return jsonify({'error': 'Authentication required'}), 401
            return redirect(url_for('auth.login', next=request.path))
        return f(*args, **kwargs)
    return decorated

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('auth.login'))
        user = User.query.get(session['user_id'])
        if not user or not user.is_admin():
            flash('Admin access required.', 'error')
            return redirect(url_for('student.dashboard'))
        return f(*args, **kwargs)
    return decorated

def super_admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('auth.login'))
        user = User.query.get(session['user_id'])
        if not user or not user.is_super_admin():
            flash('Super Admin access required.', 'error')
            return redirect(url_for('student.dashboard'))
        return f(*args, **kwargs)
    return decorated

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return redirect(url_for('student.dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        name = request.form.get('name', '').strip()
        
        if not email or not password or not name:
            flash('All fields are required.', 'error')
            return render_template('auth/register.html')
        
        if len(password) < 6:
            flash('Password must be at least 6 characters.', 'error')
            return render_template('auth/register.html')
        
        if User.query.filter_by(email=email).first():
            flash('Email already registered. Please login.', 'error')
            return render_template('auth/register.html')
        
        user = User(email=email, name=name, role='student')
        user.set_password(password)
        db.session.add(user)
        db.session.flush()
        
        profile = Profile(user_id=user.id)
        db.session.add(profile)
        
        credit = QuestionCredit(user_id=user.id, remaining=10)
        db.session.add(credit)
        
        db.session.commit()
        
        session['user_id'] = user.id
        session['user_name'] = user.name
        session['user_role'] = user.role
        
        flash('Account created successfully! Let\'s personalize your experience.', 'success')
        return redirect(url_for('student.onboarding'))
    
    return render_template('auth/register.html')

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        user = User.query.get(session['user_id'])
        if user and user.is_super_admin():
            return redirect(url_for('admin.dashboard'))
        return redirect(url_for('student.dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            if not user.is_active:
                flash('Account is deactivated. Contact support.', 'error')
                return render_template('auth/login.html')
            
            user.last_login = datetime.utcnow()
            db.session.commit()
            
            session['user_id'] = user.id
            session['user_name'] = user.name
            session['user_role'] = 'super_admin' if user.is_super_admin() else user.role
            
            next_url = request.args.get('next')
            if user.is_super_admin():
                return redirect(next_url or url_for('admin.dashboard'))
            if not user.onboarding_complete:
                return redirect(url_for('student.onboarding'))
            return redirect(next_url or url_for('student.dashboard'))
        
        flash('Invalid email or password.', 'error')
    
    return render_template('auth/login.html')

@auth_bp.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'success')
    return redirect(url_for('main.landing'))

@auth_bp.route('/api/me')
@login_required
def api_me():
    user = User.query.get(session['user_id'])
    return jsonify(user.to_dict())
