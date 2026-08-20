from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify, current_app
from app.routes.auth import login_required, admin_required, super_admin_required
from app.models import (db, User, Exam, Subject, Topic, Question, SubscriptionPlan, PlanPrice,
                        PaymentSubmission, ReceivingAccount, SupportTicket, AppSetting,
                        Subscription, QuestionCredit, Notification, Announcement)
from datetime import datetime, timedelta
from werkzeug.utils import secure_filename
import json

admin_bp = Blueprint('admin', __name__)

def get_admin():
    return User.query.get(session.get('user_id'))

@admin_bp.route('/')
@admin_required
def dashboard():
    total_students = User.query.filter_by(role='student').count()
    active_subs = Subscription.query.filter_by(status='active').count()
    pending_payments = PaymentSubmission.query.filter_by(status='pending').count()
    total_questions = Question.query.count()
    open_tickets = SupportTicket.query.filter(SupportTicket.status.in_(['pending', 'in_progress'])).count()
    
    recent_payments = PaymentSubmission.query.order_by(PaymentSubmission.created_at.desc()).limit(10).all()
    recent_users = User.query.order_by(User.created_at.desc()).limit(10).all()
    
    return render_template('admin/dashboard.html',
                           total_students=total_students,
                           active_subs=active_subs,
                           pending_payments=pending_payments,
                           total_questions=total_questions,
                           open_tickets=open_tickets,
                           recent_payments=recent_payments,
                           recent_users=recent_users)

@admin_bp.route('/users')
@admin_required
def users():
    users_list = User.query.order_by(User.created_at.desc()).all()
    return render_template('admin/users.html', users=users_list)

@admin_bp.route('/payments')
@admin_required
def payments():
    status = request.args.get('status', 'pending')
    payments_list = PaymentSubmission.query.filter_by(status=status).order_by(PaymentSubmission.created_at.desc()).all()
    return render_template('admin/payments.html', payments=payments_list, current_status=status)

@admin_bp.route('/payments/<int:payment_id>/approve', methods=['POST'])
@admin_required
def approve_payment(payment_id):
    payment = PaymentSubmission.query.get_or_404(payment_id)
    if payment.status != 'pending':
        flash('Payment already processed.', 'error')
        return redirect(url_for('admin.payments'))
    
    admin = get_admin()
    plan = SubscriptionPlan.query.get(payment.plan_id) if payment.plan_id else None
    
    # Activate subscription
    end_date = datetime.utcnow() + timedelta(days=plan.duration_days if plan else 30)
    
    # Deactivate previous active
    for sub in Subscription.query.filter_by(user_id=payment.user_id, status='active').all():
        sub.status = 'expired'
    
    sub = Subscription(
        user_id=payment.user_id,
        plan_id=payment.plan_id,
        plan_name=payment.plan_name,
        status='active',
        start_date=datetime.utcnow(),
        end_date=end_date,
        question_allowance=plan.question_allowance if plan else 200
    )
    db.session.add(sub)
    
    # Add credits
    credit = QuestionCredit.query.filter_by(user_id=payment.user_id).first()
    if not credit:
        credit = QuestionCredit(user_id=payment.user_id, remaining=0)
        db.session.add(credit)
    credit.remaining += (plan.question_allowance if plan else 200)
    credit.last_updated = datetime.utcnow()
    
    payment.status = 'approved'
    payment.reviewed_by = admin.id
    payment.reviewed_at = datetime.utcnow()
    
    # Notify student
    notif = Notification(
        user_id=payment.user_id,
        title='Payment Approved!',
        message=f'Your payment for {payment.plan_name} has been approved. Your subscription is now active until {end_date.strftime("%B %d, %Y")}.',
        type='payment',
        link='/app/subscription'
    )
    db.session.add(notif)
    
    db.session.commit()
    flash(f'Payment #{payment.id} approved. Subscription activated.', 'success')
    return redirect(url_for('admin.payments'))

@admin_bp.route('/payments/<int:payment_id>/reject', methods=['POST'])
@admin_required
def reject_payment(payment_id):
    payment = PaymentSubmission.query.get_or_404(payment_id)
    reason = request.form.get('reason', 'Payment could not be verified.')
    
    payment.status = 'rejected'
    payment.admin_note = reason
    payment.reviewed_by = get_admin().id
    payment.reviewed_at = datetime.utcnow()
    
    notif = Notification(
        user_id=payment.user_id,
        title='Payment Rejected',
        message=f'Your payment for {payment.plan_name} was rejected. Reason: {reason}. Please contact support or resubmit.',
        type='payment'
    )
    db.session.add(notif)
    db.session.commit()
    
    flash('Payment rejected.', 'success')
    return redirect(url_for('admin.payments'))

@admin_bp.route('/receiving-accounts', methods=['GET', 'POST'])
@super_admin_required
def receiving_accounts():
    if request.method == 'POST':
        currency = request.form.get('currency')
        account = ReceivingAccount.query.filter_by(currency=currency).first()
        if not account:
            account = ReceivingAccount(currency=currency)
            db.session.add(account)
        
        account.bank_name = request.form.get('bank_name', '')
        account.account_name = request.form.get('account_name', '')
        account.account_number = request.form.get('account_number', '')
        account.iban = request.form.get('iban', '')
        account.sort_code = request.form.get('sort_code', '')
        account.routing_number = request.form.get('routing_number', '')
        account.bic_swift = request.form.get('bic_swift', '')
        account.bank_address = request.form.get('bank_address', '')
        account.payment_instructions = request.form.get('payment_instructions', '')
        account.is_active = True
        account.updated_at = datetime.utcnow()
        
        db.session.commit()
        flash(f'Receiving account for {currency} updated.', 'success')
        return redirect(url_for('admin.receiving_accounts'))
    
    accounts = ReceivingAccount.query.all()
    return render_template('admin/receiving_accounts.html', accounts=accounts)

