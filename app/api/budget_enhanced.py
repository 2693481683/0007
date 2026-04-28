from flask import jsonify, request
from flask_login import login_required, current_user
from app import db
from app.api import api
from app.services import MultiDimBudgetService, FlexBudgetPoolService, BudgetAlertService, CostAlternativeService
from app.models import (
    MultiDimBudget, BudgetAdjustmentDetail, FlexBudgetPool, PoolAllocation,
    BudgetAlert, BudgetDashboardSnapshot, SupplierOption, CostAlternative,
    BudgetDimension, BudgetDimensionValue
)
from datetime import datetime
import json

@api.route('/budget/dimensions', methods=['GET'])
@login_required
def get_budget_dimensions():
    is_active = request.args.get('is_active', 'true').lower() == 'true'
    
    query = BudgetDimension.query
    if is_active:
        query = query.filter_by(is_active=is_active)
    
    dimensions = query.all()
    
    return jsonify({
        'dimensions': [{
            'id': d.id,
            'dimension_name': d.dimension_name,
            'dimension_code': d.dimension_code,
            'description': d.description,
            'value_count': d.values.count()
        } for d in dimensions]
    })

@api.route('/budget/dimensions/<int:dimension_id>/values', methods=['GET'])
@login_required
def get_dimension_values(dimension_id):
    dimension = BudgetDimension.query.get_or_404(dimension_id)
    
    values = dimension.values.filter_by(is_active=True).order_by(
        BudgetDimensionValue.order_index
    ).all()
    
    return jsonify({
        'dimension': {
            'id': dimension.id,
            'name': dimension.dimension_name,
            'code': dimension.dimension_code
        },
        'values': [{
            'id': v.id,
            'value_code': v.value_code,
            'value_name': v.value_name,
            'parent_id': v.parent_id,
            'order_index': v.order_index
        } for v in values]
    })

