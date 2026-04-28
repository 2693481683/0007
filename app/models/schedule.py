from app import db
from datetime import datetime

class Schedule(db.Model):
    __tablename__ = 'schedules'
    
    id = db.Column(db.Integer, primary_key=True)
    schedule_no = db.Column(db.String(50), unique=True, nullable=False)
    title = db.Column(db.String(200), nullable=False)
    vehicle_id = db.Column(db.Integer, db.ForeignKey('vehicles.id'))
    creator_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    driver_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    
    start_datetime = db.Column(db.DateTime, nullable=False)
    end_datetime = db.Column(db.DateTime)
    start_location = db.Column(db.String(200))
    end_location = db.Column(db.String(200))
    purpose = db.Column(db.Text)
    passengers = db.Column(db.Integer, default=1)
    estimated_distance = db.Column(db.Float)
    actual_distance = db.Column(db.Float)
    
    status = db.Column(db.String(20), default='pending')
    approver_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    approval_comment = db.Column(db.Text)
    
    notes = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    approved_at = db.Column(db.DateTime)
    started_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    
    approver = db.relationship('User', foreign_keys=[approver_id], backref='approved_schedules')
    
    def is_overdue(self):
        if self.status == 'in_progress' and self.end_datetime:
            return datetime.now() > self.end_datetime
        return False
    
    def get_duration_hours(self):
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds() / 3600
        return 0
    
    def __repr__(self):
        return f'<Schedule {self.schedule_no}>'

class InventoryRecord(db.Model):
    __tablename__ = 'inventory_records'
    
    id = db.Column(db.Integer, primary_key=True)
    record_no = db.Column(db.String(50), unique=True, nullable=False)
    inventory_type = db.Column(db.String(20), nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    creator_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    system_vehicle_count = db.Column(db.Integer)
    physical_vehicle_count = db.Column(db.Integer)
    difference_count = db.Column(db.Integer)
    
    status = db.Column(db.String(20), default='draft')
    remarks = db.Column(db.Text)
    recommendations = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    completed_at = db.Column(db.DateTime)
    
    details = db.relationship('InventoryDetail', backref='inventory_record', lazy='dynamic')
    
    def calculate_differences(self):
        if self.system_vehicle_count is not None and self.physical_vehicle_count is not None:
            self.difference_count = self.physical_vehicle_count - self.system_vehicle_count
        return self.difference_count
    
    def __repr__(self):
        return f'<InventoryRecord {self.record_no}>'

class InventoryDetail(db.Model):
    __tablename__ = 'inventory_details'
    
    id = db.Column(db.Integer, primary_key=True)
    inventory_id = db.Column(db.Integer, db.ForeignKey('inventory_records.id'))
    vehicle_id = db.Column(db.Integer, db.ForeignKey('vehicles.id'))
    
    plate_number = db.Column(db.String(20))
    system_status = db.Column(db.String(20))
    physical_status = db.Column(db.String(20))
    is_matched = db.Column(db.Boolean, default=True)
    difference_note = db.Column(db.Text)
    
    system_mileage = db.Column(db.Float)
    physical_mileage = db.Column(db.Float)
    mileage_difference = db.Column(db.Float)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    def __repr__(self):
        return f'<InventoryDetail Vehicle:{self.plate_number}>'
