from app import db
from datetime import datetime

class Repair(db.Model):
    __tablename__ = 'repairs'
    
    id = db.Column(db.Integer, primary_key=True)
    repair_no = db.Column(db.String(50), unique=True, nullable=False)
    vehicle_id = db.Column(db.Integer, db.ForeignKey('vehicles.id'))
    reporter_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    fault_type = db.Column(db.String(50))
    severity = db.Column(db.String(20), default='normal')
    mileage_at_repair = db.Column(db.Float)
    
    service_provider = db.Column(db.String(100))
    estimated_cost = db.Column(db.Float)
    actual_cost = db.Column(db.Float)
    
    status = db.Column(db.String(20), default='reported')
    approver_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    approval_comment = db.Column(db.Text)
    
    diagnosis = db.Column(db.Text)
    solution = db.Column(db.Text)
    notes = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    reported_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    approved_at = db.Column(db.DateTime)
    started_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    
    approver = db.relationship('User', foreign_keys=[approver_id], backref='approved_repairs')
    parts = db.relationship('RepairPart', backref='repair', lazy='dynamic')
    
    def get_repair_duration_hours(self):
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds() / 3600
        return 0
    
    def __repr__(self):
        return f'<Repair {self.repair_no}>'

class RepairPart(db.Model):
    __tablename__ = 'repair_parts'
    
    id = db.Column(db.Integer, primary_key=True)
    repair_id = db.Column(db.Integer, db.ForeignKey('repairs.id'))
    part_name = db.Column(db.String(100), nullable=False)
    part_code = db.Column(db.String(50))
    quantity = db.Column(db.Integer, default=1)
    unit_price = db.Column(db.Float)
    total_price = db.Column(db.Float)
    is_under_warranty = db.Column(db.Boolean, default=False)
    notes = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    def __repr__(self):
        return f'<RepairPart {self.part_name}>'
