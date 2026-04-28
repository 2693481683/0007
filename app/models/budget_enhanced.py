from app import db
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
import json

class BudgetDimension(db.Model):
    __tablename__ = 'budget_dimensions'
    
    id = db.Column(db.Integer, primary_key=True)
    dimension_name = db.Column(db.String(50), nullable=False)
    dimension_code = db.Column(db.String(50), unique=True, nullable=False)
    
    description = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    values = db.relationship('BudgetDimensionValue', backref='dimension', lazy='dynamic')
    
    def __repr__(self):
        return f'<BudgetDimension {self.dimension_code}>'

class BudgetDimensionValue(db.Model):
    __tablename__ = 'budget_dimension_values'
    
    id = db.Column(db.Integer, primary_key=True)
    dimension_id = db.Column(db.Integer, db.ForeignKey('budget_dimensions.id'))
    
    value_code = db.Column(db.String(50), nullable=False)
    value_name = db.Column(db.String(100), nullable=False)
    parent_id = db.Column(db.Integer, db.ForeignKey('budget_dimension_values.id'))
    
    order_index = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    children = db.relationship('BudgetDimensionValue', backref=db.backref('parent', remote_side=[id]))
    
    def __repr__(self):
        return f'<BudgetDimensionValue {self.value_code}>'

class MultiDimBudget(db.Model):
    __tablename__ = 'multi_dim_budgets'
    
    id = db.Column(db.Integer, primary_key=True)
    budget_no = db.Column(db.String(50), unique=True, nullable=False)
    
    fiscal_year = db.Column(db.Integer, nullable=False)
    fiscal_period = db.Column(db.String(20))
    
    dimension1_id = db.Column(db.Integer, db.ForeignKey('budget_dimension_values.id'))
    dimension2_id = db.Column(db.Integer, db.ForeignKey('budget_dimension_values.id'))
    dimension3_id = db.Column(db.Integer, db.ForeignKey('budget_dimension_values.id'))
    dimension4_id = db.Column(db.Integer, db.ForeignKey('budget_dimension_values.id'))
    dimension5_id = db.Column(db.Integer, db.ForeignKey('budget_dimension_values.id'))
    
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    vehicle_type = db.Column(db.String(50))
    usage_type = db.Column(db.String(50))
    budget_category = db.Column(db.String(50))
    
    initial_amount = db.Column(db.Float, nullable=False, default=0)
    adjusted_amount = db.Column(db.Float, default=0)
    committed_amount = db.Column(db.Float, default=0)
    actual_amount = db.Column(db.Float, default=0)
    reserved_amount = db.Column(db.Float, default=0)
    
    carry_forward_amount = db.Column(db.Float, default=0)
    pool_contribution_amount = db.Column(db.Float, default=0)
    
    description = db.Column(db.Text)
    status = db.Column(db.String(20), default='active')
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    
    adjustments = db.relationship('BudgetAdjustmentDetail', backref='budget', lazy='dynamic')
    
    @property
    def total_available(self):
        return self.initial_amount + self.adjusted_amount + self.carry_forward_amount - self.committed_amount - self.actual_amount - self.reserved_amount
    
    @property
    def total_allocated(self):
        return self.initial_amount + self.adjusted_amount + self.carry_forward_amount
    
    @property
    def utilization_rate(self):
        total = self.total_allocated
        if total > 0:
            return (self.actual_amount + self.committed_amount) / total
        return 0
    
    def get_dimension_values(self):
        values = {}
        if self.dimension1_id:
            dim = BudgetDimensionValue.query.get(self.dimension1_id)
            if dim:
                values['dimension1'] = {'code': dim.value_code, 'name': dim.value_name}
        if self.dimension2_id:
            dim = BudgetDimensionValue.query.get(self.dimension2_id)
            if dim:
                values['dimension2'] = {'code': dim.value_code, 'name': dim.value_name}
        if self.dimension3_id:
            dim = BudgetDimensionValue.query.get(self.dimension3_id)
            if dim:
                values['dimension3'] = {'code': dim.value_code, 'name': dim.value_name}
        if self.dimension4_id:
            dim = BudgetDimensionValue.query.get(self.dimension4_id)
            if dim:
                values['dimension4'] = {'code': dim.value_code, 'name': dim.value_name}
        if self.dimension5_id:
            dim = BudgetDimensionValue.query.get(self.dimension5_id)
            if dim:
                values['dimension5'] = {'code': dim.value_code, 'name': dim.value_name}
        return values
    
    def __repr__(self):
        return f'<MultiDimBudget {self.budget_no}>'

