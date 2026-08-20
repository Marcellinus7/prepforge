from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify, current_app
from app.routes.auth import login_required
from app.models import (db, User, Profile, Exam, Subject, Topic, Question, Note, TestSession, 
                        TestAnswer, StudySession, Subscription, SubscriptionPlan, PlanPrice,
                        PaymentSubmission, ReceivingAccount, SupportTicket, Notification,
                        QuestionCredit, QuestionReport)
from datetime import datetime, date, timedelta
from werkzeug.utils import secure_filename
import os
import json
import uuid

student_bp = Blueprint('student', __name__)

ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_current_user():
    return User.query.get(session.get('user_id'))

@student_bp.route('/')
@login_required
def dashboard():
    user = get_current_user()
    if not user.onboarding_complete and not user.is_super_admin():
        return redirect(url_for('student.onboarding'))
    
    profile = user.profile
    exam = profile.exam if profile else None
    days_remaining = None
    if profile and profile.target_exam_date:
        delta = profile.target_exam_date - date.today()
        days_remaining = max(0, delta.days)
    
    sub = user.get_active_subscription()
    recent_tests = user.test_sessions.filter_by(status='submitted').order_by(TestSession.submitted_at.desc()).limit(5).all()
    
    today_sessions = StudySession.query.filter_by(
        user_id=user.id, 
        scheduled_date=date.today()
    ).all()
    
    # Weak topics mock based on recent performance
    weak_topics = []  # Would be computed from TestAnswer analysis
    
    return render_template('student/dashboard.html',
                           user=user,
                           profile=profile,
                           exam=exam,
                           days_remaining=days_remaining,
                           subscription=sub,
                           recent_tests=recent_tests,
                           today_sessions=today_sessions,
                           weak_topics=weak_topics,
                           questions_remaining=user.questions_remaining())

@student_bp.route('/onboarding', methods=['GET', 'POST'])
@login_required
def onboarding():
    user = get_current_user()
    if user.onboarding_complete and not request.args.get('edit'):
        return redirect(url_for('student.dashboard'))
    
    exams = Exam.query.filter_by(is_active=True).all()
    
    if request.method == 'POST':
        profile = user.profile or Profile(user_id=user.id)
        if not user.profile:
            db.session.add(profile)
        
        user.name = request.form.get('name', user.name).strip()
        user.country = request.form.get('country', 'Nigeria')
        user.currency = request.form.get('currency', 'NGN')
        user.academic_level = request.form.get('academic_level', '')
        
        exam_id = request.form.get('exam_id')
        if exam_id:
            profile.selected_exam_id = int(exam_id)
        
        target_date = request.form.get('target_exam_date')
        if target_date:
            try:
                profile.target_exam_date = datetime.strptime(target_date, '%Y-%m-%d').date()
            except:
                pass
        
        subjects = request.form.getlist('subjects')
        profile.set_subjects([int(s) for s in subjects if s.isdigit()])
        profile.study_goals = request.form.get('study_goals', '')
        
        user.onboarding_complete = True
        db.session.commit()
        
        flash('Profile updated successfully!', 'success')
        return redirect(url_for('student.dashboard'))
    
    return render_template('student/onboarding.html', user=user, exams=exams)

@student_bp.route('/exams')
@login_required
def explore_exams():
    exams = Exam.query.filter_by(is_active=True).all()
    nigerian = [e for e in exams if e.category == 'nigerian']
    international = [e for e in exams if e.category == 'international']
    return render_template('student/exams.html', nigerian=nigerian, international=international)

@student_bp.route('/exams/<slug>')
@login_required
def exam_detail(slug):
    exam = Exam.query.filter_by(slug=slug, is_active=True).first_or_404()
    subjects = Subject.query.filter_by(exam_id=exam.id, is_active=True).all()
    return render_template('student/exam_detail.html', exam=exam, subjects=subjects)

@student_bp.route('/practice')
@login_required
def practice():
    user = get_current_user()
    exams = Exam.query.filter_by(is_active=True).all()
    return render_template('student/practice.html', user=user, exams=exams)

