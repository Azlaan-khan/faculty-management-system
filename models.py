from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

db = SQLAlchemy()

# Association table for the Many-to-Many relationship
# between Faculty (User) and Courses
course_faculty_association = db.Table('course_faculty',
    db.Column('user_id', db.Integer, db.ForeignKey('user.id'), primary_key=True),
    db.Column('course_id', db.Integer, db.ForeignKey('course.id'), primary_key=True)
)

class User(UserMixin, db.Model):
    """
    User model for authentication and roles.
    This model will store both Admins and Faculty members.
    """
    __tablename__ = 'user'
    
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='faculty')  # 'admin' or 'faculty'
    
    # Faculty-specific fields (nullable for Admin users)
    title = db.Column(db.String(100)) # e.g., "Professor", "Assistant Professor"
    phone_number = db.Column(db.String(20))
    office_location = db.Column(db.String(100))
    department_id = db.Column(db.Integer, db.ForeignKey('department.id'), nullable=True)

    # Relationships
    department = db.relationship('Department', back_populates='faculty_members')
    
    # Many-to-Many relationship with Course
    courses_taught = db.relationship('Course', secondary=course_faculty_association,
                                     back_populates='faculty', lazy='dynamic')
    
    # One-to-Many relationship with AttendanceLog
    attendance_logs = db.relationship('AttendanceLog', back_populates='faculty', lazy='dynamic')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    def __repr__(self):
        return f'<User {self.email} ({self.role})>'


class Department(db.Model):
    """Model for academic departments."""
    __tablename__ = 'department'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    
    # Relationships
    faculty_members = db.relationship('User', back_populates='department', lazy='dynamic')
    courses = db.relationship('Course', back_populates='department', lazy='dynamic')

    def __repr__(self):
        return f'<Department {self.name}>'


class Course(db.Model):
    """Model for courses offered."""
    __tablename__ = 'course'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    course_code = db.Column(db.String(20), unique=True, nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey('department.id'), nullable=False)

    # Relationships
    department = db.relationship('Department', back_populates='courses')
    
    # Many-to-Many relationship with User (Faculty)
    faculty = db.relationship('User', secondary=course_faculty_association,
                              back_populates='courses_taught', lazy='dynamic')

    def __repr__(self):
        return f'<Course {self.course_code}>'


class AttendanceLog(db.Model):
    """Model for logging faculty attendance per course."""
    __tablename__ = 'attendance_log'
    
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, default=datetime.utcnow)
    topic_covered = db.Column(db.Text, nullable=True)
    
    # Foreign Keys
    faculty_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey('course.id'), nullable=False)

    # Relationships
    faculty = db.relationship('User', back_populates='attendance_logs')
    course = db.relationship('Course')

    def __repr__(self):
        return f'<AttendanceLog {self.date} - Course {self.course_id}>'