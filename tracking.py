import secrets
from flask import url_for
from extensions import db
from models import TrackingLink, ClickLog
from datetime import datetime

def generate_unique_link(user_id, campaign_id):
    token = secrets.token_urlsafe(16)
    link = TrackingLink(token=token, user_id=user_id, campaign_id=campaign_id)
    db.session.add(link)
    db.session.commit()
    return url_for('track_click', token=token, _external=True)

def process_click(token, ip_address, user_agent):
    link = TrackingLink.query.filter_by(token=token).first()
    if not link:
        return False
    link.click_count += 1
    link.last_click_at = datetime.utcnow()
    if not link.clicked:
        link.clicked = True
        link.first_click_at = datetime.utcnow()
        link.ip_address = ip_address
        link.user_agent = user_agent
    log = ClickLog(token=token, ip_address=ip_address, user_agent=user_agent)
    db.session.add(log)
    db.session.commit()
    return True