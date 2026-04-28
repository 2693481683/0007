from app import db
from datetime import datetime, timedelta
from enum import Enum
import json

class NotificationPriority(str, Enum):
    CRITICAL = 'critical'
    HIGH = 'high'
    MEDIUM = 'medium'
    LOW = 'low'

class NotificationChannel(str, Enum):
    SYSTEM = 'system'
    EMAIL = 'email'
    SMS = 'sms'
    PUSH = 'push'
    WECHAT = 'wechat'
    DINGTALK = 'dingtalk'

class UrgencyLevel(str, Enum):
    EXTREME = 'extreme'
    HIGH = 'high'
    MEDIUM = 'medium'
    LOW = 'low'

class SmartNotificationRule(db.Model):
    __tablename__ = 'smart_notification_rules'
    
    id = db.Column(db.Integer, primary_key=True)
    rule_name = db.Column(db.String(100), nullable=False)
    rule_code = db.Column(db.String(50), unique=True, nullable=False)
    
    notification_type = db.Column(db.String(50), nullable=False)
    trigger_condition = db.Column(db.Text)
    
    urgency_level = db.Column(db.String(20), default='medium')
    base_priority = db.Column(db.String(20), default='medium')
    
    dynamic_urgency_config = db.Column(db.Text)
    
    default_channels = db.Column(db.Text)
    high_urgency_channels = db.Column(db.Text)
    extreme_urgency_channels = db.Column(db.Text)
    
    reminder_frequency_config = db.Column(db.Text)
    
    work_hours_only = db.Column(db.Boolean, default=False)
    quiet_hours_start = db.Column(db.String(10), default='22:00')
    quiet_hours_end = db.Column(db.String(10), default='08:00')
    
    do_not_disturb = db.Column(db.Boolean, default=False)
    dnd_start = db.Column(db.String(10))
    dnd_end = db.Column(db.String(10))
    
    batch_during_quiet_hours = db.Column(db.Boolean, default=True)
    
    is_active = db.Column(db.Boolean, default=True)
    priority = db.Column(db.Integer, default=0)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    
    def get_default_channels(self):
        if self.default_channels:
            return [ch.strip() for ch in self.default_channels.split(',')]
        return ['system']
    
    def get_high_urgency_channels(self):
        if self.high_urgency_channels:
            return [ch.strip() for ch in self.high_urgency_channels.split(',')]
        return self.get_default_channels() + ['email']
    
    def get_extreme_urgency_channels(self):
        if self.extreme_urgency_channels:
            return [ch.strip() for ch in self.extreme_urgency_channels.split(',')]
        return self.get_high_urgency_channels() + ['sms']
    
    def get_channels_for_urgency(self, urgency_level):
        if urgency_level == UrgencyLevel.EXTREME:
            return self.get_extreme_urgency_channels()
        elif urgency_level == UrgencyLevel.HIGH:
            return self.get_high_urgency_channels()
        else:
            return self.get_default_channels()
    
    def get_reminder_frequency(self):
        if self.reminder_frequency_config:
            return json.loads(self.reminder_frequency_config)
        return {
            'low': {'interval_hours': 24, 'max_reminders': 1},
            'medium': {'interval_hours': 8, 'max_reminders': 3},
            'high': {'interval_hours': 2, 'max_reminders': 10},
            'extreme': {'interval_hours': 0.5, 'max_reminders': 20}
        }
    
    def get_dynamic_urgency_config(self):
        if self.dynamic_urgency_config:
            return json.loads(self.dynamic_urgency_config)
        return {}
    
    def is_quiet_hour(self, check_time=None):
        if not self.work_hours_only:
            return False
        
        check_time = check_time or datetime.now()
        current_time = check_time.strftime('%H:%M')
        
        if self.quiet_hours_start and self.quiet_hours_end:
            if self.quiet_hours_start > self.quiet_hours_end:
                return current_time >= self.quiet_hours_start or current_time < self.quiet_hours_end
            else:
                return self.quiet_hours_start <= current_time < self.quiet_hours_end
        
        return False
    
    def is_dnd_time(self, check_time=None):
        if not self.do_not_disturb:
            return False
        
        check_time = check_time or datetime.now()
        current_time = check_time.strftime('%H:%M')
        
        if self.dnd_start and self.dnd_end:
            if self.dnd_start > self.dnd_end:
                return current_time >= self.dnd_start or current_time < self.dnd_end
            else:
                return self.dnd_start <= current_time < self.dnd_end
        
        return False
    
    def should_batch(self, check_time=None):
        if not self.batch_during_quiet_hours:
            return False
        return self.is_quiet_hour(check_time) or self.is_dnd_time(check_time)
    
    def evaluate_trigger(self, context):
        if not self.trigger_condition:
            return False
        
        try:
            return eval(self.trigger_condition, {'context': context})
        except:
            return False
    
    def __repr__(self):
        return f'<SmartNotificationRule {self.rule_code}>'

