from app import db
from app.models import (
    ProcessAnalytics, NodePerformance, ApproverPerformance,
    AIAssistedApproval, ApprovalPattern, ProcessOptimizationLog,
    WorkflowInstance, WorkflowTask, WorkflowHistory, WorkflowNode,
    User, WorkflowDefinition
)
from datetime import datetime, timedelta
from collections import Counter, defaultdict
from typing import Dict, List, Optional, Any, Tuple
import json
import statistics

class ProcessAnalyticsService:
    @staticmethod
    def analyze_process(
        process_type: str,
        start_date: datetime = None,
        end_date: datetime = None
    ) -> ProcessAnalytics:
        
        if not start_date:
            start_date = datetime.now() - timedelta(days=90)
        if not end_date:
            end_date = datetime.now()
        
        query = WorkflowInstance.query.filter(
            WorkflowInstance.process_type == process_type,
            WorkflowInstance.created_at >= start_date,
            WorkflowInstance.created_at <= end_date
        )
        
        instances = query.all()
        
        total_instances = len(instances)
        completed_instances = sum(1 for i in instances if i.status == 'completed')
        rejected_instances = sum(1 for i in instances if i.status == 'rejected')
        cancelled_instances = sum(1 for i in instances if i.status == 'cancelled')
        
        durations = []
        for i in instances:
            if i.started_at and i.completed_at:
                duration = (i.completed_at - i.started_at).total_seconds() / 3600
                durations.append(duration)
        
        avg_duration = statistics.mean(durations) if durations else 0
        median_duration = statistics.median(durations) if len(durations) > 1 else 0
        min_duration = min(durations) if durations else 0
        max_duration = max(durations) if durations else 0
        
        completion_rate = completed_instances / total_instances if total_instances > 0 else 0
        rejection_rate = rejected_instances / total_instances if total_instances > 0 else 0
        
        analysis_no = f'PA-{datetime.now().strftime("%Y%m%d%H%M%S")}'
        
        analysis = ProcessAnalytics(
            analysis_no=analysis_no,
            process_type=process_type,
            analysis_period_start=start_date,
            analysis_period_end=end_date,
            total_instances=total_instances,
            completed_instances=completed_instances,
            rejected_instances=rejected_instances,
            cancelled_instances=cancelled_instances,
            avg_duration_hours=avg_duration,
            median_duration_hours=median_duration,
            min_duration_hours=min_duration,
            max_duration_hours=max_duration,
            completion_rate=completion_rate,
            rejection_rate=rejection_rate
        )
        
        bottleneck_analysis = ProcessAnalyticsService._identify_bottlenecks(
            process_type, start_date, end_date
        )
        analysis.set_bottleneck_analysis(bottleneck_analysis)
        
        efficiency_scores = ProcessAnalyticsService._calculate_efficiency_scores(
            process_type, start_date, end_date
        )
        analysis.set_efficiency_scores(efficiency_scores)
        
        suggestions = ProcessAnalyticsService._generate_optimization_suggestions(
            bottleneck_analysis, efficiency_scores
        )
        analysis.set_optimization_suggestions(suggestions)
        
        db.session.add(analysis)
        db.session.commit()
        
        return analysis
    
    @staticmethod
    def _identify_bottlenecks(
        process_type: str,
        start_date: datetime,
        end_date: datetime
    ) -> Dict:
        
        workflow = WorkflowDefinition.query.filter_by(
            process_type=process_type,
            is_active=True
        ).first()
        
        if not workflow:
            return {}
        
        node_performances = defaultdict(lambda: {
            'total_tasks': 0,
            'completed_tasks': 0,
            'avg_duration': [],
            'pending_count': 0
        })
        
        for node in workflow.nodes:
            tasks = WorkflowTask.query.filter(
                WorkflowTask.node_id == node.id,
                WorkflowTask.created_at >= start_date,
                WorkflowTask.created_at <= end_date
            ).all()
            
            for task in tasks:
                np = node_performances[node.id]
                np['total_tasks'] += 1
                
                if task.status == 'completed':
                    np['completed_tasks'] += 1
                    if task.assigned_at and task.completed_at:
                        duration = (task.completed_at - task.assigned_at).total_seconds() / 3600
                        np['avg_duration'].append(duration)
                elif task.status == 'pending':
                    np['pending_count'] += 1
        
        bottlenecks = []
        
        for node_id, perf in node_performances.items():
            node = WorkflowNode.query.get(node_id)
            if not node:
                continue
            
            avg_duration = statistics.mean(perf['avg_duration']) if perf['avg_duration'] else 0
            
            is_bottleneck = False
            severity = 'low'
            
            if perf['pending_count'] > 5:
                is_bottleneck = True
                severity = 'high' if perf['pending_count'] > 10 else 'medium'
            elif avg_duration > 24:
                is_bottleneck = True
                severity = 'medium'
            elif perf['total_tasks'] > 0 and perf['completed_tasks'] / perf['total_tasks'] < 0.5:
                is_bottleneck = True
                severity = 'high'
            
            if is_bottleneck:
                bottlenecks.append({
                    'node_id': node_id,
                    'node_name': node.name,
                    'node_type': node.node_type,
                    'total_tasks': perf['total_tasks'],
                    'completed_tasks': perf['completed_tasks'],
                    'pending_count': perf['pending_count'],
                    'avg_duration_hours': avg_duration,
                    'severity': severity
                })
        
        bottlenecks.sort(key=lambda x: {
            'high': 3,
            'medium': 2,
            'low': 1
        }.get(x['severity'], 0), reverse=True)
        
        return {
            'bottlenecks': bottlenecks,
            'total_bottlenecks': len(bottlenecks),
            'critical_count': sum(1 for b in bottlenecks if b['severity'] == 'high'),
            'analysis_timestamp': datetime.now().isoformat()
        }
    
    @staticmethod
    def _calculate_efficiency_scores(
        process_type: str,
        start_date: datetime,
        end_date: datetime
    ) -> Dict:
        
        workflow = WorkflowDefinition.query.filter_by(
            process_type=process_type,
            is_active=True
        ).first()
        
        if not workflow:
            return {}
        
        node_scores = {}
        
        for node in workflow.nodes:
            tasks = WorkflowTask.query.filter(
                WorkflowTask.node_id == node.id,
                WorkflowTask.created_at >= start_date,
                WorkflowTask.created_at <= end_date
            ).all()
            
            if not tasks:
                continue
            
            total_tasks = len(tasks)
            completed_tasks = sum(1 for t in tasks if t.status == 'completed')
            
            durations = []
            for t in tasks:
                if t.assigned_at and t.completed_at:
                    durations.append((t.completed_at - t.assigned_at).total_seconds() / 3600)
            
            avg_duration = statistics.mean(durations) if durations else 0
            
            completion_rate = completed_tasks / total_tasks if total_tasks > 0 else 0
            
            efficiency_score = 0.5
            
            if completion_rate >= 0.9:
                efficiency_score += 0.3
            elif completion_rate >= 0.7:
                efficiency_score += 0.15
            
            if avg_duration <= 4:
                efficiency_score += 0.2
            elif avg_duration <= 8:
                efficiency_score += 0.1
            
            node_scores[node.id] = {
                'node_name': node.name,
                'node_type': node.node_type,
                'total_tasks': total_tasks,
                'completed_tasks': completed_tasks,
                'completion_rate': completion_rate,
                'avg_duration_hours': avg_duration,
                'efficiency_score': min(1.0, efficiency_score)
            }
        
        overall_efficiency = statistics.mean(
            [s['efficiency_score'] for s in node_scores.values()]
        ) if node_scores else 0
        
        return {
            'node_scores': node_scores,
            'overall_efficiency': overall_efficiency,
            'analysis_period': {
                'start': start_date.isoformat(),
                'end': end_date.isoformat()
            }
        }
    
    @staticmethod
    def _generate_optimization_suggestions(
        bottleneck_analysis: Dict,
        efficiency_scores: Dict
    ) -> List[Dict]:
        
        suggestions = []
        
        bottlenecks = bottleneck_analysis.get('bottlenecks', [])
        
        for bottleneck in bottlenecks:
            if bottleneck['severity'] == 'high':
                suggestions.append({
                    'priority': 'high',
                    'category': 'bottleneck',
                    'node_name': bottleneck['node_name'],
                    'suggestion': f'节点 "{bottleneck["node_name"]}" 存在严重瓶颈（待处理任务: {bottleneck["pending_count"]}）',
                    'recommendations': [
                        '增加审批人员',
                        '考虑自动审批规则',
                        '启用绿色通道'
                    ]
                })
            elif bottleneck['severity'] == 'medium':
                suggestions.append({
                    'priority': 'medium',
                    'category': 'bottleneck',
                    'node_name': bottleneck['node_name'],
                    'suggestion': f'节点 "{bottleneck["node_name"]}" 存在中度瓶颈',
                    'recommendations': [
                        '优化审批流程',
                        '考虑流程并行处理'
                    ]
                })
        
        overall_efficiency = efficiency_scores.get('overall_efficiency', 0)
        
        if overall_efficiency < 0.6:
            suggestions.append({
                'priority': 'high',
                'category': 'efficiency',
                'suggestion': '整体流程效率较低',
                'recommendations': [
                    '建议全面审查流程设计',
                    '考虑引入RPA自动化',
                    '优化审批层级'
                ]
            })
        elif overall_efficiency < 0.8:
            suggestions.append({
                'priority': 'medium',
                'category': 'efficiency',
                'suggestion': '流程效率有提升空间',
                'recommendations': [
                    '针对低效率节点进行优化',
                    '引入绩效监控'
                ]
            })
        
        return suggestions
    
    @staticmethod
    def analyze_approver_performance(
        user_id: int,
        start_date: datetime = None,
        end_date: datetime = None
    ) -> ApproverPerformance:
        
        if not start_date:
            start_date = datetime.now() - timedelta(days=90)
        if not end_date:
            end_date = datetime.now()
        
        tasks = WorkflowTask.query.filter(
            WorkflowTask.assignee_id == user_id,
            WorkflowTask.created_at >= start_date,
            WorkflowTask.created_at <= end_date
        ).all()
        
        total_tasks = len(tasks)
        completed_tasks = sum(1 for t in tasks if t.status == 'completed')
        approved_tasks = sum(1 for t in tasks if t.action == 'approve')
        rejected_tasks = sum(1 for t in tasks if t.action == 'reject')
        delegated_tasks = sum(1 for t in tasks if t.status == 'delegated')
        
        durations = []
        overdue_count = 0
        
        for t in tasks:
            if t.assigned_at and t.completed_at:
                duration = (t.completed_at - t.assigned_at).total_seconds() / 3600
                durations.append(duration)
            
            if t.is_overdue():
                overdue_count += 1
        
        avg_processing = statistics.mean(durations) if durations else 0
        median_processing = statistics.median(durations) if len(durations) > 1 else 0
        
        approval_rate = approved_tasks / completed_tasks if completed_tasks > 0 else 0
        rejection_rate = rejected_tasks / completed_tasks if completed_tasks > 0 else 0
        overdue_rate = overdue_count / total_tasks if total_tasks > 0 else 0
        
        efficiency_score = 1.0
        
        if avg_processing > 24:
            efficiency_score -= 0.3
        elif avg_processing > 8:
            efficiency_score -= 0.15
        
        if overdue_rate > 0.2:
            efficiency_score -= 0.2
        
        workload_score = min(1.0, total_tasks / 100)
        
        perf = ApproverPerformance(
            user_id=user_id,
            period_start=start_date,
            period_end=end_date,
            total_tasks=total_tasks,
            completed_tasks=completed_tasks,
            approved_tasks=approved_tasks,
            rejected_tasks=rejected_tasks,
            delegated_tasks=delegated_tasks,
            avg_processing_hours=avg_processing,
            median_processing_hours=median_processing,
            overdue_tasks=overdue_count,
            overdue_rate=overdue_rate,
            approval_rate=approval_rate,
            rejection_rate=rejection_rate,
            efficiency_score=max(0, efficiency_score),
            workload_score=workload_score
        )
        
        strengths = []
        improvements = []
        
        if approval_rate > 0.8:
            strengths.append('审批通过率较高，流程推进顺畅')
        
        if avg_processing < 8:
            strengths.append('处理速度快，响应及时')
        
        if overdue_rate < 0.1:
            strengths.append('极少逾期，按时完成率高')
        
        if avg_processing > 24:
            improvements.append('建议加快审批速度，平均处理时间较长')
        
        if overdue_rate > 0.2:
            improvements.append('逾期率较高，建议关注待处理任务')
        
        if rejection_rate > 0.3:
            improvements.append('拒绝率较高，建议加强前期指导')
        
        perf.set_strengths(strengths)
        perf.set_improvement_areas(improvements)
        
        db.session.add(perf)
        db.session.commit()
        
        return perf

