from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app import db
from app.main import main
from app.models import Vehicle, Department, User, Schedule, Maintenance, Repair, Scrap, Budget, Notification

@main.route('/')
@main.route('/index')
@login_required
def index():
    vehicle_count = Vehicle.query.count()
    active_vehicles = Vehicle.query.filter_by(status='available').count()
    department_count = Department.query.count()
    user_count = User.query.count()
    
    pending_schedules = Schedule.query.filter_by(status='pending').count()
    active_maintenances = Maintenance.query.filter_by(status='in_progress').count()
    pending_repairs = Repair.query.filter_by(status='reported').count()
    unread_notifications = Notification.query.filter_by(
        user_id=current_user.id, is_read=False
    ).count()
    
    recent_vehicles = Vehicle.query.order_by(
        Vehicle.created_at.desc()
    ).limit(5).all()
    
    recent_schedules = Schedule.query.order_by(
        Schedule.created_at.desc()
    ).limit(5).all()
    
    return render_template('index.html',
                         vehicle_count=vehicle_count,
                         active_vehicles=active_vehicles,
                         department_count=department_count,
                         user_count=user_count,
                         pending_schedules=pending_schedules,
                         active_maintenances=active_maintenances,
                         pending_repairs=pending_repairs,
                         unread_notifications=unread_notifications,
                         recent_vehicles=recent_vehicles,
                         recent_schedules=recent_schedules)

@main.route('/dashboard')
@login_required
def dashboard():
    return redirect(url_for('main.index'))

@main.route('/vehicles')
@login_required
def vehicles():
    page = request.args.get('page', 1, type=int)
    pagination = Vehicle.query.order_by(
        Vehicle.created_at.desc()
    ).paginate(page=page, per_page=20, error_out=False)
    vehicles = pagination.items
    return render_template('vehicles/list.html', 
                         vehicles=vehicles, 
                         pagination=pagination)

@main.route('/vehicles/<int:id>')
@login_required
def vehicle_detail(id):
    vehicle = Vehicle.query.get_or_404(id)
    return render_template('vehicles/detail.html', vehicle=vehicle)

@main.route('/schedules')
@login_required
def schedules():
    page = request.args.get('page', 1, type=int)
    pagination = Schedule.query.order_by(
        Schedule.created_at.desc()
    ).paginate(page=page, per_page=20, error_out=False)
    schedules = pagination.items
    return render_template('schedules/list.html', 
                         schedules=schedules, 
                         pagination=pagination)

@main.route('/maintenances')
@login_required
def maintenances():
    page = request.args.get('page', 1, type=int)
    pagination = Maintenance.query.order_by(
        Maintenance.created_at.desc()
    ).paginate(page=page, per_page=20, error_out=False)
    maintenances = pagination.items
    return render_template('maintenances/list.html', 
                         maintenances=maintenances, 
                         pagination=pagination)

@main.route('/repairs')
@login_required
def repairs():
    page = request.args.get('page', 1, type=int)
    pagination = Repair.query.order_by(
        Repair.created_at.desc()
    ).paginate(page=page, per_page=20, error_out=False)
    repairs = pagination.items
    return render_template('repairs/list.html', 
                         repairs=repairs, 
                         pagination=pagination)

@main.route('/budgets')
@login_required
def budgets():
    page = request.args.get('page', 1, type=int)
    pagination = Budget.query.order_by(
        Budget.created_at.desc()
    ).paginate(page=page, per_page=20, error_out=False)
    budgets = pagination.items
    return render_template('budgets/list.html', 
                         budgets=budgets, 
                         pagination=pagination)

@main.route('/notifications')
@login_required
def notifications():
    page = request.args.get('page', 1, type=int)
    pagination = Notification.query.filter_by(
        user_id=current_user.id
    ).order_by(
        Notification.created_at.desc()
    ).paginate(page=page, per_page=20, error_out=False)
    notifications = pagination.items
    return render_template('notifications/list.html', 
                         notifications=notifications, 
                         pagination=pagination)
