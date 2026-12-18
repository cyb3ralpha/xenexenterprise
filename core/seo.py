"""Technical SEO helpers: canonical URLs, better default meta, and schema.org JSON-LD.

Set the SITE_URL environment variable (e.g. https://www.xenex.com) once the custom domain
is live, so every canonical link, sitemap entry and structured-data URL points at one
host instead of whichever *.vercel.app address served the request.
"""
import json
import os

from django.templatetags.static import static
from django.utils.html import strip_tags

# The original out-of-the-box homepage meta. When the dashboard still holds these exact
# values, the stronger keyword-focused versions below are used instead. Anything an
# admin has customised is left untouched.
OLD_DEFAULT_TITLE = "Xenex - Your Vision, Our Technology"
OLD_DEFAULT_DESCRIPTION = ("Xenex provides AI, Cyber Security, Web Development, and Digital Marketing solutions "
                           "for startups and enterprises.")
OLD_DEFAULT_EMAIL = "info@xenex.com"
COMPANY_EMAIL = "hello@xenexenterprise.pk"
OLD_DEFAULT_KEYWORDS = "AI, Cyber Security, Web Development, Digital Marketing, Technology, Pakistan"

HOME_TITLE = "Xenex Enterprise | Software, AI & Cyber Security Company in Pakistan"
HOME_DESCRIPTION = ("Pakistan-based software house for web & app development, AI, cyber security and "
                    "digital marketing, plus hands-on tech courses at Xenex Academy. Free consultation.")
HOME_KEYWORDS = ("software house Pakistan, web development company Pakistan, AI development company, "
                 "cyber security services Pakistan, digital marketing agency Pakistan, app development, "
                 "UI/UX design, ethical hacking course, Xenex Enterprise")

# Shown on the homepage as an FAQ and marked up as FAQPage structured data.
HOME_FAQ = [
    ("What services does Xenex Enterprise offer?",
     "Xenex designs, builds and secures software: web development, mobile app development, custom software, "
     "AI and machine learning, cyber security, UI/UX design, graphic design and digital marketing. One team "
     "handles strategy, build, launch and ongoing support."),
    ("Do you work with startups and small businesses?",
     "Yes. We work with early-stage startups, growing small businesses and established enterprises, and we "
     "scope each project around your goals and budget rather than a fixed package."),
    ("How does a project with Xenex start?",
     "Send us a project inquiry. We reply within 24 hours to book a free consultation, then agree on "
     "requirements, architecture and a sprint-based plan before any development begins."),
    ("Is security included in every project?",
     "Security by design is part of every build. Each project includes security reviews during development, "
     "and we also offer dedicated cyber security services such as assessments and hardening."),
    ("Do you work with clients outside Pakistan?",
     "Yes. Xenex is based in Pakistan and works remotely with clients anywhere, using agile sprints, "
     "regular demos and clear written updates."),
    ("What is Xenex Academy?",
     "Xenex Academy is our online learning platform. It offers practical video courses taught by working "
     "engineers, with progress tracking and certificates anyone can verify."),
]


def base_url(request):
    """Absolute origin used for canonical links, the sitemap and structured data."""
    configured = os.environ.get("SITE_URL", "").strip().rstrip("/")
    if configured:
        return configured
    return f"{request.scheme}://{request.get_host()}" if request is not None else ""


def improve_site(site):
    """Swap untouched factory-default homepage meta for the keyword-focused versions."""
    site = dict(site)
    if site.get("seo_title") in ("", OLD_DEFAULT_TITLE):
        site["seo_title"] = HOME_TITLE
    if site.get("seo_description", "").strip() in ("", OLD_DEFAULT_DESCRIPTION):
        site["seo_description"] = HOME_DESCRIPTION
    if site.get("seo_keywords", "").strip() in ("", OLD_DEFAULT_KEYWORDS):
        site["seo_keywords"] = HOME_KEYWORDS
    if site.get("email", "").strip().lower() in ("", OLD_DEFAULT_EMAIL):
        site["email"] = COMPANY_EMAIL
    return site


