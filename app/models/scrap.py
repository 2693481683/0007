from app import db
from datetime import datetime

class Scrap(db.Model):
    __tablename__ = 'scraps'
    
    id = db.Column(db.Integer, primary_key=True)
    scrap_no = db.Column(db.String(50), unique=True, nullable=False)
    vehicle_id = db.Column(db.Integer, db.ForeignKey('vehicles.id'))
    requester_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    
    title = db.Column(db.String(200), nullable=False)
    reason = db.Column(db.Text)
    scrap_type = db.Column(db.String(20))
    current_mileage = db.Column(db.Float)
    service_years = db.Column(db.Float)
    estimated_residual_value = db.Column(db.Float)
    actual_residual_value = db.Column(db.Float)
    
    status = db.Column(db.String(20), default='draft')
    approver_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    approval_level = db.Column(db.Integer, default=1)
    approval_comment = db.Column(db.Text)
    
    notes = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    submitted_at = db.Column(db.DateTime)
    approved_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    
    approver = db.relationship('User', foreign_keys=[approver_id], backref='approved_scraps')
    approvals = db.relationship('ScrapApproval', backref='scrap', lazy='dynamic')
    
    def __repr__(self):
        return f'<Scrap {self.scrap_no}>'

class ScrapApproval(db.Model):
    __tablename__ = 'scrap_approvals'
    
    id = db.Column(db.Integer, primary_key=True)
    scrap_id = db.Column(db.Integer, db.ForeignKey('scraps.id'))
    approver_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    approval_level = db.Column(db.Integer, nullable=False)
    is_approved = db.Column(db.Boolean)
    comment = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    approved_at = db.Column(db.DateTime)
    
    approver = db.relationship('User', backref='scrap_approvals')
    
    def __repr__(self):
        return f'<ScrapApproval Level:{self.approval_level}>'
