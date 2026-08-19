# PrepForge

**Prepare. Practice. Perform.**

AI-powered exam preparation Progressive Web App for Nigerian and international students.

## Features Implemented (MVP)

- **Authentication**: Email/password registration & login. Super Admin: `prepforgeteams@gmail.com`
- **Student Onboarding**: Exam, subjects, goals, currency, target date
- **Personalized Dashboard**: Days remaining, streak, questions left, quick actions, recent results
- **Exam Library**: 12 exams (JAMB, WAEC, NECO, NDA, POLAC, SAT, ACT, IELTS, TOEFL, GRE, GMAT + more). Admin can add unlimited.
- **AI Question Generator**: Configurable exam/subject/topic/difficulty/count. Clearly labelled "AI Generated Practice"
- **Study From My Notes**: PDF/image upload, processing pipeline, topic detection, question generation from notes
- **CBT Engine**: Full interface with timer, flagging, navigation, auto-save, results + explanations
- **Written Exam mode**: Architecture ready (grading feedback)
- **Performance Analytics**: Scores, accuracy tracking
- **Study Planner**: Sessions, goals, streak
- **Subscription System**: Free / 2-Week / Monthly / Yearly with configurable prices in NGN/USD/GBP/EUR
- **Question Credits**: Tracked and enforced
- **Manual Payment Verification**: Full flow – choose plan → currency → receiving account → upload receipt → admin approve/reject → auto-activate subscription + credits
- **Receiving Accounts**: Secure admin-only configuration (never hardcoded)
- **Super Admin Dashboard**: Stats, payment verification, grant free access, preview plans, manage exams/plans/settings
- **Support Tickets**: Categories, status workflow
- **YouTube Recommendations**: Official API architecture (set `YOUTUBE_API_KEY`)
- **PWA**: Manifest, service worker, installable, responsive mobile-first + desktop sidebar
- **Privacy**: Users only access own data; admin routes protected

## Super Admin

- **Email**: prepforgeteams@gmail.com  
- **Default password**: `PrepForgeAdmin2026!` (change after first login)  
- Lifetime unlimited access. Never sees upgrade prompts.

## Quick Start

```bash
cd prepforge
pip install -r requirements.txt
# Optional: export OPENAI_API_KEY=... YOUTUBE_API_KEY=...
python run.py
```

Open http://localhost:5000

## Environment Variables

| Variable | Purpose |
|----------|---------|
| `SECRET_KEY` | Flask session secret |
| `DATABASE_URL` | e.g. `sqlite:////path/to/db` or PostgreSQL |
| `OPENAI_API_KEY` | Real AI question generation |
| `YOUTUBE_API_KEY` | Real video recommendations |
| `PORT` | Server port (default 5000) |

## Production Notes

- Use Gunicorn + Nginx
- Switch to PostgreSQL
- Configure real receiving account details **only** via Admin → Receiving Accounts after deployment
- Set strong `SECRET_KEY`
- Add automated payment providers later via the existing payment abstraction (manual continues to work)

## Architecture

- Flask + SQLAlchemy (relational, easily portable to dedicated mobile backends)
- Jinja2 + Tailwind (CDN) for fast mobile-first UI
- Modular AI / Note / YouTube services
- Role-based access (student / admin / super_admin)
- Extensible for future Android/iOS, teachers, schools, creators

PrepForge is an independent educational platform and is not affiliated with JAMB, WAEC, NECO, NDA, POLAC or any international examination body.
