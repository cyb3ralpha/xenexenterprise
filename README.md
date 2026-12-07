# Xenex Enterprise — Django Website

The Xenex website (*Your Vision, Our Technology*), rebuilt from the original PHP site with a
**Django 5.2** backend, a plain **HTML / CSS / JavaScript** frontend and a **Neon Postgres** database,
ready to deploy on **Vercel**.

## Stack

| Layer     | Technology                                                    |
|-----------|---------------------------------------------------------------|
| Backend   | Django 5.2 (LTS)                                              |
| Database  | Neon (Postgres) on Vercel; SQLite file locally                |
| Frontend  | HTML templates, CSS, vanilla JavaScript + anime.js (no build step) |
| Static    | WhiteNoise (fonts, icons and scripts are served locally)      |
| Uploads   | Stored in the database on Vercel (read-only filesystem)       |

## Project layout

```
xenex/                 <- deploy this folder (Vercel "Root Directory")
├── manage.py
├── requirements.txt
├── xenex/             # settings, urls, wsgi
├── core/              # website: models, views, forms, starter content
│   └── xenex_migrations/
├── control/           # admin dashboard at /admin/ (roles, audit log, 2FA, media library)
│   └── xenex_migrations/
├── academy/           # Xenex Academy student portal at /academy/ (LMS)
│   └── xenex_migrations/
├── templates/         # base.html, partials/, pages/
└── static/            # css/, js/, logo/, icons/, fonts/, vendor/
```

## Pages

| URL | Page |
|-----|------|
| `/` | Home (featured services) |
| `/about/` | About Xenex |
| `/services/`, `/services/<slug>/` | Services and service details |
| `/inquiry/`, `/inquiry/<slug>/` | Service inquiry form |
| `/courses/`, `/courses/<slug>/` | Courses and course details |
| `/enroll/`, `/enroll/<slug>/` | Course enrollment form |
| `/blog/`, `/blog/<slug>/` | Blog |
| `/newsletter/`, `/newsletter/<slug>/` | Newsletter sign-up and archive |
| `/contact/` | Contact form and map |
| `/academy/` | Xenex Academy: student sign-up/sign-in, My learning, orders, certificates |
| `/academy/course/<slug>/` | Online course: curriculum, buy, progress |
| `/academy/course/<slug>/<lesson>/` | Lesson player (video, notes, downloads, mark complete) |
| `/academy/certificate/<code>/` | Public certificate verification page |
| `/admin/` | Management dashboard |

Old PHP links (for example `service-detail.php?slug=web-development`) redirect permanently to the new URLs.

## Deploy on Vercel with Neon

1. Push this project to GitHub and import it in Vercel. If the repository contains more than this
   folder, set **Root Directory** to `xenex`. Vercel detects Django from `manage.py`.
2. **Storage → Create Database → Neon** and connect it to the project. This sets `DATABASE_URL`.
3. **Settings → Environment Variables:** add `DJANGO_SECRET_KEY`, `DJANGO_SUPERUSER_USERNAME` and
   `DJANGO_SUPERUSER_PASSWORD` (see `.env.example`).
4. Deploy, then open the site once. The first request creates the tables, loads the starter content
   (8 services, 6 courses, a welcome blog post) and creates the admin user.
5. Log in at `https://<your-site>/admin/`.

See `docs/DEPLOYMENT.md` for custom domains, email alerts and backups.

## Local development

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py loaddata xenex_content
python manage.py createsuperuser
python manage.py runserver
```

This uses a local `db.sqlite3` file. To use your Neon database locally, set `DATABASE_URL` first.
Run the tests with `python manage.py test`.

## Editing content

* **In the dashboard (`/admin/`):** services, courses, blog posts, newsletter issues, banners, the
  media library, and every enrollment, service inquiry, contact message and subscriber.
* **In code:** phone, email, address, social links, the homepage/about text and the legal pages live in
  `core/content.py` and `templates/pages/`. Edit and redeploy.

## Xenex Academy (online courses)

Students create an account at `/academy/register/`, buy a course and watch its lessons in the portal.

1. **Put a course online:** Dashboard → Courses → open a course → *Online Academy* → tick
   **Sold in the online Academy**, set the online price (0 = free) and the access period (0 = lifetime).
2. **Add lessons:** Dashboard → Course curriculum → Add section (e.g. "Module 1: Basics"), then add its lessons
   in the same page. Paste a YouTube (unlisted), Vimeo or Google Drive link as the video. Open a lesson
   under **Lessons** to add notes and download links. Tick **Free preview** to let anyone watch a lesson.
3. **Payments:** students transfer the fee (bank / JazzCash / Easypaisa: set the `PAY_*` variables in
   `.env.example`) and submit the transaction ID. Dashboard → **Course orders** → check the payment arrived
   → **Confirm payment & give access**. The course unlocks immediately. Refunded/rejected orders remove access.
4. **Manual access** (cash payments, scholarships): Dashboard → Course access → Add.
5. Students who finish every lesson get a certificate with a public verification link.

Team accounts can't sign in through the student login (they use `/admin/`, with lockout and two-factor login),
and student accounts can't open the dashboard. Team members with permission to view lessons can watch every course.
