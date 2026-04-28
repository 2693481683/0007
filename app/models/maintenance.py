from app import db
from datetime import datetime, timedelta

class MaintenancePlan(db.Model):
    __tablename__ = 'maintenance_plans'
    
    id = db.Column(db.Integer, primary_key=True)
    plan_name = db.Column(db.String(100), nullable=False)
    vehicle_type = db.Column(db.String(50))
    interval_km = db.Column(db.Integer, nullable=False)
    interval_months = db.Column(db.Integer)
    description = db.Column(db.Text)
    items = db.Column(db.Text)
    estimated_cost = db.Column(db.Float)
    is_active = db.Column(db.Boolean, default=True)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    
    def __repr__(self):
        return f'<MaintenancePlan {self.plan_name}>'

class Maintenance(db.Model):
    __tablename__ = 'maintenances'
    
    id = db.Column(db.Integer, primary_key=True)
    maintenance_no = db.Column(db.String(50), unique=True, nullable=False)
    vehicle_id = db.Column(db.Integer, db.ForeignKey('vehicles.id'))
    plan_id = db.Column(db.Integer, db.ForeignKey('maintenance_plans.id'))
    maintenance_type = db.Column(db.String(20), nullable=False)
    scheduled_date = db.Column(db.Date)
    actual_date = db.Column(db.Date)
    mileage_at_service = db.Column(db.Float)
    items = db.Column(db.Text)
    cost = db.Column(db.Float)
    service_provider = db.Column(db.String(100))
    notes = db.Column(db.Text)
    status = db.Column(db.String(20), default='scheduled')
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    
    plan = db.relationship('MaintenancePlan', backref='maintenances')
    items_detail = db.relationship('MaintenanceItem', backref='maintenance', lazy='dynamic')
    
    def predict_next_maintenance(self, vehicle):
        from config import config
        interval_km = config['default'].MAINTENANCE_INTERVAL_KM
        interval_months = config['default'].MAINTENANCE_INTERVAL_MONTHS
        
        predicted_mileage = vehicle.current_mileage + interval_km
        
        if self.actual_date:
            predicted_date = self.actual_date + timedelta(days=interval_months * 30)
        else:
            predicted_date = datetime.now().date() + timedelta(days=interval_months * 30)
        
        return {
            'predicted_mileage': predicted_mileage,
            'predicted_date': predicted_date
        }
    
    def __repr__(self):
        return f'<Maintenance {self.maintenance_no}>'

class MaintenanceItem(db.Model):
    __tablename__ = 'maintenance_items'
    
    id = db.Column(db.Integer, primary_key=True)
    maintenance_id = db.Column(db.Integer, db.ForeignKey('maintenances.id'))
    item_name = db.Column(db.String(100), nullable=False)
    item_code = db.Column(db.String(50))
    quantity = db.Column(db.Integer, default=1)
    unit_price = db.Column(db.Float)
    total_price = db.Column(db.Float)
    notes = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    def __repr__(self):
        return f'<MaintenanceItem {self.item_name}>'
