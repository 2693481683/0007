from flask import jsonify, request
from flask_login import login_required, current_user
from app import db
from app.api import api
from app.services import WorkflowEngine, GreenChannelService
from app.models import (
    WorkflowDefinition, WorkflowNode, WorkflowInstance, WorkflowTask,
    WorkflowHistory, WorkflowRule, GreenChannelConfig,
    RPATaskDefinition, RPAExecution, ApprovalRule, ApprovalMatrix,
    RiskAssessment, RiskAssessmentRule, ApprovalDelegation, TemporaryPermission
)
from datetime import datetime
import json

@api.route('/workflow/definitions', methods=['GET'])
@login_required
def get_workflow_definitions():
    process_type = request.args.get('process_type')
    is_active = request.args.get('is_active', 'true').lower() == 'true'
    
    query = WorkflowDefinition.query
    
    if process_type:
        query = query.filter_by(process_type=process_type)
    if is_active is not None:
        query = query.filter_by(is_active=is_active)
    
    definitions = query.order_by(WorkflowDefinition.created_at.desc()).all()
    
    return jsonify({
        'definitions': [{
            'id': d.id,
            'name': d.name,
            'process_type': d.process_type,
            'version': d.version,
            'is_default': d.is_default,
            'is_active': d.is_active,
            'node_count': d.nodes.count()
        } for d in definitions]
    })

