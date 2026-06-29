import os
from flask import Flask, render_template, redirect, url_for, flash, request
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_bcrypt import Bcrypt
from functools import wraps
from datetime import date

# Import config and models
from config import Config
from models import db, User, Department, Course, AttendanceLog

# --- App Initialization ---

app = Flask(__name__)
app.config.from_object(Config)

# Initialize extensions
db.init_app(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'  # Redirect to 'login' page if user is not logged in
login_manager.login_message_category = 'info' # Flash message category

# --- Flask-Login User Loader ---

@login_manager.user_loader
def load_user(user_id):
    """Required callback for Flask-Login to load a user from session."""
    return User.query.get(int(user_id))

# --- Custom Decorators ---

def role_required(role_name):
    """Custom decorator to restrict access based on user role."""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated or current_user.role != role_name:
                flash(f"You do not have permission to access this page.", "danger")
                return redirect(url_for('dashboard')) # Redirect to their own dashboard
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# --- Core Routes (Login, Logout, Index) ---

@app.route('/')
def index():
    """Home/Landing Page."""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Login page for all users."""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user = User.query.filter_by(email=email).first()

        if user and user.check_password(password):
            login_user(user)
            flash(f'Welcome back, {user.first_name}!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Login Unsuccessful. Please check email and password.', 'danger')

    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    """Logs the current user out."""
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    """Redirects user to their appropriate dashboard based on role."""
    if current_user.role == 'admin':
        return redirect(url_for('admin_dashboard'))
    elif current_user.role == 'faculty':
        return redirect(url_for('faculty_dashboard'))
    else:
        return redirect(url_for('login'))

# --- Admin Routes ---

@app.route('/admin/dashboard')
@login_required
@role_required('admin')
def admin_dashboard():
    """Admin dashboard showing overview stats."""
    stats = {
        'faculty_count': User.query.filter_by(role='faculty').count(),
        'dept_count': Department.query.count(),
        'course_count': Course.query.count(),
        'attendance_count': AttendanceLog.query.count()
    }
    return render_template('admin/dashboard.html', stats=stats)

@app.route('/admin/manage_department', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def manage_department():
    """Page for Admin to add or view departments."""
    if request.method == 'POST':
        name = request.form.get('name')
        if name:
            existing_dept = Department.query.filter_by(name=name).first()
            if not existing_dept:
                new_dept = Department(name=name)
                db.session.add(new_dept)
                db.session.commit()
                flash('Department added successfully!', 'success')
            else:
                flash('Department with this name already exists.', 'warning')
        return redirect(url_for('manage_department'))

    departments = Department.query.all()
    return render_template('admin/manage_department.html', departments=departments)

@app.route('/admin/manage_faculty', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def manage_faculty():
    """Page for Admin to create new faculty accounts."""
    if request.method == 'POST':
        # Create new faculty user
        user = User(
            email=request.form.get('email'),
            first_name=request.form.get('first_name'),
            last_name=request.form.get('last_name'),
            title=request.form.get('title'),
            department_id=request.form.get('department_id'),
            role='faculty' # Hardcode the role
        )
        user.set_password(request.form.get('password')) # Set hashed password
        db.session.add(user)
        db.session.commit()
        flash('Faculty account created successfully!', 'success')
        return redirect(url_for('manage_faculty'))

    # GET request
    faculty_list = User.query.filter_by(role='faculty').order_by(User.last_name).all()
    departments = Department.query.all()
    return render_template('admin/manage_faculty.html', faculty_list=faculty_list, departments=departments)

@app.route('/admin/manage_courses', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def manage_courses():
    """Page for Admin to create courses and assign faculty."""
    if request.method == 'POST':
        # Create new course
        course_name = request.form.get('name')
        course_code = request.form.get('course_code')
        department_id = request.form.get('department_id')
        faculty_ids = request.form.getlist('faculty_ids') # Get list of faculty IDs

        new_course = Course(
            name=course_name,
            course_code=course_code,
            department_id=department_id
        )

        # Find faculty users and append to the course's faculty list
        if faculty_ids:
            faculties = User.query.filter(User.id.in_(faculty_ids)).all()
            for faculty in faculties:
                new_course.faculty.append(faculty)

        db.session.add(new_course)
        db.session.commit()
        flash('Course created and assigned successfully!', 'success')
        return redirect(url_for('manage_courses'))

    # GET request
    courses = Course.query.order_by(Course.course_code).all()
    departments = Department.query.all()
    # Get faculty from all departments to make them assignable
    all_faculty = User.query.filter_by(role='faculty').all() 
    return render_template('admin/manage_courses.html', courses=courses, departments=departments, all_faculty=all_faculty)

@app.route('/admin/attendance')
@login_required
@role_required('admin')
def admin_attendance():
    """Admin view for all attendance logs."""
    logs = db.session.query(AttendanceLog, User, Course) \
                     .join(User, AttendanceLog.faculty_id == User.id) \
                     .join(Course, AttendanceLog.course_id == Course.id) \
                     .order_by(AttendanceLog.date.desc()).all()
    return render_template('admin/attendance.html', logs=logs)

# --- Faculty Routes ---

@app.route('/faculty/dashboard')
@login_required
@role_required('faculty')
def faculty_dashboard():
    """Faculty dashboard showing their specific stats."""
    stats = {
        'course_count': current_user.courses_taught.count(),
        'logs_count': current_user.attendance_logs.count()
    }
    # Get recent activity
    recent_logs = current_user.attendance_logs.order_by(AttendanceLog.date.desc()).limit(5).all()
    return render_template('faculty/dashboard.html', stats=stats, recent_logs=recent_logs)

@app.route('/faculty/profile', methods=['GET', 'POST'])
@login_required
@role_required('faculty')
def faculty_profile():
    """Faculty profile page, view and edit."""
    if request.method == 'POST':
        # Update user profile
        current_user.first_name = request.form.get('first_name')
        current_user.last_name = request.form.get('last_name')
        current_user.email = request.form.get('email')
        current_user.phone_number = request.form.get('phone_number')
        current_user.office_location = request.form.get('office_location')
        
        # Optionally update password
        password = request.form.get('password')
        if password:
            current_user.set_password(password)
            flash('Password updated successfully!', 'success')

        db.session.commit()
        flash('Profile updated successfully!', 'success')
        return redirect(url_for('faculty_profile'))
        
    return render_template('faculty/profile.html')

@app.route('/faculty/my_courses')
@login_required
@role_required('faculty')
def my_courses():
    """Shows all courses assigned to the logged-in faculty member."""
    courses = current_user.courses_taught.all()
    return render_template('faculty/my_courses.html', courses=courses)

@app.route('/faculty/attendance', methods=['GET', 'POST'])
@login_required
@role_required('faculty')
def faculty_attendance():
    """Page for faculty to submit their attendance logs."""
    if request.method == 'POST':
        course_id = request.form.get('course_id')
        log_date_str = request.form.get('date')
        topic_covered = request.form.get('topic_covered')

        # Check if attendance for this course on this day already exists
        log_date = date.fromisoformat(log_date_str)
        existing_log = AttendanceLog.query.filter_by(
            faculty_id=current_user.id,
            course_id=course_id,
            date=log_date
        ).first()

        if existing_log:
            flash('Attendance for this course on this date has already been logged.', 'warning')
        else:
            new_log = AttendanceLog(
                faculty_id=current_user.id,
                course_id=course_id,
                date=log_date,
                topic_covered=topic_covered
            )
            db.session.add(new_log)
            db.session.commit()
            flash('Attendance log submitted successfully!', 'success')
        
        return redirect(url_for('faculty_attendance'))

    # GET request
    my_courses = current_user.courses_taught.all()
    my_logs = current_user.attendance_logs.order_by(AttendanceLog.date.desc()).all()
    return render_template('faculty/attendance.html', my_courses=my_courses, my_logs=my_logs, today=date.today().isoformat())

# --- Database Creation & CLI Commands ---

@app.cli.command('init-db')
def init_db_command():
    """Creates the database tables."""
    with app.app_context():
        db.create_all()
    print('Initialized the database.')

@app.cli.command('create-admin')
def create_admin_command():
    """Creates the initial admin user."""
    with app.app_context():
        try:
            email = input("Enter admin email: ")
            password = input("Enter admin password: ")
            first_name = input("Enter admin first name: ")
            last_name = input("Enter admin last name: ")

            if User.query.filter_by(email=email).first():
                print(f"User with email {email} already exists.")
                return

            admin_user = User(
                email=email,
                first_name=first_name,
                last_name=last_name,
                role='admin'
            )
            admin_user.set_password(password)
            db.session.add(admin_user)
            db.session.commit()
            print(f"Admin user {email} created successfully.")
        except Exception as e:
            db.session.rollback()
            print(f"An error occurred: {e}")

if __name__ == '__main__':
    # Create the database if it doesn't exist
    if not os.path.exists(os.path.join(Config.basedir, 'fms.db')):
        with app.app_context():
            db.create_all()
            print("Database file fms.db created.")
    app.run(debug=True)