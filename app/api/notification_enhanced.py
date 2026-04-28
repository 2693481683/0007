from flask import jsonify, request
from flask_login import login_required, current_user
from app import db
from app.api import api
from app.services import SmartNotificationService, PredictiveNotificationService
from app.models import (
    SmartNotificationRule, NotificationSchedule, RoleBasedNotificationConfig,
    UserNotificationPreference, PredictiveNotificationModel, PredictiveNotification,
    NotificationBatch, NotificationBatchItem, NotificationDeliveryLog,
    Notification, User
)
from datetime import datetime
import json

@api.route('/notification/rules', methods=['GET'])
@login_required
def get_notification_rules():
    notification_type = request.args.get('notification_type')
    is_active = request.args.get('is_active', 'true').lower() == 'true'
    
    query = SmartNotificationRule.query
    
    if notification_type:
        query = query.filter_by(notification_type=notification_type)
    if is_active:
        query = query.filter_by(is_active=is_active)
    
    rules = query.order_by(SmartNotificationRule.priority.desc()).all()
    
    return jsonify({
        'rules': [{
            'id': r.id,
            'rule_name': r.rule_name,
            'rule_code': r.rule_code,
            'notification_type': r.notification_type,
            'urgency_level': r.urgency_level,
            'base_priority': r.base_priority,
            'default_channels': r.get_default_channels(),
            'high_urgency_channels': r.get_high_urgency_channels(),
            'extreme_urgency_channels': r.get_extreme_urgency_channels(),
            'work_hours_only': r.work_hours_only,
            'quiet_hours_start': r.quiet_hours_start,
            'quiet_hours_end': r.quiet_hours_end,
            'do_not_disturb': r.do_not_disturb,
            'batch_during_quiet_hours': r.batch_during_quiet_hours,
            'is_active': r.is_active
        } for r in rules]
    })

@api.route('/notification/rules', methods=['POST'])
@login_required
def create_notification_rule():
    data = request.get_json()
    
    rule = SmartNotificationRule(
        rule_name=data.get('rule_name'),
        rule_code=data.get('rule_code'),
        notification_type=data.get('notification_type'),
        urgency_level=data.get('urgency_level', 'medium'),
        base_priority=data.get('base_priority', 'medium'),
        trigger_condition=data.get('trigger_condition'),
        dynamic_urgency_config=json.dumps(data.get('dynamic_urgency_config', {})) if data.get('dynamic_urgency_config') else None,
        default_channels=','.join(data.get('default_channels', ['system'])),
        high_urgency_channels=','.join(data.get('high_urgency_channels', ['system', 'email'])) if data.get('high_urgency_channels') else None,
        extreme_urgency_channels=','.join(data.get('extreme_urgency_channels', ['system', 'email', 'sms'])) if data.get('extreme_urgency_channels') else None,
        reminder_frequency_config=json.dumps(data.get('reminder_frequency_config', {})) if data.get('reminder_frequency_config') else None,
        work_hours_only=data.get('work_hours_only', False),
        quiet_hours_start=data.get('quiet_hours_start', '22:00'),
        quiet_hours_end=data.get('quiet_hours_end', '08:00'),
        do_not_disturb=data.get('do_not_disturb', False),
        dnd_start=data.get('dnd_start'),
        dnd_end=data.get('dnd_end'),
        batch_during_quiet_hours=data.get('batch_during_quiet_hours', True),
        is_active=data.get('is_active', True),
        priority=data.get('priority', 0)
    )
    
    db.session.add(rule)
    db.session.commit()
    
    return jsonify({
        'message': '通知规则创建成功',
        'rule_id': rule.id,
        'rule_code': rule.rule_code
    }), 201

@api.route('/notification/send', methods=['POST'])
@login_required
def send_notification():
    data = request.get_json()
    
    notification = SmartNotificationService.create_notification(
        notification_type=data.get('notification_type', 'system'),
        user_id=data.get('user_id', current_user.id),
        title=data.get('title'),
        content=data.get('content'),
        context=data.get('context'),
        reference_type=data.get('reference_type'),
        reference_id=data.get('reference_id'),
        urgency_level=data.get('urgency_level', 'medium')
    )
    
    return jsonify({
        'message': '通知已发送',
        'notification_id': notification.id,
        'notification_no': notification.notification_no
    }), 201