def organization_graph(request, site, social_links, services=()):
    """Organization + WebSite + ProfessionalService graph shown on every page."""
    root = base_url(request)
    org_id = f"{root}/#organization"
    same_as = [url for _, _, url in social_links if url and url != "#"]
    org = {
        "@type": ["Organization", "ProfessionalService"],
        "@id": org_id,
        "name": site.get("company_name"),
        "alternateName": site.get("site_name"),
        "slogan": site.get("tagline"),
        "description": site.get("seo_description"),
        "url": f"{root}/",
        "logo": {"@type": "ImageObject", "url": root + static("logo/xenex-logo.png")},
        "image": root + static("images/og-default.jpg"),
        "email": site.get("email"),
        "telephone": site.get("phone_link") or site.get("phone"),
        "address": {"@type": "PostalAddress", "addressCountry": "PK",
                    "addressLocality": site.get("location") or "Pakistan"},
        "areaServed": [{"@type": "Country", "name": "Pakistan"}, {"@type": "Place", "name": "Worldwide"}],
        "knowsAbout": ["Web development", "Artificial intelligence", "Machine learning", "Cyber security",
                       "Digital marketing", "UI/UX design", "Mobile app development", "Software development"],
        "contactPoint": [{"@type": "ContactPoint", "contactType": "sales",
                          "telephone": site.get("phone_link") or site.get("phone"),
                          "email": site.get("email"), "availableLanguage": ["English", "Urdu"]}],
    }
    if same_as:
        org["sameAs"] = same_as
    if services:
        org["hasOfferCatalog"] = {
            "@type": "OfferCatalog", "name": "Technology services",
            "itemListElement": [{"@type": "Offer", "itemOffered": {
                "@type": "Service", "name": s.name, "url": root + s.get_url()}} for s in services],
        }
    website = {
        "@type": "WebSite", "@id": f"{root}/#website", "url": f"{root}/",
        "name": site.get("company_name"), "publisher": {"@id": org_id}, "inLanguage": "en",
    }
    return {"@context": "https://schema.org", "@graph": [_clean(org), _clean(website)]}


def breadcrumbs(request, trail):
    """trail: [(name, path), ...] starting after Home."""
    root = base_url(request)
    items = [("Home", "/")] + [(n, p) for n, p in trail if n]
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": strip_tags(str(n)), "item": root + p}
        for i, (n, p) in enumerate(items, 1)]}


def faq(items):
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in items]}


def service(request, svc):
    root = base_url(request)
    return _clean({
        "@context": "https://schema.org", "@type": "Service",
        "name": svc.name, "serviceType": svc.name, "category": svc.category or None,
        "description": svc.description, "url": root + svc.get_url(),
        "provider": {"@id": f"{root}/#organization"},
        "areaServed": [{"@type": "Country", "name": "Pakistan"}, {"@type": "Place", "name": "Worldwide"}],
    })


def article(request, post):
    root = base_url(request)
    image = None
    if post.featured_image:
        url = post.featured_image.url
        image = url if url.startswith("http") else root + url
    return _clean({
        "@context": "https://schema.org", "@type": "BlogPosting",
        "headline": post.title[:110], "description": strip_tags(post.excerpt or "")[:300] or None,
        "image": image or root + static("images/og-default.jpg"),
        "datePublished": post.published_at.isoformat(), "dateModified": post.updated_at.isoformat(),
        "author": {"@type": "Organization" if "xenex" in (post.author or "").lower() else "Person",
                   "name": post.author or "Xenex Team"},
        "publisher": {"@id": f"{root}/#organization"},
        "mainEntityOfPage": root + post.get_url(),
    })


def course(request, c):
    root = base_url(request)
    return _clean({
        "@context": "https://schema.org", "@type": "Course",
        "name": c.title, "description": strip_tags(c.description or "")[:500] or c.title,
        "url": root + c.get_url(),
        "provider": {"@type": "Organization", "name": "Xenex Enterprise", "sameAs": f"{root}/"},
    })


def dumps(data):
    """JSON safe to place inside <script type="application/ld+json">."""
    return (json.dumps(data, ensure_ascii=False, separators=(",", ":"))
            .replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026"))


def _clean(d):
    return {k: v for k, v in d.items() if v not in (None, "", [], {})}
