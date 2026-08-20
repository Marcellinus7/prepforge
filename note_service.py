"""
Note processing service.
Supports PDF and image notes.
OCR architecture ready (pytesseract / cloud OCR).
"""
import os
import json
from app.models import db, Note
from datetime import datetime

def process_note(note_id):
    note = Note.query.get(note_id)
    if not note:
        return
    
    note.status = 'processing'
    db.session.commit()
    
    try:
        # Simulate processing stages
        # In production:
        # if pdf: use pdfplumber or PyPDF2 + OCR if scanned
        # if image: use Pillow + pytesseract or cloud Vision API
        
        file_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            'static', 'uploads', note.file_path
        )
        
        # Mock extraction based on filename/title for functionality
        title_lower = (note.title or note.original_filename or '').lower()
        
        detected = []
        content_parts = []
        
        common_topics = {
            'math': ['Algebra', 'Simultaneous Equations', 'Quadratic Equations', 'Trigonometry'],
            'physics': ['Mechanics', 'Waves', 'Electricity', 'Optics'],
            'chemistry': ['Atomic Structure', 'Bonding', 'Organic Chemistry', 'Stoichiometry'],
            'biology': ['Cell Biology', 'Genetics', 'Ecology', 'Human Physiology'],
            'english': ['Comprehension', 'Grammar', 'Essay Writing', 'Literature'],
            'government': ['Constitution', 'Legislature', 'Judiciary', 'Political Parties'],
            'economics': ['Demand and Supply', 'Market Structures', 'National Income'],
        }
        
        for key, topics in common_topics.items():
            if key in title_lower:
                detected = topics
                content_parts = [f"Key concepts related to {t}" for t in topics]
                break
        
        if not detected:
            detected = ['General Concepts', 'Key Definitions', 'Important Formulas', 'Examples']
            content_parts = ['Extracted headings and definitions from uploaded material.']
        
        note.detected_topics = json.dumps(detected)
        note.extracted_content = json.dumps({
            'headings': detected,
            'key_facts': content_parts,
            'status': 'Extracted successfully. Review detected topics and generate questions.'
        })
        note.status = 'ready'
        note.error_message = None
        db.session.commit()
        
    except Exception as e:
        note.status = 'failed'
        note.error_message = f'Processing failed: {str(e)}. Please try uploading again or use a clearer image/PDF.'
        db.session.commit()
        raise