class NotificationSchedule(db.Model):
    __tablename__ = 'notification_schedules'
    
    id = db.Column(db.Integer, primary_key=True)
    schedule_no = db.Column(db.String(50), unique=True, nullable=False)
    
    notification_id = db.Column(db.Integer, db.ForeignKey('notifications.id'))
    rule_id = db.Column(db.Integer, db.ForeignKey('smart_notification_rules.id'))
    
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    urgency_level = db.Column(db.String(20), default='medium')
    priority = db.Column(db.String(20), default='medium')
    
    scheduled_send_time = db.Column(db.DateTime)
    latest_send_time = db.Column(db.DateTime)
    
    actual_send_time = db.Column(db.DateTime)
    
    reminder_count = db.Column(db.Integer, default=0)
    max_reminders = db.Column(db.Integer, default=3)
    
    is_sent = db.Column(db.Boolean, default=False)
    is_cancelled = db.Column(db.Boolean, default=False)
    
    send_channels = db.Column(db.Text)
    sent_channels = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    notification = db.relationship('Notification', backref='schedules')
    rule = db.relationship('SmartNotificationRule', backref='schedules')
    user = db.relationship('User', backref='notification_schedules')
    
    def get_send_channels(self):
        if self.send_channels:
            return [ch.strip() for ch in self.send_channels.split(',')]
        return []
    
    def get_sent_channels(self):
        if self.sent_channels:
            return [ch.strip() for ch in self.sent_channels.split(',')]
        return []
    
    def should_send_now(self):
        if self.is_sent or self.is_cancelled:
            return False
        
        if self.reminder_count >= self.max_reminders:
            return False
        
        now = datetime.now()
        
        if self.latest_send_time and now > self.latest_send_time:
            return False
        
        if self.scheduled_send_time and now < self.scheduled_send_time:
            return False
        
        return True
    
    def calculate_next_reminder_time(self, rule):
        if not rule:
            return None
        
        freq_config = rule.get_reminder_frequency()
        urgency_key = self.urgency_level.lower() if self.urgency_level else 'medium'
        interval_hours = freq_config.get(urgency_key, {}).get('interval_hours', 8)
        
        return datetime.now() + timedelta(hours=interval_hours)
    
    def __repr__(self):
        return f'<NotificationSchedule {self.schedule_no}>'

