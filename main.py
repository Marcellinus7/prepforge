from flask import Blueprint, render_template, session
from app.models import Exam, SubscriptionPlan, PlanPrice, AppSetting

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def landing():
    exams = Exam.query.filter_by(is_active=True).all()
    nigerian = [e for e in exams if e.category == 'nigerian']
    international = [e for e in exams if e.category == 'international']
    plans = SubscriptionPlan.query.filter_by(is_active=True).order_by(SubscriptionPlan.sort_order).all()
    
    whatsapp = AppSetting.query.filter_by(key='whatsapp_channel_url').first()
    
    return render_template('landing.html',
                           nigerian_exams=nigerian,
                           international_exams=international,
                           plans=plans,
                           whatsapp_url=whatsapp.value if whatsapp else '',
                           is_logged_in='user_id' in session)

@main_bp.route('/terms')
def terms():
    return render_template('legal/terms.html')

@main_bp.route('/privacy')
def privacy():
    return render_template('legal/privacy.html')

@main_bp.route('/faq')
def faq():
    return render_template('faq.html')
