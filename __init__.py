from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash, check_password_hash
import json

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=True)
    name = db.Column(db.String(150), nullable=False)
    role = db.Column(db.String(20), default='student')  # student, admin, super_admin
    country = db.Column(db.String(100), default='Nigeria')
    currency = db.Column(db.String(10), default='NGN')
    academic_level = db.Column(db.String(100))
    google_id = db.Column(db.String(255), unique=True, nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    onboarding_complete = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    
    # Relationships
    profile = db.relationship('Profile', backref='user', uselist=False, cascade='all, delete-orphan')
    subscriptions = db.relationship('Subscription', backref='user', lazy='dynamic')
    notes = db.relationship('Note', backref='user', lazy='dynamic')
    test_sessions = db.relationship('TestSession', backref='user', lazy='dynamic')
    study_sessions = db.relationship('StudySession', backref='user', lazy='dynamic')
    payments = db.relationship('PaymentSubmission', foreign_keys='PaymentSubmission.user_id', backref='user', lazy='dynamic')
    support_tickets = db.relationship('SupportTicket', backref='user', lazy='dynamic')
    notifications = db.relationship('Notification', backref='user', lazy='dynamic')
    question_credits = db.relationship('QuestionCredit', backref='user', uselist=False, cascade='all, delete-orphan')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        if not self.password_hash:
            return False
        return check_password_hash(self.password_hash, password)
    
    def is_super_admin(self):
        return self.role == 'super_admin' or self.email == 'prepforgeteams@gmail.com'
    
    def is_admin(self):
        return self.role in ('admin', 'super_admin') or self.is_super_admin()
    
    def has_active_subscription(self):
        if self.is_super_admin():
            return True
        sub = self.subscriptions.filter_by(status='active').order_by(Subscription.end_date.desc()).first()
        if sub and sub.end_date and sub.end_date > datetime.utcnow():
            return True
        return False
    
    def get_active_subscription(self):
        if self.is_super_admin():
            return type('obj', (object,), {
                'plan_name': 'Lifetime Admin Access',
                'status': 'active',
                'end_date': None,
                'days_remaining': 99999
            })()
        return self.subscriptions.filter_by(status='active').order_by(Subscription.end_date.desc()).first()
    
    def questions_remaining(self):
        if self.is_super_admin():
            return 999999
        if self.question_credits:
            return max(0, self.question_credits.remaining)
        return 10  # free default
    
    def to_dict(self):
        return {
            'id': self.id,
            'email': self.email,
            'name': self.name,
            'role': self.role if not self.is_super_admin() else 'super_admin',
            'country': self.country,
            'currency': self.currency,
            'academic_level': self.academic_level,
            'onboarding_complete': self.onboarding_complete,
            'is_super_admin': self.is_super_admin(),
            'questions_remaining': self.questions_remaining(),
            'has_active_subscription': self.has_active_subscription()
        }


class Profile(db.Model):
    __tablename__ = 'profiles'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True, nullable=False)
    selected_exam_id = db.Column(db.Integer, db.ForeignKey('exams.id'), nullable=True)
    target_exam_date = db.Column(db.Date, nullable=True)
    subjects = db.Column(db.Text, default='[]')  # JSON list of subject ids
    study_goals = db.Column(db.Text)
    study_streak = db.Column(db.Integer, default=0)
    last_study_date = db.Column(db.Date, nullable=True)
    notification_prefs = db.Column(db.Text, default='{"email":true,"push":true,"study":true,"payment":true}')
    
    exam = db.relationship('Exam', backref='profiles')
    
    def get_subjects(self):
        try:
            return json.loads(self.subjects or '[]')
        except:
            return []
    
    def set_subjects(self, subject_ids):
        self.subjects = json.dumps(subject_ids)


class Exam(db.Model):
    __tablename__ = 'exams'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    slug = db.Column(db.String(150), unique=True, nullable=False)
    category = db.Column(db.String(50), default='nigerian')  # nigerian, international
    description = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    structure_config = db.Column(db.Text, default='{}')  # JSON for simulation structure
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    subjects = db.relationship('Subject', backref='exam', lazy='dynamic', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'slug': self.slug,
            'category': self.category,
            'description': self.description,
            'is_active': self.is_active
        }


