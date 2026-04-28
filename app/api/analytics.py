from flask import jsonify, request
from flask_login import login_required, current_user
from app import db
from app.api import api
from app.services import ProcessAnalyticsService, AIApprovalService
from app.models import (
    ProcessAnalytics, NodePerformance, ApproverPerformance,
    AIAssistedApproval, ApprovalPattern, ProcessOptimizationLog,
    WorkflowInstance, WorkflowTask, WorkflowHistory, WorkflowDefinition,
    User
)
from datetime import datetime, timedelta
import json

@api.route('/analytics/process/analyze', methods=['POST'])
@login_required
def analyze_process():
    data = request.get_json()
    
    process_type = data.get('process_type')
    
    start_date = None
    if data.get('start_date'):
        start_date = datetime.fromisoformat(data.get('start_date'))
    
    end_date = None
    if data.get('end_date'):
        end_date = datetime.fromisoformat(data.get('end_date'))
    
    analysis = ProcessAnalyticsService.analyze_process(
        process_type=process_type,
        start_date=start_date,
        end_date=end_date
    )
    
    return jsonify({
        'analysis_no': analysis.analysis_no,
        'process_type': analysis.process_type,
        'analysis_period': {
            'start': analysis.analysis_period_start.isoformat() if analysis.analysis_period_start else None,
            'end': analysis.analysis_period_end.isoformat() if analysis.analysis_period_end else None
        },
        'instance_stats': {
            'total_instances': analysis.total_instances,
            'completed_instances': analysis.completed_instances,
            'rejected_instances': analysis.rejected_instances,
            'cancelled_instances': analysis.cancelled_instances,
            'completion_rate': analysis.completion_rate * 100,
            'rejection_rate': analysis.rejection_rate * 100
        },
        'duration_stats': {
            'avg_duration_hours': analysis.avg_duration_hours,
            'median_duration_hours': analysis.median_duration_hours,
            'min_duration_hours': analysis.min_duration_hours,
            'max_duration_hours': analysis.max_duration_hours,
            'avg_approval_time_hours': analysis.avg_approval_time_hours
        },
        'bottleneck_analysis': analysis.get_bottleneck_analysis(),
        'efficiency_scores': analysis.get_efficiency_scores(),
        'optimization_suggestions': analysis.get_optimization_suggestions()
    })

