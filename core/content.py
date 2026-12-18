"""Company details shown across the public website.

Contact details, social links, SEO text, mission/vision, the legal pages and payment
details are edited in the dashboard (Settings -> Website settings); the values here
are only the starting defaults. The remaining lists below are still edited here.
"""

SITE = {
    "site_name": "Xenex",
    "company_name": "Xenex Enterprise",
    "tagline": "Your Vision, Our Technology",
    "footer_text": "Empowering businesses with cutting-edge technology solutions.",
    "seo_title": "Xenex - Your Vision, Our Technology",
    "seo_description": ("Xenex provides AI, Cyber Security, Web Development, and Digital Marketing solutions "
                        "for startups and enterprises."),
    "seo_keywords": "AI, Cyber Security, Web Development, Digital Marketing, Technology, Pakistan",
    "phone": "+92 335 6863761",
    "phone_link": "+923356863761",
    "email": "hello@xenexenterprise.pk",
    "location": "Pakistan",
    "hours_weekdays": "9:00 AM - 6:00 PM",
    "hours_short": "Mon-Fri: 9:00 AM - 6:00 PM",
    "maintenance_message": "We're making some improvements. Please check back soon.",
}

# (name, Font Awesome classes, URL). Replace "#" with your real profile links.
SOCIAL_LINKS = [
    ("Facebook", "fab fa-facebook-f", "#"),
    ("Instagram", "fab fa-instagram", "#"),
    ("LinkedIn", "fab fa-linkedin-in", "#"),
    ("YouTube", "fab fa-youtube", "#"),
]

# How students pay for Academy courses. Each method is shown on the checkout page
# only when its details are filled in. Set these as environment variables in Vercel
# (Settings -> Environment Variables) so account numbers stay out of the code.
def _env(name):
    import os
    return os.environ.get(name, "").strip()


PAYMENT_METHODS = [m for m in [
    {"key": "bank", "label": "Bank transfer", "icon": "fa-building-columns",
     "rows": [("Bank", _env("PAY_BANK_NAME")), ("Account title", _env("PAY_BANK_TITLE")),
              ("Account number", _env("PAY_BANK_ACCOUNT")), ("IBAN", _env("PAY_BANK_IBAN"))]},
    {"key": "jazzcash", "label": "JazzCash", "icon": "fa-mobile-screen-button",
     "rows": [("Account title", _env("PAY_JAZZCASH_TITLE")), ("Mobile number", _env("PAY_JAZZCASH_NUMBER"))]},
    {"key": "easypaisa", "label": "Easypaisa", "icon": "fa-wallet",
     "rows": [("Account title", _env("PAY_EASYPAISA_TITLE")), ("Mobile number", _env("PAY_EASYPAISA_NUMBER"))]},
] if any(v for k, v in m["rows"] if k != "Account title")]
for _m in PAYMENT_METHODS:
    _m["rows"] = [(k, v) for k, v in _m["rows"] if v]

# Shown on the homepage when no featured services are published yet.
FALLBACK_SERVICES = [
    ("fa-brain", "Artificial Intelligence & Machine Learning",
     "Build intelligent products, automation systems, and AI-powered workflows."),
    ("fa-shield-halved", "Cybersecurity",
     "Strengthen digital environments with security-minded architecture and practices."),
    ("fa-cloud", "Cloud Computing", "Design cloud-ready infrastructure and scalable technology foundations."),
    ("fa-laptop-code", "Software Development", "Develop custom web applications, APIs, and business platforms."),
    ("fa-chart-line", "Data Analytics",
     "Transform operational data into useful insights and decision-support systems."),
    ("fa-sync-alt", "Digital Transformation",
     "Modernize business processes through practical digital transformation strategies."),
]

CONTACT_SUBJECTS = [("General Inquiry", "General Inquiry"), ("Services", "Our Services"),
                    ("Course Enrollment", "Course Enrollment"), ("Partnership", "Partnership"),
                    ("Career", "Career Opportunities"), ("Other", "Other")]

