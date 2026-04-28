from app import db
from app.models import (
    SmartNotificationRule, NotificationSchedule, RoleBasedNotificationConfig,
    UserNotificationPreference, PredictiveNotificationModel, PredictiveNotification,
    NotificationBatch, NotificationBatchItem, NotificationDeliveryLog,
    Notification, User, Vehicle, Maintenance
)
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import json

class SmartNotificationService:
    @staticmethod
    def create_notification(
        notification_type: str,
        user_id: int,
        title: str,
        content: str,
        context: Dict = None,
        reference_type: str = None,
        reference_id: int = None,
        urgency_level: str = 'medium'
    ) -> Notification:
        
        rule = SmartNotificationRule.query.filter_by(
            notification_type=notification_type,
            is_active=True
        ).first()
        
        if not rule:
            rule = SmartNotificationRule(
                rule_name=f'Default {notification_type}',
                rule_code=f'default_{notification_type}',
                notification_type=notification_type,
                urgency_level=urgency_level
            )
            db.session.add(rule)
            db.session.commit()
        
        channels = rule.get_channels_for_urgency(urgency_level)
        
        notification_no = f'NTF-{datetime.now().strftime("%Y%m%d%H%M%S")}'
        
        notification = Notification(
            notification_no=notification_no,
            user_id=user_id,
            title=title,
            content=content,
            notification_type=notification_type,
            priority=rule.base_priority,
            channels=','.join(channels),
            reference_type=reference_type,
            reference_id=reference_id
        )
        
        if rule.should_batch():
            SmartNotificationService._queue_for_batch(notification, rule)
        else:
            SmartNotificationService._schedule_immediate(notification, rule, urgency_level)
        
        db.session.add(notification)
        db.session.commit()
        
        return notification
    
    @staticmethod
    def _queue_for_batch(notification: Notification, rule: SmartNotificationRule):
        batch = NotificationBatch.query.filter(
            NotificationBatch.user_id == notification.user_id,
            NotificationBatch.is_sent == False,
            NotificationBatch.scheduled_send_time <= datetime.now() + timedelta(hours=1)
        ).first()
        
        if not batch:
            batch_no = f'BATCH-{datetime.now().strftime("%Y%m%d%H%M%S")}'
            
            send_time = SmartNotificationService._get_next_batch_time(rule)
            
            batch = NotificationBatch(
                batch_no=batch_no,
                user_id=notification.user_id,
                batch_type='quiet_hour',
                scheduled_send_time=send_time
            )
            db.session.add(batch)
            db.session.flush()
        
        item = NotificationBatchItem(
            batch_id=batch.id,
            notification_id=notification.id,
            order_index=batch.items.count()
        )
        db.session.add(item)
        
        batch.notification_count += 1
    
    @staticmethod
    def _get_next_batch_time(rule: SmartNotificationRule) -> datetime:
        now = datetime.now()
        
        if rule.quiet_hours_end:
            hours, minutes = map(int, rule.quiet_hours_end.split(':'))
            next_send = now.replace(hour=hours, minute=minutes, second=0, microsecond=0)
            
            if next_send <= now:
                next_send += timedelta(days=1)
            
            return next_send
        
        return now + timedelta(hours=1)
    
    @staticmethod
    def _schedule_immediate(
        notification: Notification,
        rule: SmartNotificationRule,
        urgency_level: str
    ):
        schedule_no = f'SCH-{datetime.now().strftime("%Y%m%d%H%M%S")}'
        
        freq_config = rule.get_reminder_frequency()
        urgency_key = urgency_level.lower() if urgency_level else 'medium'
        max_reminders = freq_config.get(urgency_key, {}).get('max_reminders', 3)
        
        schedule = NotificationSchedule(
            schedule_no=schedule_no,
            notification_id=notification.id,
            rule_id=rule.id,
            user_id=notification.user_id,
            urgency_level=urgency_level,
            priority=rule.base_priority,
            scheduled_send_time=datetime.now(),
            max_reminders=max_reminders,
            send_channels=notification.channels
        )
        
        db.session.add(schedule)
    
    @staticmethod
    def send_pending_notifications():
        schedules = NotificationSchedule.query.filter(
            NotificationSchedule.is_sent == False,
            NotificationSchedule.is_cancelled == False,
            NotificationSchedule.scheduled_send_time <= datetime.now()
        ).all()
        
        for schedule in schedules:
            SmartNotificationService._send_notification(schedule)
    
    @staticmethod
    def _send_notification(schedule: NotificationSchedule):
        notification = Notification.query.get(schedule.notification_id)
        if not notification:
            return
        
        user = User.query.get(schedule.user_id)
        if not user:
            return
        
        preference = UserNotificationPreference.query.filter_by(
            user_id=user.id
        ).first()
        
        if not preference:
            preference = UserNotificationPreference(user_id=user.id)
            db.session.add(preference)
        
        channels = schedule.get_send_channels()
        
        for channel in channels:
            if not preference.should_receive_channel(channel):
                continue
            
            if preference.is_quiet_hour() or preference.is_dnd_time():
                continue
            
            log_no = f'DL-{datetime.now().strftime("%Y%m%d%H%M%S")}'
            
            log = NotificationDeliveryLog(
                log_no=log_no,
                notification_id=notification.id,
                schedule_id=schedule.id,
                user_id=user.id,
                channel=channel,
                delivery_status='sent',
                sent_time=datetime.now()
            )
            
            db.session.add(log)
        
        schedule.is_sent = True
        schedule.actual_send_time = datetime.now()
        schedule.reminder_count += 1
        
        notification.is_sent = True
        notification.sent_at = datetime.now()
        
        db.session.commit()
    
    @staticmethod
    def create_urgency_based_reminder(
        notification_type: str,
        user_id: int,
        title: str,
        content: str,
        urgency_factors: Dict,
        reference_type: str = None,
        reference_id: int = None
    ) -> Notification:
        
        urgency_level = SmartNotificationService._calculate_urgency_level(urgency_factors)
        
        return SmartNotificationService.create_notification(
            notification_type=notification_type,
            user_id=user_id,
            title=title,
            content=content,
            context=urgency_factors,
            reference_type=reference_type,
            reference_id=reference_id,
            urgency_level=urgency_level
        )
    
    @staticmethod
    def _calculate_urgency_level(factors: Dict) -> str:
        impact_score = factors.get('impact_score', 0)
        time_sensitivity = factors.get('time_sensitivity', 0)
        affected_count = factors.get('affected_count', 1)
        
        total_score = (impact_score * 0.4 + time_sensitivity * 0.4 + 
                       min(affected_count / 10, 1) * 0.2)
        
        if total_score >= 0.8:
            return 'extreme'
        elif total_score >= 0.6:
            return 'high'
        elif total_score >= 0.3:
            return 'medium'
        else:
            return 'low'
    
    @staticmethod
    def get_role_based_notification_types(user: User) -> List[str]:
        config = RoleBasedNotificationConfig.query.filter_by(
            role=user.role,
            department_id=user.department_id,
            is_active=True
        ).first()
        
        if not config:
            config = RoleBasedNotificationConfig.query.filter_by(
                role=user.role,
                is_active=True
            ).first()
        
        if config:
            types = config.get_notification_types()
            if types:
                return types
        
        return ['system', 'maintenance', 'schedule', 'approval', 'budget']

