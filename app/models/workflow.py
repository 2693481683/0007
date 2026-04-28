from app import db
from datetime import datetime, timedelta
from enum import Enum

class WorkflowStatus(str, Enum):
    DRAFT = 'draft'
    PENDING = 'pending'
    IN_PROGRESS = 'in_progress'
    APPROVED = 'approved'
    REJECTED = 'rejected'
    COMPLETED = 'completed'
    CANCELLED = 'cancelled'

class ProcessType(str, Enum):
    PURCHASE = 'purchase'
    SCHEDULE = 'schedule'
    MAINTENANCE = 'maintenance'
    REPAIR = 'repair'
    SCRAP = 'scrap'
    BUDGET = 'budget'
    BUDGET_ADJUSTMENT = 'budget_adjustment'

class WorkflowDefinition(db.Model):
    __tablename__ = 'workflow_definitions'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    process_type = db.Column(db.String(50), nullable=False)
    version = db.Column(db.String(20), default='1.0')
    description = db.Column(db.Text)
    
    is_active = db.Column(db.Boolean, default=True)
    is_default = db.Column(db.Boolean, default=False)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    
    nodes = db.relationship('WorkflowNode', backref='workflow', lazy='dynamic', order_by='WorkflowNode.order_index')
    instances = db.relationship('WorkflowInstance', backref='definition', lazy='dynamic')
    rules = db.relationship('WorkflowRule', backref='workflow', lazy='dynamic')
    
    def get_start_node(self):
        return self.nodes.filter_by(node_type='start').first()
    
    def get_next_node(self, current_node_id, conditions=None):
        current_node = WorkflowNode.query.get(current_node_id)
        if not current_node:
            return None
        
        outgoing_edges = WorkflowEdge.query.filter_by(from_node_id=current_node_id).all()
        
        if len(outgoing_edges) == 1:
            return WorkflowNode.query.get(outgoing_edges[0].to_node_id)
        
        for edge in outgoing_edges:
            if edge.evaluate_condition(conditions):
                return WorkflowNode.query.get(edge.to_node_id)
        
        return None
    
    def __repr__(self):
        return f'<WorkflowDefinition {self.name} v{self.version}>'