class AIApprovalService:
    @staticmethod
    def generate_recommendation(
        workflow_instance_id: int,
        workflow_task_id: int = None
    ) -> AIAssistedApproval:
        
        instance = WorkflowInstance.query.get(workflow_instance_id)
        if not instance:
            raise ValueError(f"Workflow instance not found: {workflow_instance_id}")
        
        context = instance.get_context()
        amount = context.get('amount', 0)
        department_id = instance.department_id
        
        similar_cases = AIApprovalService._find_similar_cases(
            process_type=instance.process_type,
            amount=amount,
            department_id=department_id,
            limit=10
        )
        
        similar_count = len(similar_cases)
        
        if similar_count > 0:
            approved_count = sum(1 for c in similar_cases if c.get('action') == 'approve')
            similarity_score = approved_count / similar_count
            
            if similarity_score >= 0.8:
                recommended_action = 'approve'
                confidence = 0.7 + similarity_score * 0.2
            elif similarity_score <= 0.2:
                recommended_action = 'reject'
                confidence = 0.8 - similarity_score * 0.2
            else:
                recommended_action = 'review'
                confidence = 0.5
        else:
            from app.services import ApprovalRuleEngine
            
            approval_config = ApprovalRuleEngine.determine_approval_level(
                process_type=instance.process_type,
                amount=amount,
                department_id=department_id,
                context=context
            )
            
            if approval_config.get('auto_approve'):
                recommended_action = 'approve'
                confidence = 0.8
            else:
                recommended_action = 'review'
                confidence = 0.5
        
        key_factors = AIApprovalService._identify_key_factors(context, amount)
        
        risk_assessment = AIApprovalService._assess_risk(context, amount)
        
        rec_no = f'AI-{datetime.now().strftime("%Y%m%d%H%M%S")}'
        
        recommendation = AIAssistedApproval(
            recommendation_no=rec_no,
            workflow_instance_id=workflow_instance_id,
            workflow_task_id=workflow_task_id,
            reference_type=instance.reference_type,
            reference_id=instance.reference_id,
            approver_id=instance.initiator_id,
            recommended_action=recommended_action,
            recommendation_confidence=confidence,
            similarity_score=similarity_score if similar_count > 0 else None,
            similar_history_count=similar_count,
            reasoning=AIApprovalService._generate_reasoning(
                recommended_action, confidence, similar_cases
            )
        )
        
        recommendation.set_key_factors(key_factors)
        recommendation.set_risk_assessment(risk_assessment)
        recommendation.set_similar_cases(similar_cases)
        
        db.session.add(recommendation)
        db.session.commit()
        
        return recommendation
    
    @staticmethod
    def _find_similar_cases(
        process_type: str,
        amount: float,
        department_id: int = None,
        limit: int = 10
    ) -> List[Dict]:
        
        thirty_days_ago = datetime.now() - timedelta(days=30)
        
        similar_histories = WorkflowHistory.query.filter(
            WorkflowHistory.action.in_(['approve', 'reject']),
            WorkflowHistory.created_at >= thirty_days_ago
        ).order_by(WorkflowHistory.created_at.desc()).limit(limit).all()
        
        similar_cases = []
        
        for history in similar_histories:
            instance = WorkflowInstance.query.get(history.instance_id)
            if not instance:
                continue
            
            if instance.process_type != process_type:
                continue
            
            context = instance.get_context()
            instance_amount = context.get('amount', 0)
            
            amount_similarity = 1 - abs(instance_amount - amount) / max(amount, instance_amount, 1)
            
            dept_match = (not department_id) or (instance.department_id == department_id)
            
            if amount_similarity > 0.5 or dept_match:
                similar_cases.append({
                    'instance_id': instance.id,
                    'instance_no': instance.instance_no,
                    'amount': instance_amount,
                    'action': history.action,
                    'actor_name': history.actor_name,
                    'comment': history.comment,
                    'created_at': history.created_at.isoformat(),
                    'similarity_score': amount_similarity
                })
        
        return similar_cases
    
    @staticmethod
    def _identify_key_factors(context: Dict, amount: float) -> List[Dict]:
        factors = []
        
        if amount > 100000:
            factors.append({
                'factor': '金额较大',
                'value': f'¥ {amount:,.2f}',
                'impact': 'high',
                'description': '大额支出需要重点关注'
            })
        elif amount > 10000:
            factors.append({
                'factor': '中等金额',
                'value': f'¥ {amount:,.2f}',
                'impact': 'medium',
                'description': '标准审批流程'
            })
        else:
            factors.append({
                'factor': '小额支出',
                'value': f'¥ {amount:,.2f}',
                'impact': 'low',
                'description': '考虑自动审批'
            })
        
        urgency = context.get('urgency', 'normal')
        if urgency == 'high':
            factors.append({
                'factor': '紧急程度',
                'value': '高',
                'impact': 'high',
                'description': '可能需要绿色通道处理'
            })
        
        is_new_supplier = context.get('is_new_supplier', False)
        if is_new_supplier:
            factors.append({
                'factor': '新供应商',
                'value': '是',
                'impact': 'medium',
                'description': '建议核实供应商资质'
            })
        
        return factors
    
    @staticmethod
    def _assess_risk(context: Dict, amount: float) -> Dict:
        risk_score = 0
        risk_level = 'low'
        
        if amount > 500000:
            risk_score += 40
        elif amount > 100000:
            risk_score += 20
        elif amount > 10000:
            risk_score += 10
        
        is_new_supplier = context.get('is_new_supplier', False)
        if is_new_supplier:
            risk_score += 20
        
        urgency = context.get('urgency', 'normal')
        if urgency == 'high':
            risk_score += 15
        
        has_historical_issues = context.get('has_historical_issues', False)
        if has_historical_issues:
            risk_score += 25
        
        if risk_score >= 60:
            risk_level = 'high'
        elif risk_score >= 30:
            risk_level = 'medium'
        
        return {
            'risk_score': risk_score,
            'risk_level': risk_level,
            'factors': [
                '金额因素' if amount > 10000 else None,
                '新供应商' if is_new_supplier else None,
                '紧急需求' if urgency == 'high' else None
            ]
        }
    
    @staticmethod
    def _generate_reasoning(
        action: str,
        confidence: float,
        similar_cases: List[Dict]
    ) -> str:
        
        reasoning_parts = []
        
        if action == 'approve':
            reasoning_parts.append('基于历史数据分析，建议批准此申请。')
        elif action == 'reject':
            reasoning_parts.append('基于历史数据分析，建议拒绝此申请。')
        else:
            reasoning_parts.append('建议人工审核此申请。')
        
        if similar_cases:
            approved = sum(1 for c in similar_cases if c.get('action') == 'approve')
            total = len(similar_cases)
            reasoning_parts.append(f'找到 {total} 个类似案例，其中 {approved} 个被批准。')
        
        reasoning_parts.append(f'推荐置信度: {confidence*100:.0f}%')
        
        return ' '.join(reasoning_parts)
    
    @staticmethod
    def record_feedback(
        recommendation_id: int,
        human_action: str,
        is_accepted: bool = None
    ) -> AIAssistedApproval:
        
        recommendation = AIAssistedApproval.query.get(recommendation_id)
        if not recommendation:
            raise ValueError(f"Recommendation not found: {recommendation_id}")
        
        recommendation.human_action = human_action
        recommendation.is_accepted = is_accepted
        recommendation.action_taken_at = datetime.now()
        
        db.session.commit()
        
        pattern = ApprovalPattern.query.filter_by(
            process_type=recommendation.instance.process_type if recommendation.instance else None,
            is_automated=False
        ).first()
        
        if pattern:
            pattern.frequency += 1
            pattern.last_observed_at = datetime.now()
        
        return recommendation
