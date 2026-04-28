from app import db
from datetime import datetime
import json

class ApprovalRule(db.Model):
    __tablename__ = 'approval_rules'
    
    id = db.Column(db.Integer, primary_key=True)
    rule_name = db.Column(db.String(100), nullable=False)
    rule_code = db.Column(db.String(50), unique=True, nullable=False)
    
    process_type = db.Column(db.String(50), nullable=False)
    rule_type = db.Column(db.String(50), default='amount')
    
    min_amount = db.Column(db.Float, default=0)
    max_amount = db.Column(db.Float)
    
    min_risk_score = db.Column(db.Integer, default=0)
    max_risk_score = db.Column(db.Integer)
    
    vehicle_type = db.Column(db.String(50))
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    
    condition_expression = db.Column(db.Text)
    
    approval_level = db.Column(db.Integer, default=1)
    auto_approve = db.Column(db.Boolean, default=False)
    require_additional_approval = db.Column(db.Boolean, default=False)
    
    approver_roles = db.Column(db.Text)
    specific_approvers = db.Column(db.Text)
    
    notify_roles = db.Column(db.Text)
    
    priority = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    
    def get_approver_roles(self):
        if self.approver_roles:
            return [r.strip() for r in self.approver_roles.split(',')]
        return []
    
    def get_specific_approvers(self):
        if self.specific_approvers:
            return [int(a.strip()) for a in self.specific_approvers.split(',') if a.strip().isdigit()]
        return []
    
    def get_notify_roles(self):
        if self.notify_roles:
            return [r.strip() for r in self.notify_roles.split(',')]
        return []
    
    def matches(self, amount=None, risk_score=None, vehicle_type=None, department_id=None, context=None):
        if not self.is_active:
            return False
        
        if amount is not None:
            if self.min_amount is not None and amount < self.min_amount:
                return False
            if self.max_amount is not None and amount > self.max_amount:
                return False
        
        if risk_score is not None:
            if self.min_risk_score is not None and risk_score < self.min_risk_score:
                return False
            if self.max_risk_score is not None and risk_score > self.max_risk_score:
                return False
        
        if vehicle_type and self.vehicle_type:
            if self.vehicle_type != vehicle_type:
                return False
        
        if department_id and self.department_id:
            if self.department_id != department_id:
                return False
        
        if self.condition_expression and context:
            try:
                if not eval(self.condition_expression, {'context': context}):
                    return False
            except:
                return False
        
        return True
    
    def __repr__(self):
        return f'<ApprovalRule {self.rule_code}>'

class ApprovalMatrix(db.Model):
    __tablename__ = 'approval_matrix'
    
    id = db.Column(db.Integer, primary_key=True)
    matrix_name = db.Column(db.String(100), nullable=False)
    process_type = db.Column(db.String(50), nullable=False)
    
    min_amount = db.Column(db.Float, default=0)
    max_amount = db.Column(db.Float)
    
    level_1_role = db.Column(db.String(50))
    level_1_approver_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    level_2_role = db.Column(db.String(50))
    level_2_approver_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    level_3_role = db.Column(db.String(50))
    level_3_approver_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    auto_approve_threshold = db.Column(db.Float)
    
    is_active = db.Column(db.Boolean, default=True)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    
    def get_approval_levels(self, amount):
        levels = []
        
        if self.level_1_role or self.level_1_approver_id:
            levels.append({
                'level': 1,
                'role': self.level_1_role,
                'approver_id': self.level_1_approver_id
            })
        
        if self.level_2_role or self.level_2_approver_id:
            levels.append({
                'level': 2,
                'role': self.level_2_role,
                'approver_id': self.level_2_approver_id
            })
        
        if self.level_3_role or self.level_3_approver_id:
            levels.append({
                'level': 3,
                'role': self.level_3_role,
                'approver_id': self.level_3_approver_id
            })
        
        return levels
    
    def should_auto_approve(self, amount):
        if self.auto_approve_threshold is None:
            return False
        return amount <= self.auto_approve_threshold
    
    def __repr__(self):
        return f'<ApprovalMatrix {self.matrix_name}>'

class RiskAssessmentRule(db.Model):
    __tablename__ = 'risk_assessment_rules'
    
    id = db.Column(db.Integer, primary_key=True)
    rule_name = db.Column(db.String(100), nullable=False)
    rule_code = db.Column(db.String(50), unique=True, nullable=False)
    
    process_type = db.Column(db.String(50))
    field_name = db.Column(db.String(100))
    
    condition_type = db.Column(db.String(50), default='value')
    condition_value = db.Column(db.String(200))
    condition_expression = db.Column(db.Text)
    
    risk_score = db.Column(db.Integer, default=10)
    risk_level = db.Column(db.String(20), default='low')
    
    recommendation = db.Column(db.Text)
    
    is_active = db.Column(db.Boolean, default=True)
    priority = db.Column(db.Integer, default=0)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    
    def evaluate(self, value=None, context=None):
        if not self.is_active:
            return None
        
        if self.condition_expression and context:
            try:
                if eval(self.condition_expression, {'context': context, 'value': value}):
                    return {
                        'risk_score': self.risk_score,
                        'risk_level': self.risk_level,
                        'recommendation': self.recommendation,
                        'rule_code': self.rule_code
                    }
            except:
                pass
        
        if value is not None and self.condition_value:
            if self.condition_type == 'value':
                if str(value) == str(self.condition_value):
                    return {
                        'risk_score': self.risk_score,
                        'risk_level': self.risk_level,
                        'recommendation': self.recommendation,
                        'rule_code': self.rule_code
                    }
            elif self.condition_type == 'greater_than':
                try:
                    if float(value) > float(self.condition_value):
                        return {
                            'risk_score': self.risk_score,
                            'risk_level': self.risk_level,
                            'recommendation': self.recommendation,
                            'rule_code': self.rule_code
                        }
                except:
                    pass
            elif self.condition_type == 'less_than':
                try:
                    if float(value) < float(self.condition_value):
                        return {
                            'risk_score': self.risk_score,
                            'risk_level': self.risk_level,
                            'recommendation': self.recommendation,
                            'rule_code': self.rule_code
                        }
                except:
                    pass
            elif self.condition_type == 'contains':
                if self.condition_value in str(value):
                    return {
                        'risk_score': self.risk_score,
                        'risk_level': self.risk_level,
                        'recommendation': self.recommendation,
                        'rule_code': self.rule_code
                    }
        
        return None
    
    def __repr__(self):
        return f'<RiskAssessmentRule {self.rule_code}>'