class WorkflowNode(db.Model):
    __tablename__ = 'workflow_nodes'
    
    id = db.Column(db.Integer, primary_key=True)
    workflow_id = db.Column(db.Integer, db.ForeignKey('workflow_definitions.id'))
    node_id = db.Column(db.String(50), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    node_type = db.Column(db.String(50), nullable=False)
    
    order_index = db.Column(db.Integer, default=0)
    
    approver_role = db.Column(db.String(50))
    approver_department_level = db.Column(db.Integer)
    specific_approver_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    auto_approve = db.Column(db.Boolean, default=False)
    timeout_hours = db.Column(db.Integer, default=24)
    
    task_config = db.Column(db.Text)
    rpa_task = db.Column(db.String(100))
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    specific_approver = db.relationship('User', backref='workflow_nodes')
    outgoing_edges = db.relationship('WorkflowEdge', 
                                      foreign_keys='WorkflowEdge.from_node_id',
                                      backref='from_node', 
                                      lazy='dynamic')
    incoming_edges = db.relationship('WorkflowEdge',
                                      foreign_keys='WorkflowEdge.to_node_id',
                                      backref='to_node', 
                                      lazy='dynamic')
    
    def needs_approval(self):
        return self.node_type in ['approval', 'review']
    
    def is_rpa_task(self):
        return self.node_type == 'rpa' or self.rpa_task is not None
    
    def get_approvers(self, department_id=None):
        from app.models import User, Department
        
        approvers = []
        
        if self.specific_approver_id:
            approvers.append(User.query.get(self.specific_approver_id))
        elif self.approver_role:
            query = User.query.filter_by(role=self.approver_role, is_active=True)
            if department_id:
                query = query.filter_by(department_id=department_id)
            approvers = query.all()
        elif self.approver_department_level:
            dept = Department.query.get(department_id)
            if dept:
                if dept.manager_id:
                    approvers.append(User.query.get(dept.manager_id))
                
                if self.approver_department_level > 1 and dept.parent:
                    parent_dept = dept.parent
                    if parent_dept.manager_id:
                        approvers.append(User.query.get(parent_dept.manager_id))
        
        return [a for a in approvers if a]
    
    def __repr__(self):
        return f'<WorkflowNode {self.name} ({self.node_type})>'

class WorkflowEdge(db.Model):
    __tablename__ = 'workflow_edges'
    
    id = db.Column(db.Integer, primary_key=True)
    workflow_id = db.Column(db.Integer, db.ForeignKey('workflow_definitions.id'))
    from_node_id = db.Column(db.Integer, db.ForeignKey('workflow_nodes.id'))
    to_node_id = db.Column(db.Integer, db.ForeignKey('workflow_nodes.id'))
    
    condition_expression = db.Column(db.Text)
    condition_type = db.Column(db.String(50), default='always')
    
    priority = db.Column(db.Integer, default=0)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    def evaluate_condition(self, context):
        if self.condition_type == 'always':
            return True
        if self.condition_type == 'expression' and self.condition_expression:
            try:
                return eval(self.condition_expression, {'context': context or {}})
            except:
                return False
        return True
    
    def __repr__(self):
        return f'<WorkflowEdge {self.from_node_id} -> {self.to_node_id}>'

class WorkflowInstance(db.Model):
    __tablename__ = 'workflow_instances'
    
    id = db.Column(db.Integer, primary_key=True)
    instance_no = db.Column(db.String(50), unique=True, nullable=False)
    workflow_id = db.Column(db.Integer, db.ForeignKey('workflow_definitions.id'))
    process_type = db.Column(db.String(50), nullable=False)
    
    initiator_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    
    reference_type = db.Column(db.String(50))
    reference_id = db.Column(db.Integer)
    
    current_node_id = db.Column(db.Integer, db.ForeignKey('workflow_nodes.id'))
    status = db.Column(db.String(20), default='draft')
    
    context_data = db.Column(db.Text)
    variables = db.Column(db.Text)
    
    is_urgent = db.Column(db.Boolean, default=False)
    urgent_reason = db.Column(db.Text)
    use_green_channel = db.Column(db.Boolean, default=False)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    started_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    
    initiator = db.relationship('User', backref='initiated_workflows')
    department = db.relationship('Department', backref='workflow_instances')
    current_node = db.relationship('WorkflowNode', backref='active_instances')
    tasks = db.relationship('WorkflowTask', backref='instance', lazy='dynamic')
    history = db.relationship('WorkflowHistory', backref='instance', lazy='dynamic')
    
    def get_context(self):
        import json
        if self.context_data:
            return json.loads(self.context_data)
        return {}
    
    def set_context(self, data):
        import json
        self.context_data = json.dumps(data, ensure_ascii=False)
    
    def get_variables(self):
        import json
        if self.variables:
            return json.loads(self.variables)
        return {}
    
    def set_variables(self, data):
        import json
        self.variables = json.dumps(data, ensure_ascii=False)
    
    def calculate_duration_hours(self):
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds() / 3600
        return None
    
    def __repr__(self):
        return f'<WorkflowInstance {self.instance_no}>'

class WorkflowTask(db.Model):
    __tablename__ = 'workflow_tasks'
    
    id = db.Column(db.Integer, primary_key=True)
    task_no = db.Column(db.String(50), unique=True, nullable=False)
    instance_id = db.Column(db.Integer, db.ForeignKey('workflow_instances.id'))
    node_id = db.Column(db.Integer, db.ForeignKey('workflow_nodes.id'))
    
    assignee_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    assignee_role = db.Column(db.String(50))
    
    task_type = db.Column(db.String(50), default='approval')
    action = db.Column(db.String(20))
    comment = db.Column(db.Text)
    
    status = db.Column(db.String(20), default='pending')
    
    assigned_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    claimed_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    due_at = db.Column(db.DateTime)
    
    assignee = db.relationship('User', backref='workflow_tasks')
    node = db.relationship('WorkflowNode', backref='tasks')
    
    def is_overdue(self):
        if self.due_at and self.status == 'pending':
            return datetime.now() > self.due_at
        return False
    
    def get_remaining_hours(self):
        if self.due_at and self.status == 'pending':
            remaining = self.due_at - datetime.now()
            return max(0, remaining.total_seconds() / 3600)
        return 0
    
    def __repr__(self):
        return f'<WorkflowTask {self.task_no}>'

class WorkflowHistory(db.Model):
    __tablename__ = 'workflow_history'
    
    id = db.Column(db.Integer, primary_key=True)
    instance_id = db.Column(db.Integer, db.ForeignKey('workflow_instances.id'))
    node_id = db.Column(db.Integer, db.ForeignKey('workflow_nodes.id'))
    
    node_name = db.Column(db.String(100))
    node_type = db.Column(db.String(50))
    
    actor_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    actor_name = db.Column(db.String(100))
    
    action = db.Column(db.String(20))
    comment = db.Column(db.Text)
    
    duration_seconds = db.Column(db.Integer)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    actor = db.relationship('User', backref='workflow_history')
    node = db.relationship('WorkflowNode', backref='history')
    
    def __repr__(self):
        return f'<WorkflowHistory {self.instance_id}:{self.action}>'

class WorkflowRule(db.Model):
    __tablename__ = 'workflow_rules'
    
    id = db.Column(db.Integer, primary_key=True)
    workflow_id = db.Column(db.Integer, db.ForeignKey('workflow_definitions.id'))
    rule_name = db.Column(db.String(100), nullable=False)
    rule_type = db.Column(db.String(50), nullable=False)
    
    condition_field = db.Column(db.String(100))
    condition_operator = db.Column(db.String(20))
    condition_value = db.Column(db.String(200))
    condition_expression = db.Column(db.Text)
    
    action_type = db.Column(db.String(50))
    action_config = db.Column(db.Text)
    
    priority = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    
    def evaluate(self, context):
        if self.condition_expression:
            try:
                return eval(self.condition_expression, {'context': context})
            except:
                return False
        
        if not self.condition_field or not context:
            return True
        
        field_value = context.get(self.condition_field)
        rule_value = self.condition_value
        
        if self.condition_operator == 'eq':
            return str(field_value) == str(rule_value)
        elif self.condition_operator == 'ne':
            return str(field_value) != str(rule_value)
        elif self.condition_operator == 'gt':
            try:
                return float(field_value) > float(rule_value)
            except:
                return False
        elif self.condition_operator == 'gte':
            try:
                return float(field_value) >= float(rule_value)
            except:
                return False
        elif self.condition_operator == 'lt':
            try:
                return float(field_value) < float(rule_value)
            except:
                return False
        elif self.condition_operator == 'lte':
            try:
                return float(field_value) <= float(rule_value)
            except:
                return False
        elif self.condition_operator == 'contains':
            return str(rule_value) in str(field_value)
        elif self.condition_operator == 'in':
            return str(field_value) in [v.strip() for v in rule_value.split(',')]
        
        return True
    
    def get_action_config(self):
        import json
        if self.action_config:
            return json.loads(self.action_config)
        return {}
    
    def set_action_config(self, config):
        import json
        self.action_config = json.dumps(config, ensure_ascii=False)
    
    def __repr__(self):
        return f'<WorkflowRule {self.rule_name}>'

class GreenChannelConfig(db.Model):
    __tablename__ = 'green_channel_configs'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    process_type = db.Column(db.String(50), nullable=False)
    
    trigger_condition = db.Column(db.Text)
    skip_nodes = db.Column(db.Text)
    
    auto_approve_threshold = db.Column(db.Float)
    require_urgent_flag = db.Column(db.Boolean, default=True)
    
    notify_users = db.Column(db.Text)
    notify_roles = db.Column(db.Text)
    
    is_active = db.Column(db.Boolean, default=True)
    priority = db.Column(db.Integer, default=0)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    
    def get_skip_node_ids(self):
        if self.skip_nodes:
            return [int(n.strip()) for n in self.skip_nodes.split(',') if n.strip().isdigit()]
        return []
    
    def get_notify_users(self):
        if self.notify_users:
            return [int(u.strip()) for u in self.notify_users.split(',') if u.strip().isdigit()]
        return []
    
    def get_notify_roles(self):
        if self.notify_roles:
            return [r.strip() for r in self.notify_roles.split(',')]
        return []
    
    def should_trigger(self, context):
        if not self.trigger_condition:
            return False
        
        try:
            return eval(self.trigger_condition, {'context': context})
        except:
            return False
    
    def __repr__(self):
        return f'<GreenChannelConfig {self.name}>'

class RPATaskDefinition(db.Model):
    __tablename__ = 'rpa_task_definitions'
    
    id = db.Column(db.Integer, primary_key=True)
    task_code = db.Column(db.String(50), unique=True, nullable=False)
    task_name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    
    task_type = db.Column(db.String(50), default='data_validation')
    script_path = db.Column(db.String(500))
    
    input_schema = db.Column(db.Text)
    output_schema = db.Column(db.Text)
    
    timeout_seconds = db.Column(db.Integer, default=300)
    retry_count = db.Column(db.Integer, default=3)
    
    is_active = db.Column(db.Boolean, default=True)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    
    executions = db.relationship('RPAExecution', backref='definition', lazy='dynamic')
    
    def get_input_schema(self):
        import json
        if self.input_schema:
            return json.loads(self.input_schema)
        return {}
    
    def get_output_schema(self):
        import json
        if self.output_schema:
            return json.loads(self.output_schema)
        return {}
    
    def __repr__(self):
        return f'<RPATaskDefinition {self.task_code}>'

class RPAExecution(db.Model):
    __tablename__ = 'rpa_executions'
    
    id = db.Column(db.Integer, primary_key=True)
    execution_no = db.Column(db.String(50), unique=True, nullable=False)
    task_id = db.Column(db.Integer, db.ForeignKey('rpa_task_definitions.id'))
    
    workflow_instance_id = db.Column(db.Integer, db.ForeignKey('workflow_instances.id'))
    workflow_task_id = db.Column(db.Integer, db.ForeignKey('workflow_tasks.id'))
    
    input_data = db.Column(db.Text)
    output_data = db.Column(db.Text)
    error_message = db.Column(db.Text)
    
    status = db.Column(db.String(20), default='pending')
    retry_attempt = db.Column(db.Integer, default=0)
    
    started_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    def get_input_data(self):
        import json
        if self.input_data:
            return json.loads(self.input_data)
        return {}
    
    def get_output_data(self):
        import json
        if self.output_data:
            return json.loads(self.output_data)
        return {}
    
    def get_duration_seconds(self):
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None
    
    def __repr__(self):
        return f'<RPAExecution {self.execution_no}>'