@api.route('/analytics/process/history', methods=['GET'])
@login_required
def get_analysis_history():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    process_type = request.args.get('process_type')
    
    query = ProcessAnalytics.query
    
    if process_type:
        query = query.filter_by(process_type=process_type)
    
    pagination = query.order_by(
        ProcessAnalytics.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    analyses = [{
        'id': a.id,
        'analysis_no': a.analysis_no,
        'process_type': a.process_type,
        'total_instances': a.total_instances,
        'completed_instances': a.completed_instances,
        'avg_duration_hours': a.avg_duration_hours,
        'completion_rate': a.completion_rate * 100,
        'analysis_period': {
            'start': a.analysis_period_start.isoformat() if a.analysis_period_start else None,
            'end': a.analysis_period_end.isoformat() if a.analysis_period_end else None
        },
        'created_at': a.created_at.isoformat()
    } for a in pagination.items]
    
    return jsonify({
        'analyses': analyses,
        'total': pagination.total,
        'pages': pagination.pages
    })

@api.route('/analytics/approver/performance', methods=['POST'])
@login_required
def analyze_approver_performance():
    data = request.get_json()
    
    user_id = data.get('user_id', current_user.id)
    
    start_date = None
    if data.get('start_date'):
        start_date = datetime.fromisoformat(data.get('start_date'))
    
    end_date = None
    if data.get('end_date'):
        end_date = datetime.fromisoformat(data.get('end_date'))
    
    performance = ProcessAnalyticsService.analyze_approver_performance(
        user_id=user_id,
        start_date=start_date,
        end_date=end_date
    )
    
    return jsonify({
        'id': performance.id,
        'user_id': performance.user_id,
        'period': {
            'start': performance.period_start.isoformat() if performance.period_start else None,
            'end': performance.period_end.isoformat() if performance.period_end else None
        },
        'task_stats': {
            'total_tasks': performance.total_tasks,
            'completed_tasks': performance.completed_tasks,
            'approved_tasks': performance.approved_tasks,
            'rejected_tasks': performance.rejected_tasks,
            'delegated_tasks': performance.delegated_tasks
        },
        'performance_metrics': {
            'avg_processing_hours': performance.avg_processing_hours,
            'median_processing_hours': performance.median_processing_hours,
            'overdue_tasks': performance.overdue_tasks,
            'overdue_rate': performance.overdue_rate * 100,
            'approval_rate': performance.approval_rate * 100,
            'rejection_rate': performance.rejection_rate * 100
        },
        'scores': {
            'efficiency_score': performance.efficiency_score,
            'workload_score': performance.workload_score
        },
        'strengths': performance.get_strengths(),
        'improvement_areas': performance.get_improvement_areas()
    })

@api.route('/analytics/approver/rankings', methods=['GET'])
@login_required
def get_approver_rankings():
    days = request.args.get('days', 30, type=int)
    limit = request.args.get('limit', 10, type=int)
    
    start_date = datetime.now() - timedelta(days=days)
    
    performances = ApproverPerformance.query.filter(
        ApproverPerformance.created_at >= start_date
    ).order_by(
        ApproverPerformance.efficiency_score.desc()
    ).limit(limit).all()
    
    rankings = []
    for idx, p in enumerate(performances):
        rankings.append({
            'rank': idx + 1,
            'user_id': p.user_id,
            'user_name': User.query.get(p.user_id).username if p.user_id else None,
            'total_tasks': p.total_tasks,
            'completed_tasks': p.completed_tasks,
            'avg_processing_hours': p.avg_processing_hours,
            'overdue_rate': p.overdue_rate * 100,
            'efficiency_score': p.efficiency_score
        })
    
    return jsonify({
        'period_days': days,
        'rankings': rankings
    })

@api.route('/analytics/ai/recommendations/<int:instance_id>', methods=['GET'])
@login_required
def get_ai_recommendation(instance_id):
    recommendation = AIAssistedApproval.query.filter_by(
        workflow_instance_id=instance_id
    ).order_by(AIAssistedApproval.created_at.desc()).first()
    
    if not recommendation:
        try:
            recommendation = AIApprovalService.generate_recommendation(
                workflow_instance_id=instance_id
            )
        except Exception as e:
            return jsonify({'error': str(e)}), 400
    
    return jsonify({
        'recommendation_no': recommendation.recommendation_no,
        'workflow_instance_id': recommendation.workflow_instance_id,
        'workflow_task_id': recommendation.workflow_task_id,
        'reference_type': recommendation.reference_type,
        'reference_id': recommendation.reference_id,
        'recommended_action': recommendation.recommended_action,
        'recommendation_confidence': recommendation.recommendation_confidence,
        'similarity_score': recommendation.similarity_score,
        'similar_history_count': recommendation.similar_history_count,
        'reasoning': recommendation.reasoning,
        'key_factors': recommendation.get_key_factors(),
        'risk_assessment': recommendation.get_risk_assessment(),
        'similar_cases': recommendation.get_similar_cases(),
        'human_action': recommendation.human_action,
        'is_accepted': recommendation.is_accepted,
        'created_at': recommendation.created_at.isoformat()
    })

@api.route('/analytics/ai/recommendations', methods=['POST'])
@login_required
def create_ai_recommendation():
    data = request.get_json()
    
    try:
        recommendation = AIApprovalService.generate_recommendation(
            workflow_instance_id=data.get('workflow_instance_id'),
            workflow_task_id=data.get('workflow_task_id')
        )
        
        return jsonify({
            'message': 'AI推荐生成成功',
            'recommendation_no': recommendation.recommendation_no,
            'recommended_action': recommendation.recommended_action,
            'confidence': recommendation.recommendation_confidence
        }), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@api.route('/analytics/ai/recommendations/<int:recommendation_id>/feedback', methods=['POST'])
@login_required
def record_feedback(recommendation_id):
    data = request.get_json()
    
    try:
        recommendation = AIApprovalService.record_feedback(
            recommendation_id=recommendation_id,
            human_action=data.get('human_action'),
            is_accepted=data.get('is_accepted')
        )
        
        return jsonify({
            'message': '反馈已记录',
            'recommendation_no': recommendation.recommendation_no,
            'human_action': recommendation.human_action,
            'is_accepted': recommendation.is_accepted
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@api.route('/analytics/approval-patterns', methods=['GET'])
@login_required
def get_approval_patterns():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    process_type = request.args.get('process_type')
    is_validated = request.args.get('is_validated', type=bool)
    is_automated = request.args.get('is_automated', type=bool)
    
    query = ApprovalPattern.query
    
    if process_type:
        query = query.filter_by(process_type=process_type)
    if is_validated is not None:
        query = query.filter_by(is_validated=is_validated)
    if is_automated is not None:
        query = query.filter_by(is_automated=is_automated)
    
    pagination = query.order_by(
        ApprovalPattern.frequency.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    patterns = [{
        'id': p.id,
        'pattern_code': p.pattern_code,
        'pattern_name': p.pattern_name,
        'process_type': p.process_type,
        'pattern_type': p.pattern_type,
        'pattern_description': p.pattern_description,
        'condition_pattern': p.get_condition_pattern(),
        'action_pattern': p.get_action_pattern(),
        'frequency': p.frequency,
        'support_score': p.support_score,
        'confidence_score': p.confidence_score,
        'typical_amount_range': p.get_typical_amount_range(),
        'typical_departments': p.get_typical_departments(),
        'is_validated': p.is_validated,
        'is_automated': p.is_automated,
        'last_observed_at': p.last_observed_at.isoformat() if p.last_observed_at else None
    } for p in pagination.items]
    
    return jsonify({
        'patterns': patterns,
        'total': pagination.total,
        'pages': pagination.pages
    })

@api.route('/analytics/optimization-logs', methods=['GET'])
@login_required
def get_optimization_logs():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    process_type = request.args.get('process_type')
    optimization_type = request.args.get('optimization_type')
    is_implemented = request.args.get('is_implemented', type=bool)
    
    query = ProcessOptimizationLog.query
    
    if process_type:
        query = query.filter_by(process_type=process_type)
    if optimization_type:
        query = query.filter_by(optimization_type=optimization_type)
    if is_implemented is not None:
        query = query.filter_by(is_implemented=is_implemented)
    
    pagination = query.order_by(
        ProcessOptimizationLog.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    logs = [{
        'id': l.id,
        'log_no': l.log_no,
        'process_type': l.process_type,
        'workflow_id': l.workflow_id,
        'optimization_type': l.optimization_type,
        'optimization_reason': l.optimization_reason,
        'before_config': l.get_before_config(),
        'after_config': l.get_after_config(),
        'expected_improvement': l.get_expected_improvement(),
        'actual_improvement': l.get_actual_improvement(),
        'is_implemented': l.is_implemented,
        'implemented_by': l.implemented_by,
        'implemented_at': l.implemented_at.isoformat() if l.implemented_at else None,
        'created_at': l.created_at.isoformat()
    } for l in pagination.items]
    
    return jsonify({
        'logs': logs,
        'total': pagination.total,
        'pages': pagination.pages
    })

@api.route('/analytics/process/summary', methods=['GET'])
@login_required
def get_process_summary():
    days = request.args.get('days', 30, type=int)
    start_date = datetime.now() - timedelta(days=days)
    
    instance_query = WorkflowInstance.query.filter(
        WorkflowInstance.created_at >= start_date
    )
    
    total_instances = instance_query.count()
    completed_instances = instance_query.filter_by(status='completed').count()
    rejected_instances = instance_query.filter_by(status='rejected').count()
    pending_instances = instance_query.filter_by(status='pending').count()
    
    task_query = WorkflowTask.query.filter(
        WorkflowTask.created_at >= start_date
    )
    
    total_tasks = task_query.count()
    pending_tasks = task_query.filter_by(status='pending').count()
    overdue_tasks = sum(1 for t in task_query.all() if t.is_overdue())
    
    workflows = WorkflowDefinition.query.filter_by(is_active=True).all()
    
    return jsonify({
        'period_days': days,
        'summary': {
            'total_instances': total_instances,
            'completed_instances': completed_instances,
            'rejected_instances': rejected_instances,
            'pending_instances': pending_instances,
            'total_tasks': total_tasks,
            'pending_tasks': pending_tasks,
            'overdue_tasks': overdue_tasks,
            'active_workflows': len(workflows)
        },
        'workflows': [{
            'id': w.id,
            'name': w.name,
            'process_type': w.process_type,
            'version': w.version,
            'is_default': w.is_default
        } for w in workflows]
    })

@api.route('/analytics/node/performance', methods=['GET'])
@login_required
def get_node_performance():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    workflow_id = request.args.get('workflow_id', type=int)
    is_bottleneck = request.args.get('is_bottleneck', type=bool)
    
    query = NodePerformance.query
    
    if workflow_id:
        query = query.filter_by(workflow_id=workflow_id)
    if is_bottleneck is not None:
        query = query.filter_by(is_bottleneck=is_bottleneck)
    
    pagination = query.order_by(
        NodePerformance.avg_processing_hours.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    performances = [{
        'id': p.id,
        'workflow_id': p.workflow_id,
        'node_id': p.node_id,
        'node_name': p.node_name,
        'node_type': p.node_type,
        'period': {
            'start': p.period_start.isoformat() if p.period_start else None,
            'end': p.period_end.isoformat() if p.period_end else None
        },
        'task_stats': {
            'total_tasks': p.total_tasks,
            'completed_tasks': p.completed_tasks,
            'rejected_tasks': p.rejected_tasks,
            'auto_approve_count': p.auto_approve_count,
            'delegate_count': p.delegate_count
        },
        'performance_metrics': {
            'avg_processing_hours': p.avg_processing_hours,
            'median_processing_hours': p.median_processing_hours,
            'p95_processing_hours': p.p95_processing_hours,
            'p99_processing_hours': p.p99_processing_hours,
            'avg_approvers_count': p.avg_approvers_count
        },
        'bottleneck_info': {
            'is_bottleneck': p.is_bottleneck,
            'bottleneck_severity': p.bottleneck_severity,
            'efficiency_score': p.efficiency_score,
            'improvement_suggestions': p.get_improvement_suggestions()
        }
    } for p in pagination.items]
    
    return jsonify({
        'performances': performances,
        'total': pagination.total,
        'pages': pagination.pages
    })
