from app import db
from datetime import datetime, timedelta
from collections import Counter
import json

class ProcessAnalytics(db.Model):
    __tablename__ = 'process_analytics'
    
    id = db.Column(db.Integer, primary_key=True)
    analysis_no = db.Column(db.String(50), unique=True, nullable=False)
    
    process_type = db.Column(db.String(50), nullable=False)
    analysis_period_start = db.Column(db.DateTime)
    analysis_period_end = db.Column(db.DateTime)
    
    total_instances = db.Column(db.Integer, default=0)
    completed_instances = db.Column(db.Integer, default=0)
    rejected_instances = db.Column(db.Integer, default=0)
    cancelled_instances = db.Column(db.Integer, default=0)
    
    avg_duration_hours = db.Column(db.Float)
    median_duration_hours = db.Column(db.Float)
    min_duration_hours = db.Column(db.Float)
    max_duration_hours = db.Column(db.Float)
    
    avg_approval_time_hours = db.Column(db.Float)
    
    completion_rate = db.Column(db.Float)
    rejection_rate = db.Column(db.Float)
    
    bottleneck_analysis = db.Column(db.Text)
    efficiency_scores = db.Column(db.Text)
    
    optimization_suggestions = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    def get_bottleneck_analysis(self):
        if self.bottleneck_analysis:
            return json.loads(self.bottleneck_analysis)
        return {}
    
    def set_bottleneck_analysis(self, data):
        self.bottleneck_analysis = json.dumps(data, ensure_ascii=False)
    
    def get_efficiency_scores(self):
        if self.efficiency_scores:
            return json.loads(self.efficiency_scores)
        return {}
    
    def set_efficiency_scores(self, data):
        self.efficiency_scores = json.dumps(data, ensure_ascii=False)
    
    def get_optimization_suggestions(self):
        if self.optimization_suggestions:
            return json.loads(self.optimization_suggestions)
        return []
    
    def set_optimization_suggestions(self, data):
        self.optimization_suggestions = json.dumps(data, ensure_ascii=False)
    
    def __repr__(self):
        return f'<ProcessAnalytics {self.analysis_no}>'

class NodePerformance(db.Model):
    __tablename__ = 'node_performance'
    
    id = db.Column(db.Integer, primary_key=True)
    
    workflow_id = db.Column(db.Integer, db.ForeignKey('workflow_definitions.id'))
    node_id = db.Column(db.Integer, db.ForeignKey('workflow_nodes.id'))
    
    node_name = db.Column(db.String(100))
    node_type = db.Column(db.String(50))
    
    period_start = db.Column(db.DateTime)
    period_end = db.Column(db.DateTime)
    
    total_tasks = db.Column(db.Integer, default=0)
    completed_tasks = db.Column(db.Integer, default=0)
    rejected_tasks = db.Column(db.Integer, default=0)
    
    avg_processing_hours = db.Column(db.Float)
    median_processing_hours = db.Column(db.Float)
    
    p95_processing_hours = db.Column(db.Float)
    p99_processing_hours = db.Column(db.Float)
    
    avg_approvers_count = db.Column(db.Float)
    
    auto_approve_count = db.Column(db.Integer, default=0)
    delegate_count = db.Column(db.Integer, default=0)
    
    efficiency_score = db.Column(db.Float)
    is_bottleneck = db.Column(db.Boolean, default=False)
    bottleneck_severity = db.Column(db.String(20))
    
    performance_data = db.Column(db.Text)
    improvement_suggestions = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    workflow = db.relationship('WorkflowDefinition', backref='node_performances')
    node = db.relationship('WorkflowNode', backref='performances')
    
    def get_performance_data(self):
        if self.performance_data:
            return json.loads(self.performance_data)
        return {}
    
    def set_performance_data(self, data):
        self.performance_data = json.dumps(data, ensure_ascii=False)
    
    def get_improvement_suggestions(self):
        if self.improvement_suggestions:
            return json.loads(self.improvement_suggestions)
        return []
    
    def set_improvement_suggestions(self, data):
        self.improvement_suggestions = json.dumps(data, ensure_ascii=False)
    
    def __repr__(self):
        return f'<NodePerformance Node:{self.node_name}>'