@api.route('/workflow/instances', methods=['GET'])
@login_required
def get_workflow_instances():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    process_type = request.args.get('process_type')
    status = request.args.get('status')
    initiator_id = request.args.get('initiator_id', type=int)
    
    query = WorkflowInstance.query
    
    if process_type:
        query = query.filter_by(process_type=process_type)
    if status:
        query = query.filter_by(status=status)
    if initiator_id:
        query = query.filter_by(initiator_id=initiator_id)
    
    pagination = query.order_by(
        WorkflowInstance.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    instances = [{
        'id': i.id,
        'instance_no': i.instance_no,
        'process_type': i.process_type,
        'workflow_id': i.workflow_id,
        'initiator_id': i.initiator_id,
        'department_id': i.department_id,
        'reference_type': i.reference_type,
        'reference_id': i.reference_id,
        'current_node_id': i.current_node_id,
        'status': i.status,
        'is_urgent': i.is_urgent,
        'use_green_channel': i.use_green_channel,
        'created_at': i.created_at.isoformat(),
        'started_at': i.started_at.isoformat() if i.started_at else None,
        'completed_at': i.completed_at.isoformat() if i.completed_at else None
    } for i in pagination.items]
    
    return jsonify({
        'instances': instances,
        'total': pagination.total,
        'pages': pagination.pages
    })

@api.route('/workflow/instances', methods=['POST'])
@login_required
def create_workflow_instance():
    data = request.get_json()
    
    try:
        instance = WorkflowEngine.create_instance(
            process_type=data.get('process_type'),
            initiator_id=current_user.id,
            department_id=data.get('department_id'),
            reference_type=data.get('reference_type'),
            reference_id=data.get('reference_id'),
            context=data.get('context'),
            is_urgent=data.get('is_urgent', False),
            urgent_reason=data.get('urgent_reason')
        )
        
        return jsonify({
            'message': '流程实例创建成功',
            'instance_id': instance.id,
            'instance_no': instance.instance_no
        }), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@api.route('/workflow/instances/<int:instance_id>/start', methods=['POST'])
@login_required
def start_workflow_instance(instance_id):
    try:
        instance = WorkflowEngine.start_instance(instance_id)
        
        return jsonify({
            'message': '流程已启动',
            'instance_id': instance.id,
            'status': instance.status
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@api.route('/workflow/instances/<int:instance_id>', methods=['GET'])
@login_required
def get_workflow_instance(instance_id):
    instance = WorkflowInstance.query.get_or_404(instance_id)
    
    tasks = WorkflowTask.query.filter_by(instance_id=instance.id).all()
    history = WorkflowHistory.query.filter_by(instance_id=instance.id).order_by(
        WorkflowHistory.created_at
    ).all()
    
    return jsonify({
        'id': instance.id,
        'instance_no': instance.instance_no,
        'process_type': instance.process_type,
        'workflow_id': instance.workflow_id,
        'initiator_id': instance.initiator_id,
        'department_id': instance.department_id,
        'reference_type': instance.reference_type,
        'reference_id': instance.reference_id,
        'current_node_id': instance.current_node_id,
        'status': instance.status,
        'context': instance.get_context(),
        'is_urgent': instance.is_urgent,
        'urgent_reason': instance.urgent_reason,
        'use_green_channel': instance.use_green_channel,
        'created_at': instance.created_at.isoformat(),
        'started_at': instance.started_at.isoformat() if instance.started_at else None,
        'completed_at': instance.completed_at.isoformat() if instance.completed_at else None,
        'tasks': [{
            'id': t.id,
            'task_no': t.task_no,
            'node_id': t.node_id,
            'assignee_id': t.assignee_id,
            'status': t.status,
            'action': t.action,
            'created_at': t.created_at.isoformat()
        } for t in tasks],
        'history': [{
            'id': h.id,
            'node_id': h.node_id,
            'node_name': h.node_name,
            'actor_id': h.actor_id,
            'actor_name': h.actor_name,
            'action': h.action,
            'comment': h.comment,
            'created_at': h.created_at.isoformat()
        } for h in history]
    })

@api.route('/workflow/tasks', methods=['GET'])
@login_required
def get_workflow_tasks():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    assignee_id = request.args.get('assignee_id', type=int)
    status = request.args.get('status')
    
    query = WorkflowTask.query
    
    if assignee_id:
        query = query.filter_by(assignee_id=assignee_id)
    else:
        query = query.filter_by(assignee_id=current_user.id)
    
    if status:
        query = query.filter_by(status=status)
    
    pagination = query.order_by(
        WorkflowTask.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    tasks = [{
        'id': t.id,
        'task_no': t.task_no,
        'instance_id': t.instance_id,
        'node_id': t.node_id,
        'assignee_id': t.assignee_id,
        'status': t.status,
        'action': t.action,
        'comment': t.comment,
        'is_overdue': t.is_overdue(),
        'remaining_hours': t.get_remaining_hours(),
        'due_at': t.due_at.isoformat() if t.due_at else None,
        'created_at': t.created_at.isoformat(),
        'completed_at': t.completed_at.isoformat() if t.completed_at else None
    } for t in pagination.items]
    
    return jsonify({
        'tasks': tasks,
        'total': pagination.total,
        'pages': pagination.pages
    })

@api.route('/workflow/tasks/<int:task_id>/approve', methods=['POST'])
@login_required
def approve_task(task_id):
    data = request.get_json()
    
    try:
        task = WorkflowEngine.approve_task(
            task_id=task_id,
            approver_id=current_user.id,
            comment=data.get('comment')
        )
        
        return jsonify({
            'message': '审批通过',
            'task_id': task.id,
            'status': task.status
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@api.route('/workflow/tasks/<int:task_id>/reject', methods=['POST'])
@login_required
def reject_task(task_id):
    data = request.get_json()
    
    try:
        task = WorkflowEngine.reject_task(
            task_id=task_id,
            approver_id=current_user.id,
            comment=data.get('comment')
        )
        
        return jsonify({
            'message': '审批拒绝',
            'task_id': task.id,
            'status': task.status
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@api.route('/workflow/green-channel/configs', methods=['GET'])
@login_required
def get_green_channel_configs():
    process_type = request.args.get('process_type')
    is_active = request.args.get('is_active', 'true').lower() == 'true'
    
    query = GreenChannelConfig.query
    
    if process_type:
        query = query.filter_by(process_type=process_type)
    if is_active:
        query = query.filter_by(is_active=is_active)
    
    configs = query.order_by(GreenChannelConfig.priority.desc()).all()
    
    return jsonify({
        'configs': [{
            'id': c.id,
            'name': c.name,
            'process_type': c.process_type,
            'auto_approve_threshold': c.auto_approve_threshold,
            'require_urgent_flag': c.require_urgent_flag,
            'is_active': c.is_active,
            'priority': c.priority
        } for c in configs]
    })

@api.route('/workflow/green-channel/urgent', methods=['POST'])
@login_required
def create_urgent_instance():
    data = request.get_json()
    
    try:
        instance = GreenChannelService.create_urgent_instance(
            process_type=data.get('process_type'),
            initiator_id=current_user.id,
            urgent_reason=data.get('urgent_reason'),
            department_id=data.get('department_id'),
            context=data.get('context')
        )
        
        return jsonify({
            'message': '紧急流程已创建并启用绿色通道',
            'instance_id': instance.id,
            'instance_no': instance.instance_no,
            'use_green_channel': instance.use_green_channel
        }), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@api.route('/workflow/approval-rules', methods=['GET'])
@login_required
def get_approval_rules():
    process_type = request.args.get('process_type')
    is_active = request.args.get('is_active', 'true').lower() == 'true'
    
    query = ApprovalRule.query
    
    if process_type:
        query = query.filter_by(process_type=process_type)
    if is_active:
        query = query.filter_by(is_active=is_active)
    
    rules = query.order_by(ApprovalRule.priority.desc()).all()
    
    return jsonify({
        'rules': [{
            'id': r.id,
            'rule_name': r.rule_name,
            'rule_code': r.rule_code,
            'process_type': r.process_type,
            'min_amount': r.min_amount,
            'max_amount': r.max_amount,
            'approval_level': r.approval_level,
            'auto_approve': r.auto_approve,
            'priority': r.priority,
            'is_active': r.is_active
        } for r in rules]
    })

@api.route('/workflow/approval-rules/evaluate', methods=['POST'])
@login_required
def evaluate_approval_rules():
    from app.services import ApprovalRuleEngine
    
    data = request.get_json()
    
    result = ApprovalRuleEngine.determine_approval_level(
        process_type=data.get('process_type'),
        amount=data.get('amount', 0),
        department_id=data.get('department_id'),
        vehicle_type=data.get('vehicle_type'),
        context=data.get('context')
    )
    
    return jsonify(result)

@api.route('/workflow/risk-assessment', methods=['POST'])
@login_required
def assess_risk():
    from app.services import RiskAssessmentEngine
    
    data = request.get_json()
    
    assessment = RiskAssessmentEngine.assess_risk(
        process_type=data.get('process_type'),
        reference_type=data.get('reference_type'),
        reference_id=data.get('reference_id'),
        context=data.get('context')
    )
    
    config = RiskAssessmentEngine.get_risk_based_approval_config(assessment.risk_level)
    
    return jsonify({
        'assessment_no': assessment.assessment_no,
        'total_risk_score': assessment.total_risk_score,
        'risk_level': assessment.risk_level,
        'applied_rules': assessment.get_rules_applied(),
        'recommendations': assessment.get_recommendations(),
        'approval_config': config
    })

@api.route('/workflow/delegations', methods=['GET'])
@login_required
def get_delegations():
    user_id = request.args.get('user_id', type=int) or current_user.id
    is_active = request.args.get('is_active', 'true').lower() == 'true'
    
    query = ApprovalDelegation.query.filter_by(
        delegator_id=user_id
    )
    
    if is_active:
        query = query.filter_by(is_active=is_active, is_revoked=False)
    
    delegations = query.order_by(ApprovalDelegation.created_at.desc()).all()
    
    return jsonify({
        'delegations': [{
            'id': d.id,
            'delegation_no': d.delegation_no,
            'delegate_id': d.delegate_id,
            'process_types': d.get_process_types(),
            'approval_levels': d.get_approval_levels(),
            'start_datetime': d.start_datetime.isoformat(),
            'end_datetime': d.end_datetime.isoformat(),
            'reason': d.reason,
            'is_active': d.is_active
        } for d in delegations]
    })

@api.route('/workflow/delegations', methods=['POST'])
@login_required
def create_delegation():
    data = request.get_json()
    
    delegation_no = f'DEL-{datetime.now().strftime("%Y%m%d%H%M%S")}'
    
    delegation = ApprovalDelegation(
        delegation_no=delegation_no,
        delegator_id=current_user.id,
        delegate_id=data.get('delegate_id'),
        process_types=data.get('process_types'),
        approval_levels=data.get('approval_levels'),
        start_datetime=datetime.fromisoformat(data.get('start_datetime')),
        end_datetime=datetime.fromisoformat(data.get('end_datetime')),
        reason=data.get('reason'),
        is_active=True
    )
    
    db.session.add(delegation)
    db.session.commit()
    
    return jsonify({
        'message': '审批委托创建成功',
        'delegation_no': delegation_no,
        'delegation_id': delegation.id
    }), 201

@api.route('/workflow/temporary-permissions', methods=['GET'])
@login_required
def get_temporary_permissions():
    user_id = request.args.get('user_id', type=int) or current_user.id
    is_active = request.args.get('is_active', 'true').lower() == 'true'
    
    query = TemporaryPermission.query.filter_by(user_id=user_id)
    
    if is_active:
        query = query.filter_by(is_active=is_active, is_revoked=False)
    
    permissions = query.order_by(TemporaryPermission.created_at.desc()).all()
    
    return jsonify({
        'permissions': [{
            'id': p.id,
            'permission_no': p.permission_no,
            'permission_type': p.permission_type,
            'permission_scope': p.get_permission_scope(),
            'start_datetime': p.start_datetime.isoformat(),
            'end_datetime': p.end_datetime.isoformat(),
            'reason': p.reason,
            'is_active': p.is_active()
        } for p in permissions]
    })
