from app import app, db, User, Team, Alert, Severity, VisibilityType
from datetime import datetime, timedelta

def seed_data():
    """Seeds the database with initial data."""
    # Clean up existing data
    db.drop_all()
    db.create_all()

    # Create Teams
    team_eng = Team(name='Engineering')
    team_mkt = Team(name='Marketing')
    team_hr = Team(name='HR')

    db.session.add_all([team_eng, team_mkt, team_hr])
    db.session.commit()

    # Create Users
    user_alice = User(name='Alice', team=team_eng)
    user_bob = User(name='Bob', team=team_eng)
    user_charlie = User(name='Charlie', team=team_mkt)
    user_diana = User(name='Diana', team=team_hr)
    user_eve = User(name='Eve', team=None) # A user not in any team

    db.session.add_all([user_alice, user_bob, user_charlie, user_diana, user_eve])
    db.session.commit()

    # Create Alerts
    # 1. An alert for the entire organization
    alert_org = Alert(
        title="Welcome to the New Notification System!",
        message="This is an info alert for everyone in the company.",
        severity=Severity.INFO,
        visibility_type=VisibilityType.ORGANIZATION,
        start_time=datetime.utcnow() - timedelta(hours=3),
        expiry_time=datetime.utcnow() + timedelta(days=7)
    )

    # 2. An alert for the Engineering team
    alert_eng = Alert(
        title="Critical Security Patch Required",
        message="All engineers must apply the latest security patch to their development environments by EOD.",
        severity=Severity.CRITICAL,
        visibility_type=VisibilityType.TEAM,
        target_teams=str(team_eng.id),
        start_time=datetime.utcnow() - timedelta(minutes=10)
    )

    # 3. An alert for a specific user (Charlie)
    alert_user = Alert(
        title="Marketing Campaign Review",
        message="Charlie, please review the Q4 marketing campaign draft.",
        severity=Severity.WARNING,
        visibility_type=VisibilityType.USER,
        target_users=str(user_charlie.id),
        start_time=datetime.utcnow()
    )
    
    # 4. An expired alert
    alert_expired = Alert(
        title="Expired: Office Pizza Party",
        message="This was last week.",
        severity=Severity.INFO,
        visibility_type=VisibilityType.ORGANIZATION,
        start_time=datetime.utcnow() - timedelta(days=8),
        expiry_time=datetime.utcnow() - timedelta(days=7)
    )

    db.session.add_all([alert_org, alert_eng, alert_user, alert_expired])
    db.session.commit()

    print("Database seeded successfully!")

if __name__ == '__main__':
    with app.app_context():
        seed_data()
