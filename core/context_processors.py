"""Make site-wide data available to every template."""
import hashlib
from pathlib import Path

from django.conf import settings

from . import content


def _asset_version():
    """Short fingerprint of the site's CSS and JS. It changes whenever those files
    change, so browsers fetch the new copy instead of an old cached one."""
    h = hashlib.md5()
    base = Path(settings.BASE_DIR)
    for path in (base / "static/css/theme.css", base / "static/css/academy.css", base / "static/js/theme.js",
                 base / "control/static/control/control.css", base / "control/static/control/control.js"):
        try:
            h.update(path.read_bytes())
        except OSError:
            pass
    return h.hexdigest()[:10]


ASSET_VERSION = _asset_version()


def site(request):
    from .models import Announcement, Service
    from .settings_models import current

    settings_row = current()
    try:
        nav_services = list(Service.public().only("name", "slug", "icon")[:8])
        announcement = Announcement.current()
    except Exception:  # database not ready yet (first deploy, migrations running)
        nav_services, announcement = [], None
    return {
        "site": settings_row.as_site(),
        "site_name": settings_row.site_name,
        "social_links": settings_row.social_links(),
        "nav_services": nav_services,
        "announcement": announcement,
        "asset_v": ASSET_VERSION,
    }