PAGES_UPDATED = "2026-12-01"
PAGES = {
    "privacy-policy": {
        "title": "Privacy Policy",
        "intro": "How Xenex Enterprise collects, uses and protects the information you share with us.",
        "body": """
<h2>Information we collect</h2>
<p>When you contact us, request a service consultation, enroll in a course or subscribe to our newsletter, we
collect the details you enter in the form, such as your name, email address, phone number and message.</p>
<h2>How we use it</h2>
<p>We use this information only to respond to you, provide the services or courses you asked about, and send the
newsletter you subscribed to. We do not sell or rent your personal information.</p>
<h2>Website analytics</h2>
<p>We count page visits to understand which pages are useful. We do not use tracking cookies and we do not store
IP addresses.</p>
<h2>Your choices</h2>
<p>You can unsubscribe from the newsletter at any time, or ask us to update or delete your information by writing
to <a href="mailto:hello@xenexenterprise.pk">hello@xenexenterprise.pk</a>.</p>
""",
    },
    "terms": {
        "title": "Terms of Use",
        "intro": "The terms that apply when you use the Xenex Enterprise website.",
        "body": """
<h2>Using this website</h2>
<p>The content on this website is provided for general information about Xenex Enterprise and its services and
courses. We work to keep it accurate but it may change without notice.</p>
<h2>Courses and services</h2>
<p>Submitting an enrollment or inquiry form is a request, not a contract. Fees, schedules and project scope are
confirmed with you directly by our team.</p>
<h2>Intellectual property</h2>
<p>The Xenex name, logo and website content belong to Xenex Enterprise and may not be reused without permission.</p>
<h2>Contact</h2>
<p>Questions about these terms can be sent to <a href="mailto:hello@xenexenterprise.pk">hello@xenexenterprise.pk</a>.</p>
""",
    },
}

# --------------------------------------------------------------------------- homepage & about text

# Accent colour per scroll panel: [hex, "r,g,b"] (Xenex purple, orange and in-between tones)
ACCENTS = [["#8A2BE2", "138,43,226"], ["#FF5722", "255,87,34"], ["#B57BFF", "181,123,255"],
           ["#FF8A50", "255,138,80"], ["#C850C0", "200,80,192"], ["#9B45EC", "155,69,236"]]

MISSION_TITLE = "Technology that accelerates, never slows down."
MISSION = ("To enable organizations to operate faster, smarter and more efficiently by delivering custom, secure "
           "and future-proof digital solutions, and to train the next generation of technology talent.")
VISION_TITLE = "A premier technology hub from Pakistan."
VISION = ("To establish Xenex as a recognized leader in software engineering, technical training and enterprise "
          "solutions across domestic and global markets.")

# [icon, title, short line, [topics]]  -> stacked cards on the homepage
PROCESS = [
    ["fa-magnifying-glass", "Discover", "We understand your business needs, challenges and goals through in-depth consultation.",
     ["Consultation", "Requirements", "Goals & budget"]],
    ["fa-pen-ruler", "Design", "We create a tailored technology strategy and architecture aligned with your vision.",
     ["Architecture", "UI/UX design", "Project plan"]],
    ["fa-code", "Develop", "We build, test and refine your solution using agile methodologies.",
     ["Agile sprints", "Quality testing", "Security reviews"]],
    ["fa-rocket", "Deploy & Scale", "We deploy, support and continuously improve your solution.",
     ["Launch", "Monitoring", "Ongoing support"]],
]

# [icon, title, text] -> bento tiles
PHILOSOPHY = [
    ["fa-bullseye", "Business-First Architecture", "Technology decisions connect directly to business goals and measurable outcomes."],
    ["fa-shield-halved", "Security by Design", "Security belongs in architecture, development, deployment and maintenance."],
    ["fa-layer-group", "Scalable Foundations", "Systems that evolve as users, data and business requirements grow."],
    ["fa-users", "Human-Centered Engineering", "Technology that stays useful, understandable and accessible to the people who depend on it."],
    ["fa-graduation-cap", "Training the Next Generation", "Hands-on courses that turn students into job-ready technology professionals."],
]

INDUSTRIES = ["Technology", "Education", "Healthcare", "E-commerce", "Financial Services", "Startups", "SMEs", "Enterprises"]

# [number, suffix, label] -> counters on the About page
STATS = [[6, "+", "Core technology domains"], [24, "/7", "Digital-first support"], [100, "%", "Solution-focused"],
         [1, "", "Technology partner for your vision"]]

VALUES = [
    ["fa-code", "Engineering Excellence", "Clean code, comprehensive test coverage and thorough documentation."],
    ["fa-eye", "Client-Centric Transparency", "Direct stakeholder communication and transparent sprint reviews."],
    ["fa-lock", "Security & Confidentiality", "Non-disclosure agreements and strict intellectual property protection."],
]