@api.route('/notification/send-urgency-based', methods=['POST'])
@login_required
def send_urgency_based_notification():
    data = request.get_json()
    
    notification = SmartNotificationService.create_urgency_based_reminder(
        notification_type=data.get('notification_type', 'system'),
        user_id=data.get('user_id', current_user.id),
        title=data.get('title'),
        content=data.get('content'),
        urgency_factors=data.get('urgency_factors', {}),
        reference_type=data.get('reference_type'),
        reference_id=data.get('reference_id')
    )
    
    return jsonify({
        'message': '通知已发送',
        'notification_id': notification.id,
        'notification_no': notification.notification_no
    }), 201

@api.route('/notification/schedules', methods=['GET'])
@login_required
def get_notification_schedules():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    user_id = request.args.get('user_id', type=int) or current_user.id
    is_sent = request.args.get('is_sent', type=bool)
    is_cancelled = request.args.get('is_cancelled', type=bool)
    
    query = NotificationSchedule.query.filter_by(user_id=user_id)
    
    if is_sent is not None:
        query = query.filter_by(is_sent=is_sent)
    if is_cancelled is not None:
        query = query.filter_by(is_cancelled=is_cancelled)
    
    pagination = query.order_by(
        NotificationSchedule.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    schedules = [{
        'id': s.id,
        'schedule_no': s.schedule_no,
        'notification_id': s.notification_id,
        'rule_id': s.rule_id,
        'urgency_level': s.urgency_level,
        'priority': s.priority,
        'scheduled_send_time': s.scheduled_send_time.isoformat() if s.scheduled_send_time else None,
        'latest_send_time': s.latest_send_time.isoformat() if s.latest_send_time else None,
        'actual_send_time': s.actual_send_time.isoformat() if s.actual_send_time else None,
        'reminder_count': s.reminder_count,
        'max_reminders': s.max_reminders,
        'is_sent': s.is_sent,
        'is_cancelled': s.is_cancelled,
        'send_channels': s.get_send_channels(),
        'sent_channels': s.get_sent_channels()
    } for s in pagination.items]
    
    return jsonify({
        'schedules': schedules,
        'total': pagination.total,
        'pages': pagination.pages
    })

@api.route('/notification/role-configs', methods=['GET'])
@login_required
def get_role_configs():
    role = request.args.get('role')
    department_id = request.args.get('department_id', type=int)
    is_active = request.args.get('is_active', 'true').lower() == 'true'
    
    query = RoleBasedNotificationConfig.query
    
    if role:
        query = query.filter_by(role=role)
    if department_id:
        query = query.filter_by(department_id=department_id)
    if is_active:
        query = query.filter_by(is_active=is_active)
    
    configs = query.all()
    
    return jsonify({
        'configs': [{
            'id': c.id,
            'role': c.role,
            'department_id': c.department_id,
            'notification_types': c.get_notification_types(),
            'excluded_types': c.get_excluded_types(),
            'default_channels': c.get_default_channels(),
            'priority_filter': c.priority_filter,
            'work_hours_only': c.work_hours_only,
            'custom_work_start': c.custom_work_start,
            'custom_work_end': c.custom_work_end,
            'is_active': c.is_active
        } for c in configs]
    })

@api.route('/notification/user-preferences', methods=['GET'])
@login_required
def get_user_preferences():
    user_id = request.args.get('user_id', type=int) or current_user.id
    
    preference = UserNotificationPreference.query.filter_by(user_id=user_id).first()
    
    if not preference:
        preference = UserNotificationPreference(user_id=user_id)
        db.session.add(preference)
        db.session.commit()
    
    return jsonify({
        'id': preference.id,
        'user_id': preference.user_id,
        'enable_email': preference.enable_email,
        'enable_sms': preference.enable_sms,
        'enable_push': preference.enable_push,
        'enable_system': preference.enable_system,
        'quiet_hours_start': preference.quiet_hours_start,
        'quiet_hours_end': preference.quiet_hours_end,
        'enable_quiet_hours': preference.enable_quiet_hours,
        'do_not_disturb': preference.do_not_disturb,
        'dnd_start': preference.dnd_start,
        'dnd_end': preference.dnd_end,
        'minimum_priority': preference.minimum_priority,
        'custom_settings': preference.get_custom_settings()
    })

@api.route('/notification/user-preferences', methods=['PUT'])
@login_required
def update_user_preferences():
    data = request.get_json()
    
    preference = UserNotificationPreference.query.filter_by(user_id=current_user.id).first()
    
    if not preference:
        preference = UserNotificationPreference(user_id=current_user.id)
        db.session.add(preference)
    
    preference.enable_email = data.get('enable_email', preference.enable_email)
    preference.enable_sms = data.get('enable_sms', preference.enable_sms)
    preference.enable_push = data.get('enable_push', preference.enable_push)
    preference.enable_system = data.get('enable_system', preference.enable_system)
    preference.quiet_hours_start = data.get('quiet_hours_start', preference.quiet_hours_start)
    preference.quiet_hours_end = data.get('quiet_hours_end', preference.quiet_hours_end)
    preference.enable_quiet_hours = data.get('enable_quiet_hours', preference.enable_quiet_hours)
    preference.do_not_disturb = data.get('do_not_disturb', preference.do_not_disturb)
    preference.dnd_start = data.get('dnd_start')
    preference.dnd_end = data.get('dnd_end')
    preference.minimum_priority = data.get('minimum_priority', preference.minimum_priority)
    
    if data.get('custom_settings'):
        preference.set_custom_settings(data.get('custom_settings'))
    
    db.session.commit()
    
    return jsonify({'message': '用户偏好已更新'})

@api.route('/notification/predictive/models', methods=['GET'])
@login_required
def get_predictive_models():
    notification_type = request.args.get('notification_type')
    prediction_type = request.args.get('prediction_type')
    is_active = request.args.get('is_active', 'true').lower() == 'true'
    
    query = PredictiveNotificationModel.query
    
    if notification_type:
        query = query.filter_by(notification_type=notification_type)
    if prediction_type:
        query = query.filter_by(prediction_type=prediction_type)
    if is_active:
        query = query.filter_by(is_active=is_active)
    
    models = query.all()
    
    return jsonify({
        'models': [{
            'id': m.id,
            'model_name': m.model_name,
            'model_code': m.model_code,
            'notification_type': m.notification_type,
            'prediction_type': m.prediction_type,
            'prediction_window_hours': m.prediction_window_hours,
            'confidence_threshold': m.confidence_threshold,
            'lead_time_hours': m.lead_time_hours,
            'is_active': m.is_active,
            'last_trained_at': m.last_trained_at.isoformat() if m.last_trained_at else None,
            'training_accuracy': m.training_accuracy
        } for m in models]
    })

@api.route('/notification/predictive/notifications', methods=['GET'])
@login_required
def get_predictive_notifications():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    user_id = request.args.get('user_id', type=int)
    risk_level = request.args.get('risk_level')
    is_acknowledged = request.args.get('is_acknowledged', type=bool)
    notification_created = request.args.get('notification_created', type=bool)
    
    query = PredictiveNotification.query
    
    if user_id:
        query = query.filter_by(user_id=user_id)
    if risk_level:
        query = query.filter_by(risk_level=risk_level)
    if is_acknowledged is not None:
        query = query.filter_by(is_acknowledged=is_acknowledged)
    if notification_created is not None:
        query = query.filter_by(notification_created=notification_created)
    
    pagination = query.order_by(
        PredictiveNotification.confidence_score.desc(),
        PredictiveNotification.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    predictions = [{
        'id': p.id,
        'prediction_no': p.prediction_no,
        'model_id': p.model_id,
        'reference_type': p.reference_type,
        'reference_id': p.reference_id,
        'user_id': p.user_id,
        'predicted_event': p.predicted_event,
        'predicted_time': p.predicted_time.isoformat() if p.predicted_time else None,
        'confidence_score': p.confidence_score,
        'risk_level': p.risk_level,
        'input_features': p.get_input_features(),
        'prediction_details': p.get_prediction_details(),
        'recommendation': p.recommendation,
        'suggested_actions': p.get_suggested_actions(),
        'notification_created': p.notification_created,
        'notification_id': p.notification_id,
        'is_acknowledged': p.is_acknowledged,
        'acknowledged_at': p.acknowledged_at.isoformat() if p.acknowledged_at else None,
        'actual_occurred': p.actual_occurred,
        'created_at': p.created_at.isoformat()
    } for p in pagination.items]
    
    return jsonify({
        'predictions': predictions,
        'total': pagination.total,
        'pages': pagination.pages
    })

@api.route('/notification/predictive/notifications/<int:prediction_id>/acknowledge', methods=['POST'])
@login_required
def acknowledge_prediction(prediction_id):
    prediction = PredictiveNotification.query.get_or_404(prediction_id)
    
    prediction.is_acknowledged = True
    prediction.acknowledged_by = current_user.id
    prediction.acknowledged_at = datetime.now()
    
    db.session.commit()
    
    return jsonify({'message': '预测通知已确认'})

@api.route('/notification/predictive/notifications/<int:prediction_id>/convert', methods=['POST'])
@login_required
def convert_prediction_to_notification(prediction_id):
    prediction = PredictiveNotification.query.get_or_404(prediction_id)
    
    notification = PredictiveNotificationService.convert_to_notification(prediction)
    
    if notification:
        return jsonify({
            'message': '预测已转换为通知',
            'notification_id': notification.id
        })
    else:
        return jsonify({'error': '转换失败'}), 400

@api.route('/notification/batches', methods=['GET'])
@login_required
def get_notification_batches():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    user_id = request.args.get('user_id', type=int) or current_user.id
    is_sent = request.args.get('is_sent', type=bool)
    
    query = NotificationBatch.query.filter_by(user_id=user_id)
    
    if is_sent is not None:
        query = query.filter_by(is_sent=is_sent)
    
    pagination = query.order_by(
        NotificationBatch.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    batches = [{
        'id': b.id,
        'batch_no': b.batch_no,
        'batch_type': b.batch_type,
        'batch_reason': b.batch_reason,
        'notification_count': b.notification_count,
        'scheduled_send_time': b.scheduled_send_time.isoformat() if b.scheduled_send_time else None,
        'actual_send_time': b.actual_send_time.isoformat() if b.actual_send_time else None,
        'is_sent': b.is_sent,
        'created_at': b.created_at.isoformat()
    } for b in pagination.items]
    
    return jsonify({
        'batches': batches,
        'total': pagination.total,
        'pages': pagination.pages
    })

@api.route('/notification/delivery-logs', methods=['GET'])
@login_required
def get_delivery_logs():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    user_id = request.args.get('user_id', type=int) or current_user.id
    notification_id = request.args.get('notification_id', type=int)
    channel = request.args.get('channel')
    delivery_status = request.args.get('delivery_status')
    
    query = NotificationDeliveryLog.query.filter_by(user_id=user_id)
    
    if notification_id:
        query = query.filter_by(notification_id=notification_id)
    if channel:
        query = query.filter_by(channel=channel)
    if delivery_status:
        query = query.filter_by(delivery_status=delivery_status)
    
    pagination = query.order_by(
        NotificationDeliveryLog.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    logs = [{
        'id': l.id,
        'log_no': l.log_no,
        'notification_id': l.notification_id,
        'schedule_id': l.schedule_id,
        'channel': l.channel,
        'delivery_status': l.delivery_status,
        'error_message': l.error_message,
        'retry_count': l.retry_count,
        'scheduled_time': l.scheduled_time.isoformat() if l.scheduled_time else None,
        'sent_time': l.sent_time.isoformat() if l.sent_time else None,
        'delivered_time': l.delivered_time.isoformat() if l.delivered_time else None,
        'read_time': l.read_time.isoformat() if l.read_time else None,
        'created_at': l.created_at.isoformat()
    } for l in pagination.items]
    
    return jsonify({
        'logs': logs,
        'total': pagination.total,
        'pages': pagination.pages
    })

@api.route('/notification/role-based-types/<int:user_id>', methods=['GET'])
@login_required
def get_role_based_types(user_id):
    user = User.query.get_or_404(user_id)
    
    types = SmartNotificationService.get_role_based_notification_types(user)
    
    return jsonify({
        'user_id': user_id,
        'role': user.role,
        'notification_types': types
    })
