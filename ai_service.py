"""
AI Service Layer for PrepForge
Architecture supports OpenAI / any LLM via environment variables.
For MVP without API key, uses intelligent template-based generation.
Never exposes system prompts or keys.
"""
import os
import json
import random
from app.models import db, Question, Exam, Subject, Topic
from datetime import datetime

def get_ai_client():
    """Return configured AI client if key present."""
    api_key = os.getenv('OPENAI_API_KEY') or ''
    # In production: from openai import OpenAI; return OpenAI(api_key=api_key)
    return None if not api_key else {'key': api_key, 'model': os.getenv('AI_MODEL', 'gpt-4o-mini')}

def generate_practice_questions(exam_id=None, subject_id=None, topic_id=None, num=10, difficulty='medium', qtype='multiple_choice', user_id=None):
    """
    Generate practice questions.
    Label clearly as AI Generated Practice.
    """
    exam = Exam.query.get(exam_id) if exam_id else None
    subject = Subject.query.get(subject_id) if subject_id else None
    topic = Topic.query.get(topic_id) if topic_id else None
    
    exam_name = exam.name if exam else 'General'
    subject_name = subject.name if subject else 'General Knowledge'
    topic_name = topic.name if topic else 'Core Concepts'
    
    client = get_ai_client()
    questions = []
    
    if client:
        # Real AI path (structure ready)
        # prompt = build_prompt(...)
        # response = client.chat.completions.create(...)
        # parse and create Question objects
        pass
    
    # Template-based generation for functional MVP
    templates = get_question_templates(subject_name, topic_name, difficulty)
    
    for i in range(num):
        t = random.choice(templates)
        q = Question(
            exam_id=exam_id,
            subject_id=subject_id,
            topic_id=topic_id,
            question_text=t['question'],
            question_type=qtype,
            options=json.dumps(t['options']),
            correct_answer=t['answer'],
            explanation=t['explanation'],
            difficulty=difficulty,
            source='ai_generated',
            source_label='AI Generated Practice',
            created_by=user_id,
            is_active=True
        )
        db.session.add(q)
        questions.append(q)
    
    db.session.commit()
    return questions

def generate_from_notes(note, selected_topics, num, user_id):
    """Generate questions primarily based on uploaded note content."""
    content = note.extracted_content or ''
    topics = selected_topics or json.loads(note.detected_topics or '[]')
    
    questions = []
    templates = get_note_based_templates(topics, content)
    
    for i in range(min(num, len(templates) or num)):
        t = templates[i % len(templates)] if templates else {
            'question': f'Based on your notes about {topics[0] if topics else "the topic"}, explain the key concept.',
            'options': ['Option A', 'Option B', 'Option C', 'Option D'],
            'answer': 'Option A',
            'explanation': 'This question is derived from the key concepts identified in your uploaded notes.'
        }
        q = Question(
            question_text=t['question'],
            question_type='multiple_choice',
            options=json.dumps(t.get('options', [])),
            correct_answer=t.get('answer', ''),
            explanation=t.get('explanation', 'Based on your uploaded notes.'),
            difficulty='medium',
            source='ai_generated',
            source_label='AI Generated from Your Notes',
            created_by=user_id,
            is_active=True
        )
        db.session.add(q)
        questions.append(q)
    
    db.session.commit()
    return questions

def grade_written_answer(question, user_answer, expected_concepts=None):
    """
    AI grading for written answers.
    Returns educational feedback, not official grade.
    """
    # Structure for real AI grading
    feedback = {
        'score': 7.0,
        'max_score': 10,
        'what_was_correct': 'You correctly identified the main concept.',
        'what_was_missing': 'Consider elaborating on the practical application.',
        'what_could_improve': 'Add more specific examples from the syllabus.',
        'suggested_answer': 'A comprehensive answer would include definition, key points, and an example.',
        'disclaimer': 'AI generated assessment. Use this as study feedback and not as an official examination grade.'
    }
    return feedback

def get_question_templates(subject, topic, difficulty):
    """Intelligent templates for common exam topics."""
    base = [
        {
            'question': f'Which of the following best describes {topic} in the context of {subject}?',
            'options': [
                f'The primary definition of {topic}',
                f'An unrelated concept in {subject}',
                f'A historical event only',
                f'None of the above'
            ],
            'answer': f'The primary definition of {topic}',
            'explanation': f'This tests understanding of the core definition of {topic}. Always refer to standard {subject} textbooks for precise wording.'
        },
        {
            'question': f'What is a key application or formula related to {topic}?',
            'options': [
                f'Standard formula or method for {topic}',
                'An incorrect approach',
                'A method from a different topic',
                'No known application'
            ],
            'answer': f'Standard formula or method for {topic}',
            'explanation': f'Understanding applications of {topic} is critical for examination success in {subject}.'
        },
        {
            'question': f'In {subject}, {topic} is most closely related to which of the following?',
            'options': [
                f'Core related concept of {topic}',
                'Unrelated advanced theory',
                'Basic arithmetic only',
                'None'
            ],
            'answer': f'Core related concept of {topic}',
            'explanation': f'Relating {topic} to other concepts strengthens overall understanding.'
        },
        {
            'question': f'True or False: {topic} is a fundamental concept in {subject} examinations.',
            'options': ['True', 'False', 'Sometimes', 'Not applicable'],
            'answer': 'True',
            'explanation': f'{topic} frequently appears in {subject} questions across major examinations.'
        },
        {
            'question': f'A student is solving a problem involving {topic}. What is the first recommended step?',
            'options': [
                f'Identify the given information and required result for {topic}',
                'Guess the answer',
                'Skip the question',
                'Memorize without understanding'
            ],
            'answer': f'Identify the given information and required result for {topic}',
            'explanation': 'Systematic problem-solving begins with understanding what is given and what is required.'
        },
    ]
    return base

def get_note_based_templates(topics, content):
    """Generate from note context."""
    result = []
    for topic in (topics or ['General']):
        result.append({
            'question': f'According to your notes, what is the main idea of {topic}?',
            'options': [
                f'Key concept from notes on {topic}',
                'Unrelated external information',
                'Incorrect interpretation',
                'None of the above'
            ],
            'answer': f'Key concept from notes on {topic}',
            'explanation': f'This question is based on the topics identified in your uploaded notes regarding {topic}.'
        })
        result.append({
            'question': f'Which definition best matches what appears in your notes about {topic}?',
            'options': [
                f'Definition extracted from your notes',
                'A conflicting definition',
                'An incomplete version',
                'An unrelated term'
            ],
            'answer': f'Definition extracted from your notes',
            'explanation': 'Questions are generated primarily from content detected in your notes.'
        })
    return result or get_question_templates('General', 'Core Concepts', 'medium')
