from app.models import db, User, Exam, Subject, Topic, SubscriptionPlan, PlanPrice, AppSetting, QuestionCredit
from datetime import datetime

def seed_initial_data():
    # Super Admin
    admin = User.query.filter_by(email='prepforgeteams@gmail.com').first()
    if not admin:
        admin = User(
            email='prepforgeteams@gmail.com',
            name='PrepForge Super Admin',
            role='super_admin',
            country='Nigeria',
            currency='NGN',
            onboarding_complete=True,
            is_active=True
        )
        admin.set_password('PrepForgeAdmin2026!')  # Change after first login
        db.session.add(admin)
        db.session.flush()
        credit = QuestionCredit(user_id=admin.id, remaining=999999)
        db.session.add(credit)
    
    # Exams
    exams_data = [
        {'name': 'JAMB UTME', 'slug': 'jamb-utme', 'category': 'nigerian', 'description': 'Joint Admissions and Matriculation Board Unified Tertiary Matriculation Examination for Nigerian universities.'},
        {'name': 'WAEC', 'slug': 'waec', 'category': 'nigerian', 'description': 'West African Examinations Council Senior School Certificate Examination.'},
        {'name': 'NECO', 'slug': 'neco', 'category': 'nigerian', 'description': 'National Examinations Council Senior School Certificate Examination.'},
        {'name': 'NDA', 'slug': 'nda', 'category': 'nigerian', 'description': 'Nigerian Defence Academy Entrance Examination.'},
        {'name': 'POLAC', 'slug': 'polac', 'category': 'nigerian', 'description': 'Nigeria Police Academy Entrance Examination.'},
        {'name': 'University Examinations', 'slug': 'university-exams', 'category': 'nigerian', 'description': 'General university course examinations and continuous assessments.'},
        {'name': 'SAT', 'slug': 'sat', 'category': 'international', 'description': 'Scholastic Assessment Test for US college admissions.'},
        {'name': 'ACT', 'slug': 'act', 'category': 'international', 'description': 'American College Testing for US college admissions.'},
        {'name': 'IELTS', 'slug': 'ielts', 'category': 'international', 'description': 'International English Language Testing System.'},
        {'name': 'TOEFL', 'slug': 'toefl', 'category': 'international', 'description': 'Test of English as a Foreign Language.'},
        {'name': 'GRE', 'slug': 'gre', 'category': 'international', 'description': 'Graduate Record Examinations for graduate school admissions.'},
        {'name': 'GMAT', 'slug': 'gmat', 'category': 'international', 'description': 'Graduate Management Admission Test for business schools.'},
    ]
    
    for e in exams_data:
        if not Exam.query.filter_by(slug=e['slug']).first():
            exam = Exam(**e, is_active=True)
            db.session.add(exam)
    
    db.session.flush()
    
    # Subjects for JAMB (example)
    jamb = Exam.query.filter_by(slug='jamb-utme').first()
    if jamb:
        subjects = [
            ('Mathematics', 'mathematics'),
            ('English Language', 'english'),
            ('Physics', 'physics'),
            ('Chemistry', 'chemistry'),
            ('Biology', 'biology'),
            ('Economics', 'economics'),
            ('Government', 'government'),
            ('Literature in English', 'literature'),
            ('Geography', 'geography'),
            ('Commerce', 'commerce'),
            ('Accounting', 'accounting'),
            ('Christian Religious Studies', 'crs'),
            ('Islamic Religious Studies', 'irs'),
            ('Further Mathematics', 'further-mathematics'),
            ('Computer Science', 'computer-science'),
        ]
        for name, slug in subjects:
            if not Subject.query.filter_by(exam_id=jamb.id, slug=slug).first():
                sub = Subject(exam_id=jamb.id, name=name, slug=slug, is_active=True)
                db.session.add(sub)
        
        db.session.flush()
        
        # Sample topics for Mathematics
        math = Subject.query.filter_by(exam_id=jamb.id, slug='mathematics').first()
        if math:
            topics = [
                'Algebra', 'Simultaneous Equations', 'Quadratic Equations', 'Logarithms',
                'Trigonometry', 'Geometry', 'Mensuration', 'Statistics', 'Probability',
                'Differentiation', 'Integration', 'Sets', 'Number Bases', 'Variation'
            ]
            for t in topics:
                if not Topic.query.filter_by(subject_id=math.id, name=t).first():
                    topic = Topic(subject_id=math.id, name=t, slug=t.lower().replace(' ', '-'), is_active=True)
                    db.session.add(topic)
    
    # Subscription Plans
    plans_data = [
        {
            'name': 'Free Plan', 'slug': 'free', 'duration_days': 0, 'question_allowance': 10,
            'description': 'Get started with basic practice.',
            'features': '["10 practice questions","Basic CBT","Limited note uploads","Basic results"]',
            'is_best_value': False, 'sort_order': 0,
            'prices': {'USD': 0, 'NGN': 0, 'GBP': 0, 'EUR': 0}
        },
        {
            'name': '2 Week Plan', 'slug': '2-week', 'duration_days': 14, 'question_allowance': 200,
            'description': 'Perfect for short intensive preparation.',
            'features': '["200 questions","PDF and image notes","CBT mode","Written mode","AI explanations","Performance tracking"]',
            'is_best_value': False, 'sort_order': 1,
            'prices': {'USD': 2, 'NGN': 3000, 'GBP': 1.5, 'EUR': 1.8}
        },
        {
            'name': 'Monthly Plan', 'slug': 'monthly', 'duration_days': 30, 'question_allowance': 600,
            'description': 'Full access for consistent monthly study.',
            'features': '["600 questions","Everything in 2 Week","Exam simulation","Weak topic practice","Detailed analytics"]',
            'is_best_value': False, 'sort_order': 2,
            'prices': {'USD': 5, 'NGN': 7500, 'GBP': 4, 'EUR': 4.5}
        },
        {
            'name': 'Yearly Plan', 'slug': 'yearly', 'duration_days': 365, 'question_allowance': 5000,
            'description': 'Best value for long-term excellence.',
            'features': '["5,000+ questions","Everything in Monthly","Full exam simulations","Long term performance tracking","Priority support"]',
            'is_best_value': True, 'sort_order': 3,
            'prices': {'USD': 20, 'NGN': 30000, 'GBP': 15, 'EUR': 18}
        },
    ]
    
    for p in plans_data:
        if not SubscriptionPlan.query.filter_by(slug=p['slug']).first():
            plan = SubscriptionPlan(
                name=p['name'], slug=p['slug'], duration_days=p['duration_days'],
                question_allowance=p['question_allowance'], description=p['description'],
                features=p['features'], is_best_value=p['is_best_value'],
                is_active=True, sort_order=p['sort_order']
            )
            db.session.add(plan)
            db.session.flush()
            for curr, amt in p['prices'].items():
                price = PlanPrice(plan_id=plan.id, currency=curr, amount=amt)
                db.session.add(price)
    
    # App Settings
    settings = [
        ('whatsapp_channel_url', ''),
        ('support_email', 'prepforgeteams@gmail.com'),
        ('app_name', 'PrepForge'),
        ('tagline', 'Prepare. Practice. Perform.'),
        ('youtube_api_key', ''),  # Set in admin or env
        ('openai_api_key', ''),   # Set via env
        ('ai_model', 'gpt-4o-mini'),
    ]
    for key, val in settings:
        if not AppSetting.query.filter_by(key=key).first():
            db.session.add(AppSetting(key=key, value=val))
    
    db.session.commit()
    print("Seed data applied successfully.")
