"""Make site-wide data available to every template."""
import hashlib
from pathlib import Path

from django.conf import settings

from . import content


def _asset_version():
    """Short fingerprint of the site's CSS and JS. It changes whenever those files
    change, so browsers fetch the new copy instead of an old cached one."""
    h = hashlib.md5()
    for rel in ("css/theme.css", "css/academy.css", "js/theme.js"):
        try:
            h.update((Path(settings.BASE_DIR) / "static" / rel).read_bytes())
        except OSError:
            pass
    return h.hexdigest()[:10]


ASSET_VERSION = _asset_version()


def site(request):
    from .models import Announcement, Service

    try:
        nav_services = list(Service.public().only("name", "slug", "icon")[:8])
        announcement = Announcement.current()
    except Exception:  # database not ready yet (first deploy, migrations running)
        nav_services, announcement = [], None
    return {
        "site": content.SITE,
        "site_name": content.SITE["site_name"],
        "social_links": content.SOCIAL_LINKS,
        "nav_services": nav_services,
        "announcement": announcement,
        "asset_v": ASSET_VERSION,
    }