@student_bp.route('/practice/generate', methods=['POST'])
@login_required
def generate_questions():
    user = get_current_user()
    
    if user.questions_remaining() <= 0 and not user.is_super_admin():
        return jsonify({'error': 'Your practice question allowance has been used. Please upgrade your plan.'}), 403
    
    data = request.get_json() or request.form
    exam_id = data.get('exam_id')
    subject_id = data.get('subject_id')
    topic_id = data.get('topic_id')
    num_questions = min(int(data.get('num_questions', 10)), 50)
    difficulty = data.get('difficulty', 'medium')
    question_type = data.get('question_type', 'multiple_choice')
    
    # Check credits
    remaining = user.questions_remaining()
    if not user.is_super_admin() and remaining < num_questions:
        num_questions = remaining
    
    # Generate AI questions (mock for MVP - architecture ready for real AI)
    from app.services.ai_service import generate_practice_questions
    questions = generate_practice_questions(
        exam_id=exam_id,
        subject_id=subject_id,
        topic_id=topic_id,
        num=num_questions,
        difficulty=difficulty,
        qtype=question_type,
        user_id=user.id
    )
    
    # Deduct credits
    if not user.is_super_admin() and user.question_credits:
        user.question_credits.remaining = max(0, user.question_credits.remaining - len(questions))
        user.question_credits.total_used += len(questions)
        user.question_credits.last_updated = datetime.utcnow()
        db.session.commit()
    
    return jsonify({
        'questions': [q.to_dict(include_answer=False) for q in questions],
        'remaining': user.questions_remaining(),
        'session_ready': True
    })

@student_bp.route('/cbt/start', methods=['POST'])
@login_required
def cbt_start():
    user = get_current_user()
    data = request.get_json() or {}
    question_ids = data.get('question_ids', [])
    time_limit = data.get('time_limit_minutes')
    mode = data.get('mode', 'cbt')
    
    if not question_ids:
        return jsonify({'error': 'No questions provided'}), 400
    
    session_obj = TestSession(
        user_id=user.id,
        exam_id=data.get('exam_id'),
        subject_id=data.get('subject_id'),
        topic_id=data.get('topic_id'),
        mode=mode,
        total_questions=len(question_ids),
        time_limit_minutes=time_limit,
        status='in_progress'
    )
    db.session.add(session_obj)
    db.session.flush()
    
    for qid in question_ids:
        ans = TestAnswer(session_id=session_obj.id, question_id=qid)
        db.session.add(ans)
    
    db.session.commit()
    
    return jsonify({'session_id': session_obj.id, 'redirect': url_for('student.cbt_take', session_id=session_obj.id)})

@student_bp.route('/cbt/<int:session_id>')
@login_required
def cbt_take(session_id):
    user = get_current_user()
    ts = TestSession.query.filter_by(id=session_id, user_id=user.id).first_or_404()
    if ts.status != 'in_progress':
        return redirect(url_for('student.cbt_result', session_id=session_id))
    
    answers = TestAnswer.query.filter_by(session_id=session_id).all()
    questions = []
    for a in answers:
        q = Question.query.get(a.question_id)
        if q:
            questions.append({
                'answer_id': a.id,
                'question': q.to_dict(include_answer=False),
                'user_answer': a.user_answer,
                'is_flagged': a.is_flagged
            })
    
    return render_template('student/cbt.html', session=ts, questions=questions)

@student_bp.route('/cbt/<int:session_id>/save', methods=['POST'])
@login_required
def cbt_save(session_id):
    user = get_current_user()
    ts = TestSession.query.filter_by(id=session_id, user_id=user.id).first_or_404()
    data = request.get_json()
    
    for item in data.get('answers', []):
        ans = TestAnswer.query.filter_by(id=item['answer_id'], session_id=session_id).first()
        if ans:
            ans.user_answer = item.get('answer')
            ans.is_flagged = item.get('flagged', False)
    
    db.session.commit()
    return jsonify({'ok': True})

@student_bp.route('/cbt/<int:session_id>/submit', methods=['POST'])
@login_required
def cbt_submit(session_id):
    user = get_current_user()
    ts = TestSession.query.filter_by(id=session_id, user_id=user.id).first_or_404()
    
    if ts.status != 'in_progress':
        return jsonify({'error': 'Already submitted'}), 400
    
    answers = TestAnswer.query.filter_by(session_id=session_id).all()
    correct = 0
    incorrect = 0
    unanswered = 0
    
    for ans in answers:
        q = Question.query.get(ans.question_id)
        if not ans.user_answer or ans.user_answer.strip() == '':
            unanswered += 1
            ans.is_correct = False
        elif q and str(ans.user_answer).strip().lower() == str(q.correct_answer).strip().lower():
            correct += 1
            ans.is_correct = True
        else:
            incorrect += 1
            ans.is_correct = False
    
    total = len(answers)
    ts.correct_count = correct
    ts.incorrect_count = incorrect
    ts.unanswered_count = unanswered
    ts.score = correct
    ts.percentage = round((correct / total * 100) if total else 0, 1)
    ts.submitted_at = datetime.utcnow()
    ts.status = 'submitted'
    if ts.started_at:
        ts.time_used_seconds = int((ts.submitted_at - ts.started_at).total_seconds())
    
    db.session.commit()
    
    return jsonify({
        'redirect': url_for('student.cbt_result', session_id=session_id),
        'score': correct,
        'percentage': ts.percentage
    })

