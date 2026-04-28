from flask import jsonify, request
from flask_login import login_required, current_user
from app import db
from app.api import api
from app.models import Maintenance, MaintenancePlan, MaintenanceItem, Vehicle, Repair, RepairPart
from datetime import datetime

@api.route('/maintenance-plans', methods=['GET'])
@login_required
def get_maintenance_plans():
    plans = MaintenancePlan.query.filter_by(is_active=True).all()
    
    return jsonify({
        'plans': [{
            'id': p.id,
            'plan_name': p.plan_name,
            'vehicle_type': p.vehicle_type,
            'interval_km': p.interval_km,
            'interval_months': p.interval_months,
            'description': p.description,
            'estimated_cost': p.estimated_cost
        } for p in plans]
    })

@api.route('/maintenances', methods=['GET'])
@login_required
def get_maintenances():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status')
    vehicle_id = request.args.get('vehicle_id', type=int)
    
    query = Maintenance.query
    
    if status:
        query = query.filter_by(status=status)
    if vehicle_id:
        query = query.filter_by(vehicle_id=vehicle_id)
    
    pagination = query.order_by(
        Maintenance.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    maintenances = [{
        'id': m.id,
        'maintenance_no': m.maintenance_no,
        'vehicle_id': m.vehicle_id,
        'plan_id': m.plan_id,
        'maintenance_type': m.maintenance_type,
        'scheduled_date': m.scheduled_date.isoformat() if m.scheduled_date else None,
        'actual_date': m.actual_date.isoformat() if m.actual_date else None,
        'mileage_at_service': m.mileage_at_service,
        'cost': m.cost,
        'status': m.status,
        'created_at': m.created_at.isoformat()
    } for m in pagination.items]
    
    return jsonify({
        'maintenances': maintenances,
        'total': pagination.total,
        'pages': pagination.pages
    })

@api.route('/maintenances/<int:id>', methods=['GET'])
@login_required
def get_maintenance(id):
    maintenance = Maintenance.query.get_or_404(id)
    
    return jsonify({
        'id': maintenance.id,
        'maintenance_no': maintenance.maintenance_no,
        'vehicle_id': maintenance.vehicle_id,
        'plan_id': maintenance.plan_id,
        'maintenance_type': maintenance.maintenance_type,
        'scheduled_date': maintenance.scheduled_date.isoformat() if maintenance.scheduled_date else None,
        'actual_date': maintenance.actual_date.isoformat() if maintenance.actual_date else None,
        'mileage_at_service': maintenance.mileage_at_service,
        'items': maintenance.items,
        'cost': maintenance.cost,
        'service_provider': maintenance.service_provider,
        'notes': maintenance.notes,
        'status': maintenance.status,
        'created_at': maintenance.created_at.isoformat()
    })

@api.route('/maintenances', methods=['POST'])
@login_required
def create_maintenance():
    data = request.get_json()
    
    maintenance_no = f'MNT-{datetime.now().strftime("%Y%m%d%H%M%S")}'
    
    maintenance = Maintenance(
        maintenance_no=maintenance_no,
        vehicle_id=data.get('vehicle_id'),
        plan_id=data.get('plan_id'),
        maintenance_type=data.get('maintenance_type', 'regular'),
        scheduled_date=datetime.strptime(data.get('scheduled_date'), '%Y-%m-%d').date() if data.get('scheduled_date') else None,
        items=data.get('items'),
        service_provider=data.get('service_provider'),
        status='scheduled'
    )
    
    db.session.add(maintenance)
    db.session.commit()
    
    return jsonify({
        'message': '维保计划创建成功',
        'maintenance_no': maintenance_no
    }), 201

@api.route('/maintenances/<int:id>/start', methods=['POST'])
@login_required
def start_maintenance(id):
    maintenance = Maintenance.query.get_or_404(id)
    data = request.get_json()
    
    maintenance.status = 'in_progress'
    maintenance.mileage_at_service = data.get('mileage_at_service')
    
    db.session.commit()
    
    return jsonify({'message': '维保已开始'})

@api.route('/maintenances/<int:id>/complete', methods=['POST'])
@login_required
def complete_maintenance(id):
    maintenance = Maintenance.query.get_or_404(id)
    data = request.get_json()
    
    maintenance.status = 'completed'
    maintenance.actual_date = datetime.now().date()
    maintenance.cost = data.get('cost')
    maintenance.notes = data.get('notes')
    
    vehicle = Vehicle.query.get(maintenance.vehicle_id)
    if vehicle:
        vehicle.last_maintenance_mileage = maintenance.mileage_at_service or vehicle.current_mileage
        vehicle.last_maintenance_date = maintenance.actual_date
    
    db.session.commit()
    
    return jsonify({'message': '维保已完成'})

@api.route('/repairs', methods=['GET'])
@login_required
def get_repairs():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status')
    vehicle_id = request.args.get('vehicle_id', type=int)
    
    query = Repair.query
    
    if status:
        query = query.filter_by(status=status)
    if vehicle_id:
        query = query.filter_by(vehicle_id=vehicle_id)
    
    pagination = query.order_by(
        Repair.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    repairs = [{
        'id': r.id,
        'repair_no': r.repair_no,
        'vehicle_id': r.vehicle_id,
        'title': r.title,
        'fault_type': r.fault_type,
        'severity': r.severity,
        'status': r.status,
        'estimated_cost': r.estimated_cost,
        'actual_cost': r.actual_cost,
        'created_at': r.created_at.isoformat()
    } for r in pagination.items]
    
    return jsonify({
        'repairs': repairs,
        'total': pagination.total,
        'pages': pagination.pages
    })

@api.route('/repairs', methods=['POST'])
@login_required
def create_repair():
    data = request.get_json()
    
    repair_no = f'REP-{datetime.now().strftime("%Y%m%d%H%M%S")}'
    
    repair = Repair(
        repair_no=repair_no,
        vehicle_id=data.get('vehicle_id'),
        reporter_id=current_user.id,
        department_id=data.get('department_id'),
        title=data.get('title'),
        description=data.get('description'),
        fault_type=data.get('fault_type'),
        severity=data.get('severity', 'normal'),
        mileage_at_repair=data.get('mileage_at_repair'),
        status='reported'
    )
    
    db.session.add(repair)
    db.session.commit()
    
    return jsonify({
        'message': '报修申请创建成功',
        'repair_no': repair_no
    }), 201

@api.route('/repairs/<int:id>/approve', methods=['POST'])
@login_required
def approve_repair(id):
    repair = Repair.query.get_or_404(id)
    data = request.get_json()
    
    is_approved = data.get('is_approved', True)
    
    if is_approved:
        repair.status = 'approved'
        repair.approver_id = current_user.id
        repair.approval_comment = data.get('comment')
        repair.approved_at = datetime.now()
    else:
        repair.status = 'rejected'
        repair.approval_comment = data.get('comment')
    
    db.session.commit()
    
    return jsonify({
        'message': f'报修已{"批准" if is_approved else "拒绝"}'
    })

@api.route('/repairs/<int:id>/start', methods=['POST'])
@login_required
def start_repair(id):
    repair = Repair.query.get_or_404(id)
    
    repair.status = 'in_progress'
    repair.started_at = datetime.now()
    
    db.session.commit()
    
    return jsonify({'message': '维修已开始'})

@api.route('/repairs/<int:id>/complete', methods=['POST'])
@login_required
def complete_repair(id):
    repair = Repair.query.get_or_404(id)
    data = request.get_json()
    
    repair.status = 'completed'
    repair.completed_at = datetime.now()
    repair.actual_cost = data.get('actual_cost')
    repair.diagnosis = data.get('diagnosis')
    repair.solution = data.get('solution')
    repair.notes = data.get('notes')
    
    db.session.commit()
    
    return jsonify({'message': '维修已完成'})
