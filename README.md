# Deadline Guard

A full stack web app for international students in the US. It tracks the dates that matter
(OPT, STEM OPT, H-1B, passport), counts OPT unemployment days, explains the road from F-1 to
green card, and reads new rules from the Federal Register.

**This is a date calculator and a news reader, not legal advice.** Rules change. Every deadline
shows the rule it comes from and a link, and the app shows the date the rules were last checked.

## What it does
- **My dates.** You enter the dates from your I-20, EAD card or approval notice. The app builds
  your deadlines (OPT window, 30-day filing rule, STEM OPT window, 6-month check-ins, 60-day grace
  periods, passport) and shows the next one as a big countdown. You can add your own dates.
- **Unemployment counter.** One tick per day, for the 90 days (or 150 with STEM OPT) limit. You
  add your jobs. A job counts when it is at least 20 hours a week.
- **Pathway.** F-1, OPT, STEM OPT, H-1B, green card. For each step: what you do, what to watch out
  for, official sources. It marks where you are.
- **Green card routes.** EB-1A/B/C, EB-2 NIW, PERM, marriage to a US citizen, EB-5, the DV lottery, and O-1 (a work visa, not a green card). A compare table plus a page per route: who files, what you need, steps, risks, questions for a lawyer, official sources and a checked date. Content lives in `app/content/routes.json`; update it and its `last_checked` dates when rules change.
- **Start from zero.** A guide for students who are not in the US yet: bachelor's after HSC, or master's after a bachelor's. Ten steps from choosing a path to arriving, each with what to do, path-specific notes, watch-outs, official sources and a checked date. Optional: enter your program start date and every step gets a suggested start-by and finish-by date (nothing is saved). Content is in `app/content/start.json`; the date maths is in `app/rules/start_guide.py`. The dates are a suggested plan, not official deadlines.
- **News.** Proposed and final rules, notices and presidential orders about F-1, OPT, H-1B and
  green cards, from the Federal Register API (free, no key). Items are tagged by topic and marked
  "affects your stage". Open comment periods show a countdown.
- **Alerts.** A daily job creates reminders (30, 7, 1 days before, you choose) and alerts for new
  rules that touch your stage. Email is optional.
- **Rule changes to watch.** A short, dated list of pending changes that could move your dates
  (for example the paused "duration of status" rule that would cut the grace period to 30 days).

## Run it (Docker)
    cp .env.example .env
    # put a long random text after SECRET_KEY= and a password after POSTGRES_PASSWORD=
    python3 -c "import secrets; print(secrets.token_urlsafe(48))"     # makes a secret
    docker compose up -d --build
Open http://localhost:8090. Stop with `docker compose down` (your data stays in a Docker volume).

## Run it without Docker (development)
    pip install -r requirements-dev.txt
    pytest                                   # 65 tests, no network needed
    uvicorn app.main:app --reload            # API on :8000, SQLite file by default
    cd frontend && npm install && npm run dev   # app on :5173, proxies /api to :8000

## How it works
    React + TypeScript (Vite)  ->  FastAPI  ->  PostgreSQL (SQLite in tests)
                                      |
                       APScheduler: once a day (13:05 UTC)
                       1. pull news from federalregister.gov
                       2. create reminders and alerts (email if SMTP is set)
- `app/rules/deadlines.py` and `app/rules/unemployment.py` are plain functions with no database.
  They hold the rules and are covered by tests with hand-checked dates.
- `app/news.py` searches the Federal Register for a few terms, keeps documents whose title or
  abstract matches a topic, and stores them. It does not rewrite or summarize them.
- `app/reminders.py` makes each reminder once (unique key per user), so running the job twice sends nothing twice.
- Login uses bcrypt password hashes and signed tokens. Login and sign-up are rate limited.
- Users only see their own rows. Tests check this.

## Privacy
Only dates, your email and the jobs you add are stored. No passport number, SEVIS ID or A-number.
In Profile you can download everything or delete your account (which deletes all rows).

## Limits you should know about
- **The rules are written by hand** from official pages and school guides, checked on the date in
  `app/rules/deadlines.py` (`RULES_AS_OF`). When a rule changes, update that file and
  `app/content/*.json`. The news feed updates itself, the rules do not.
- The unemployment counter is an estimate from the dates you enter. Your school (DSO) holds the
  official SEVIS record.
- Sources disagreed on some things (for example the $100,000 H-1B payment), so the app says
  "unclear" instead of guessing.
- Visa Bulletin dates are not pulled live. The Pathway page only quotes one dated example.
- One server process on purpose, because the daily job runs inside it. For many users, move the job to its own worker.
- Put it behind HTTPS (for example nginx and certbot) before real users sign up. The login token is kept in the browser's local storage.

## Ideas for next
- AI plain-language summary of each news item, grounded in the abstract, with a "check the source" label
- Pull the monthly Visa Bulletin and compare it to a user's priority date
- Per-school rules (some schools ask for OPT requests earlier than the federal limit)
- Database migrations with Alembic (tables are created at start-up today)