class Subject(db.Model):
    __tablename__ = 'subjects'
    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey('exams.id'), nullable=False)
    name = db.Column(db.String(150), nullable=False)
    slug = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    
    topics = db.relationship('Topic', backref='subject', lazy='dynamic', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'exam_id': self.exam_id,
            'name': self.name,
            'slug': self.slug,
            'description': self.description
        }


class Topic(db.Model):
    __tablename__ = 'topics'
    id = db.Column(db.Integer, primary_key=True)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=False)
    name = db.Column(db.String(200), nullable=False)
    slug = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    
    def to_dict(self):
        return {
            'id': self.id,
            'subject_id': self.subject_id,
            'name': self.name,
            'slug': self.slug
        }


class Question(db.Model):
    __tablename__ = 'questions'
    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey('exams.id'), nullable=True)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=True)
    topic_id = db.Column(db.Integer, db.ForeignKey('topics.id'), nullable=True)
    question_text = db.Column(db.Text, nullable=False)
    question_type = db.Column(db.String(50), default='multiple_choice')  # multiple_choice, true_false, short_answer, essay
    options = db.Column(db.Text)  # JSON list
    correct_answer = db.Column(db.Text)
    explanation = db.Column(db.Text)
    difficulty = db.Column(db.String(20), default='medium')  # easy, medium, hard
    source = db.Column(db.String(50), default='ai_generated')  # ai_generated, verified_bank, admin_added
    source_label = db.Column(db.String(100), default='AI Generated Practice')
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    
    options_rel = db.relationship('QuestionOption', backref='question', cascade='all, delete-orphan')
    
    def get_options(self):
        try:
            return json.loads(self.options or '[]')
        except:
            return []
    
    def to_dict(self, include_answer=False):
        data = {
            'id': self.id,
            'question_text': self.question_text,
            'question_type': self.question_type,
            'options': self.get_options(),
            'difficulty': self.difficulty,
            'source': self.source,
            'source_label': self.source_label,
            'subject_id': self.subject_id,
            'topic_id': self.topic_id
        }
        if include_answer:
            data['correct_answer'] = self.correct_answer
            data['explanation'] = self.explanation
        return data


class QuestionOption(db.Model):
    __tablename__ = 'question_options'
    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(db.Integer, db.ForeignKey('questions.id'), nullable=False)
    option_text = db.Column(db.Text, nullable=False)
    is_correct = db.Column(db.Boolean, default=False)
    order = db.Column(db.Integer, default=0)


class Note(db.Model):
    __tablename__ = 'notes'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    title = db.Column(db.String(255))
    file_path = db.Column(db.String(500))
    file_type = db.Column(db.String(50))  # pdf, image
    original_filename = db.Column(db.String(255))
    status = db.Column(db.String(50), default='uploaded')  # uploaded, processing, ready, failed
    extracted_content = db.Column(db.Text)  # JSON
    detected_topics = db.Column(db.Text)  # JSON
    error_message = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'file_type': self.file_type,
            'status': self.status,
            'detected_topics': json.loads(self.detected_topics or '[]'),
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class TestSession(db.Model):
    __tablename__ = 'test_sessions'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    exam_id = db.Column(db.Integer, db.ForeignKey('exams.id'), nullable=True)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=True)
    topic_id = db.Column(db.Integer, db.ForeignKey('topics.id'), nullable=True)
    mode = db.Column(db.String(50), default='cbt')  # cbt, written, simulation
    total_questions = db.Column(db.Integer, default=0)
    time_limit_minutes = db.Column(db.Integer, nullable=True)
    started_at = db.Column(db.DateTime, default=datetime.utcnow)
    submitted_at = db.Column(db.DateTime, nullable=True)
    score = db.Column(db.Float, nullable=True)
    percentage = db.Column(db.Float, nullable=True)
    correct_count = db.Column(db.Integer, default=0)
    incorrect_count = db.Column(db.Integer, default=0)
    unanswered_count = db.Column(db.Integer, default=0)
    time_used_seconds = db.Column(db.Integer, nullable=True)
    status = db.Column(db.String(30), default='in_progress')  # in_progress, submitted, abandoned
    is_simulation = db.Column(db.Boolean, default=False)
    
    answers = db.relationship('TestAnswer', backref='session', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'mode': self.mode,
            'total_questions': self.total_questions,
            'score': self.score,
            'percentage': self.percentage,
            'correct_count': self.correct_count,
            'incorrect_count': self.incorrect_count,
            'unanswered_count': self.unanswered_count,
            'status': self.status,
            'started_at': self.started_at.isoformat() if self.started_at else None,
            'submitted_at': self.submitted_at.isoformat() if self.submitted_at else None
        }


