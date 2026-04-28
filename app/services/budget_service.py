from app import db
from app.models import (
    BudgetDimension, BudgetDimensionValue, MultiDimBudget, BudgetAdjustmentDetail,
    FlexBudgetPool, PoolAllocation, BudgetAlert, BudgetDashboardSnapshot,
    SupplierOption, CostAlternative, Budget, Department, User
)
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
import json

class MultiDimBudgetService:
    @staticmethod
    def create_budget(
        fiscal_year: int,
        initial_amount: float,
        department_id: int = None,
        vehicle_type: str = None,
        usage_type: str = None,
        budget_category: str = None,
        dimensions: Dict[int, int] = None,
        description: str = None
    ) -> MultiDimBudget:
        
        budget_no = f'MDB-{fiscal_year}-{datetime.now().strftime("%m%d%H%M%S")}'
        
        budget = MultiDimBudget(
            budget_no=budget_no,
            fiscal_year=fiscal_year,
            department_id=department_id,
            vehicle_type=vehicle_type,
            usage_type=usage_type,
            budget_category=budget_category,
            initial_amount=initial_amount,
            description=description,
            status='active'
        )
        
        if dimensions:
            for dim_idx, dim_value_id in dimensions.items():
                if dim_idx == 1:
                    budget.dimension1_id = dim_value_id
                elif dim_idx == 2:
                    budget.dimension2_id = dim_value_id
                elif dim_idx == 3:
                    budget.dimension3_id = dim_value_id
                elif dim_idx == 4:
                    budget.dimension4_id = dim_value_id
                elif dim_idx == 5:
                    budget.dimension5_id = dim_value_id
        
        db.session.add(budget)
        db.session.commit()
        
        return budget
    
    @staticmethod
    def check_budget_availability(
        amount: float,
        department_id: int = None,
        budget_category: str = None,
        vehicle_type: str = None,
        fiscal_year: int = None
    ) -> Dict:
        
        if not fiscal_year:
            fiscal_year = datetime.now().year
        
        query = MultiDimBudget.query.filter_by(
            fiscal_year=fiscal_year,
            status='active'
        )
        
        if department_id:
            query = query.filter_by(department_id=department_id)
        if budget_category:
            query = query.filter_by(budget_category=budget_category)
        if vehicle_type:
            query = query.filter_by(vehicle_type=vehicle_type)
        
        budgets = query.all()
        
        total_available = 0
        total_allocated = 0
        total_used = 0
        
        for budget in budgets:
            total_available += budget.total_available
            total_allocated += budget.total_allocated
            total_used += budget.actual_amount
        
        sufficient = total_available >= amount
        deficit = max(0, amount - total_available)
        
        utilization_rate = total_used / total_allocated if total_allocated > 0 else 0
        
        return {
            'sufficient': sufficient,
            'available_amount': total_available,
            'allocated_amount': total_allocated,
            'used_amount': total_used,
            'requested_amount': amount,
            'deficit': deficit,
            'utilization_rate': utilization_rate,
            'needs_warning': utilization_rate >= 0.9,
            'needs_approval': utilization_rate >= 0.8 or deficit > 0
        }
    
    @staticmethod
    def consume_budget(
        amount: float,
        department_id: int = None,
        budget_category: str = None,
        reference_type: str = None,
        reference_id: int = None,
        description: str = None
    ) -> Tuple[bool, str]:
        
        fiscal_year = datetime.now().year
        
        check_result = MultiDimBudgetService.check_budget_availability(
            amount=amount,
            department_id=department_id,
            budget_category=budget_category,
            fiscal_year=fiscal_year
        )
        
        if not check_result['sufficient']:
            return False, f'预算不足。可用: {check_result["available_amount"]}, 申请: {amount}'
        
        query = MultiDimBudget.query.filter_by(
            fiscal_year=fiscal_year,
            status='active'
        )
        
        if department_id:
            query = query.filter_by(department_id=department_id)
        if budget_category:
            query = query.filter_by(budget_category=budget_category)
        
        budgets = query.order_by(MultiDimBudget.utilization_rate).all()
        
        remaining = amount
        
        for budget in budgets:
            if remaining <= 0:
                break
            
            available = budget.total_available
            
            if available <= 0:
                continue
            
            consume_amount = min(available, remaining)
            
            budget.actual_amount += consume_amount
            remaining -= consume_amount
            
            adjustment = BudgetAdjustmentDetail(
                adjustment_no=f'ADJ-{datetime.now().strftime("%Y%m%d%H%M%S")}',
                budget_id=budget.id,
                adjustment_type='consume',
                amount=consume_amount,
                reason=description or '消费扣减',
                status='completed'
            )
            db.session.add(adjustment)
        
        if remaining > 0:
            db.session.rollback()
            return False, '预算扣减失败'
        
        MultiDimBudgetService.check_and_create_alert(department_id, budget_category)
        
        db.session.commit()
        
        return True, '预算扣减成功'
    
    @staticmethod
    def rollback_budget_consumption(
        amount: float,
        department_id: int = None,
        budget_category: str = None,
        reference_type: str = None,
        reference_id: int = None
    ) -> Tuple[bool, str]:
        
        fiscal_year = datetime.now().year
        
        query = MultiDimBudget.query.filter_by(
            fiscal_year=fiscal_year,
            status='active'
        )
        
        if department_id:
            query = query.filter_by(department_id=department_id)
        if budget_category:
            query = query.filter_by(budget_category=budget_category)
        
        budgets = query.order_by(MultiDimBudget.utilization_rate.desc()).all()
        
        remaining = amount
        
        for budget in budgets:
            if remaining <= 0:
                break
            
            if budget.actual_amount <= 0:
                continue
            
            rollback_amount = min(budget.actual_amount, remaining)
            
            budget.actual_amount -= rollback_amount
            remaining -= rollback_amount
            
            adjustment = BudgetAdjustmentDetail(
                adjustment_no=f'ADJ-R-{datetime.now().strftime("%Y%m%d%H%M%S")}',
                budget_id=budget.id,
                adjustment_type='rollback',
                amount=rollback_amount,
                reason='回滚操作',
                status='completed'
            )
            db.session.add(adjustment)
        
        db.session.commit()
        
        return True, '预算回滚成功'