@student_bp.route('/cbt/<int:session_id>/result')
@login_required
def cbt_result(session_id):
    user = get_current_user()
    ts = TestSession.query.filter_by(id=session_id, user_id=user.id).first_or_404()
    answers = TestAnswer.query.filter_by(session_id=session_id).all()
    
    details = []
    for a in answers:
        q = Question.query.get(a.question_id)
        details.append({
            'question': q.to_dict(include_answer=True) if q else {},
            'user_answer': a.user_answer,
            'is_correct': a.is_correct,
            'is_flagged': a.is_flagged
        })
    
    return render_template('student/cbt_result.html', session=ts, details=details)

@student_bp.route('/notes')
@login_required
def notes():
    user = get_current_user()
    notes_list = user.notes.order_by(Note.created_at.desc()).all()
    return render_template('student/notes.html', notes=notes_list)

@student_bp.route('/notes/upload', methods=['POST'])
@login_required
def notes_upload():
    user = get_current_user()
    
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    
    file = request.files['file']
    if file.filename == '' or not allowed_file(file.filename):
        return jsonify({'error': 'Invalid file type. Allowed: PDF, PNG, JPG, JPEG'}), 400
    
    filename = secure_filename(file.filename)
    unique_name = f"{user.id}_{uuid.uuid4().hex[:12]}_{filename}"
    filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], unique_name)
    file.save(filepath)
    
    note = Note(
        user_id=user.id,
        title=request.form.get('title') or filename,
        file_path=unique_name,
        file_type='pdf' if filename.lower().endswith('.pdf') else 'image',
        original_filename=filename,
        status='processing'
    )
    db.session.add(note)
    db.session.commit()
    
    # Process asynchronously in real system; here sync mock
    from app.services.note_service import process_note
    try:
        process_note(note.id)
    except Exception as e:
        note.status = 'failed'
        note.error_message = str(e)
        db.session.commit()
        return jsonify({'error': 'Processing failed. Please retry.', 'note_id': note.id}), 500
    
    return jsonify({'ok': True, 'note': note.to_dict()})

@student_bp.route('/notes/<int:note_id>/generate', methods=['POST'])
@login_required
def notes_generate(note_id):
    user = get_current_user()
    note = Note.query.filter_by(id=note_id, user_id=user.id).first_or_404()
    
    if note.status != 'ready':
        return jsonify({'error': 'Note is not ready for question generation'}), 400
    
    data = request.get_json() or {}
    topics = data.get('topics', [])
    num = min(int(data.get('num_questions', 10)), 30)
    
    if user.questions_remaining() < num and not user.is_super_admin():
        return jsonify({'error': 'Insufficient question credits'}), 403
    
    from app.services.ai_service import generate_from_notes
    questions = generate_from_notes(note, topics, num, user.id)
    
    if not user.is_super_admin() and user.question_credits:
        user.question_credits.remaining = max(0, user.question_credits.remaining - len(questions))
        user.question_credits.total_used += len(questions)
        db.session.commit()
    
    return jsonify({
        'questions': [q.to_dict() for q in questions],
        'remaining': user.questions_remaining()
    })

@student_bp.route('/progress')
@login_required
def progress():
    user = get_current_user()
    sessions = user.test_sessions.filter_by(status='submitted').order_by(TestSession.submitted_at.desc()).limit(50).all()
    
    total_attempted = sum(s.total_questions or 0 for s in sessions)
    total_correct = sum(s.correct_count or 0 for s in sessions)
    avg_score = round(sum(s.percentage or 0 for s in sessions) / len(sessions), 1) if sessions else 0
    
    return render_template('student/progress.html',
                           user=user,
                           sessions=sessions,
                           total_attempted=total_attempted,
                           total_correct=total_correct,
                           avg_score=avg_score,
                           streak=user.profile.study_streak if user.profile else 0)

@student_bp.route('/study-planner')
@login_required
def study_planner():
    user = get_current_user()
    today = date.today()
    sessions = StudySession.query.filter_by(user_id=user.id).order_by(StudySession.scheduled_date).all()
    return render_template('student/study_planner.html', user=user, sessions=sessions, today=today)

