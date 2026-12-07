# Xenex website architecture

One Django project serves the public website and the management dashboard from one Neon Postgres database.

## Apps
* **`core`** — the public website.
  * `models.py`: `Service`, `Course`, `BlogPost`, `Newsletter` (content) and `Enrollment`, `ServiceInquiry`,
    `ContactMessage`, `Subscriber` (submissions); `StoredFile` (uploads kept in the database);
    `PageView` (anonymous analytics), `Announcement`, `MediaAsset`.
  * `views.py` / `urls.py`: pages, forms, sitemap, robots.txt, redirects from the old `.php` URLs.
  * `forms.py`: validation for the contact, inquiry, enrollment and newsletter forms (same rules as the PHP site).
  * `content.py`: company details (phone, email, address, socials) and legal pages.
  * `security.py`: Content-Security-Policy, per-visitor rate limits and a honeypot field against spam bots.
  * `bootstrap.py`: on Vercel cold start runs migrations, loads starter content into an empty database and
    creates the first admin from environment variables.
* **`control`** — the dashboard at `/admin/`.
  * `modules.py`: one `Module` per section (list columns, filters, form layout, bulk actions, CSV export).
    To add a section: add a model + migration, a `Module` subclass, and add it to `REGISTRY`.
  * `roles.py`: roles and their default permissions. Every view checks Django permissions on the server.
  * Audit log, failed-login lockout, optional two-factor login, revision history with restore, media library.

* **`academy`**: Xenex Academy, the student portal at `/academy/`.
  * `models.py`: `StudentProfile`, `Section` → `Lesson` (per `core.Course`), `Order` (manual payment check),
    `CourseAccess` (who can open what, optional expiry), `LessonProgress`, `Certificate`.
  * A paid `Order` grants `CourseAccess` (`Order.sync_access`); refunded/rejected removes it. Dashboard bulk
    actions call the module's `after_bulk` hook so this also works for bulk updates.
  * Students are ordinary non-staff users. The student login refuses staff accounts, so the dashboard's
    lockout and 2FA can't be bypassed. Lesson videos are embedded from YouTube (nocookie), Vimeo or Google
    Drive only; these hosts are allowed in the CSP `frame-src`.
  * Dashboard sections are in `control/academy_modules.py`.

## Frontend
Plain Django templates (`templates/`) using the layout and animations of the xevion.pk design system,
in a light theme with the Xenex brand colours (white background, ink text `#120B24`, purple `#8A2BE2`, orange `#FF5722`):
* `static/css/theme.css`: the whole design system (header, hero, pinned scroll sections, cards, forms, footer).
* `static/js/theme.js`: scroll reveals, split-text headings, sticky/hiding header, full-screen mobile menu,
  pinned horizontal service panels and stacked process cards, 3D spinning logo mark, tilt and magnetic
  effects, counters and toasts. Everything is driven by `data-` attributes and respects reduced motion.
* Shared pieces: `partials/page_hero.html`, `course_card.html`, `post_card.html`, `cta_band.html`.
* Fonts (Poppins) and Font Awesome are served locally, so the CSP only allows the site's own origin
  (plus Google Maps for the contact page map and https images).

## Migrations
The fresh migration history lives in `core/xenex_migrations/`, `control/xenex_migrations/` and `academy/xenex_migrations/`
(`MIGRATION_MODULES` in `xenex/settings.py`).