class RiskAssessment(db.Model):
    __tablename__ = 'risk_assessments'
    
    id = db.Column(db.Integer, primary_key=True)
    assessment_no = db.Column(db.String(50), unique=True, nullable=False)
    
    process_type = db.Column(db.String(50))
    reference_type = db.Column(db.String(50))
    reference_id = db.Column(db.Integer)
    
    total_risk_score = db.Column(db.Integer, default=0)
    risk_level = db.Column(db.String(20), default='low')
    
    assessment_data = db.Column(db.Text)
    rules_applied = db.Column(db.Text)
    recommendations = db.Column(db.Text)
    
    assessed_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    def get_assessment_data(self):
        if self.assessment_data:
            return json.loads(self.assessment_data)
        return {}
    
    def set_assessment_data(self, data):
        self.assessment_data = json.dumps(data, ensure_ascii=False)
    
    def get_rules_applied(self):
        if self.rules_applied:
            return json.loads(self.rules_applied)
        return []
    
    def set_rules_applied(self, rules):
        self.rules_applied = json.dumps(rules, ensure_ascii=False)
    
    def get_recommendations(self):
        if self.recommendations:
            return json.loads(self.recommendations)
        return []
    
    def set_recommendations(self, recs):
        self.recommendations = json.dumps(recs, ensure_ascii=False)
    
    def __repr__(self):
        return f'<RiskAssessment {self.assessment_no}>'

class ApprovalDelegation(db.Model):
    __tablename__ = 'approval_delegations'
    
    id = db.Column(db.Integer, primary_key=True)
    delegation_no = db.Column(db.String(50), unique=True, nullable=False)
    
    delegator_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    delegate_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    process_types = db.Column(db.Text)
    approval_levels = db.Column(db.Text)
    
    start_datetime = db.Column(db.DateTime, nullable=False)
    end_datetime = db.Column(db.DateTime, nullable=False)
    
    reason = db.Column(db.Text)
    
    is_active = db.Column(db.Boolean, default=True)
    is_revoked = db.Column(db.Boolean, default=False)
    revoked_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    revoked_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    delegator = db.relationship('User', foreign_keys=[delegator_id], backref='delegations_made')
    delegate = db.relationship('User', foreign_keys=[delegate_id], backref='delegations_received')
    
    def get_process_types(self):
        if self.process_types:
            return [pt.strip() for pt in self.process_types.split(',')]
        return []
    
    def get_approval_levels(self):
        if self.approval_levels:
            return [int(l.strip()) for l in self.approval_levels.split(',') if l.strip().isdigit()]
        return []
    
    def is_valid(self, process_type=None, approval_level=None):
        if not self.is_active or self.is_revoked:
            return False
        
        now = datetime.now()
        if now < self.start_datetime or now > self.end_datetime:
            return False
        
        if process_type and self.process_types:
            allowed_types = self.get_process_types()
            if process_type not in allowed_types:
                return False
        
        if approval_level and self.approval_levels:
            allowed_levels = self.get_approval_levels()
            if approval_level not in allowed_levels:
                return False
        
        return True
    
    def __repr__(self):
        return f'<ApprovalDelegation {self.delegation_no}>'

class TemporaryPermission(db.Model):
    __tablename__ = 'temporary_permissions'
    
    id = db.Column(db.Integer, primary_key=True)
    permission_no = db.Column(db.String(50), unique=True, nullable=False)
    
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    permission_type = db.Column(db.String(50), nullable=False)
    permission_scope = db.Column(db.Text)
    
    start_datetime = db.Column(db.DateTime, nullable=False)
    end_datetime = db.Column(db.DateTime, nullable=False)
    
    reason = db.Column(db.Text)
    
    granted_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    is_active = db.Column(db.Boolean, default=True)
    is_revoked = db.Column(db.Boolean, default=False)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    user = db.relationship('User', backref='temporary_permissions')
    
    def get_permission_scope(self):
        if self.permission_scope:
            return json.loads(self.permission_scope)
        return {}
    
    def set_permission_scope(self, scope):
        self.permission_scope = json.dumps(scope, ensure_ascii=False)
    
    def is_valid(self):
        if not self.is_active or self.is_revoked:
            return False
        
        now = datetime.now()
        return now >= self.start_datetime and now <= self.end_datetime
    
    def __repr__(self):
        return f'<TemporaryPermission {self.permission_no}>'