@student_bp.route('/study-planner/add', methods=['POST'])
@login_required
def study_add():
    user = get_current_user()
    data = request.form
    
    session_obj = StudySession(
        user_id=user.id,
        title=data.get('title', 'Study Session'),
        scheduled_date=datetime.strptime(data.get('date'), '%Y-%m-%d').date(),
        start_time=data.get('start_time', '09:00'),
        duration_minutes=int(data.get('duration', 60)),
        goal=data.get('goal', ''),
        subject_id=int(data['subject_id']) if data.get('subject_id') else None,
        is_recurring=data.get('recurring') == 'on'
    )
    db.session.add(session_obj)
    db.session.commit()
    flash('Study session added!', 'success')
    return redirect(url_for('student.study_planner'))

@student_bp.route('/subscription')
@login_required
def subscription():
    user = get_current_user()
    plans = SubscriptionPlan.query.filter_by(is_active=True).order_by(SubscriptionPlan.sort_order).all()
    currency = user.currency or 'USD'
    current_sub = user.get_active_subscription()
    return render_template('student/subscription.html', user=user, plans=plans, currency=currency, current_sub=current_sub)

@student_bp.route('/subscription/pay/<int:plan_id>', methods=['GET', 'POST'])
@login_required
def subscription_pay(plan_id):
    user = get_current_user()
    plan = SubscriptionPlan.query.get_or_404(plan_id)
    currency = request.args.get('currency') or user.currency or 'USD'
    
    price = PlanPrice.query.filter_by(plan_id=plan.id, currency=currency).first()
    if not price:
        price = PlanPrice.query.filter_by(plan_id=plan.id, currency='USD').first()
        currency = 'USD'
    
    account = ReceivingAccount.query.filter_by(currency=currency, is_active=True).first()
    
    if request.method == 'POST':
        # Handle payment verification submission
        if 'receipt' not in request.files:
            flash('Receipt is required.', 'error')
            return redirect(request.url)
        
        file = request.files['receipt']
        if file.filename == '':
            flash('Receipt is required.', 'error')
            return redirect(request.url)
        
        filename = secure_filename(file.filename)
        unique = f"receipt_{user.id}_{uuid.uuid4().hex[:10]}_{filename}"
        path = os.path.join(current_app.config['UPLOAD_FOLDER'], unique)
        file.save(path)
        
        payment = PaymentSubmission(
            user_id=user.id,
            plan_id=plan.id,
            plan_name=plan.name,
            amount=price.amount if price else 0,
            currency=currency,
            payment_method=request.form.get('payment_method', 'bank_transfer'),
            student_name=request.form.get('student_name', user.name),
            transaction_reference=request.form.get('transaction_reference', ''),
            payment_date=datetime.strptime(request.form.get('payment_date'), '%Y-%m-%d').date() if request.form.get('payment_date') else date.today(),
            receipt_path=unique,
            status='pending'
        )
        db.session.add(payment)
        db.session.commit()
        
        # Notify
        notif = Notification(
            user_id=user.id,
            title='Payment Verification Pending',
            message=f'Your payment for {plan.name} is being verified. You will be notified once approved.',
            type='payment'
        )
        db.session.add(notif)
        db.session.commit()
        
        flash('Payment submitted for verification. You will be notified once approved by the admin.', 'success')
        return redirect(url_for('student.subscription'))
    
    return render_template('student/payment.html', user=user, plan=plan, price=price, currency=currency, account=account)

@student_bp.route('/profile')
@login_required
def profile():
    user = get_current_user()
    return render_template('student/profile.html', user=user)

@student_bp.route('/settings')
@login_required
def settings():
    user = get_current_user()
    return render_template('student/settings.html', user=user)

@student_bp.route('/support', methods=['GET', 'POST'])
@login_required
def support():
    user = get_current_user()
    if request.method == 'POST':
        ticket = SupportTicket(
            user_id=user.id,
            subject=request.form.get('subject', 'Support Request'),
            category=request.form.get('category', 'Other'),
            message=request.form.get('message', '')
        )
        if 'attachment' in request.files and request.files['attachment'].filename:
            f = request.files['attachment']
            fname = f"support_{user.id}_{uuid.uuid4().hex[:8]}_{secure_filename(f.filename)}"
            f.save(os.path.join(current_app.config['UPLOAD_FOLDER'], fname))
            ticket.attachment_path = fname
        
        db.session.add(ticket)
        db.session.commit()
        flash('Support ticket submitted. We will respond soon.', 'success')
        return redirect(url_for('student.support'))
    
    tickets = user.support_tickets.order_by(SupportTicket.created_at.desc()).all()
    return render_template('student/support.html', user=user, tickets=tickets)

@student_bp.route('/videos')
@login_required
def videos():
    user = get_current_user()
    # YouTube recommendations - architecture ready; requires YOUTUBE_API_KEY
    from app.services.youtube_service import get_recommendations
    recs = get_recommendations(user)
    return render_template('student/videos.html', user=user, videos=recs)