class RoleBasedNotificationConfig(db.Model):
    __tablename__ = 'role_based_notification_configs'
    
    id = db.Column(db.Integer, primary_key=True)
    
    role = db.Column(db.String(50), nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    
    notification_types = db.Column(db.Text)
    excluded_types = db.Column(db.Text)
    
    default_channels = db.Column(db.Text)
    priority_filter = db.Column(db.String(20))
    
    work_hours_only = db.Column(db.Boolean, default=True)
    custom_work_start = db.Column(db.String(10))
    custom_work_end = db.Column(db.String(10))
    
    is_active = db.Column(db.Boolean, default=True)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    
    def get_notification_types(self):
        if self.notification_types:
            return [t.strip() for t in self.notification_types.split(',')]
        return []
    
    def get_excluded_types(self):
        if self.excluded_types:
            return [t.strip() for t in self.excluded_types.split(',')]
        return []
    
    def get_default_channels(self):
        if self.default_channels:
            return [ch.strip() for ch in self.default_channels.split(',')]
        return ['system']
    
    def should_receive(self, notification_type, urgency_level=None):
        excluded = self.get_excluded_types()
        if notification_type in excluded:
            return False
        
        included = self.get_notification_types()
        if included and notification_type not in included:
            return False
        
        if self.priority_filter and urgency_level:
            priority_order = ['low', 'medium', 'high', 'critical']
            try:
                required_level = priority_order.index(self.priority_filter)
                actual_level = priority_order.index(urgency_level.lower())
                if actual_level < required_level:
                    return False
            except:
                pass
        
        return True
    
    def is_work_hour(self, check_time=None):
        if not self.work_hours_only:
            return True
        
        check_time = check_time or datetime.now()
        current_time = check_time.strftime('%H:%M')
        
        work_start = self.custom_work_start or '09:00'
        work_end = self.custom_work_end or '18:00'
        
        return work_start <= current_time < work_end
    
    def __repr__(self):
        return f'<RoleBasedNotificationConfig {self.role}>'

class UserNotificationPreference(db.Model):
    __tablename__ = 'user_notification_preferences'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True)
    
    enable_email = db.Column(db.Boolean, default=True)
    enable_sms = db.Column(db.Boolean, default=False)
    enable_push = db.Column(db.Boolean, default=True)
    enable_system = db.Column(db.Boolean, default=True)
    
    quiet_hours_start = db.Column(db.String(10), default='22:00')
    quiet_hours_end = db.Column(db.String(10), default='08:00')
    enable_quiet_hours = db.Column(db.Boolean, default=True)
    
    do_not_disturb = db.Column(db.Boolean, default=False)
    dnd_start = db.Column(db.String(10))
    dnd_end = db.Column(db.String(10))
    
    minimum_priority = db.Column(db.String(20), default='low')
    
    custom_settings = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    
    user = db.relationship('User', backref='notification_preference', uselist=False)
    
    def get_custom_settings(self):
        if self.custom_settings:
            return json.loads(self.custom_settings)
        return {}
    
    def set_custom_settings(self, settings):
        self.custom_settings = json.dumps(settings, ensure_ascii=False)
    
    def is_quiet_hour(self, check_time=None):
        if not self.enable_quiet_hours:
            return False
        
        check_time = check_time or datetime.now()
        current_time = check_time.strftime('%H:%M')
        
        if self.quiet_hours_start > self.quiet_hours_end:
            return current_time >= self.quiet_hours_start or current_time < self.quiet_hours_end
        else:
            return self.quiet_hours_start <= current_time < self.quiet_hours_end
    
    def is_dnd_time(self, check_time=None):
        if not self.do_not_disturb:
            return False
        
        check_time = check_time or datetime.now()
        current_time = check_time.strftime('%H:%M')
        
        if self.dnd_start and self.dnd_end:
            if self.dnd_start > self.dnd_end:
                return current_time >= self.dnd_start or current_time < self.dnd_end
            else:
                return self.dnd_start <= current_time < self.dnd_end
        
        return False
    
    def should_receive_channel(self, channel):
        channel_flags = {
            'system': self.enable_system,
            'email': self.enable_email,
            'sms': self.enable_sms,
            'push': self.enable_push
        }
        return channel_flags.get(channel, True)
    
    def meets_priority_threshold(self, priority):
        priority_order = ['low', 'medium', 'high', 'critical']
        try:
            user_threshold = priority_order.index(self.minimum_priority)
            notification_priority = priority_order.index(priority.lower())
            return notification_priority >= user_threshold
        except:
            return True
    
    def __repr__(self):
        return f'<UserNotificationPreference User:{self.user_id}>'

class PredictiveNotificationModel(db.Model):
    __tablename__ = 'predictive_notification_models'
    
    id = db.Column(db.Integer, primary_key=True)
    model_name = db.Column(db.String(100), nullable=False)
    model_code = db.Column(db.String(50), unique=True, nullable=False)
    
    notification_type = db.Column(db.String(50), nullable=False)
    prediction_type = db.Column(db.String(50), nullable=False)
    
    model_config = db.Column(db.Text)
    feature_fields = db.Column(db.Text)
    
    prediction_window_hours = db.Column(db.Integer, default=24)
    confidence_threshold = db.Column(db.Float, default=0.7)
    
    lead_time_hours = db.Column(db.Integer, default=24)
    
    is_active = db.Column(db.Boolean, default=True)
    
    last_trained_at = db.Column(db.DateTime)
    training_accuracy = db.Column(db.Float)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    
    predictions = db.relationship('PredictiveNotification', backref='model', lazy='dynamic')
    
    def get_model_config(self):
        if self.model_config:
            return json.loads(self.model_config)
        return {}
    
    def get_feature_fields(self):
        if self.feature_fields:
            return json.loads(self.feature_fields)
        return []
    
    def __repr__(self):
        return f'<PredictiveNotificationModel {self.model_code}>'

