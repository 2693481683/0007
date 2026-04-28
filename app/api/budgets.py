from flask import jsonify, request
from flask_login import login_required, current_user
from app import db
from app.api import api
from app.models import Budget, BudgetTransaction, BudgetAdjustment, Department, Scrap
from datetime import datetime

@api.route('/budgets', methods=['GET'])
@login_required
def get_budgets():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    year = request.args.get('year', type=int)
    department_id = request.args.get('department_id', type=int)
    budget_type = request.args.get('budget_type')
    
    query = Budget.query
    
    if year:
        query = query.filter_by(year=year)
    if department_id:
        query = query.filter_by(department_id=department_id)
    if budget_type:
        query = query.filter_by(budget_type=budget_type)
    
    pagination = query.order_by(
        Budget.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    budgets = [{
        'id': b.id,
        'budget_no': b.budget_no,
        'year': b.year,
        'department_id': b.department_id,
        'budget_type': b.budget_type,
        'initial_amount': b.initial_amount,
        'used_amount': b.used_amount,
        'reserved_amount': b.reserved_amount,
        'available_amount': b.available_amount,
        'usage_percentage': b.usage_percentage,
        'status': b.status,
        'is_over_warning': b.usage_percentage >= 0.9
    } for b in pagination.items]
    
    return jsonify({
        'budgets': budgets,
        'total': pagination.total,
        'pages': pagination.pages
    })

@api.route('/budgets/<int:id>', methods=['GET'])
@login_required
def get_budget(id):
    budget = Budget.query.get_or_404(id)
    
    return jsonify({
        'id': budget.id,
        'budget_no': budget.budget_no,
        'year': budget.year,
        'department_id': budget.department_id,
        'budget_type': budget.budget_type,
        'initial_amount': budget.initial_amount,
        'used_amount': budget.used_amount,
        'reserved_amount': budget.reserved_amount,
        'allocated_amount': budget.allocated_amount,
        'available_amount': budget.available_amount,
        'usage_percentage': budget.usage_percentage,
        'description': budget.description,
        'status': budget.status,
        'is_over_budget': budget.available_amount < 0,
        'needs_approval': lambda amount: budget.needs_approval(amount) if callable(budget.needs_approval) else False,
        'created_at': budget.created_at.isoformat()
    })

@api.route('/budgets', methods=['POST'])
@login_required
def create_budget():
    data = request.get_json()
    
    budget_no = f'BDG-{datetime.now().strftime("%Y%m%d%H%M%S")}'
    
    budget = Budget(
        budget_no=budget_no,
        year=data.get('year', datetime.now().year),
        department_id=data.get('department_id'),
        budget_type=data.get('budget_type'),
        initial_amount=data.get('initial_amount'),
        description=data.get('description'),
        status='active'
    )
    
    db.session.add(budget)
    db.session.commit()
    
    return jsonify({
        'message': '预算创建成功',
        'budget_no': budget_no
    }), 201

@api.route('/budgets/<int:id>/reserve', methods=['POST'])
@login_required
def reserve_budget(id):
    budget = Budget.query.get_or_404(id)
    data = request.get_json()
    
    amount = data.get('amount')
    reference_type = data.get('reference_type')
    reference_id = data.get('reference_id')
    
    if budget.is_over_budget(amount):
        return jsonify({
            'error': '预算不足',
            'available_amount': budget.available_amount,
            'requested_amount': amount
        }), 400
    
    needs_approval = budget.needs_approval(amount)
    
    transaction_no = f'TRX-{datetime.now().strftime("%Y%m%d%H%M%S")}'
    
    transaction = BudgetTransaction(
        transaction_no=transaction_no,
        budget_id=budget.id,
        transaction_type='reserve',
        amount=amount,
        reference_type=reference_type,
        reference_id=reference_id,
        description=data.get('description'),
        created_by=current_user.id
    )
    
    budget.reserved_amount += amount
    
    db.session.add(transaction)
    db.session.commit()
    
    return jsonify({
        'message': '预算预留成功',
        'transaction_no': transaction_no,
        'needs_approval': needs_approval,
        'available_amount': budget.available_amount
    })

@api.route('/budgets/<int:id>/consume', methods=['POST'])
@login_required
def consume_budget(id):
    budget = Budget.query.get_or_404(id)
    data = request.get_json()
    
    amount = data.get('amount')
    reference_type = data.get('reference_type')
    reference_id = data.get('reference_id')
    
    transaction_no = f'TRX-{datetime.now().strftime("%Y%m%d%H%M%S")}'
    
    transaction = BudgetTransaction(
        transaction_no=transaction_no,
        budget_id=budget.id,
        transaction_type='consume',
        amount=amount,
        reference_type=reference_type,
        reference_id=reference_id,
        description=data.get('description'),
        created_by=current_user.id
    )
    
    if budget.reserved_amount >= amount:
        budget.reserved_amount -= amount
    budget.used_amount += amount
    
    db.session.add(transaction)
    db.session.commit()
    
    return jsonify({
        'message': '预算扣减成功',
        'transaction_no': transaction_no
    })

@api.route('/budget-adjustments', methods=['GET'])
@login_required
def get_budget_adjustments():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status')
    
    query = BudgetAdjustment.query
    
    if status:
        query = query.filter_by(status=status)
    
    pagination = query.order_by(
        BudgetAdjustment.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    adjustments = [{
        'id': a.id,
        'adjustment_no': a.adjustment_no,
        'budget_id': a.budget_id,
        'from_budget_id': a.from_budget_id,
        'to_budget_id': a.to_budget_id,
        'amount': a.amount,
        'reason': a.reason,
        'status': a.status,
        'created_at': a.created_at.isoformat()
    } for a in pagination.items]
    
    return jsonify({
        'adjustments': adjustments,
        'total': pagination.total,
        'pages': pagination.pages
    })

@api.route('/budget-adjustments', methods=['POST'])
@login_required
def create_budget_adjustment():
    data = request.get_json()
    
    adjustment_no = f'ADJ-{datetime.now().strftime("%Y%m%d%H%M%S")}'
    
    adjustment = BudgetAdjustment(
        adjustment_no=adjustment_no,
        budget_id=data.get('budget_id'),
        from_budget_id=data.get('from_budget_id'),
        to_budget_id=data.get('to_budget_id'),
        amount=data.get('amount'),
        reason=data.get('reason'),
        status='pending'
    )
    
    db.session.add(adjustment)
    db.session.commit()
    
    return jsonify({
        'message': '预算调整申请创建成功',
        'adjustment_no': adjustment_no
    }), 201

@api.route('/budget-adjustments/<int:id>/approve', methods=['POST'])
@login_required
def approve_budget_adjustment(id):
    adjustment = BudgetAdjustment.query.get_or_404(id)
    data = request.get_json()
    
    is_approved = data.get('is_approved', True)
    
    if is_approved:
        adjustment.status = 'approved'
        adjustment.approver_id = current_user.id
        adjustment.approval_comment = data.get('comment')
        adjustment.approved_at = datetime.now()
        
        if adjustment.from_budget_id and adjustment.to_budget_id:
            from_budget = Budget.query.get(adjustment.from_budget_id)
            to_budget = Budget.query.get(adjustment.to_budget_id)
            
            if from_budget and to_budget:
                from_budget.allocated_amount -= adjustment.amount
                to_budget.allocated_amount += adjustment.amount
                to_budget.initial_amount += adjustment.amount
    else:
        adjustment.status = 'rejected'
        adjustment.approval_comment = data.get('comment')
    
    db.session.commit()
    
    return jsonify({
        'message': f'预算调整已{"批准" if is_approved else "拒绝"}'
    })

@api.route('/scraps', methods=['GET'])
@login_required
def get_scraps():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status')
    
    query = Scrap.query
    
    if status:
        query = query.filter_by(status=status)
    
    pagination = query.order_by(
        Scrap.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    scraps = [{
        'id': s.id,
        'scrap_no': s.scrap_no,
        'vehicle_id': s.vehicle_id,
        'title': s.title,
        'reason': s.reason,
        'current_mileage': s.current_mileage,
        'service_years': s.service_years,
        'estimated_residual_value': s.estimated_residual_value,
        'status': s.status,
        'created_at': s.created_at.isoformat()
    } for s in pagination.items]
    
    return jsonify({
        'scraps': scraps,
        'total': pagination.total,
        'pages': pagination.pages
    })

@api.route('/scraps', methods=['POST'])
@login_required
def create_scrap():
    data = request.get_json()
    
    scrap_no = f'SCP-{datetime.now().strftime("%Y%m%d%H%M%S")}'
    
    scrap = Scrap(
        scrap_no=scrap_no,
        vehicle_id=data.get('vehicle_id'),
        requester_id=current_user.id,
        department_id=data.get('department_id'),
        title=data.get('title'),
        reason=data.get('reason'),
        scrap_type=data.get('scrap_type'),
        current_mileage=data.get('current_mileage'),
        service_years=data.get('service_years'),
        estimated_residual_value=data.get('estimated_residual_value'),
        status='draft'
    )
    
    db.session.add(scrap)
    db.session.commit()
    
    return jsonify({
        'message': '报废申请创建成功',
        'scrap_no': scrap_no
    }), 201

@api.route('/scraps/<int:id>/submit', methods=['POST'])
@login_required
def submit_scrap(id):
    scrap = Scrap.query.get_or_404(id)
    
    scrap.status = 'pending_approval'
    scrap.submitted_at = datetime.now()
    
    db.session.commit()
    
    return jsonify({'message': '报废申请已提交审批'})

@api.route('/scraps/<int:id>/approve', methods=['POST'])
@login_required
def approve_scrap(id):
    scrap = Scrap.query.get_or_404(id)
    data = request.get_json()
    
    is_approved = data.get('is_approved', True)
    
    if is_approved:
        scrap.status = 'approved'
        scrap.approver_id = current_user.id
        scrap.approval_comment = data.get('comment')
        scrap.approved_at = datetime.now()
        
        vehicle = Vehicle.query.get(scrap.vehicle_id)
        if vehicle:
            vehicle.status = 'scrapped'
    else:
        scrap.status = 'rejected'
        scrap.approval_comment = data.get('comment')
    
    db.session.commit()
    
    return jsonify({
        'message': f'报废申请已{"批准" if is_approved else "拒绝"}'
    })
