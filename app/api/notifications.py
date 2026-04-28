from flask import jsonify, request
from flask_login import login_required, current_user
from app import db
from app.api import api
from app.models import Notification, NotificationTemplate
from datetime import datetime, timedelta

@api.route('/notifications', methods=['GET'])
@login_required
def get_notifications():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    is_read = request.args.get('is_read', type=bool)
    notification_type = request.args.get('notification_type')
    
    query = Notification.query.filter_by(user_id=current_user.id)
    
    if is_read is not None:
        query = query.filter_by(is_read=is_read)
    if notification_type:
        query = query.filter_by(notification_type=notification_type)
    
    pagination = query.order_by(
        Notification.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    notifications = [{
        'id': n.id,
        'notification_no': n.notification_no,
        'title': n.title,
        'content': n.content,
        'notification_type': n.notification_type,
        'priority': n.priority,
        'is_read': n.is_read,
        'is_sent': n.is_sent,
        'reference_type': n.reference_type,
        'reference_id': n.reference_id,
        'created_at': n.created_at.isoformat(),
        'read_at': n.read_at.isoformat() if n.read_at else None
    } for n in pagination.items]
    
    return jsonify({
        'notifications': notifications,
        'total': pagination.total,
        'pages': pagination.pages,
        'unread_count': Notification.query.filter_by(
            user_id=current_user.id, is_read=False
        ).count()
    })

@api.route('/notifications/<int:id>', methods=['GET'])
@login_required
def get_notification(id):
    notification = Notification.query.filter_by(
        id=id, user_id=current_user.id
    ).first_or_404()
    
    return jsonify({
        'id': notification.id,
        'notification_no': notification.notification_no,
        'title': notification.title,
        'content': notification.content,
        'notification_type': notification.notification_type,
        'priority': notification.priority,
        'channels': notification.get_channels_list(),
        'is_read': notification.is_read,
        'is_sent': notification.is_sent,
        'sent_at': notification.sent_at.isoformat() if notification.sent_at else None,
        'read_at': notification.read_at.isoformat() if notification.read_at else None,
        'reference_type': notification.reference_type,
        'reference_id': notification.reference_id,
        'schedule_time': notification.schedule_time.isoformat() if notification.schedule_time else None,
        'expire_time': notification.expire_time.isoformat() if notification.expire_time else None,
        'is_expired': notification.is_expired(),
        'created_at': notification.created_at.isoformat()
    })

@api.route('/notifications/<int:id>/read', methods=['POST'])
@login_required
def mark_notification_read(id):
    notification = Notification.query.filter_by(
        id=id, user_id=current_user.id
    ).first_or_404()
    
    notification.mark_as_read()
    db.session.commit()
    
    return jsonify({'message': '通知已标记为已读'})

@api.route('/notifications/read-all', methods=['POST'])
@login_required
def mark_all_notifications_read():
    notifications = Notification.query.filter_by(
        user_id=current_user.id, is_read=False
    ).all()
    
    for notification in notifications:
        notification.mark_as_read()
    
    db.session.commit()
    
    return jsonify({
        'message': f'已标记 {len(notifications)} 条通知为已读'
    })

@api.route('/notifications', methods=['POST'])
@login_required
def create_notification():
    data = request.get_json()
    
    notification_no = f'NTF-{datetime.now().strftime("%Y%m%d%H%M%S")}'
    
    notification = Notification(
        notification_no=notification_no,
        user_id=data.get('user_id'),
        title=data.get('title'),
        content=data.get('content'),
        notification_type=data.get('notification_type', 'system'),
        priority=data.get('priority', 'normal'),
        channels=data.get('channels', 'system'),
        reference_type=data.get('reference_type'),
        reference_id=data.get('reference_id'),
        schedule_time=datetime.fromisoformat(data.get('schedule_time')) if data.get('schedule_time') else None,
        expire_time=datetime.fromisoformat(data.get('expire_time')) if data.get('expire_time') else None
    )
    
    db.session.add(notification)
    db.session.commit()
    
    return jsonify({
        'message': '通知创建成功',
        'notification_no': notification_no
    }), 201

@api.route('/notification-templates', methods=['GET'])
@login_required
def get_notification_templates():
    templates = NotificationTemplate.query.filter_by(is_active=True).all()
    
    return jsonify({
        'templates': [{
            'id': t.id,
            'template_code': t.template_code,
            'template_name': t.template_name,
            'notification_type': t.notification_type,
            'title_template': t.title_template,
            'default_channels': t.get_default_channels_list(),
            'default_priority': t.default_priority,
            'description': t.description
        } for t in templates]
    })

@api.route('/notification-templates/<code>/send', methods=['POST'])
@login_required
def send_from_template(code):
    template = NotificationTemplate.query.filter_by(
        template_code=code, is_active=True
    ).first_or_404()
    
    data = request.get_json()
    context = data.get('context', {})
    
    title = template.render_title(**context)
    content = template.render_content(**context)
    
    notification_no = f'NTF-{datetime.now().strftime("%Y%m%d%H%M%S")}'
    
    notification = Notification(
        notification_no=notification_no,
        user_id=data.get('user_id'),
        title=title,
        content=content,
        notification_type=template.notification_type,
        priority=template.default_priority,
        channels=','.join(template.get_default_channels_list()),
        reference_type=data.get('reference_type'),
        reference_id=data.get('reference_id')
    )
    
    db.session.add(notification)
    db.session.commit()
    
    return jsonify({
        'message': '通知已发送',
        'notification_no': notification_no,
        'title': title,
        'content': content
    })

@api.route('/notifications/reminders/maintenance-due', methods=['GET'])
@login_required
def get_maintenance_due_reminders():
    from app.models import Vehicle
    
    due_vehicles = Vehicle.query.filter(
        Vehicle.needs_maintenance() == True
    ).all()
    
    reminders = [{
        'vehicle_id': v.id,
        'plate_number': v.plate_number,
        'brand': v.brand,
        'model': v.model,
        'current_mileage': v.current_mileage,
        'next_maintenance_mileage': v.get_next_maintenance_mileage(),
        'last_maintenance_date': v.last_maintenance_date.isoformat() if v.last_maintenance_date else None,
        'overdue_km': v.current_mileage - v.get_next_maintenance_mileage() if v.current_mileage > v.get_next_maintenance_mileage() else 0
    } for v in due_vehicles]
    
    return jsonify({
        'maintenance_due_reminders': reminders,
        'count': len(reminders)
    })

@api.route('/notifications/reminders/schedule-overdue', methods=['GET'])
@login_required
def get_schedule_overdue_reminders():
    from app.models import Schedule
    
    now = datetime.now()
    overdue_schedules = Schedule.query.filter(
        Schedule.status == 'in_progress',
        Schedule.end_datetime < now
    ).all()
    
    reminders = [{
        'schedule_id': s.id,
        'schedule_no': s.schedule_no,
        'title': s.title,
        'vehicle_id': s.vehicle_id,
        'driver_id': s.driver_id,
        'end_datetime': s.end_datetime.isoformat() if s.end_datetime else None,
        'overdue_hours': (now - s.end_datetime).total_seconds() / 3600 if s.end_datetime else 0
    } for s in overdue_schedules]
    
    return jsonify({
        'schedule_overdue_reminders': reminders,
        'count': len(reminders)
    })

@api.route('/notifications/reminders/pending-approvals', methods=['GET'])
@login_required
def get_pending_approvals():
    from app.models import PurchaseRequest, Schedule, Repair, BudgetAdjustment, Scrap
    
    approvals = {
        'purchase_requests': [],
        'schedules': [],
        'repairs': [],
        'budget_adjustments': [],
        'scraps': []
    }
    
    prs = PurchaseRequest.query.filter_by(status='pending').all()
    approvals['purchase_requests'] = [{
        'id': pr.id,
        'request_no': pr.request_no,
        'title': pr.title,
        'creator_id': pr.creator_id,
        'created_at': pr.created_at.isoformat()
    } for pr in prs]
    
    schedules = Schedule.query.filter_by(status='pending').all()
    approvals['schedules'] = [{
        'id': s.id,
        'schedule_no': s.schedule_no,
        'title': s.title,
        'creator_id': s.creator_id,
        'created_at': s.created_at.isoformat()
    } for s in schedules]
    
    repairs = Repair.query.filter_by(status='reported').all()
    approvals['repairs'] = [{
        'id': r.id,
        'repair_no': r.repair_no,
        'title': r.title,
        'reporter_id': r.reporter_id,
        'created_at': r.created_at.isoformat()
    } for r in repairs]
    
    adjustments = BudgetAdjustment.query.filter_by(status='pending').all()
    approvals['budget_adjustments'] = [{
        'id': a.id,
        'adjustment_no': a.adjustment_no,
        'amount': a.amount,
        'reason': a.reason,
        'created_at': a.created_at.isoformat()
    } for a in adjustments]
    
    scraps = Scrap.query.filter_by(status='pending_approval').all()
    approvals['scraps'] = [{
        'id': s.id,
        'scrap_no': s.scrap_no,
        'title': s.title,
        'requester_id': s.requester_id,
        'created_at': s.created_at.isoformat()
    } for s in scraps]
    
    return jsonify({
        'pending_approvals': approvals,
        'total_count': sum(len(v) for v in approvals.values())
    })