class FlexBudgetPoolService:
    @staticmethod
    def create_pool(
        fiscal_year: int,
        total_amount: float,
        department_id: int = None,
        budget_category: str = None,
        max_single_allocation: float = None,
        approval_threshold: float = None,
        description: str = None
    ) -> FlexBudgetPool:
        
        pool_no = f'FBP-{fiscal_year}-{datetime.now().strftime("%m%d%H%M%S")}'
        
        pool = FlexBudgetPool(
            pool_no=pool_no,
            pool_name=f'{fiscal_year}年度弹性预算池',
            fiscal_year=fiscal_year,
            department_id=department_id,
            budget_category=budget_category,
            total_amount=total_amount,
            max_single_allocation=max_single_allocation,
            approval_threshold=approval_threshold,
            description=description,
            status='active'
        )
        
        db.session.add(pool)
        db.session.commit()
        
        return pool
    
    @staticmethod
    def request_allocation(
        pool_id: int,
        target_budget_id: int,
        amount: float,
        reason: str,
        emergency_level: str = 'normal',
        requester_id: int = None
    ) -> Dict:
        
        pool = FlexBudgetPool.query.get(pool_id)
        if not pool:
            return {'success': False, 'message': '预算池不存在'}
        
        if not pool.can_allocate(amount):
            return {
                'success': False,
                'message': f'无法分配该金额。可用: {pool.available_amount}, 单笔最大: {pool.max_single_allocation}',
                'available_amount': pool.available_amount
            }
        
        needs_approval = pool.needs_approval(amount)
        
        allocation_no = f'PA-{datetime.now().strftime("%Y%m%d%H%M%S")}'
        
        allocation = PoolAllocation(
            allocation_no=allocation_no,
            pool_id=pool_id,
            target_budget_id=target_budget_id,
            amount=amount,
            reason=reason,
            emergency_level=emergency_level,
            status='pending' if needs_approval else 'approved'
        )
        
        pool.reserved_amount += amount
        
        if not needs_approval:
            allocation.status = 'approved'
            pool.used_amount += amount
            pool.reserved_amount -= amount
            
            target_budget = MultiDimBudget.query.get(target_budget_id)
            if target_budget:
                target_budget.adjusted_amount += amount
        
        db.session.add(allocation)
        db.session.commit()
        
        return {
            'success': True,
            'allocation_no': allocation_no,
            'needs_approval': needs_approval,
            'status': allocation.status
        }
    
    @staticmethod
    def approve_allocation(
        allocation_id: int,
        approver_id: int,
        is_approved: bool,
        comment: str = None
    ) -> Dict:
        
        allocation = PoolAllocation.query.get(allocation_id)
        if not allocation:
            return {'success': False, 'message': '分配记录不存在'}
        
        if allocation.status != 'pending':
            return {'success': False, 'message': '该分配已处理'}
        
        pool = FlexBudgetPool.query.get(allocation.pool_id)
        if not pool:
            return {'success': False, 'message': '预算池不存在'}
        
        if is_approved:
            allocation.status = 'approved'
            allocation.approver_id = approver_id
            allocation.approval_comment = comment
            allocation.approved_at = datetime.now()
            
            pool.used_amount += allocation.amount
            pool.reserved_amount -= allocation.amount
            
            target_budget = MultiDimBudget.query.get(allocation.target_budget_id)
            if target_budget:
                target_budget.adjusted_amount += allocation.amount
        else:
            allocation.status = 'rejected'
            allocation.approver_id = approver_id
            allocation.approval_comment = comment
            
            pool.reserved_amount -= allocation.amount
        
        db.session.commit()
        
        return {
            'success': True,
            'status': allocation.status
        }

