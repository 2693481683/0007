from app import db
from app.models import (
    ApprovalRule, ApprovalMatrix, RiskAssessmentRule, RiskAssessment,
    ApprovalDelegation, TemporaryPermission, User, Department
)
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
import json

class RuleEngine:
    @staticmethod
    def evaluate_rules(
        rules: List,
        context: Dict,
        amount: float = None,
        risk_score: int = None,
        vehicle_type: str = None,
        department_id: int = None
    ) -> List:
        matched_rules = []
        
        for rule in rules:
            if rule.matches(
                amount=amount,
                risk_score=risk_score,
                vehicle_type=vehicle_type,
                department_id=department_id,
                context=context
            ):
                matched_rules.append(rule)
        
        matched_rules.sort(key=lambda r: r.priority, reverse=True)
        
        return matched_rules

class ApprovalRuleEngine:
    @staticmethod
    def determine_approval_level(
        process_type: str,
        amount: float,
        department_id: int = None,
        vehicle_type: str = None,
        context: Dict = None
    ) -> Dict:
        
        rules = ApprovalRule.query.filter_by(
            process_type=process_type,
            is_active=True
        ).order_by(ApprovalRule.priority.desc()).all()
        
        matched_rules = RuleEngine.evaluate_rules(
            rules=rules,
            context=context,
            amount=amount,
            department_id=department_id,
            vehicle_type=vehicle_type
        )
        
        if matched_rules:
            rule = matched_rules[0]
            return {
                'approval_level': rule.approval_level,
                'auto_approve': rule.auto_approve,
                'require_additional_approval': rule.require_additional_approval,
                'approver_roles': rule.get_approver_roles(),
                'specific_approvers': rule.get_specific_approvers(),
                'matched_rule': rule.rule_code
            }
        
        matrix = ApprovalMatrix.query.filter_by(
            process_type=process_type,
            is_active=True
        ).first()
        
        if matrix:
            return {
                'approval_levels': matrix.get_approval_levels(amount),
                'auto_approve': matrix.should_auto_approve(amount),
                'matched_matrix': matrix.matrix_name
            }
        
        return {
            'approval_level': 1,
            'auto_approve': False,
            'approver_roles': ['manager'],
            'matched_rule': 'default'
        }
    
    @staticmethod
    def get_approvers_for_level(
        approval_level: int,
        department_id: int = None,
        process_type: str = None
    ) -> List[User]:
        approvers = []
        
        dept = None
        if department_id:
            dept = Department.query.get(department_id)
        
        if approval_level == 1:
            if dept and dept.manager_id:
                manager = User.query.get(dept.manager_id)
                if manager and manager.is_active:
                    approvers.append(manager)
            
            if not approvers:
                approvers = User.query.filter_by(
                    role='manager',
                    is_active=True
                ).all()
        
        elif approval_level >= 2:
            if dept and dept.parent:
                parent_dept = dept.parent
                if parent_dept.manager_id:
                    manager = User.query.get(parent_dept.manager_id)
                    if manager and manager.is_active:
                        approvers.append(manager)
            
            if not approvers:
                approvers = User.query.filter_by(
                    role='admin',
                    is_active=True
                ).all()
        
        return approvers
    
    @staticmethod
    def check_delegation(
        user_id: int,
        process_type: str = None,
        approval_level: int = None
    ) -> Optional[User]:
        delegations = ApprovalDelegation.query.filter_by(
            delegator_id=user_id,
            is_active=True,
            is_revoked=False
        ).all()
        
        for delegation in delegations:
            if delegation.is_valid(process_type=process_type, approval_level=approval_level):
                return User.query.get(delegation.delegate_id)
        
        return None
    
    @staticmethod
    def check_temporary_permission(
        user_id: int,
        permission_type: str
    ) -> bool:
        permissions = TemporaryPermission.query.filter_by(
            user_id=user_id,
            permission_type=permission_type,
            is_active=True,
            is_revoked=False
        ).all()
        
        for perm in permissions:
            if perm.is_valid():
                return True
        
        return False

class RiskAssessmentEngine:
    @staticmethod
    def assess_risk(
        process_type: str,
        reference_type: str = None,
        reference_id: int = None,
        context: Dict = None
    ) -> RiskAssessment:
        
        rules = RiskAssessmentRule.query.filter_by(
            process_type=process_type,
            is_active=True
        ).order_by(RiskAssessmentRule.priority.desc()).all()
        
        total_score = 0
        max_score = 0
        applied_rules = []
        recommendations = []
        
        for rule in rules:
            max_score += rule.risk_score
            
            field_value = None
            if context and rule.field_name:
                field_value = context.get(rule.field_name)
            
            result = rule.evaluate(value=field_value, context=context)
            
            if result:
                total_score += result['risk_score']
                applied_rules.append(result)
                if result.get('recommendation'):
                    recommendations.append(result['recommendation'])
        
        if max_score > 0:
            score_percent = total_score / max_score
        else:
            score_percent = 0
        
        if score_percent >= 0.7:
            risk_level = 'high'
        elif score_percent >= 0.4:
            risk_level = 'medium'
        else:
            risk_level = 'low'
        
        assessment_no = f'RA-{datetime.now().strftime("%Y%m%d%H%M%S")}'
        
        assessment = RiskAssessment(
            assessment_no=assessment_no,
            process_type=process_type,
            reference_type=reference_type,
            reference_id=reference_id,
            total_risk_score=total_score,
            risk_level=risk_level
        )
        
        if context:
            assessment.set_assessment_data(context)
        
        assessment.set_rules_applied(applied_rules)
        assessment.set_recommendations(recommendations)
        
        db.session.add(assessment)
        db.session.commit()
        
        return assessment
    
    @staticmethod
    def get_risk_based_approval_config(risk_level: str) -> Dict:
        configs = {
            'low': {
                'approval_level': 1,
                'auto_approve_threshold': 10000,
                'timeout_hours': 48,
                'notification_channels': ['system', 'email']
            },
            'medium': {
                'approval_level': 2,
                'auto_approve_threshold': 5000,
                'timeout_hours': 24,
                'notification_channels': ['system', 'email', 'sms']
            },
            'high': {
                'approval_level': 3,
                'auto_approve_threshold': 0,
                'timeout_hours': 4,
                'notification_channels': ['system', 'email', 'sms', 'push']
            }
        }
        
        return configs.get(risk_level, configs['low'])
    
    @staticmethod
    def calculate_risk_score_from_factors(factors: Dict[str, float]) -> Tuple[float, str]:
        weights = {
            'amount_risk': 0.3,
            'timing_risk': 0.2,
            'complexity_risk': 0.2,
            'historical_risk': 0.15,
            'external_risk': 0.15
        }
        
        total_score = 0.0
        
        for factor, weight in weights.items():
            value = factors.get(factor, 0.5)
            total_score += value * weight
        
        if total_score >= 0.7:
            risk_level = 'high'
        elif total_score >= 0.4:
            risk_level = 'medium'
        else:
            risk_level = 'low'
        
        return total_score, risk_level