@api.route('/budget/multi-dim', methods=['GET'])
@login_required
def get_multi_dim_budgets():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    fiscal_year = request.args.get('fiscal_year', type=int)
    department_id = request.args.get('department_id', type=int)
    budget_category = request.args.get('budget_category')
    status = request.args.get('status')
    
    query = MultiDimBudget.query
    
    if fiscal_year:
        query = query.filter_by(fiscal_year=fiscal_year)
    if department_id:
        query = query.filter_by(department_id=department_id)
    if budget_category:
        query = query.filter_by(budget_category=budget_category)
    if status:
        query = query.filter_by(status=status)
    
    pagination = query.order_by(
        MultiDimBudget.fiscal_year.desc(),
        MultiDimBudget.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    budgets = [{
        'id': b.id,
        'budget_no': b.budget_no,
        'fiscal_year': b.fiscal_year,
        'department_id': b.department_id,
        'vehicle_type': b.vehicle_type,
        'usage_type': b.usage_type,
        'budget_category': b.budget_category,
        'initial_amount': b.initial_amount,
        'adjusted_amount': b.adjusted_amount,
        'committed_amount': b.committed_amount,
        'actual_amount': b.actual_amount,
        'reserved_amount': b.reserved_amount,
        'total_available': b.total_available,
        'total_allocated': b.total_allocated,
        'utilization_rate': b.utilization_rate * 100,
        'status': b.status,
        'dimensions': b.get_dimension_values()
    } for b in pagination.items]
    
    return jsonify({
        'budgets': budgets,
        'total': pagination.total,
        'pages': pagination.pages
    })

@api.route('/budget/multi-dim', methods=['POST'])
@login_required
def create_multi_dim_budget():
    data = request.get_json()
    
    budget = MultiDimBudgetService.create_budget(
        fiscal_year=data.get('fiscal_year', datetime.now().year),
        initial_amount=data.get('initial_amount', 0),
        department_id=data.get('department_id'),
        vehicle_type=data.get('vehicle_type'),
        usage_type=data.get('usage_type'),
        budget_category=data.get('budget_category'),
        dimensions=data.get('dimensions'),
        description=data.get('description')
    )
    
    return jsonify({
        'message': '多维预算创建成功',
        'budget_id': budget.id,
        'budget_no': budget.budget_no
    }), 201

@api.route('/budget/multi-dim/<int:budget_id>', methods=['GET'])
@login_required
def get_multi_dim_budget(budget_id):
    budget = MultiDimBudget.query.get_or_404(budget_id)
    
    adjustments = BudgetAdjustmentDetail.query.filter_by(
        budget_id=budget.id
    ).order_by(BudgetAdjustmentDetail.created_at.desc()).limit(10).all()
    
    return jsonify({
        'id': budget.id,
        'budget_no': budget.budget_no,
        'fiscal_year': budget.fiscal_year,
        'department_id': budget.department_id,
        'vehicle_type': budget.vehicle_type,
        'usage_type': budget.usage_type,
        'budget_category': budget.budget_category,
        'initial_amount': budget.initial_amount,
        'adjusted_amount': budget.adjusted_amount,
        'committed_amount': budget.committed_amount,
        'actual_amount': budget.actual_amount,
        'reserved_amount': budget.reserved_amount,
        'carry_forward_amount': budget.carry_forward_amount,
        'pool_contribution_amount': budget.pool_contribution_amount,
        'total_available': budget.total_available,
        'total_allocated': budget.total_allocated,
        'utilization_rate': budget.utilization_rate * 100,
        'status': budget.status,
        'description': budget.description,
        'dimensions': budget.get_dimension_values(),
        'recent_adjustments': [{
            'id': a.id,
            'adjustment_no': a.adjustment_no,
            'adjustment_type': a.adjustment_type,
            'amount': a.amount,
            'reason': a.reason,
            'status': a.status,
            'created_at': a.created_at.isoformat()
        } for a in adjustments]
    })

@api.route('/budget/check-availability', methods=['POST'])
@login_required
def check_budget_availability():
    data = request.get_json()
    
    result = MultiDimBudgetService.check_budget_availability(
        amount=data.get('amount', 0),
        department_id=data.get('department_id'),
        budget_category=data.get('budget_category'),
        vehicle_type=data.get('vehicle_type'),
        fiscal_year=data.get('fiscal_year')
    )
    
    return jsonify(result)

@api.route('/budget/consume', methods=['POST'])
@login_required
def consume_budget():
    data = request.get_json()
    
    success, message = MultiDimBudgetService.consume_budget(
        amount=data.get('amount'),
        department_id=data.get('department_id'),
        budget_category=data.get('budget_category'),
        reference_type=data.get('reference_type'),
        reference_id=data.get('reference_id'),
        description=data.get('description')
    )
    
    if success:
        return jsonify({'message': message})
    else:
        return jsonify({'error': message}), 400

@api.route('/budget/flex-pools', methods=['GET'])
@login_required
def get_flex_pools():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    fiscal_year = request.args.get('fiscal_year', type=int)
    department_id = request.args.get('department_id', type=int)
    status = request.args.get('status')
    
    query = FlexBudgetPool.query
    
    if fiscal_year:
        query = query.filter_by(fiscal_year=fiscal_year)
    if department_id:
        query = query.filter_by(department_id=department_id)
    if status:
        query = query.filter_by(status=status)
    
    pagination = query.order_by(
        FlexBudgetPool.fiscal_year.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    pools = [{
        'id': p.id,
        'pool_no': p.pool_no,
        'pool_name': p.pool_name,
        'fiscal_year': p.fiscal_year,
        'department_id': p.department_id,
        'budget_category': p.budget_category,
        'total_amount': p.total_amount,
        'used_amount': p.used_amount,
        'reserved_amount': p.reserved_amount,
        'available_amount': p.available_amount,
        'utilization_rate': p.utilization_rate * 100,
        'max_single_allocation': p.max_single_allocation,
        'approval_threshold': p.approval_threshold,
        'status': p.status
    } for p in pagination.items]
    
    return jsonify({
        'pools': pools,
        'total': pagination.total,
        'pages': pagination.pages
    })

@api.route('/budget/flex-pools', methods=['POST'])
@login_required
def create_flex_pool():
    data = request.get_json()
    
    pool = FlexBudgetPoolService.create_pool(
        fiscal_year=data.get('fiscal_year', datetime.now().year),
        total_amount=data.get('total_amount'),
        department_id=data.get('department_id'),
        budget_category=data.get('budget_category'),
        max_single_allocation=data.get('max_single_allocation'),
        approval_threshold=data.get('approval_threshold'),
        description=data.get('description')
    )
    
    return jsonify({
        'message': '弹性预算池创建成功',
        'pool_id': pool.id,
        'pool_no': pool.pool_no
    }), 201

@api.route('/budget/flex-pools/<int:pool_id>/allocations', methods=['POST'])
@login_required
def request_pool_allocation(pool_id):
    data = request.get_json()
    
    result = FlexBudgetPoolService.request_allocation(
        pool_id=pool_id,
        target_budget_id=data.get('target_budget_id'),
        amount=data.get('amount'),
        reason=data.get('reason'),
        emergency_level=data.get('emergency_level', 'normal'),
        requester_id=current_user.id
    )
    
    if result.get('success'):
        return jsonify(result)
    else:
        return jsonify(result), 400

@api.route('/budget/allocations/<int:allocation_id>/approve', methods=['POST'])
@login_required
def approve_allocation(allocation_id):
    data = request.get_json()
    
    result = FlexBudgetPoolService.approve_allocation(
        allocation_id=allocation_id,
        approver_id=current_user.id,
        is_approved=data.get('is_approved', True),
        comment=data.get('comment')
    )
    
    if result.get('success'):
        return jsonify(result)
    else:
        return jsonify(result), 400

@api.route('/budget/alerts', methods=['GET'])
@login_required
def get_budget_alerts():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    budget_id = request.args.get('budget_id', type=int)
    alert_level = request.args.get('alert_level')
    is_resolved = request.args.get('is_resolved', 'false').lower() == 'true'
    
    query = BudgetAlert.query
    
    if budget_id:
        query = query.filter_by(budget_id=budget_id)
    if alert_level:
        query = query.filter_by(alert_level=alert_level)
    query = query.filter_by(is_resolved=is_resolved)
    
    pagination = query.order_by(
        BudgetAlert.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    alerts = [{
        'id': a.id,
        'alert_no': a.alert_no,
        'budget_id': a.budget_id,
        'alert_type': a.alert_type,
        'alert_level': a.alert_level,
        'threshold_percent': a.threshold_percent,
        'current_percent': a.current_percent,
        'amount': a.amount,
        'projected_overage': a.projected_overage,
        'message': a.message,
        'recommendations': a.get_recommendations_list(),
        'is_resolved': a.is_resolved,
        'created_at': a.created_at.isoformat()
    } for a in pagination.items]
    
    return jsonify({
        'alerts': alerts,
        'total': pagination.total,
        'pages': pagination.pages
    })

@api.route('/budget/alerts/<int:alert_id>/resolve', methods=['POST'])
@login_required
def resolve_alert(alert_id):
    data = request.get_json()
    
    alert = BudgetAlert.query.get_or_404(alert_id)
    
    alert.is_resolved = True
    alert.resolved_by = current_user.id
    alert.resolved_at = datetime.now()
    alert.resolution_note = data.get('resolution_note')
    
    db.session.commit()
    
    return jsonify({'message': '预警已标记为已解决'})

@api.route('/budget/dashboard/snapshot', methods=['GET'])
@login_required
def get_latest_snapshot():
    fiscal_year = request.args.get('fiscal_year', type=int)
    department_id = request.args.get('department_id', type=int)
    
    snapshot = BudgetDashboardSnapshot.query.filter_by(
        fiscal_year=fiscal_year or datetime.now().year
    )
    
    if department_id:
        snapshot = snapshot.filter_by(department_id=department_id)
    
    snapshot = snapshot.order_by(
        BudgetDashboardSnapshot.created_at.desc()
    ).first()
    
    if not snapshot:
        snapshot = BudgetAlertService.generate_dashboard_snapshot(
            fiscal_year=fiscal_year,
            department_id=department_id
        )
    
    return jsonify({
        'snapshot_no': snapshot.snapshot_no,
        'fiscal_year': snapshot.fiscal_year,
        'department_id': snapshot.department_id,
        'total_budget': snapshot.total_budget,
        'total_used': snapshot.total_used,
        'total_available': snapshot.total_available,
        'pool_total': snapshot.pool_total,
        'pool_used': snapshot.pool_used,
        'pool_available': snapshot.pool_available,
        'alerts_count': snapshot.alerts_count,
        'critical_alerts_count': snapshot.critical_alerts_count,
        'warning_alerts_count': snapshot.warning_alerts_count,
        'utilization_rate': snapshot.utilization_rate * 100,
        'snapshot_data': snapshot.get_snapshot_data(),
        'created_at': snapshot.created_at.isoformat()
    })

@api.route('/budget/suppliers', methods=['GET'])
@login_required
def get_suppliers():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    category = request.args.get('category')
    is_preferred = request.args.get('is_preferred', type=bool)
    is_active = request.args.get('is_active', 'true').lower() == 'true'
    
    query = SupplierOption.query
    
    if category:
        query = query.filter_by(category=category)
    if is_preferred is not None:
        query = query.filter_by(is_preferred=is_preferred)
    if is_active:
        query = query.filter_by(is_active=is_active)
    
    pagination = query.order_by(
        SupplierOption.rating.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    suppliers = [{
        'id': s.id,
        'supplier_name': s.supplier_name,
        'supplier_code': s.supplier_code,
        'category': s.category,
        'service_type': s.service_type,
        'contact_person': s.contact_person,
        'contact_phone': s.contact_phone,
        'contact_email': s.contact_email,
        'rating': s.rating,
        'is_preferred': s.is_preferred,
        'is_active': s.is_active
    } for s in pagination.items]
    
    return jsonify({
        'suppliers': suppliers,
        'total': pagination.total,
        'pages': pagination.pages
    })

@api.route('/budget/alternatives', methods=['POST'])
@login_required
def find_cost_alternatives():
    data = request.get_json()
    
    alternatives = CostAlternativeService.find_alternatives(
        original_supplier_id=data.get('original_supplier_id'),
        request_type=data.get('request_type'),
        amount=data.get('amount')
    )
    
    return jsonify({
        'alternatives': [{
            'id': a.id,
            'alternative_no': a.alternative_no,
            'original_supplier_id': a.original_supplier_id,
            'alternative_supplier_id': a.alternative_supplier_id,
            'original_cost': a.original_cost,
            'alternative_cost': a.alternative_cost,
            'savings_amount': a.savings_amount,
            'savings_percent': a.savings_percent,
            'is_recommended': a.is_recommended,
            'created_at': a.created_at.isoformat()
        } for a in alternatives]
    })
