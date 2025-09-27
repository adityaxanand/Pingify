import os
from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import create_engine
from datetime import datetime, timedelta
from enum import Enum
import abc

# --- App Initialization ---
app = Flask(__name__)
basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'database.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# --- Enums for controlled vocabularies ---
class Severity(Enum):
    INFO = "Info"
    WARNING = "Warning"
    CRITICAL = "Critical"

class VisibilityType(Enum):
    ORGANIZATION = "ORGANIZATION"
    TEAM = "TEAM"
    USER = "USER"

class UserAlertStatus(Enum):
    UNREAD = "UNREAD"
    READ = "READ"
    SNOOZED = "SNOOZED"

# --- Database Models ---
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    team_id = db.Column(db.Integer, db.ForeignKey('team.id'), nullable=True)

class Team(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    users = db.relationship('User', backref='team', lazy=True)

class Alert(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    message = db.Column(db.String(500), nullable=False)
    severity = db.Column(db.Enum(Severity), nullable=False, default=Severity.INFO)
    start_time = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    expiry_time = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Visibility fields
    visibility_type = db.Column(db.Enum(VisibilityType), nullable=False)
    target_teams = db.Column(db.String(200))  # Comma-separated list of team IDs
    target_users = db.Column(db.String(200))  # Comma-separated list of user IDs

class NotificationDelivery(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    alert_id = db.Column(db.Integer, db.ForeignKey('alert.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    sent_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    is_reminder = db.Column(db.Boolean, default=False)

class UserAlertPreference(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    alert_id = db.Column(db.Integer, db.ForeignKey('alert.id'), nullable=False)
    status = db.Column(db.Enum(UserAlertStatus), default=UserAlertStatus.UNREAD)
    snoozed_until = db.Column(db.DateTime, nullable=True)
    
    __table_args__ = (db.UniqueConstraint('user_id', 'alert_id', name='_user_alert_uc'),)


# --- Design Patterns: Strategy for Notification Channels ---
class NotificationChannel(abc.ABC):
    @abc.abstractmethod
    def send(self, user, alert):
        pass

class InAppChannel(NotificationChannel):
    def send(self, user, alert, is_reminder=False):
        """Simulates sending an in-app notification by logging it."""
        print(f"Sending In-App notification for alert '{alert.title}' to user '{user.name}'.")
        delivery = NotificationDelivery(
            alert_id=alert.id,
            user_id=user.id,
            is_reminder=is_reminder
        )
        db.session.add(delivery)
        # In a real app, this would also push to a WebSocket or similar service.
        return True

# --- Service Layer for Business Logic ---
class NotificationService:
    def __init__(self, channel: NotificationChannel):
        self.channel = channel

    def get_target_users(self, alert):
        if alert.visibility_type == VisibilityType.ORGANIZATION:
            return User.query.all()
        elif alert.visibility_type == VisibilityType.TEAM:
            team_ids = [int(tid) for tid in alert.target_teams.split(',')]
            return User.query.filter(User.team_id.in_(team_ids)).all()
        elif alert.visibility_type == VisibilityType.USER:
            user_ids = [int(uid) for uid in alert.target_users.split(',')]
            return User.query.filter(User.id.in_(user_ids)).all()
        return []

    def dispatch_alert(self, alert):
        target_users = self.get_target_users(alert)
        for user in target_users:
            # Create a preference entry if it doesn't exist
            preference = UserAlertPreference.query.filter_by(user_id=user.id, alert_id=alert.id).first()
            if not preference:
                preference = UserAlertPreference(user_id=user.id, alert_id=alert.id)
                db.session.add(preference)
            
            self.channel.send(user, alert, is_reminder=False)
        db.session.commit()

    def dispatch_reminders(self):
        """Sends reminders for active, non-snoozed, non-expired alerts."""
        now = datetime.utcnow()
        active_alerts = Alert.query.filter(Alert.start_time <= now, (Alert.expiry_time == None) | (Alert.expiry_time > now)).all()
        
        reminders_sent = 0
        for alert in active_alerts:
            target_users = self.get_target_users(alert)
            for user in target_users:
                preference = UserAlertPreference.query.filter_by(user_id=user.id, alert_id=alert.id).first()
                if not preference or preference.status == UserAlertStatus.READ:
                    continue

                # Check if snoozed
                if preference.status == UserAlertStatus.SNOOZED:
                    if preference.snoozed_until and preference.snoozed_until > now:
                        continue
                    else: # Snooze expired, reset it
                        preference.status = UserAlertStatus.UNREAD
                        preference.snoozed_until = None
                
                # Check reminder frequency (every 2 hours)
                last_delivery = NotificationDelivery.query.filter_by(user_id=user.id, alert_id=alert.id).order_by(NotificationDelivery.sent_at.desc()).first()
                if last_delivery and last_delivery.sent_at > now - timedelta(hours=2):
                    continue
                
                self.channel.send(user, alert, is_reminder=True)
                reminders_sent += 1

        db.session.commit()
        return reminders_sent

# Instantiate the service with the In-App channel
notification_service = NotificationService(InAppChannel())


# --- API Endpoints ---

@app.route('/', methods=['GET'])
def index():
    return jsonify({'message': 'Welcome to the Alerting System API'})

# Admin Endpoints
@app.route('/admin/alerts', methods=['POST'])
def create_alert():
    data = request.get_json()
    start_time = datetime.fromisoformat(data['start_time']) if 'start_time' in data else datetime.utcnow()
    expiry_time = datetime.fromisoformat(data['expiry_time']) if 'expiry_time' in data and data['expiry_time'] else None

    new_alert = Alert(
        title=data['title'],
        message=data['message'],
        severity=Severity(data['severity']),
        visibility_type=VisibilityType(data['visibility_type']),
        target_teams=data.get('target_teams'),
        target_users=data.get('target_users'),
        start_time=start_time,
        expiry_time=expiry_time
    )
    db.session.add(new_alert)
    db.session.commit()

    # Dispatch the new alert to relevant users
    notification_service.dispatch_alert(new_alert)

    return jsonify({'message': 'Alert created successfully', 'alert_id': new_alert.id}), 201

@app.route('/admin/alerts/<int:alert_id>', methods=['PUT'])
def update_alert(alert_id):
    alert = Alert.query.get_or_404(alert_id)
    data = request.get_json()
    
    alert.title = data.get('title', alert.title)
    alert.message = data.get('message', alert.message)
    alert.severity = Severity(data.get('severity', alert.severity.value))
    alert.expiry_time = datetime.fromisoformat(data['expiry_time']) if 'expiry_time' in data else alert.expiry_time
    
    db.session.commit()
    return jsonify({'message': 'Alert updated successfully'}), 200

@app.route('/admin/alerts', methods=['GET'])
def list_alerts():
    query = Alert.query
    
    # Filtering
    if 'status' in request.args:
        now = datetime.utcnow()
        if request.args['status'] == 'active':
            query = query.filter(Alert.start_time <= now, (Alert.expiry_time == None) | (Alert.expiry_time > now))
        elif request.args['status'] == 'expired':
            query = query.filter(Alert.expiry_time != None, Alert.expiry_time <= now)

    if 'severity' in request.args:
        query = query.filter(Alert.severity == Severity(request.args['severity']))

    alerts = query.order_by(Alert.created_at.desc()).all()
    
    output = []
    for alert in alerts:
        output.append({
            'id': alert.id,
            'title': alert.title,
            'message': alert.message,
            'severity': alert.severity.value,
            'start_time': alert.start_time.isoformat(),
            'expiry_time': alert.expiry_time.isoformat() if alert.expiry_time else None,
            'visibility_type': alert.visibility_type.value
        })
    return jsonify(output)

@app.route('/admin/trigger_reminders', methods=['POST'])
def trigger_reminders():
    """Endpoint to manually trigger the reminder logic for demo purposes."""
    reminders_sent = notification_service.dispatch_reminders()
    return jsonify({'message': f'Reminder check completed. {reminders_sent} reminders sent.'})


# User Endpoints
@app.route('/users/<int:user_id>/alerts', methods=['GET'])
def get_user_alerts(user_id):
    user = User.query.get_or_404(user_id)
    now = datetime.utcnow()

    # Find alerts visible to the user (org, their team, or them directly)
    org_alerts = Alert.query.filter_by(visibility_type=VisibilityType.ORGANIZATION)
    team_alerts = Alert.query.filter(Alert.visibility_type == VisibilityType.TEAM, Alert.target_teams.contains(str(user.team_id)))
    user_alerts = Alert.query.filter(Alert.visibility_type == VisibilityType.USER, Alert.target_users.contains(str(user.id)))

    all_visible_alerts_query = org_alerts.union(team_alerts, user_alerts)
    
    # Filter for active alerts
    active_alerts = all_visible_alerts_query.filter(Alert.start_time <= now, (Alert.expiry_time == None) | (Alert.expiry_time > now)).all()

    output = []
    for alert in active_alerts:
        preference = UserAlertPreference.query.filter_by(user_id=user_id, alert_id=alert.id).first()
        status = preference.status.value if preference else UserAlertStatus.UNREAD.value
        
        # Don't show snoozed alerts for today
        if status == 'SNOOZED' and preference.snoozed_until > now:
            continue
            
        output.append({
            'id': alert.id,
            'title': alert.title,
            'message': alert.message,
            'severity': alert.severity.value,
            'sent_at': alert.start_time.isoformat(), # This should ideally be from NotificationDelivery
            'status': status
        })
        
    return jsonify(output)

@app.route('/users/<int:user_id>/alerts/<int:alert_id>/read', methods=['POST'])
def mark_as_read(user_id, alert_id):
    preference = UserAlertPreference.query.filter_by(user_id=user_id, alert_id=alert_id).first()
    if not preference:
        preference = UserAlertPreference(user_id=user_id, alert_id=alert_id)
        db.session.add(preference)
        
    preference.status = UserAlertStatus.READ
    preference.snoozed_until = None
    db.session.commit()
    return jsonify({'message': 'Alert marked as read.'})

@app.route('/users/<int:user_id>/alerts/<int:alert_id>/snooze', methods=['POST'])
def snooze_alert(user_id, alert_id):
    preference = UserAlertPreference.query.filter_by(user_id=user_id, alert_id=alert_id).first()
    if not preference:
        preference = UserAlertPreference(user_id=user_id, alert_id=alert_id)
        db.session.add(preference)

    preference.status = UserAlertStatus.SNOOZED
    # Snooze until the end of the current day (UTC)
    end_of_day = datetime.utcnow().replace(hour=23, minute=59, second=59, microsecond=999999)
    preference.snoozed_until = end_of_day
    
    db.session.commit()
    return jsonify({'message': f'Alert snoozed until {end_of_day.isoformat()}.'})

# Analytics Endpoint
@app.route('/analytics', methods=['GET'])
def get_analytics():
    total_alerts = Alert.query.count()
    total_delivered = NotificationDelivery.query.count()
    
    read_count = UserAlertPreference.query.filter_by(status=UserAlertStatus.READ).count()
    snoozed_count = UserAlertPreference.query.filter_by(status=UserAlertStatus.SNOOZED).count()

    severity_breakdown = db.session.query(Alert.severity, db.func.count(Alert.severity)).group_by(Alert.severity).all()
    severity_map = {sev.value: count for sev, count in severity_breakdown}

    return jsonify({
        'total_alerts_created': total_alerts,
        'total_notifications_delivered': total_delivered,
        'total_alerts_read': read_count,
        'total_alerts_snoozed': snoozed_count,
        'breakdown_by_severity': {
            'Info': severity_map.get('Info', 0),
            'Warning': severity_map.get('Warning', 0),
            'Critical': severity_map.get('Critical', 0),
        }
    })

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