class BudgetAlertService:
    @staticmethod
    def check_and_create_alert(
        department_id: int = None,
        budget_category: str = None,
        fiscal_year: int = None
    ):
        
        if not fiscal_year:
            fiscal_year = datetime.now().year
        
        query = MultiDimBudget.query.filter_by(
            fiscal_year=fiscal_year,
            status='active'
        )
        
        if department_id:
            query = query.filter_by(department_id=department_id)
        if budget_category:
            query = query.filter_by(budget_category=budget_category)
        
        budgets = query.all()
        
        for budget in budgets:
            utilization = budget.utilization_rate
            
            existing_alert = BudgetAlert.query.filter_by(
                budget_id=budget.id,
                is_resolved=False
            ).first()
            
            if existing_alert:
                existing_alert.current_percent = utilization * 100
                db.session.commit()
                continue
            
            alert_level = None
            threshold = None
            projected_overage = 0
            
            if utilization >= 0.95:
                alert_level = 'critical'
                threshold = 0.95
                projected_overage = budget.actual_amount + budget.committed_amount - budget.total_allocated
            elif utilization >= 0.9:
                alert_level = 'warning'
                threshold = 0.9
            
            if alert_level:
                alert_no = f'BA-{datetime.now().strftime("%Y%m%d%H%M%S")}'
                
                alert = BudgetAlert(
                    alert_no=alert_no,
                    budget_id=budget.id,
                    alert_type='utilization',
                    alert_level=alert_level,
                    threshold_percent=threshold * 100,
                    current_percent=utilization * 100,
                    amount=budget.actual_amount + budget.committed_amount,
                    projected_overage=max(0, projected_overage),
                    message=f'预算使用率已达到 {utilization*100:.1f}%'
                )
                
                recommendations = BudgetAlertService._generate_recommendations(budget, alert_level)
                alert.set_recommendations_list(recommendations)
                
                db.session.add(alert)
        
        db.session.commit()
    
    @staticmethod
    def _generate_recommendations(budget: MultiDimBudget, alert_level: str) -> List[Dict]:
        recommendations = []
        
        if budget.department_id:
            alternatives = SupplierOption.query.filter_by(
                is_active=True,
                is_preferred=True
            ).limit(5).all()
            
            if alternatives:
                recommendations.append({
                    'type': 'supplier_alternative',
                    'title': '考虑替代供应商',
                    'description': f'建议评估 {len(alternatives)} 家优选供应商以降低成本',
                    'actionable': True
                })
        
        recommendations.append({
            'type': 'budget_review',
            'title': '预算执行回顾',
            'description': '建议回顾本部门预算执行情况，分析超支原因',
            'actionable': True
        })
        
        if alert_level == 'critical':
            recommendations.append({
                'type': 'pool_allocation',
                'title': '申请弹性预算池',
                'description': '可申请弹性预算池资金以缓解当前压力',
                'actionable': True
            })
        
        return recommendations
    
    @staticmethod
    def generate_dashboard_snapshot(
        fiscal_year: int = None,
        department_id: int = None
    ) -> BudgetDashboardSnapshot:
        
        if not fiscal_year:
            fiscal_year = datetime.now().year
        
        budget_query = MultiDimBudget.query.filter_by(
            fiscal_year=fiscal_year,
            status='active'
        )
        
        if department_id:
            budget_query = budget_query.filter_by(department_id=department_id)
        
        budgets = budget_query.all()
        
        total_budget = sum(b.total_allocated for b in budgets)
        total_used = sum(b.actual_amount for b in budgets)
        total_available = sum(b.total_available for b in budgets)
        
        pool_query = FlexBudgetPool.query.filter_by(
            fiscal_year=fiscal_year,
            status='active'
        )
        
        if department_id:
            pool_query = pool_query.filter_by(department_id=department_id)
        
        pools = pool_query.all()
        
        pool_total = sum(p.total_amount for p in pools)
        pool_used = sum(p.used_amount for p in pools)
        pool_available = sum(p.available_amount for p in pools)
        
        alert_query = BudgetAlert.query.filter_by(is_resolved=False)
        
        critical_alerts = alert_query.filter_by(alert_level='critical').count()
        warning_alerts = alert_query.filter_by(alert_level='warning').count()
        total_alerts = critical_alerts + warning_alerts
        
        utilization_rate = total_used / total_budget if total_budget > 0 else 0
        
        snapshot_no = f'BDS-{fiscal_year}-{datetime.now().strftime("%m%d%H%M%S")}'
        
        snapshot = BudgetDashboardSnapshot(
            snapshot_no=snapshot_no,
            fiscal_year=fiscal_year,
            department_id=department_id,
            total_budget=total_budget,
            total_used=total_used,
            total_available=total_available,
            pool_total=pool_total,
            pool_used=pool_used,
            pool_available=pool_available,
            alerts_count=total_alerts,
            critical_alerts_count=critical_alerts,
            warning_alerts_count=warning_alerts,
            utilization_rate=utilization_rate
        )
        
        summary_data = {
            'budget_breakdown': [
                {'category': '已使用', 'amount': total_used, 'percent': (total_used/total_budget*100) if total_budget>0 else 0},
                {'category': '已预留', 'amount': sum(b.committed_amount for b in budgets), 'percent': (sum(b.committed_amount for b in budgets)/total_budget*100) if total_budget>0 else 0},
                {'category': '可用', 'amount': total_available, 'percent': (total_available/total_budget*100) if total_budget>0 else 0}
            ],
            'pool_status': {
                'total': pool_total,
                'used': pool_used,
                'available': pool_available
            }
        }
        snapshot.set_snapshot_data(summary_data)
        
        db.session.add(snapshot)
        db.session.commit()
        
        return snapshot