class TestAnswer(db.Model):
    __tablename__ = 'test_answers'
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey('test_sessions.id'), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey('questions.id'), nullable=False)
    user_answer = db.Column(db.Text)
    is_correct = db.Column(db.Boolean, nullable=True)
    is_flagged = db.Column(db.Boolean, default=False)
    time_spent_seconds = db.Column(db.Integer, default=0)
    ai_feedback = db.Column(db.Text)  # for written answers


class SubscriptionPlan(db.Model):
    __tablename__ = 'subscription_plans'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    slug = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text)
    duration_days = db.Column(db.Integer, nullable=False)
    question_allowance = db.Column(db.Integer, nullable=False)
    is_best_value = db.Column(db.Boolean, default=False)
    is_active = db.Column(db.Boolean, default=True)
    features = db.Column(db.Text, default='[]')  # JSON
    sort_order = db.Column(db.Integer, default=0)
    
    prices = db.relationship('PlanPrice', backref='plan', cascade='all, delete-orphan')
    
    def get_features(self):
        try:
            return json.loads(self.features or '[]')
        except:
            return []
    
    def to_dict(self, currency='USD'):
        price_obj = next((p for p in self.prices if p.currency == currency), None)
        return {
            'id': self.id,
            'name': self.name,
            'slug': self.slug,
            'description': self.description,
            'duration_days': self.duration_days,
            'question_allowance': self.question_allowance,
            'is_best_value': self.is_best_value,
            'features': self.get_features(),
            'price': price_obj.amount if price_obj else None,
            'currency': currency
        }


class PlanPrice(db.Model):
    __tablename__ = 'plan_prices'
    id = db.Column(db.Integer, primary_key=True)
    plan_id = db.Column(db.Integer, db.ForeignKey('subscription_plans.id'), nullable=False)
    currency = db.Column(db.String(10), nullable=False)  # NGN, USD, GBP, EUR
    amount = db.Column(db.Float, nullable=False)


class Subscription(db.Model):
    __tablename__ = 'subscriptions'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    plan_id = db.Column(db.Integer, db.ForeignKey('subscription_plans.id'), nullable=True)
    plan_name = db.Column(db.String(100))
    status = db.Column(db.String(30), default='active')  # active, expired, cancelled
    start_date = db.Column(db.DateTime, default=datetime.utcnow)
    end_date = db.Column(db.DateTime, nullable=True)
    question_allowance = db.Column(db.Integer, default=0)
    is_manual_grant = db.Column(db.Boolean, default=False)
    grant_reason = db.Column(db.Text)
    auto_renew = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    plan = db.relationship('SubscriptionPlan')
    
    @property
    def days_remaining(self):
        if not self.end_date:
            return 99999
        delta = self.end_date - datetime.utcnow()
        return max(0, delta.days)
    
    def to_dict(self):
        return {
            'id': self.id,
            'plan_name': self.plan_name,
            'status': self.status,
            'start_date': self.start_date.isoformat() if self.start_date else None,
            'end_date': self.end_date.isoformat() if self.end_date else None,
            'days_remaining': self.days_remaining,
            'question_allowance': self.question_allowance
        }


class QuestionCredit(db.Model):
    __tablename__ = 'question_credits'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True, nullable=False)
    remaining = db.Column(db.Integer, default=10)
    total_used = db.Column(db.Integer, default=0)
    last_updated = db.Column(db.DateTime, default=datetime.utcnow)


