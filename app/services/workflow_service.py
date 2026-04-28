from app import db
from app.models import (
    WorkflowDefinition, WorkflowNode, WorkflowEdge, WorkflowInstance,
    WorkflowTask, WorkflowHistory, WorkflowRule,
    GreenChannelConfig, RPATaskDefinition, RPAExecution,
    ApprovalRule, ApprovalRule
)
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import json

class WorkflowEngine:
    @staticmethod
    def create_instance(
        process_type: str,
        initiator_id: int,
        department_id: int = None,
        reference_type: str = None,
        reference_id: int = None,
        context: Dict = None,
        is_urgent: bool = False,
        urgent_reason: str = None
    ) -> WorkflowInstance:
        
        workflow = WorkflowDefinition.query.filter_by(
            process_type=process_type,
            is_active=True,
            is_default=True
        ).first()
        
        if not workflow:
            workflow = WorkflowDefinition.query.filter_by(
                process_type=process_type,
                is_active=True
            ).first()
        
        if not workflow:
            raise ValueError(f"No workflow definition found for process type: {process_type}")
        
        instance_no = f'WF-{datetime.now().strftime("%Y%m%d%H%M%S")}'
        
        instance = WorkflowInstance(
            instance_no=instance_no,
            workflow_id=workflow.id,
            process_type=process_type,
            initiator_id=initiator_id,
            department_id=department_id,
            reference_type=reference_type,
            reference_id=reference_id,
            status='draft',
            is_urgent=is_urgent,
            urgent_reason=urgent_reason
        )
        
        if context:
            instance.set_context(context)
        
        start_node = workflow.get_start_node()
        if start_node:
            instance.current_node_id = start_node.id
        
        db.session.add(instance)
        db.session.commit()
        
        return instance
    
    @staticmethod
    def start_instance(instance_id: int) -> WorkflowInstance:
        instance = WorkflowInstance.query.get(instance_id)
        if not instance:
            raise ValueError(f"Workflow instance not found: {instance_id}")
        
        instance.status = 'in_progress'
        instance.started_at = datetime.now()
        
        WorkflowEngine._process_current_node(instance)
        
        db.session.commit()
        
        return instance
    
    @staticmethod
    def _process_current_node(instance: WorkflowInstance):
        if not instance.current_node_id:
            return
        
        node = WorkflowNode.query.get(instance.current_node_id)
        if not node:
            return
        
        if node.node_type == 'start':
            WorkflowEngine._move_to_next_node(instance, {})
        
        elif node.node_type == 'rpa':
            WorkflowEngine._execute_rpa_task(instance, node)
        
        elif node.node_type in ['approval', 'review']:
            WorkflowEngine._create_approval_tasks(instance, node)
        
        elif node.node_type == 'end':
            instance.status = 'completed'
            instance.completed_at = datetime.now()
    
    @staticmethod
    def _move_to_next_node(instance: WorkflowInstance, context: Dict):
        workflow = WorkflowDefinition.query.get(instance.workflow_id)
        if not workflow:
            return
        
        current_node = WorkflowNode.query.get(instance.current_node_id)
        if not current_node:
            return
        
        next_node = workflow.get_next_node(current_node.id, context)
        
        if next_node:
            instance.current_node_id = next_node.id
            WorkflowEngine._process_current_node(instance)
        else:
            instance.status = 'completed'
            instance.completed_at = datetime.now()
    
    @staticmethod
    def _create_approval_tasks(instance: WorkflowInstance, node: WorkflowNode):
        approvers = node.get_approvers(instance.department_id)
        
        for approver in approvers:
            task_no = f'TASK-{datetime.now().strftime("%Y%m%d%H%M%S")}-{approver.id}'
            
            due_at = None
            if node.timeout_hours:
                due_at = datetime.now() + timedelta(hours=node.timeout_hours)
            
            task = WorkflowTask(
                task_no=task_no,
                instance_id=instance.id,
                node_id=node.id,
                assignee_id=approver.id,
                assignee_role=approver.role,
                task_type='approval',
                status='pending',
                due_at=due_at
            )
            
            db.session.add(task)
        
        instance.status = 'pending'
    
    @staticmethod
    def _execute_rpa_task(instance: WorkflowInstance, node: WorkflowNode):
        if node.rpa_task:
            rpa_def = RPATaskDefinition.query.filter_by(
                task_code=node.rpa_task,
                is_active=True
            ).first()
            
            if rpa_def:
                execution_no = f'RPA-{datetime.now().strftime("%Y%m%d%H%M%S")}'
                
                execution = RPAExecution(
                    execution_no=execution_no,
                    task_id=rpa_def.id,
                    workflow_instance_id=instance.id,
                    workflow_task_id=None,
                    status='pending'
                )
                
                context = instance.get_context()
                execution.set_input_data(context)
                
                db.session.add(execution)
                db.session.commit()
                
                try:
                    result = WorkflowEngine._run_rpa_task(rpa_def, context)
                    execution.status = 'completed'
                    execution.started_at = datetime.now()
                    execution.completed_at = datetime.now()
                    execution.set_output_data(result)
                    
                    context.update(result)
                    instance.set_context(context)
                    
                    WorkflowEngine._move_to_next_node(instance, context)
                    
                except Exception as e:
                    execution.status = 'failed'
                    execution.error_message = str(e)
                    instance.status = 'failed'
                
                db.session.commit()
                return
        
        WorkflowEngine._move_to_next_node(instance, {})
    
    @staticmethod
    def _run_rpa_task(rpa_def: RPATaskDefinition, context: Dict) -> Dict:
        task_type = rpa_def.task_type
        
        if task_type == 'data_validation':
            return WorkflowEngine._validate_data(context)
        elif task_type == 'budget_check':
            return WorkflowEngine._check_budget(context)
        elif task_type == 'duplicate_check':
            return WorkflowEngine._check_duplicates(context)
        
        return {'validation_passed': True}
    
    @staticmethod
    def _validate_data(context: Dict) -> Dict:
        required_fields = context.get('required_fields', [])
        errors = []
        
        for field in required_fields:
            if field not in context or context[field] is None:
                errors.append(f"Missing required field: {field}")
        
        return {
            'validation_passed': len(errors) == 0,
            'validation_errors': errors
        }
    
    @staticmethod
    def _check_budget(context: Dict) -> Dict:
        from app.models import Budget, MultiDimBudget
        
        amount = context.get('amount', 0)
        department_id = context.get('department_id')
        budget_category = context.get('budget_category')
        
        budget = None
        if department_id:
            budget = MultiDimBudget.query.filter_by(
                department_id=department_id,
                budget_category=budget_category,
                status='active'
            ).first()
            
            if not budget:
                budget = Budget.query.filter_by(
                    department_id=department_id,
                    status='active'
                ).first()
        
        if budget:
            available = budget.available_amount if hasattr(budget, 'available_amount') else (budget.initial_amount - budget.used_amount - budget.reserved_amount)
            return {
                'budget_sufficient': available >= amount,
                'available_amount': available,
                'requested_amount': amount,
                'deficit': max(0, amount - available)
            }
        
        return {'budget_check_skipped': True}
    
    @staticmethod
    def _check_duplicates(context: Dict) -> Dict:
        from app.models import PurchaseRequest, Schedule
        
        reference_type = context.get('reference_type')
        reference_value = context.get('reference_value')
        
        duplicates = []
        
        if reference_type == 'purchase_request':
            existing = PurchaseRequest.query.filter_by(
                title=reference_value,
                status='pending'
            ).first()
            if existing:
                duplicates.append({
                    'type': 'purchase_request',
                    'id': existing.id,
                    'no': existing.request_no
                })
        
        return {
            'has_duplicates': len(duplicates) > 0,
            'duplicates': duplicates
        }
    
    @staticmethod
    def approve_task(task_id: int, approver_id: int, comment: str = None) -> WorkflowTask:
        task = WorkflowTask.query.get(task_id)
        if not task:
            raise ValueError(f"Task not found: {task_id}")
        
        if task.status != 'pending':
            raise ValueError(f"Task is not in pending status: {task.status}")
        
        task.action = 'approve'
        task.comment = comment
        task.status = 'completed'
        task.completed_at = datetime.now()
        
        instance = WorkflowInstance.query.get(task.instance_id)
        
        history = WorkflowHistory(
            instance_id=instance.id,
            node_id=task.node_id,
            node_name=task.node.name if task.node else None,
            node_type=task.node.node_type if task.node else None,
            actor_id=approver_id,
            action='approve',
            comment=comment
        )
        db.session.add(history)
        
        other_pending = WorkflowTask.query.filter_by(
            instance_id=instance.id,
            node_id=task.node_id,
            status='pending'
        ).first()
        
        if not other_pending:
            context = instance.get_context()
            WorkflowEngine._move_to_next_node(instance, context)
        
        db.session.commit()
        
        return task
    
    @staticmethod
    def reject_task(task_id: int, approver_id: int, comment: str = None) -> WorkflowTask:
        task = WorkflowTask.query.get(task_id)
        if not task:
            raise ValueError(f"Task not found: {task_id}")
        
        if task.status != 'pending':
            raise ValueError(f"Task is not in pending status: {task.status}")
        
        task.action = 'reject'
        task.comment = comment
        task.status = 'completed'
        task.completed_at = datetime.now()
        
        instance = WorkflowInstance.query.get(task.instance_id)
        instance.status = 'rejected'
        instance.completed_at = datetime.now()
        
        history = WorkflowHistory(
            instance_id=instance.id,
            node_id=task.node_id,
            node_name=task.node.name if task.node else None,
            node_type=task.node.node_type if task.node else None,
            actor_id=approver_id,
            action='reject',
            comment=comment
        )
        db.session.add(history)
        
        pending_tasks = WorkflowTask.query.filter_by(
            instance_id=instance.id,
            status='pending'
        ).all()
        
        for pending in pending_tasks:
            pending.status = 'cancelled'
        
        db.session.commit()
        
        return task

