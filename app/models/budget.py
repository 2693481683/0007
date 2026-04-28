from app import db
from datetime import datetime

class Budget(db.Model):
    __tablename__ = 'budgets'
    
    id = db.Column(db.Integer, primary_key=True)
    budget_no = db.Column(db.String(50), unique=True, nullable=False)
    year = db.Column(db.Integer, nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    budget_type = db.Column(db.String(20), nullable=False)
    initial_amount = db.Column(db.Float, nullable=False)
    used_amount = db.Column(db.Float, default=0)
    reserved_amount = db.Column(db.Float, default=0)
    allocated_amount = db.Column(db.Float, default=0)
    description = db.Column(db.Text)
    status = db.Column(db.String(20), default='active')
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    
    transactions = db.relationship('BudgetTransaction', backref='budget', lazy='dynamic')
    adjustments = db.relationship('BudgetAdjustment', backref='budget', lazy='dynamic')
    
    @property
    def available_amount(self):
        return self.initial_amount - self.used_amount - self.reserved_amount
    
    @property
    def usage_percentage(self):
        if self.initial_amount > 0:
            return (self.used_amount + self.reserved_amount) / self.initial_amount
        return 0
    
    def is_over_budget(self, amount):
        return self.available_amount < amount
    
    def needs_approval(self, amount):
        from config import config
        threshold = config['default'].BUDGET_WARNING_THRESHOLD
        projected_usage = (self.used_amount + self.reserved_amount + amount) / self.initial_amount
        return projected_usage >= threshold
    
    def __repr__(self):
        return f'<Budget {self.budget_no}>'

class BudgetTransaction(db.Model):
    __tablename__ = 'budget_transactions'
    
    id = db.Column(db.Integer, primary_key=True)
    transaction_no = db.Column(db.String(50), unique=True, nullable=False)
    budget_id = db.Column(db.Integer, db.ForeignKey('budgets.id'))
    transaction_type = db.Column(db.String(20), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    reference_type = db.Column(db.String(50))
    reference_id = db.Column(db.Integer)
    description = db.Column(db.Text)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    def __repr__(self):
        return f'<BudgetTransaction {self.transaction_no}>'

class BudgetAdjustment(db.Model):
    __tablename__ = 'budget_adjustments'
    
    id = db.Column(db.Integer, primary_key=True)
    adjustment_no = db.Column(db.String(50), unique=True, nullable=False)
    budget_id = db.Column(db.Integer, db.ForeignKey('budgets.id'))
    from_budget_id = db.Column(db.Integer, db.ForeignKey('budgets.id'))
    to_budget_id = db.Column(db.Integer, db.ForeignKey('budgets.id'))
    amount = db.Column(db.Float, nullable=False)
    reason = db.Column(db.Text)
    status = db.Column(db.String(20), default='pending')
    approver_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    approval_comment = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    approved_at = db.Column(db.DateTime)
    
    __table_args__ = (
        db.ForeignKeyConstraint(['from_budget_id'], ['budgets.id']),
        db.ForeignKeyConstraint(['to_budget_id'], ['budgets.id']),
    )
    
    def __repr__(self):
        return f'<BudgetAdjustment {self.adjustment_no}>'
