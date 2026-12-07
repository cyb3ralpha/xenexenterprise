# Deployment, backup and administrator setup

## Hosting (Vercel + Neon)
The site runs on Vercel's Python runtime with a Neon Postgres database. Things to know:

* **No persistent disk.** Images uploaded in the dashboard (blog images, media library) are stored in the
  database, so a database backup includes them.
* **Request size ~4.5 MB.** The dashboard limits uploads to 4 MB.
* **Cold starts** run migrations automatically (`core/bootstrap.py`).
* Use Neon's **pooled** connection string (the host contains `-pooler`). The Vercel integration does this for you.

## Environment variables (Vercel → Settings → Environment Variables)
| Variable | Required | Notes |
|---|---|---|
| `DATABASE_URL` | yes | set automatically by the Neon integration |
| `DJANGO_SECRET_KEY` | strongly recommended | long random string; never commit it |
| `DJANGO_SUPERUSER_USERNAME` / `DJANGO_SUPERUSER_PASSWORD` / `DJANGO_SUPERUSER_EMAIL` | first run | creates the first Super Administrator only if none exists |
| `DJANGO_ALLOWED_HOSTS` | for custom domains | e.g. `xenex.pk,www.xenex.pk` (`*.vercel.app`, `xenex.com`, `www.xenex.com` are built in) |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | for custom domains | e.g. `https://xenex.pk,https://www.xenex.pk` |
| `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `ALERT_EMAILS` | optional | email alerts for new submissions |
| `MAINTENANCE_MODE` | optional | `1` shows visitors a maintenance page |
| `REQUIRE_2FA` | optional | `1` makes every administrator use two-factor login |
| `DJANGO_DEBUG` | no | must be unset or `0` in production |

## Deploying
1. Import the repository in Vercel (Root Directory `xenex` if the repo has other folders).
2. Connect a Neon database under **Storage**.
3. Add the variables above, then deploy.
4. Open the site once; check `https://<your-site>/admin/` shows the login page.

To run migrations by hand from your computer: set `DATABASE_URL` to the Neon connection string and run
`python manage.py migrate`.

## Moving data from the old PHP/MySQL site
The new database starts with sample services, courses and a welcome post (from `core/fixtures/xenex_content.json`).
Edit or replace them in the dashboard. Old enrollments and inquiries from MySQL are not imported automatically;
export them from phpMyAdmin as CSV if you need to keep them.

## Creating administrators
* **Automatic:** set `DJANGO_SUPERUSER_USERNAME` and `DJANGO_SUPERUSER_PASSWORD`, redeploy, open the site once.
* **Manual:** with the production `DATABASE_URL` set locally, run `python manage.py createsuperuser`.
* Then add people under **Administration → Administrators** and give each a role
  (Administrator, Editor, Course Manager, Sales & Support, Viewer).
* Forgot the password? Set `ADMIN_RESET_PASSWORD`, redeploy, log in, then delete the variable.

## Backup and recovery
* **Neon** keeps point-in-time history. In the Neon console use **Branches → Restore**, or create a branch
  from a past time to inspect data first.
* **Manual backup:** `pg_dump "$DATABASE_URL" --format=custom --file=xenex-$(date +%F).dump`
* **Restore:** `pg_restore --no-owner --dbname "$NEW_DATABASE_URL" xenex-YYYY-MM-DD.dump`
* **Content only:** `python manage.py dumpdata core --indent 2 > content.json`
