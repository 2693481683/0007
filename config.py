import os

basedir = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'vehicle-monitoring-system-secret-key-2024'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(basedir, 'app.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    MAINTENANCE_INTERVAL_KM = 5000
    MAINTENANCE_INTERVAL_MONTHS = 6
    
    REMINDER_CHANNELS = ['system', 'email', 'sms']
    
    BUDGET_WARNING_THRESHOLD = 0.9
    BUDGET_CRITICAL_THRESHOLD = 0.95

class DevelopmentConfig(Config):
    DEBUG = True

class ProductionConfig(Config):
    DEBUG = False

config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}