class CostAlternativeService:
    @staticmethod
    def find_alternatives(
        original_supplier_id: int,
        request_type: str,
        amount: float
    ) -> List[CostAlternative]:
        
        original = SupplierOption.query.get(original_supplier_id)
        
        alternatives = []
        
        if original:
            similar_suppliers = SupplierOption.query.filter(
                SupplierOption.id != original_supplier_id,
                SupplierOption.category == original.category,
                SupplierOption.is_active == True
            ).order_by(SupplierOption.rating.desc()).limit(5).all()
            
            for supplier in similar_suppliers:
                alt_no = f'CA-{datetime.now().strftime("%Y%m%d%H%M%S")}-{supplier.id}'
                
                pricing_data = supplier.get_pricing_data()
                estimated_cost = pricing_data.get('estimated_cost', amount * 0.9)
                
                alternative = CostAlternative(
                    alternative_no=alt_no,
                    original_request_type=request_type,
                    original_supplier_id=original_supplier_id,
                    alternative_supplier_id=supplier.id,
                    original_cost=amount,
                    alternative_cost=estimated_cost
                )
                
                alternative.calculate_savings()
                
                if supplier.rating >= original.rating:
                    alternative.is_recommended = alternative.savings_amount > 0
                
                if supplier.is_preferred and not original.is_preferred:
                    alternative.is_recommended = True
                
                alternatives.append(alternative)
                db.session.add(alternative)
            
            db.session.commit()
        
        return alternatives
