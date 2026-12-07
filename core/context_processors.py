"""Make site-wide data available to every template."""
from . import content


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
    }