class ApproverPerformance(db.Model):
    __tablename__ = 'approver_performance'
    
    id = db.Column(db.Integer, primary_key=True)
    
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    period_start = db.Column(db.DateTime)
    period_end = db.Column(db.DateTime)
    
    total_tasks = db.Column(db.Integer, default=0)
    completed_tasks = db.Column(db.Integer, default=0)
    approved_tasks = db.Column(db.Integer, default=0)
    rejected_tasks = db.Column(db.Integer, default=0)
    delegated_tasks = db.Column(db.Integer, default=0)
    
    avg_processing_hours = db.Column(db.Float)
    median_processing_hours = db.Column(db.Float)
    
    overdue_tasks = db.Column(db.Integer, default=0)
    overdue_rate = db.Column(db.Float)
    
    approval_rate = db.Column(db.Float)
    rejection_rate = db.Column(db.Float)
    
    efficiency_score = db.Column(db.Float)
    workload_score = db.Column(db.Float)
    
    performance_ranking = db.Column(db.Integer)
    
    strengths = db.Column(db.Text)
    improvement_areas = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    user = db.relationship('User', backref='approver_performances')
    
    def get_strengths(self):
        if self.strengths:
            return json.loads(self.strengths)
        return []
    
    def set_strengths(self, data):
        self.strengths = json.dumps(data, ensure_ascii=False)
    
    def get_improvement_areas(self):
        if self.improvement_areas:
            return json.loads(self.improvement_areas)
        return []
    
    def set_improvement_areas(self, data):
        self.improvement_areas = json.dumps(data, ensure_ascii=False)
    
    def __repr__(self):
        return f'<ApproverPerformance User:{self.user_id}>'

class AIAssistedApproval(db.Model):
    __tablename__ = 'ai_assisted_approvals'
    
    id = db.Column(db.Integer, primary_key=True)
    recommendation_no = db.Column(db.String(50), unique=True, nullable=False)
    
    workflow_instance_id = db.Column(db.Integer, db.ForeignKey('workflow_instances.id'))
    workflow_task_id = db.Column(db.Integer, db.ForeignKey('workflow_tasks.id'))
    
    reference_type = db.Column(db.String(50))
    reference_id = db.Column(db.Integer)
    
    approver_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    recommended_action = db.Column(db.String(20))
    recommendation_confidence = db.Column(db.Float)
    
    similarity_score = db.Column(db.Float)
    similar_history_count = db.Column(db.Integer)
    
    reasoning = db.Column(db.Text)
    key_factors = db.Column(db.Text)
    risk_assessment = db.Column(db.Text)
    
    similar_cases = db.Column(db.Text)
    
    human_action = db.Column(db.String(20))
    is_accepted = db.Column(db.Boolean)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    action_taken_at = db.Column(db.DateTime)
    
    instance = db.relationship('WorkflowInstance', backref='ai_recommendations')
    task = db.relationship('WorkflowTask', backref='ai_recommendations')
    approver = db.relationship('User', backref='ai_assisted_approvals')
    
    def get_key_factors(self):
        if self.key_factors:
            return json.loads(self.key_factors)
        return []
    
    def set_key_factors(self, data):
        self.key_factors = json.dumps(data, ensure_ascii=False)
    
    def get_risk_assessment(self):
        if self.risk_assessment:
            return json.loads(self.risk_assessment)
        return {}
    
    def set_risk_assessment(self, data):
        self.risk_assessment = json.dumps(data, ensure_ascii=False)
    
    def get_similar_cases(self):
        if self.similar_cases:
            return json.loads(self.similar_cases)
        return []
    
    def set_similar_cases(self, data):
        self.similar_cases = json.dumps(data, ensure_ascii=False)
    
    def __repr__(self):
        return f'<AIAssistedApproval {self.recommendation_no}>'

