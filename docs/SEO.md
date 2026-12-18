# Xenex SEO guide

The code now handles on-page and technical SEO. Rankings also depend on the off-page work below,
which happens outside the codebase and takes steady effort over months.

## 1. What the code does

| Area | Where |
|------|-------|
| Keyword-focused titles and meta descriptions on every public page | `templates/pages/*.html`, `core/seo.py` |
| Keyword line inside the homepage H1 ("Software, AI & Cyber Security Company in Pakistan") | `templates/pages/home.html` |
| Canonical URL, `og:url`, `og:locale`, `hreflang`, robots meta with large image previews | `templates/base.html` |
| Structured data: Organization + ProfessionalService + WebSite (every page), FAQPage (home), Service, BlogPosting, Course, BreadcrumbList | `core/seo.py`, `core/templatetags/xenex_extras.py` |
| Visible breadcrumbs on inner pages | `templates/partials/page_hero.html` |
| Sitemap with `<lastmod>`, de-duplicated | `/sitemap.xml` |
| robots.txt that blocks login, checkout and preview URLs, and blocks preview hosts entirely once `SITE_URL` is set | `/robots.txt` |
| `llms.txt` summary for AI search tools (ChatGPT, Perplexity, Gemini) | `/llms.txt` |
| `noindex` on 404 and private Academy pages | templates |
| Search Console / Bing verification tags from environment variables | `templates/base.html` |

Homepage title, description and keywords can still be edited in **Admin → Settings → SEO**. The new
defaults are used only while those fields still hold the original factory values.

## 2. Do these first (one-time setup)

1. **Use a custom domain.** A `*.vercel.app` address is the biggest thing holding rankings back. Connect
   the domain in Vercel (Settings → Domains), then add the environment variable
   `SITE_URL=https://www.yourdomain.com` and redeploy. Canonical links, the sitemap and structured data
   will all point at the main domain, and the `vercel.app` copy stops being crawled.
   Make sure the email shown on the site uses the same domain.
2. **Google Search Console.** Add the domain property, copy the HTML-tag token into the environment
   variable `GOOGLE_SITE_VERIFICATION`, redeploy, verify, then submit `https://yourdomain/sitemap.xml`.
3. **Bing Webmaster Tools.** Import from Search Console, or set `BING_SITE_VERIFICATION`. Bing also
   feeds ChatGPT search and DuckDuckGo.
4. **Dashboard settings.** Fill in every social profile URL (they become `sameAs` links that tie the brand
   together for Google), the WhatsApp number (shows a floating chat button), and the city in "location"
   (for example "Lahore, Pakistan") so local searches can match.
5. **Test** a few pages in Google's Rich Results Test and PageSpeed Insights.

## 3. Off-page SEO plan

**Brand and local presence (month 1)**
- Create a Google Business Profile with the exact same name, phone and city as the website footer.
  Add services, photos, and post weekly.
- Keep name, address and phone identical everywhere (NAP consistency).
- Complete profiles on LinkedIn (company page), Facebook, Instagram, X, YouTube and Crunchbase, each
  linking back to the site.

**Directory and listing backlinks (months 1–2)**
- Agency directories: Clutch, GoodFirms, DesignRush, TechBehemoths, Sortlist, The Manifest.
- Pakistan-specific: P@SHA membership listing, Rozee.pk company page, local business directories,
  chambers of commerce.
- Education: list Xenex Academy courses on course aggregators where allowed.

**Reviews (ongoing)**
- Ask every real, satisfied client for a review on Google and Clutch. Reviews must come from genuine
  clients; never buy or write them yourself.

**Content and links (ongoing, 2–4 posts a month)**
- Write blog posts that target questions buyers search for, each linking to the matching service page.
  Examples: "How much does a website cost in Pakistan in 2027", "Cyber security checklist for small
  businesses", "How to choose a software house", "AI automation ideas for SMEs", "Ethical hacking
  career roadmap".
- Turn useful posts into LinkedIn articles and short videos that link back.
- Guest posts and expert quotes on tech blogs and Pakistani business publications (TechJuice, ProPakistan,
  Dawn business pages); submit to HARO-style journalist request platforms.
- Publish real case studies (with client permission) and share them.
- Academy certificates are shareable on LinkedIn; encourage students to post them, as each share links
  back to the verification page.

**Avoid**: paid link packages, private blog networks, link exchanges at scale and AI-spun content.
They can lead to Google penalties.

## 4. Keyword map

| Page | Primary keywords |
|------|------------------|
| Home | software house Pakistan, software company Pakistan, IT company Pakistan |
| /services/web-development/ | web development company Pakistan, website design Pakistan |
| /services/app-development/ | app development company Pakistan, mobile app developers |
| /services/ai-machine-learning/ | AI development company Pakistan, AI automation services |
| /services/cybersecurity/ | cyber security company Pakistan, penetration testing services |
| /services/digital-marketing/ | digital marketing agency Pakistan, SEO services Pakistan |
| /services/ui-ux-design/ | UI UX design agency Pakistan |
| /courses/, /academy/ | cyber security course Pakistan, ethical hacking course online |

Track positions monthly in Search Console (Performance → Queries) and adjust content around queries
that already get impressions.