class BudgetAdjustmentDetail(db.Model):
    __tablename__ = 'budget_adjustment_details'
    
    id = db.Column(db.Integer, primary_key=True)
    adjustment_no = db.Column(db.String(50), nullable=False)
    budget_id = db.Column(db.Integer, db.ForeignKey('multi_dim_budgets.id'))
    
    from_budget_id = db.Column(db.Integer, db.ForeignKey('multi_dim_budgets.id'))
    to_budget_id = db.Column(db.Integer, db.ForeignKey('multi_dim_budgets.id'))
    
    adjustment_type = db.Column(db.String(20), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    
    reason = db.Column(db.Text)
    adjustment_source = db.Column(db.String(50))
    
    status = db.Column(db.String(20), default='pending')
    approver_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    approval_comment = db.Column(db.Text)
    
    effective_date = db.Column(db.Date)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    approved_at = db.Column(db.DateTime)
    
    from_budget = db.relationship('MultiDimBudget', foreign_keys=[from_budget_id], backref='outgoing_adjustments')
    to_budget = db.relationship('MultiDimBudget', foreign_keys=[to_budget_id], backref='incoming_adjustments')
    
    def __repr__(self):
        return f'<BudgetAdjustmentDetail {self.adjustment_no}>'

class FlexBudgetPool(db.Model):
    __tablename__ = 'flex_budget_pools'
    
    id = db.Column(db.Integer, primary_key=True)
    pool_no = db.Column(db.String(50), unique=True, nullable=False)
    pool_name = db.Column(db.String(100), nullable=False)
    
    fiscal_year = db.Column(db.Integer, nullable=False)
    
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    budget_category = db.Column(db.String(50))
    
    total_amount = db.Column(db.Float, nullable=False, default=0)
    used_amount = db.Column(db.Float, default=0)
    reserved_amount = db.Column(db.Float, default=0)
    
    max_single_allocation = db.Column(db.Float)
    approval_threshold = db.Column(db.Float)
    
    description = db.Column(db.Text)
    status = db.Column(db.String(20), default='active')
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    
    allocations = db.relationship('PoolAllocation', backref='pool', lazy='dynamic')
    
    @property
    def available_amount(self):
        return self.total_amount - self.used_amount - self.reserved_amount
    
    @property
    def utilization_rate(self):
        if self.total_amount > 0:
            return (self.used_amount + self.reserved_amount) / self.total_amount
        return 0
    
    def can_allocate(self, amount):
        if amount <= 0:
            return False
        
        if self.max_single_allocation and amount > self.max_single_allocation:
            return False
        
        return amount <= self.available_amount
    
    def needs_approval(self, amount):
        if self.approval_threshold is None:
            return True
        return amount > self.approval_threshold
    
    def __repr__(self):
        return f'<FlexBudgetPool {self.pool_no}>'

class PoolAllocation(db.Model):
    __tablename__ = 'pool_allocations'
    
    id = db.Column(db.Integer, primary_key=True)
    allocation_no = db.Column(db.String(50), unique=True, nullable=False)
    pool_id = db.Column(db.Integer, db.ForeignKey('flex_budget_pools.id'))
    
    target_budget_id = db.Column(db.Integer, db.ForeignKey('multi_dim_budgets.id'))
    
    amount = db.Column(db.Float, nullable=False)
    
    reason = db.Column(db.Text)
    emergency_level = db.Column(db.String(20), default='normal')
    
    status = db.Column(db.String(20), default='pending')
    approver_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    approval_comment = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    approved_at = db.Column(db.DateTime)
    
    target_budget = db.relationship('MultiDimBudget', backref='pool_allocations')
    
    def __repr__(self):
        return f'<PoolAllocation {self.allocation_no}>'

class BudgetAlert(db.Model):
    __tablename__ = 'budget_alerts'
    
    id = db.Column(db.Integer, primary_key=True)
    alert_no = db.Column(db.String(50), unique=True, nullable=False)
    
    budget_id = db.Column(db.Integer, db.ForeignKey('multi_dim_budgets.id'))
    pool_id = db.Column(db.Integer, db.ForeignKey('flex_budget_pools.id'))
    
    alert_type = db.Column(db.String(50), nullable=False)
    alert_level = db.Column(db.String(20), default='warning')
    
    threshold_percent = db.Column(db.Float)
    current_percent = db.Column(db.Float)
    
    amount = db.Column(db.Float)
    projected_overage = db.Column(db.Float)
    
    message = db.Column(db.Text)
    recommendations = db.Column(db.Text)
    
    is_resolved = db.Column(db.Boolean, default=False)
    resolved_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    resolved_at = db.Column(db.DateTime)
    resolution_note = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    def get_recommendations_list(self):
        if self.recommendations:
            return json.loads(self.recommendations)
        return []
    
    def set_recommendations_list(self, recs):
        self.recommendations = json.dumps(recs, ensure_ascii=False)
    
    def __repr__(self):
        return f'<BudgetAlert {self.alert_no}>'

class BudgetDashboardSnapshot(db.Model):
    __tablename__ = 'budget_dashboard_snapshots'
    
    id = db.Column(db.Integer, primary_key=True)
    snapshot_no = db.Column(db.String(50), unique=True, nullable=False)
    
    fiscal_year = db.Column(db.Integer)
    fiscal_period = db.Column(db.String(20))
    
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    
    total_budget = db.Column(db.Float, default=0)
    total_used = db.Column(db.Float, default=0)
    total_available = db.Column(db.Float, default=0)
    
    pool_total = db.Column(db.Float, default=0)
    pool_used = db.Column(db.Float, default=0)
    pool_available = db.Column(db.Float, default=0)
    
    alerts_count = db.Column(db.Integer, default=0)
    critical_alerts_count = db.Column(db.Integer, default=0)
    warning_alerts_count = db.Column(db.Integer, default=0)
    
    utilization_rate = db.Column(db.Float, default=0)
    
    snapshot_data = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    def get_snapshot_data(self):
        if self.snapshot_data:
            return json.loads(self.snapshot_data)
        return {}
    
    def set_snapshot_data(self, data):
        self.snapshot_data = json.dumps(data, ensure_ascii=False)
    
    def __repr__(self):
        return f'<BudgetDashboardSnapshot {self.snapshot_no}>'

class SupplierOption(db.Model):
    __tablename__ = 'supplier_options'
    
    id = db.Column(db.Integer, primary_key=True)
    supplier_name = db.Column(db.String(200), nullable=False)
    supplier_code = db.Column(db.String(50), unique=True, nullable=False)
    
    category = db.Column(db.String(100))
    service_type = db.Column(db.String(100))
    
    contact_person = db.Column(db.String(100))
    contact_phone = db.Column(db.String(50))
    contact_email = db.Column(db.String(200))
    address = db.Column(db.Text)
    
    rating = db.Column(db.Float, default=3.0)
    is_preferred = db.Column(db.Boolean, default=False)
    
    pricing_data = db.Column(db.Text)
    service_terms = db.Column(db.Text)
    
    is_active = db.Column(db.Boolean, default=True)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    
    def get_pricing_data(self):
        if self.pricing_data:
            return json.loads(self.pricing_data)
        return {}
    
    def set_pricing_data(self, data):
        self.pricing_data = json.dumps(data, ensure_ascii=False)
    
    def __repr__(self):
        return f'<SupplierOption {self.supplier_code}>'

class CostAlternative(db.Model):
    __tablename__ = 'cost_alternatives'
    
    id = db.Column(db.Integer, primary_key=True)
    alternative_no = db.Column(db.String(50), unique=True, nullable=False)
    
    original_request_type = db.Column(db.String(50))
    original_reference_id = db.Column(db.Integer)
    
    original_supplier_id = db.Column(db.Integer, db.ForeignKey('supplier_options.id'))
    alternative_supplier_id = db.Column(db.Integer, db.ForeignKey('supplier_options.id'))
    
    original_cost = db.Column(db.Float)
    alternative_cost = db.Column(db.Float)
    
    savings_amount = db.Column(db.Float)
    savings_percent = db.Column(db.Float)
    
    trade_off_notes = db.Column(db.Text)
    delivery_time_difference = db.Column(db.String(100))
    quality_impact = db.Column(db.String(200))
    
    is_recommended = db.Column(db.Boolean, default=False)
    is_accepted = db.Column(db.Boolean)
    accepted_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    accepted_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    original_supplier = db.relationship('SupplierOption', foreign_keys=[original_supplier_id])
    alternative_supplier = db.relationship('SupplierOption', foreign_keys=[alternative_supplier_id])
    
    def calculate_savings(self):
        if self.original_cost and self.alternative_cost:
            self.savings_amount = self.original_cost - self.alternative_cost
            if self.original_cost > 0:
                self.savings_percent = (self.savings_amount / self.original_cost) * 100
    
    def __repr__(self):
        return f'<CostAlternative {self.alternative_no}>'
