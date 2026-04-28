from app import db
from datetime import datetime

class Vehicle(db.Model):
    __tablename__ = 'vehicles'
    
    id = db.Column(db.Integer, primary_key=True)
    plate_number = db.Column(db.String(20), unique=True, nullable=False)
    vin = db.Column(db.String(50), unique=True, nullable=False)
    brand = db.Column(db.String(50), nullable=False)
    model = db.Column(db.String(50), nullable=False)
    vehicle_type = db.Column(db.String(50), nullable=False)
    color = db.Column(db.String(30))
    purchase_date = db.Column(db.Date, nullable=False)
    purchase_price = db.Column(db.Float, nullable=False)
    current_mileage = db.Column(db.Float, default=0)
    last_maintenance_mileage = db.Column(db.Float, default=0)
    last_maintenance_date = db.Column(db.Date)
    engine_number = db.Column(db.String(50))
    fuel_type = db.Column(db.String(20))
    status = db.Column(db.String(20), default='available')
    gps_device_id = db.Column(db.String(50))
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    purchase_request_id = db.Column(db.Integer, db.ForeignKey('purchase_requests.id'))
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    
    schedules = db.relationship('Schedule', backref='vehicle', lazy='dynamic')
    maintenances = db.relationship('Maintenance', backref='vehicle', lazy='dynamic')
    repairs = db.relationship('Repair', backref='vehicle', lazy='dynamic')
    scraps = db.relationship('Scrap', backref='vehicle', lazy='dynamic')
    gps_records = db.relationship('GPSRecord', backref='vehicle', lazy='dynamic')
    
    def get_service_years(self):
        if self.purchase_date:
            return (datetime.now().date() - self.purchase_date).days / 365.25
        return 0
    
    def get_next_maintenance_mileage(self):
        from config import config
        interval = config['default'].MAINTENANCE_INTERVAL_KM
        return self.last_maintenance_mileage + interval
    
    def needs_maintenance(self):
        next_mileage = self.get_next_maintenance_mileage()
        return self.current_mileage >= next_mileage
    
    def __repr__(self):
        return f'<Vehicle {self.plate_number}>'

class PurchaseRequest(db.Model):
    __tablename__ = 'purchase_requests'
    
    id = db.Column(db.Integer, primary_key=True)
    request_no = db.Column(db.String(50), unique=True, nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    vehicle_type = db.Column(db.String(50))
    estimated_price = db.Column(db.Float)
    quantity = db.Column(db.Integer, default=1)
    reason = db.Column(db.Text)
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    creator_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    approver_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    status = db.Column(db.String(20), default='draft')
    approval_comment = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    submitted_at = db.Column(db.DateTime)
    approved_at = db.Column(db.DateTime)
    
    vehicles = db.relationship('Vehicle', backref='purchase_request', lazy='dynamic')
    
    def __repr__(self):
        return f'<PurchaseRequest {self.request_no}>'

class GPSRecord(db.Model):
    __tablename__ = 'gps_records'
    
    id = db.Column(db.Integer, primary_key=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey('vehicles.id'))
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    altitude = db.Column(db.Float)
    speed = db.Column(db.Float)
    direction = db.Column(db.Float)
    mileage = db.Column(db.Float)
    status = db.Column(db.String(20))
    recorded_at = db.Column(db.DateTime, nullable=False, default=db.func.current_timestamp())
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    def __repr__(self):
        return f'<GPSRecord Vehicle:{self.vehicle_id} At:{self.recorded_at}>'
