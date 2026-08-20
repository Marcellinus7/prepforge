from flask import Blueprint, jsonify, request, session
from app.routes.auth import login_required
from app.models import db, User, Exam, Subject, Topic, Notification

api_bp = Blueprint('api', __name__)

@api_bp.route('/exams')
def list_exams():
    exams = Exam.query.filter_by(is_active=True).all()
    return jsonify([e.to_dict() for e in exams])

@api_bp.route('/exams/<int:exam_id>/subjects')
def exam_subjects(exam_id):
    subjects = Subject.query.filter_by(exam_id=exam_id, is_active=True).all()
    return jsonify([s.to_dict() for s in subjects])

@api_bp.route('/subjects/<int:subject_id>/topics')
def subject_topics(subject_id):
    topics = Topic.query.filter_by(subject_id=subject_id, is_active=True).all()
    return jsonify([t.to_dict() for t in topics])

@api_bp.route('/notifications')
@login_required
def notifications():
    user_id = session['user_id']
    notifs = Notification.query.filter_by(user_id=user_id).order_by(Notification.created_at.desc()).limit(30).all()
    return jsonify([{
        'id': n.id,
        'title': n.title,
        'message': n.message,
        'type': n.type,
        'is_read': n.is_read,
        'created_at': n.created_at.isoformat() if n.created_at else None
    } for n in notifs])

@api_bp.route('/notifications/<int:nid>/read', methods=['POST'])
@login_required
def mark_read(nid):
    n = Notification.query.filter_by(id=nid, user_id=session['user_id']).first()
    if n:
        n.is_read = True
        db.session.commit()
    return jsonify({'ok': True})
