from flask import Blueprint

api = Blueprint('api', __name__)

from . import vehicles, schedules, maintenances, budgets, notifications
