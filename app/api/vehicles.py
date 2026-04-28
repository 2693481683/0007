from flask import jsonify, request
from flask_login import login_required, current_user
from app import db
from app.api import api
from app.models import Vehicle, Department, PurchaseRequest, GPSRecord
from datetime import datetime
import json

@api.route('/vehicles', methods=['GET'])
@login_required
def get_vehicles():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status')
    department_id = request.args.get('department_id', type=int)
    
    query = Vehicle.query
    
    if status:
        query = query.filter_by(status=status)
    if department_id:
        query = query.filter_by(department_id=department_id)
    
    pagination = query.order_by(
        Vehicle.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    vehicles = [{
        'id': v.id,
        'plate_number': v.plate_number,
        'vin': v.vin,
        'brand': v.brand,
        'model': v.model,
        'vehicle_type': v.vehicle_type,
        'status': v.status,
        'current_mileage': v.current_mileage,
        'purchase_date': v.purchase_date.isoformat() if v.purchase_date else None,
        'department_id': v.department_id,
        'needs_maintenance': v.needs_maintenance()
    } for v in pagination.items]
    
    return jsonify({
        'vehicles': vehicles,
        'total': pagination.total,
        'pages': pagination.pages,
        'current_page': page
    })

@api.route('/vehicles/<int:id>', methods=['GET'])
@login_required
def get_vehicle(id):
    vehicle = Vehicle.query.get_or_404(id)
    
    return jsonify({
        'id': vehicle.id,
        'plate_number': vehicle.plate_number,
        'vin': vehicle.vin,
        'brand': vehicle.brand,
        'model': vehicle.model,
        'vehicle_type': vehicle.vehicle_type,
        'color': vehicle.color,
        'purchase_date': vehicle.purchase_date.isoformat() if vehicle.purchase_date else None,
        'purchase_price': vehicle.purchase_price,
        'current_mileage': vehicle.current_mileage,
        'last_maintenance_mileage': vehicle.last_maintenance_mileage,
        'last_maintenance_date': vehicle.last_maintenance_date.isoformat() if vehicle.last_maintenance_date else None,
        'engine_number': vehicle.engine_number,
        'fuel_type': vehicle.fuel_type,
        'status': vehicle.status,
        'gps_device_id': vehicle.gps_device_id,
        'department_id': vehicle.department_id,
        'service_years': vehicle.get_service_years(),
        'needs_maintenance': vehicle.needs_maintenance(),
        'next_maintenance_mileage': vehicle.get_next_maintenance_mileage()
    })

@api.route('/vehicles', methods=['POST'])
@login_required
def create_vehicle():
    data = request.get_json()
    
    if Vehicle.query.filter_by(plate_number=data.get('plate_number')).first():
        return jsonify({'error': '车牌号已存在'}), 400
    
    if Vehicle.query.filter_by(vin=data.get('vin')).first():
        return jsonify({'error': '车架号已存在'}), 400
    
    vehicle = Vehicle(
        plate_number=data.get('plate_number'),
        vin=data.get('vin'),
        brand=data.get('brand'),
        model=data.get('model'),
        vehicle_type=data.get('vehicle_type'),
        color=data.get('color'),
        purchase_date=datetime.strptime(data.get('purchase_date'), '%Y-%m-%d').date() if data.get('purchase_date') else None,
        purchase_price=data.get('purchase_price'),
        current_mileage=data.get('current_mileage', 0),
        engine_number=data.get('engine_number'),
        fuel_type=data.get('fuel_type'),
        status=data.get('status', 'available'),
        gps_device_id=data.get('gps_device_id'),
        department_id=data.get('department_id')
    )
    
    db.session.add(vehicle)
    db.session.commit()
    
    return jsonify({
        'message': '车辆创建成功',
        'vehicle_id': vehicle.id
    }), 201

@api.route('/vehicles/<int:id>', methods=['PUT'])
@login_required
def update_vehicle(id):
    vehicle = Vehicle.query.get_or_404(id)
    data = request.get_json()
    
    for key, value in data.items():
        if hasattr(vehicle, key) and key not in ['id', 'created_at', 'updated_at']:
            if key == 'purchase_date' and value:
                setattr(vehicle, key, datetime.strptime(value, '%Y-%m-%d').date())
            elif key == 'last_maintenance_date' and value:
                setattr(vehicle, key, datetime.strptime(value, '%Y-%m-%d').date())
            else:
                setattr(vehicle, key, value)
    
    db.session.commit()
    
    return jsonify({'message': '车辆信息更新成功'})

@api.route('/vehicles/<int:id>/gps', methods=['POST'])
@login_required
def update_vehicle_gps(id):
    vehicle = Vehicle.query.get_or_404(id)
    data = request.get_json()
    
    gps_record = GPSRecord(
        vehicle_id=vehicle.id,
        latitude=data.get('latitude'),
        longitude=data.get('longitude'),
        altitude=data.get('altitude'),
        speed=data.get('speed'),
        direction=data.get('direction'),
        mileage=data.get('mileage'),
        status=data.get('status'),
        recorded_at=datetime.now()
    )
    
    if data.get('mileage'):
        vehicle.current_mileage = data.get('mileage')
    
    db.session.add(gps_record)
    db.session.commit()
    
    return jsonify({'message': 'GPS数据更新成功'})

@api.route('/vehicles/<int:id>/gps/latest', methods=['GET'])
@login_required
def get_vehicle_latest_gps(id):
    vehicle = Vehicle.query.get_or_404(id)
    
    latest_gps = GPSRecord.query.filter_by(
        vehicle_id=vehicle.id
    ).order_by(GPSRecord.recorded_at.desc()).first()
    
    if latest_gps:
        return jsonify({
            'vehicle_id': vehicle.id,
            'plate_number': vehicle.plate_number,
            'latitude': latest_gps.latitude,
            'longitude': latest_gps.longitude,
            'altitude': latest_gps.altitude,
            'speed': latest_gps.speed,
            'direction': latest_gps.direction,
            'mileage': latest_gps.mileage,
            'status': latest_gps.status,
            'recorded_at': latest_gps.recorded_at.isoformat()
        })
    else:
        return jsonify({
            'vehicle_id': vehicle.id,
            'plate_number': vehicle.plate_number,
            'message': '暂无GPS数据'
        }), 404

@api.route('/purchase-requests', methods=['GET'])
@login_required
def get_purchase_requests():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status')
    
    query = PurchaseRequest.query
    
    if status:
        query = query.filter_by(status=status)
    
    pagination = query.order_by(
        PurchaseRequest.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    requests = [{
        'id': pr.id,
        'request_no': pr.request_no,
        'title': pr.title,
        'vehicle_type': pr.vehicle_type,
        'estimated_price': pr.estimated_price,
        'quantity': pr.quantity,
        'status': pr.status,
        'department_id': pr.department_id,
        'creator_id': pr.creator_id,
        'created_at': pr.created_at.isoformat()
    } for pr in pagination.items]
    
    return jsonify({
        'purchase_requests': requests,
        'total': pagination.total,
        'pages': pagination.pages
    })

@api.route('/purchase-requests', methods=['POST'])
@login_required
def create_purchase_request():
    data = request.get_json()
    
    request_no = f'PR-{datetime.now().strftime("%Y%m%d%H%M%S")}'
    
    purchase_request = PurchaseRequest(
        request_no=request_no,
        title=data.get('title'),
        description=data.get('description'),
        vehicle_type=data.get('vehicle_type'),
        estimated_price=data.get('estimated_price'),
        quantity=data.get('quantity', 1),
        reason=data.get('reason'),
        department_id=data.get('department_id'),
        creator_id=current_user.id,
        status='draft'
    )
    
    db.session.add(purchase_request)
    db.session.commit()
    
    return jsonify({
        'message': '采购申请创建成功',
        'request_no': request_no
    }), 201