@admin_bp.route('/plans', methods=['GET', 'POST'])
@admin_required
def plans():
    if request.method == 'POST':
        # Update plan prices etc.
        plan_id = request.form.get('plan_id')
        plan = SubscriptionPlan.query.get(plan_id)
        if plan:
            for curr in ['USD', 'NGN', 'GBP', 'EUR']:
                amt = request.form.get(f'price_{curr}')
                if amt is not None:
                    price = PlanPrice.query.filter_by(plan_id=plan.id, currency=curr).first()
                    if price:
                        price.amount = float(amt)
                    else:
                        db.session.add(PlanPrice(plan_id=plan.id, currency=curr, amount=float(amt or 0)))
            db.session.commit()
            flash('Plan prices updated.', 'success')
    
    plans_list = SubscriptionPlan.query.order_by(SubscriptionPlan.sort_order).all()
    return render_template('admin/plans.html', plans=plans_list)

@admin_bp.route('/exams')
@admin_required
def exams():
    exams_list = Exam.query.order_by(Exam.name).all()
    return render_template('admin/exams.html', exams=exams_list)

@admin_bp.route('/exams/add', methods=['POST'])
@admin_required
def exam_add():
    name = request.form.get('name')
    slug = request.form.get('slug') or name.lower().replace(' ', '-')
    category = request.form.get('category', 'nigerian')
    description = request.form.get('description', '')
    
    if Exam.query.filter_by(slug=slug).first():
        flash('Exam with this slug already exists.', 'error')
    else:
        exam = Exam(name=name, slug=slug, category=category, description=description, is_active=True)
        db.session.add(exam)
        db.session.commit()
        flash('Exam added.', 'success')
    return redirect(url_for('admin.exams'))

@admin_bp.route('/grant-access', methods=['GET', 'POST'])
@super_admin_required
def grant_access():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        plan_slug = request.form.get('plan')
        days = int(request.form.get('days', 30))
        questions = int(request.form.get('questions', 500))
        reason = request.form.get('reason', 'Manual grant by Super Admin')
        
        user = User.query.filter_by(email=email).first()
        if not user:
            flash('User not found.', 'error')
            return redirect(url_for('admin.grant_access'))
        
        plan = SubscriptionPlan.query.filter_by(slug=plan_slug).first()
        
        for s in Subscription.query.filter_by(user_id=user.id, status='active').all():
            s.status = 'expired'
        
        sub = Subscription(
            user_id=user.id,
            plan_id=plan.id if plan else None,
            plan_name=plan.name if plan else 'Custom Grant',
            status='active',
            start_date=datetime.utcnow(),
            end_date=datetime.utcnow() + timedelta(days=days),
            question_allowance=questions,
            is_manual_grant=True,
            grant_reason=reason
        )
        db.session.add(sub)
        
        credit = QuestionCredit.query.filter_by(user_id=user.id).first()
        if not credit:
            credit = QuestionCredit(user_id=user.id, remaining=0)
            db.session.add(credit)
        credit.remaining += questions
        
        notif = Notification(
            user_id=user.id,
            title='Premium Access Granted',
            message=f'You have been granted {plan.name if plan else "premium"} access for {days} days with {questions} questions. Reason: {reason}',
            type='system'
        )
        db.session.add(notif)
        db.session.commit()
        
        flash(f'Access granted to {email}.', 'success')
        return redirect(url_for('admin.grant_access'))
    
    return render_template('admin/grant_access.html')

@admin_bp.route('/preview/<plan_type>')
@super_admin_required
def preview(plan_type):
    # Preview mode - set session flag
    session['preview_mode'] = plan_type
    session['preview_original_role'] = session.get('user_role')
    flash(f'Preview mode: {plan_type}. Click Exit Preview to return.', 'info')
    return redirect(url_for('student.dashboard'))

@admin_bp.route('/exit-preview')
@login_required
def exit_preview():
    session.pop('preview_mode', None)
    session.pop('preview_original_role', None)
    return redirect(url_for('admin.dashboard'))

@admin_bp.route('/settings', methods=['GET', 'POST'])
@super_admin_required
def settings():
    if request.method == 'POST':
        for key in ['whatsapp_channel_url', 'support_email', 'youtube_api_key']:
            val = request.form.get(key)
            if val is not None:
                setting = AppSetting.query.filter_by(key=key).first()
                if setting:
                    setting.value = val
                else:
                    db.session.add(AppSetting(key=key, value=val))
        db.session.commit()
        flash('Settings updated.', 'success')
    
    settings_dict = {s.key: s.value for s in AppSetting.query.all()}
    return render_template('admin/settings.html', settings=settings_dict)

@admin_bp.route('/support')
@admin_required
def support():
    tickets = SupportTicket.query.order_by(SupportTicket.created_at.desc()).all()
    return render_template('admin/support.html', tickets=tickets)

@admin_bp.route('/support/<int:ticket_id>', methods=['GET', 'POST'])
@admin_required
def support_ticket(ticket_id):
    ticket = SupportTicket.query.get_or_404(ticket_id)
    if request.method == 'POST':
        ticket.admin_reply = request.form.get('reply', '')
        ticket.status = request.form.get('status', ticket.status)
        ticket.internal_notes = request.form.get('internal_notes', ticket.internal_notes)
        ticket.updated_at = datetime.utcnow()
        db.session.commit()
        flash('Ticket updated.', 'success')
        return redirect(url_for('admin.support_ticket', ticket_id=ticket_id))
    
    return render_template('admin/support_ticket.html', ticket=ticket)