class PredictiveNotificationService:
    @staticmethod
    def generate_maintenance_prediction(vehicle: Vehicle) -> PredictiveNotification:
        model = PredictiveNotificationModel.query.filter_by(
            notification_type='maintenance',
            prediction_type='maintenance_due',
            is_active=True
        ).first()
        
        if not model:
            model = PredictiveNotificationModel(
                model_name='维保到期预测',
                model_code='maintenance_due_v1',
                notification_type='maintenance',
                prediction_type='maintenance_due',
                prediction_window_hours=168,
                confidence_threshold=0.7,
                lead_time_hours=72
            )
            db.session.add(model)
            db.session.commit()
        
        next_mileage = vehicle.get_next_maintenance_mileage()
        current_mileage = vehicle.current_mileage
        mileage_gap = next_mileage - current_mileage
        
        confidence = 0.5
        risk_level = 'low'
        
        if mileage_gap <= 0:
            confidence = 0.95
            risk_level = 'high'
        elif mileage_gap <= 500:
            confidence = 0.85
            risk_level = 'high'
        elif mileage_gap <= 1000:
            confidence = 0.7
            risk_level = 'medium'
        elif mileage_gap <= 2000:
            confidence = 0.5
            risk_level = 'low'
        
        prediction_no = f'PN-{datetime.now().strftime("%Y%m%d%H%M%S")}'
        
        prediction = PredictiveNotification(
            prediction_no=prediction_no,
            model_id=model.id,
            reference_type='vehicle',
            reference_id=vehicle.id,
            user_id=vehicle.department.manager_id if vehicle.department else None,
            predicted_event='maintenance_due',
            predicted_time=datetime.now() + timedelta(days=7),
            confidence_score=confidence,
            risk_level=risk_level,
            recommendation=f'车辆 {vehicle.plate_number} 即将达到维保里程。当前里程: {current_mileage}km, 下次维保里程: {next_mileage}km'
        )
        
        features = {
            'current_mileage': current_mileage,
            'next_maintenance_mileage': next_mileage,
            'mileage_gap': mileage_gap,
            'last_maintenance_date': vehicle.last_maintenance_date.isoformat() if vehicle.last_maintenance_date else None,
            'purchase_date': vehicle.purchase_date.isoformat() if vehicle.purchase_date else None,
            'service_years': vehicle.get_service_years()
        }
        prediction.set_input_features(features)
        
        suggested_actions = []
        if risk_level == 'high':
            suggested_actions.append('立即安排维保')
            suggested_actions.append('检查车辆状态')
        elif risk_level == 'medium':
            suggested_actions.append('近期安排维保')
            suggested_actions.append('关注车辆状态')
        else:
            suggested_actions.append('按计划维保')
        
        prediction.set_suggested_actions(suggested_actions)
        
        db.session.add(prediction)
        db.session.commit()
        
        return prediction
    
    @staticmethod
    def convert_to_notification(prediction: PredictiveNotification) -> Notification:
        if prediction.notification_created:
            return Notification.query.get(prediction.notification_id)
        
        user = User.query.get(prediction.user_id)
        if not user:
            return None
        
        notification = SmartNotificationService.create_notification(
            notification_type='maintenance',
            user_id=user.id,
            title=f'预测性维保提醒: {prediction.reference_type}',
            content=prediction.recommendation or '根据预测分析，相关资产需要关注',
            context=prediction.get_input_features(),
            reference_type=prediction.reference_type,
            reference_id=prediction.reference_id,
            urgency_level=prediction.risk_level
        )
        
        prediction.notification_created = True
        prediction.notification_id = notification.id
        db.session.commit()
        
        return notification
    
    @staticmethod
    def scan_and_generate_predictions():
        from app.models import Vehicle
        
        vehicles = Vehicle.query.filter_by(status='available').all()
        
        predictions = []
        for vehicle in vehicles:
            if vehicle.needs_maintenance() or vehicle.current_mileage >= vehicle.get_next_maintenance_mileage() - 2000:
                prediction = PredictiveNotificationService.generate_maintenance_prediction(vehicle)
                predictions.append(prediction)
                
                if prediction.risk_level in ['high', 'medium']:
                    PredictiveNotificationService.convert_to_notification(prediction)
        
        return predictions