class GreenChannelService:
    @staticmethod
    def check_green_channel(instance: WorkflowInstance) -> Optional[GreenChannelConfig]:
        context = instance.get_context()
        context['is_urgent'] = instance.is_urgent
        context['urgent_reason'] = instance.urgent_reason
        
        configs = GreenChannelConfig.query.filter_by(
            process_type=instance.process_type,
            is_active=True
        ).order_by(GreenChannelConfig.priority.desc()).all()
        
        for config in configs:
            if config.should_trigger(context):
                return config
        
        return None
    
    @staticmethod
    def apply_green_channel(instance: WorkflowInstance, config: GreenChannelConfig):
        instance.use_green_channel = True
        
        skip_node_ids = config.get_skip_node_ids()
        
        for node_id in skip_node_ids:
            node = WorkflowNode.query.get(node_id)
            if node:
                tasks = WorkflowTask.query.filter_by(
                    instance_id=instance.id,
                    node_id=node_id,
                    status='pending'
                ).all()
                
                for task in tasks:
                    if node.auto_approve:
                        task.status = 'completed'
                        task.action = 'auto_approve'
                        task.comment = '绿色通道自动审批'
                        
                        history = WorkflowHistory(
                            instance_id=instance.id,
                            node_id=node_id,
                            node_name=node.name,
                            node_type=node.node_type,
                            action='auto_approve',
                            comment='绿色通道自动审批'
                        )
                        db.session.add(history)
                    else:
                        task.status = 'skipped'
        
        db.session.commit()
        
        notify_users = config.get_notify_users()
        notify_roles = config.get_notify_roles()
        
        for user_id in notify_users:
            from app.models import Notification
            notification = Notification(
                notification_no=f'NTF-GC-{datetime.now().strftime("%Y%m%d%H%M%S")}',
                user_id=user_id,
                title=f'绿色通道启用: {instance.instance_no}',
                content=f'流程 {instance.instance_no} 已启用绿色通道。原因: {instance.urgent_reason or "紧急处理"}',
                notification_type='system',
                priority='high'
            )
            db.session.add(notification)
        
        db.session.commit()
    
    @staticmethod
    def create_urgent_instance(
        process_type: str,
        initiator_id: int,
        urgent_reason: str,
        department_id: int = None,
        context: Dict = None
    ) -> WorkflowInstance:
        
        instance = WorkflowEngine.create_instance(
            process_type=process_type,
            initiator_id=initiator_id,
            department_id=department_id,
            context=context,
            is_urgent=True,
            urgent_reason=urgent_reason
        )
        
        green_channel = GreenChannelService.check_green_channel(instance)
        
        if green_channel:
            instance = WorkflowEngine.start_instance(instance.id)
            GreenChannelService.apply_green_channel(instance, green_channel)
        else:
            instance = WorkflowEngine.start_instance(instance.id)
        
        return instance
