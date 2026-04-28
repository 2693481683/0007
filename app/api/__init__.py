from flask import Blueprint

api = Blueprint('api', __name__)

from . import vehicles, schedules, maintenances, budgets, notifications
from . import workflow, budget_enhanced, notification_enhanced, analytics