class PaymentSubmission(db.Model):
    __tablename__ = 'payment_submissions'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    plan_id = db.Column(db.Integer, db.ForeignKey('subscription_plans.id'), nullable=True)
    plan_name = db.Column(db.String(100))
    amount = db.Column(db.Float, nullable=False)
    currency = db.Column(db.String(10), nullable=False)
    payment_method = db.Column(db.String(50))  # bank_transfer, etc
    student_name = db.Column(db.String(150))
    transaction_reference = db.Column(db.String(200))
    payment_date = db.Column(db.Date)
    receipt_path = db.Column(db.String(500))
    status = db.Column(db.String(30), default='pending')  # pending, approved, rejected, expired
    admin_note = db.Column(db.Text)
    reviewed_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    plan = db.relationship('SubscriptionPlan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'plan_name': self.plan_name,
            'amount': self.amount,
            'currency': self.currency,
            'status': self.status,
            'transaction_reference': self.transaction_reference,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'student_name': self.student_name
        }


class ReceivingAccount(db.Model):
    __tablename__ = 'receiving_accounts'
    id = db.Column(db.Integer, primary_key=True)
    currency = db.Column(db.String(10), unique=True, nullable=False)
    bank_name = db.Column(db.String(200))
    account_name = db.Column(db.String(200))
    account_number = db.Column(db.String(100))
    iban = db.Column(db.String(100))
    sort_code = db.Column(db.String(50))
    routing_number = db.Column(db.String(50))
    bic_swift = db.Column(db.String(50))
    bank_address = db.Column(db.Text)
    payment_instructions = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self, public=True):
        # Only return non-sensitive or all based on context
        data = {
            'currency': self.currency,
            'bank_name': self.bank_name,
            'account_name': self.account_name,
            'payment_instructions': self.payment_instructions
        }
        if not public:
            data.update({
                'account_number': self.account_number,
                'iban': self.iban,
                'sort_code': self.sort_code,
                'routing_number': self.routing_number,
                'bic_swift': self.bic_swift,
                'bank_address': self.bank_address
            })
        else:
            # For students, show relevant fields
            if self.currency == 'NGN':
                data['account_number'] = self.account_number
            elif self.currency in ('USD', 'GBP', 'EUR'):
                data['iban'] = self.iban
                data['bic_swift'] = self.bic_swift
                data['account_number'] = self.account_number
                data['sort_code'] = self.sort_code
                data['routing_number'] = self.routing_number
        return data


class StudySession(db.Model):
    __tablename__ = 'study_sessions'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=True)
    topic_id = db.Column(db.Integer, db.ForeignKey('topics.id'), nullable=True)
    title = db.Column(db.String(200))
    scheduled_date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.String(10))  # HH:MM
    duration_minutes = db.Column(db.Integer, default=60)
    goal = db.Column(db.Text)
    is_recurring = db.Column(db.Boolean, default=False)
    recurrence_rule = db.Column(db.String(50))  # daily, weekly
    status = db.Column(db.String(30), default='scheduled')  # scheduled, completed, missed
    completed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class SupportTicket(db.Model):
    __tablename__ = 'support_tickets'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    subject = db.Column(db.String(255), nullable=False)
    category = db.Column(db.String(100))
    message = db.Column(db.Text, nullable=False)
    attachment_path = db.Column(db.String(500))
    status = db.Column(db.String(30), default='pending')  # pending, in_progress, resolved, closed
    admin_reply = db.Column(db.Text)
    internal_notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Notification(db.Model):
    __tablename__ = 'notifications'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    message = db.Column(db.Text)
    type = db.Column(db.String(50))  # study, payment, exam, system, support
    is_read = db.Column(db.Boolean, default=False)
    link = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class AppSetting(db.Model):
    __tablename__ = 'app_settings'
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), unique=True, nullable=False)
    value = db.Column(db.Text)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Announcement(db.Model):
    __tablename__ = 'announcements'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    content = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class QuestionReport(db.Model):
    __tablename__ = 'question_reports'
    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(db.Integer, db.ForeignKey('questions.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    reason = db.Column(db.String(100))
    details = db.Column(db.Text)
    status = db.Column(db.String(30), default='pending')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
