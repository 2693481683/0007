from flask import jsonify, request
from flask_login import login_required, current_user
from app import db
from app.api import api
from app.models import Schedule, Vehicle, User, Department, InventoryRecord, InventoryDetail
from datetime import datetime

@api.route('/schedules', methods=['GET'])
@login_required
def get_schedules():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status')
    vehicle_id = request.args.get('vehicle_id', type=int)
    driver_id = request.args.get('driver_id', type=int)
    
    query = Schedule.query
    
    if status:
        query = query.filter_by(status=status)
    if vehicle_id:
        query = query.filter_by(vehicle_id=vehicle_id)
    if driver_id:
        query = query.filter_by(driver_id=driver_id)
    
    pagination = query.order_by(
        Schedule.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    schedules = [{
        'id': s.id,
        'schedule_no': s.schedule_no,
        'title': s.title,
        'vehicle_id': s.vehicle_id,
        'driver_id': s.driver_id,
        'start_datetime': s.start_datetime.isoformat() if s.start_datetime else None,
        'end_datetime': s.end_datetime.isoformat() if s.end_datetime else None,
        'start_location': s.start_location,
        'end_location': s.end_location,
        'purpose': s.purpose,
        'status': s.status,
        'is_overdue': s.is_overdue(),
        'created_at': s.created_at.isoformat()
    } for s in pagination.items]
    
    return jsonify({
        'schedules': schedules,
        'total': pagination.total,
        'pages': pagination.pages
    })

@api.route('/schedules/<int:id>', methods=['GET'])
@login_required
def get_schedule(id):
    schedule = Schedule.query.get_or_404(id)
    
    return jsonify({
        'id': schedule.id,
        'schedule_no': schedule.schedule_no,
        'title': schedule.title,
        'vehicle_id': schedule.vehicle_id,
        'creator_id': schedule.creator_id,
        'driver_id': schedule.driver_id,
        'department_id': schedule.department_id,
        'start_datetime': schedule.start_datetime.isoformat() if schedule.start_datetime else None,
        'end_datetime': schedule.end_datetime.isoformat() if schedule.end_datetime else None,
        'start_location': schedule.start_location,
        'end_location': schedule.end_location,
        'purpose': schedule.purpose,
        'passengers': schedule.passengers,
        'estimated_distance': schedule.estimated_distance,
        'actual_distance': schedule.actual_distance,
        'status': schedule.status,
        'approver_id': schedule.approver_id,
        'approval_comment': schedule.approval_comment,
        'notes': schedule.notes,
        'is_overdue': schedule.is_overdue(),
        'duration_hours': schedule.get_duration_hours(),
        'created_at': schedule.created_at.isoformat()
    })

@api.route('/schedules', methods=['POST'])
@login_required
def create_schedule():
    data = request.get_json()
    
    schedule_no = f'SCH-{datetime.now().strftime("%Y%m%d%H%M%S")}'
    
    schedule = Schedule(
        schedule_no=schedule_no,
        title=data.get('title'),
        vehicle_id=data.get('vehicle_id'),
        creator_id=current_user.id,
        driver_id=data.get('driver_id'),
        department_id=data.get('department_id'),
        start_datetime=datetime.fromisoformat(data.get('start_datetime')) if data.get('start_datetime') else None,
        end_datetime=datetime.fromisoformat(data.get('end_datetime')) if data.get('end_datetime') else None,
        start_location=data.get('start_location'),
        end_location=data.get('end_location'),
        purpose=data.get('purpose'),
        passengers=data.get('passengers', 1),
        estimated_distance=data.get('estimated_distance'),
        status='pending'
    )
    
    db.session.add(schedule)
    db.session.commit()
    
    return jsonify({
        'message': '调度申请创建成功',
        'schedule_no': schedule_no
    }), 201

@api.route('/schedules/<int:id>/approve', methods=['POST'])
@login_required
def approve_schedule(id):
    schedule = Schedule.query.get_or_404(id)
    data = request.get_json()
    
    is_approved = data.get('is_approved', True)
    comment = data.get('comment')
    
    if is_approved:
        schedule.status = 'approved'
        schedule.approver_id = current_user.id
        schedule.approval_comment = comment
        schedule.approved_at = datetime.now()
        
        vehicle = Vehicle.query.get(schedule.vehicle_id)
        if vehicle:
            vehicle.status = 'in_use'
    else:
        schedule.status = 'rejected'
        schedule.approval_comment = comment
    
    db.session.commit()
    
    return jsonify({
        'message': f'调度已{"批准" if is_approved else "拒绝"}'
    })

@api.route('/schedules/<int:id>/start', methods=['POST'])
@login_required
def start_schedule(id):
    schedule = Schedule.query.get_or_404(id)
    
    if schedule.status not in ['approved']:
        return jsonify({'error': '调度状态不正确，无法开始'}), 400
    
    schedule.status = 'in_progress'
    schedule.started_at = datetime.now()
    
    db.session.commit()
    
    return jsonify({'message': '调度已开始'})

@api.route('/schedules/<int:id>/complete', methods=['POST'])
@login_required
def complete_schedule(id):
    schedule = Schedule.query.get_or_404(id)
    data = request.get_json()
    
    if schedule.status not in ['in_progress']:
        return jsonify({'error': '调度状态不正确，无法完成'}), 400
    
    schedule.status = 'completed'
    schedule.completed_at = datetime.now()
    schedule.actual_distance = data.get('actual_distance')
    
    vehicle = Vehicle.query.get(schedule.vehicle_id)
    if vehicle and data.get('actual_distance'):
        vehicle.current_mileage += data.get('actual_distance')
        vehicle.status = 'available'
    
    db.session.commit()
    
    return jsonify({'message': '调度已完成'})

@api.route('/inventory', methods=['GET'])
@login_required
def get_inventory_records():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    pagination = InventoryRecord.query.order_by(
        InventoryRecord.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    records = [{
        'id': ir.id,
        'record_no': ir.record_no,
        'inventory_type': ir.inventory_type,
        'department_id': ir.department_id,
        'system_vehicle_count': ir.system_vehicle_count,
        'physical_vehicle_count': ir.physical_vehicle_count,
        'difference_count': ir.difference_count,
        'status': ir.status,
        'created_at': ir.created_at.isoformat()
    } for ir in pagination.items]
    
    return jsonify({
        'inventory_records': records,
        'total': pagination.total,
        'pages': pagination.pages
    })

@api.route('/inventory', methods=['POST'])
@login_required
def create_inventory():
    data = request.get_json()
    
    record_no = f'INV-{datetime.now().strftime("%Y%m%d%H%M%S")}'
    
    inventory = InventoryRecord(
        record_no=record_no,
        inventory_type=data.get('inventory_type', 'regular'),
        department_id=data.get('department_id'),
        creator_id=current_user.id,
        status='draft'
    )
    
    db.session.add(inventory)
    db.session.commit()
    
    return jsonify({
        'message': '盘点记录创建成功',
        'record_no': record_no
    }), 201

@api.route('/inventory/<int:id>/details', methods=['POST'])
@login_required
def add_inventory_detail(id):
    inventory = InventoryRecord.query.get_or_404(id)
    data = request.get_json()
    
    detail = InventoryDetail(
        inventory_id=inventory.id,
        vehicle_id=data.get('vehicle_id'),
        plate_number=data.get('plate_number'),
        system_status=data.get('system_status'),
        physical_status=data.get('physical_status'),
        is_matched=data.get('is_matched', True),
        difference_note=data.get('difference_note'),
        system_mileage=data.get('system_mileage'),
        physical_mileage=data.get('physical_mileage'),
        mileage_difference=data.get('mileage_difference')
    )
    
    db.session.add(detail)
    db.session.commit()
    
    return jsonify({'message': '盘点明细添加成功'})

@api.route('/inventory/<int:id>/complete', methods=['POST'])
@login_required
def complete_inventory(id):
    inventory = InventoryRecord.query.get_or_404(id)
    data = request.get_json()
    
    inventory.system_vehicle_count = data.get('system_vehicle_count')
    inventory.physical_vehicle_count = data.get('physical_vehicle_count')
    inventory.remarks = data.get('remarks')
    inventory.recommendations = data.get('recommendations')
    inventory.status = 'completed'
    inventory.completed_at = datetime.now()
    
    inventory.calculate_differences()
    
    db.session.commit()
    
    return jsonify({'message': '盘点完成'})