class PredictiveNotification(db.Model):
    __tablename__ = 'predictive_notifications'
    
    id = db.Column(db.Integer, primary_key=True)
    prediction_no = db.Column(db.String(50), unique=True, nullable=False)
    
    model_id = db.Column(db.Integer, db.ForeignKey('predictive_notification_models.id'))
    
    reference_type = db.Column(db.String(50))
    reference_id = db.Column(db.Integer)
    
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    predicted_event = db.Column(db.String(100))
    predicted_time = db.Column(db.DateTime)
    
    confidence_score = db.Column(db.Float)
    risk_level = db.Column(db.String(20))
    
    input_features = db.Column(db.Text)
    prediction_details = db.Column(db.Text)
    
    recommendation = db.Column(db.Text)
    suggested_actions = db.Column(db.Text)
    
    notification_created = db.Column(db.Boolean, default=False)
    notification_id = db.Column(db.Integer, db.ForeignKey('notifications.id'))
    
    is_acknowledged = db.Column(db.Boolean, default=False)
    acknowledged_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    acknowledged_at = db.Column(db.DateTime)
    
    actual_occurred = db.Column(db.Boolean)
    actual_time = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    user = db.relationship('User', backref='predictive_notifications')
    notification = db.relationship('Notification', backref='predictive_source', uselist=False)
    
    def get_input_features(self):
        if self.input_features:
            return json.loads(self.input_features)
        return {}
    
    def get_prediction_details(self):
        if self.prediction_details:
            return json.loads(self.prediction_details)
        return {}
    
    def get_suggested_actions(self):
        if self.suggested_actions:
            return json.loads(self.suggested_actions)
        return []
    
    def __repr__(self):
        return f'<PredictiveNotification {self.prediction_no}>'

class NotificationBatch(db.Model):
    __tablename__ = 'notification_batches'
    
    id = db.Column(db.Integer, primary_key=True)
    batch_no = db.Column(db.String(50), unique=True, nullable=False)
    
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    batch_type = db.Column(db.String(50), default='quiet_hour')
    batch_reason = db.Column(db.String(100))
    
    scheduled_send_time = db.Column(db.DateTime)
    actual_send_time = db.Column(db.DateTime)
    
    notification_count = db.Column(db.Integer, default=0)
    is_sent = db.Column(db.Boolean, default=False)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    user = db.relationship('User', backref='notification_batches')
    items = db.relationship('NotificationBatchItem', backref='batch', lazy='dynamic')
    
    def __repr__(self):
        return f'<NotificationBatch {self.batch_no}>'

class NotificationBatchItem(db.Model):
    __tablename__ = 'notification_batch_items'
    
    id = db.Column(db.Integer, primary_key=True)
    batch_id = db.Column(db.Integer, db.ForeignKey('notification_batches.id'))
    
    notification_id = db.Column(db.Integer, db.ForeignKey('notifications.id'))
    schedule_id = db.Column(db.Integer, db.ForeignKey('notification_schedules.id'))
    
    order_index = db.Column(db.Integer, default=0)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    notification = db.relationship('Notification', backref='batch_items')
    schedule = db.relationship('NotificationSchedule', backref='batch_items')
    
    def __repr__(self):
        return f'<NotificationBatchItem Batch:{self.batch_id}>'

class NotificationDeliveryLog(db.Model):
    __tablename__ = 'notification_delivery_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    log_no = db.Column(db.String(50), unique=True, nullable=False)
    
    notification_id = db.Column(db.Integer, db.ForeignKey('notifications.id'))
    schedule_id = db.Column(db.Integer, db.ForeignKey('notification_schedules.id'))
    
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    channel = db.Column(db.String(20), nullable=False)
    delivery_status = db.Column(db.String(20), default='pending')
    
    error_message = db.Column(db.Text)
    retry_count = db.Column(db.Integer, default=0)
    
    scheduled_time = db.Column(db.DateTime)
    sent_time = db.Column(db.DateTime)
    delivered_time = db.Column(db.DateTime)
    read_time = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    notification = db.relationship('Notification', backref='delivery_logs')
    schedule = db.relationship('NotificationSchedule', backref='delivery_logs')
    user = db.relationship('User', backref='notification_delivery_logs')
    
    def __repr__(self):
        return f'<NotificationDeliveryLog {self.log_no}>'
