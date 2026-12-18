from django.urls import path, re_path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("about/", views.about, name="about"),
    path("services/", views.services, name="services"),
    path("services/<slug:slug>/", views.service_detail, name="service_detail"),
    path("inquiry/", views.service_inquiry, name="inquiry"),
    path("inquiry/<slug:slug>/", views.service_inquiry, name="inquiry_service"),
    path("courses/", views.courses, name="courses"),
    path("courses/<slug:slug>/", views.course_detail, name="course_detail"),
    path("enroll/", views.enroll, name="enroll"),
    path("enroll/<slug:slug>/", views.enroll, name="enroll_course"),
    path("blog/", views.blog, name="blog"),
    path("blog/<slug:slug>/", views.blog_detail, name="blog_detail"),
    path("newsletter/", views.newsletter, name="newsletter"),
    path("newsletter/<slug:slug>/", views.newsletter_detail, name="newsletter_detail"),
    path("contact/", views.contact, name="contact"),
    path("privacy-policy/", views.legal, {"slug": "privacy-policy"}, name="privacy"),
    path("terms/", views.legal, {"slug": "terms"}, name="terms"),
    path("robots.txt", views.robots_txt, name="robots"),
    path("sitemap.xml", views.sitemap_xml, name="sitemap"),
    path("llms.txt", views.llms_txt, name="llms"),
    # links to the old PHP website, e.g. /service-detail.php?slug=web-development
    re_path(r"^(?P<page>[a-z-]+)\.php$", views.legacy_php, name="legacy_php"),
]