class ApprovalPattern(db.Model):
    __tablename__ = 'approval_patterns'
    
    id = db.Column(db.Integer, primary_key=True)
    pattern_code = db.Column(db.String(50), unique=True, nullable=False)
    pattern_name = db.Column(db.String(100), nullable=False)
    
    process_type = db.Column(db.String(50))
    
    pattern_type = db.Column(db.String(50))
    pattern_description = db.Column(db.Text)
    
    condition_pattern = db.Column(db.Text)
    action_pattern = db.Column(db.Text)
    
    frequency = db.Column(db.Integer, default=0)
    support_score = db.Column(db.Float)
    confidence_score = db.Column(db.Float)
    
    typical_amount_range = db.Column(db.Text)
    typical_departments = db.Column(db.Text)
    
    is_validated = db.Column(db.Boolean, default=False)
    is_automated = db.Column(db.Boolean, default=False)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    last_observed_at = db.Column(db.DateTime)
    
    def get_condition_pattern(self):
        if self.condition_pattern:
            return json.loads(self.condition_pattern)
        return {}
    
    def set_condition_pattern(self, data):
        self.condition_pattern = json.dumps(data, ensure_ascii=False)
    
    def get_action_pattern(self):
        if self.action_pattern:
            return json.loads(self.action_pattern)
        return {}
    
    def set_action_pattern(self, data):
        self.action_pattern = json.dumps(data, ensure_ascii=False)
    
    def get_typical_amount_range(self):
        if self.typical_amount_range:
            return json.loads(self.typical_amount_range)
        return {}
    
    def set_typical_amount_range(self, data):
        self.typical_amount_range = json.dumps(data, ensure_ascii=False)
    
    def get_typical_departments(self):
        if self.typical_departments:
            return json.loads(self.typical_departments)
        return []
    
    def set_typical_departments(self, data):
        self.typical_departments = json.dumps(data, ensure_ascii=False)
    
    def __repr__(self):
        return f'<ApprovalPattern {self.pattern_code}>'

class ProcessOptimizationLog(db.Model):
    __tablename__ = 'process_optimization_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    log_no = db.Column(db.String(50), unique=True, nullable=False)
    
    process_type = db.Column(db.String(50))
    workflow_id = db.Column(db.Integer, db.ForeignKey('workflow_definitions.id'))
    
    optimization_type = db.Column(db.String(50))
    optimization_reason = db.Column(db.Text)
    
    before_config = db.Column(db.Text)
    after_config = db.Column(db.Text)
    
    expected_improvement = db.Column(db.Text)
    actual_improvement = db.Column(db.Text)
    
    is_implemented = db.Column(db.Boolean, default=False)
    implemented_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    implemented_at = db.Column(db.DateTime)
    
    workflow = db.relationship('WorkflowDefinition', backref='optimization_logs')
    
    def get_before_config(self):
        if self.before_config:
            return json.loads(self.before_config)
        return {}
    
    def set_before_config(self, data):
        self.before_config = json.dumps(data, ensure_ascii=False)
    
    def get_after_config(self):
        if self.after_config:
            return json.loads(self.after_config)
        return {}
    
    def set_after_config(self, data):
        self.after_config = json.dumps(data, ensure_ascii=False)
    
    def get_expected_improvement(self):
        if self.expected_improvement:
            return json.loads(self.expected_improvement)
        return {}
    
    def set_expected_improvement(self, data):
        self.expected_improvement = json.dumps(data, ensure_ascii=False)
    
    def get_actual_improvement(self):
        if self.actual_improvement:
            return json.loads(self.actual_improvement)
        return {}
    
    def set_actual_improvement(self, data):
        self.actual_improvement = json.dumps(data, ensure_ascii=False)
    
    def __repr__(self):
        return f'<ProcessOptimizationLog {self.log_no}>'
