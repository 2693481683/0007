from app import db
from datetime import datetime

class Notification(db.Model):
    __tablename__ = 'notifications'
    
    id = db.Column(db.Integer, primary_key=True)
    notification_no = db.Column(db.String(50), unique=True, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text)
    notification_type = db.Column(db.String(50), nullable=False)
    priority = db.Column(db.String(20), default='normal')
    channels = db.Column(db.String(200), default='system')
    
    reference_type = db.Column(db.String(50))
    reference_id = db.Column(db.Integer)
    
    is_read = db.Column(db.Boolean, default=False)
    is_sent = db.Column(db.Boolean, default=False)
    sent_at = db.Column(db.DateTime)
    read_at = db.Column(db.DateTime)
    
    schedule_time = db.Column(db.DateTime)
    expire_time = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    def get_channels_list(self):
        if self.channels:
            return [ch.strip() for ch in self.channels.split(',')]
        return []
    
    def is_expired(self):
        if self.expire_time:
            return datetime.now() > self.expire_time
        return False
    
    def mark_as_read(self):
        self.is_read = True
        self.read_at = datetime.now()
    
    def mark_as_sent(self):
        self.is_sent = True
        self.sent_at = datetime.now()
    
    def __repr__(self):
        return f'<Notification {self.notification_no}>'

class NotificationTemplate(db.Model):
    __tablename__ = 'notification_templates'
    
    id = db.Column(db.Integer, primary_key=True)
    template_code = db.Column(db.String(50), unique=True, nullable=False)
    template_name = db.Column(db.String(100), nullable=False)
    notification_type = db.Column(db.String(50), nullable=False)
    
    title_template = db.Column(db.String(200), nullable=False)
    content_template = db.Column(db.Text, nullable=False)
    
    default_channels = db.Column(db.String(200), default='system')
    default_priority = db.Column(db.String(20), default='normal')
    
    is_active = db.Column(db.Boolean, default=True)
    description = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    
    def render_title(self, **kwargs):
        from string import Template
        template = Template(self.title_template)
        return template.safe_substitute(**kwargs)
    
    def render_content(self, **kwargs):
        from string import Template
        template = Template(self.content_template)
        return template.safe_substitute(**kwargs)
    
    def get_default_channels_list(self):
        if self.default_channels:
            return [ch.strip() for ch in self.default_channels.split(',')]
        return ['system']
    
    def __repr__(self):
        return f'<NotificationTemplate {self.template_code}>'
