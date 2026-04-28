from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from app import db, login_manager

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, index=True)
    password_hash = db.Column(db.String(128))
    email = db.Column(db.String(128), unique=True, index=True)
    phone = db.Column(db.String(20))
    role = db.Column(db.String(20), default='user')
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    is_active = db.Column(db.Boolean, default=True)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    
    created_requests = db.relationship('PurchaseRequest', backref='creator', lazy='dynamic')
    approved_requests = db.relationship('PurchaseRequest', backref='approver', lazy='dynamic', foreign_keys='PurchaseRequest.approver_id')
    
    created_schedules = db.relationship('Schedule', backref='creator', lazy='dynamic', foreign_keys='Schedule.creator_id')
    assigned_schedules = db.relationship('Schedule', backref='driver', lazy='dynamic', foreign_keys='Schedule.driver_id')
    
    created_repairs = db.relationship('Repair', backref='reporter', lazy='dynamic')
    notifications = db.relationship('Notification', backref='user', lazy='dynamic')
    
    @property
    def password(self):
        raise AttributeError('password is not a readable attribute')
    
    @password.setter
    def password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def verify_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def __repr__(self):
        return f'<User {self.username}>'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))
