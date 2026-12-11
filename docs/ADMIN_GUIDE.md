# Xenex dashboard: guide for administrators

**Address:** `https://<your-site>/admin/` (log in with your administrator username and password).

## Finding your way
* **Sidebar** (left on computers; ☰ button on phones) has five groups. Click a group name to open or close it;
  the menu remembers your choice. The groups are:
  **Inbox** (messages, service requests, course applications, payments to confirm, subscribers),
  **Website** (services, courses, blog, newsletter, site banner, images), **Academy** (lessons, students,
  course access, certificates), **Reports** (visitors & trends) and **Settings** (website settings, team members,
  roles, activity log). You only see what your role allows. A purple number shows items waiting for you.
* **Bell** (top bar): payments to confirm, new messages, requests and applications, draft blog posts and
  (for Super Administrators) repeated failed logins.
* **Moon / sun** switches light and dark mode. Press **/** to jump to search.
* **Dashboard** starts with **Needs your attention** (click a card to open what is waiting), then shortcuts for
  everyday jobs, the latest submissions and a few numbers about the website. Charts are under Reports.
* **Forms**: web addresses and display order fill themselves in; change them under **Advanced settings** if needed.

## Everyday tasks
| Task | Where |
|---|---|
| Add or edit a service | Services → Add service / open a service |
| Show a service on the homepage | Services → open → tick **Featured** (or tick several → Feature on homepage) |
| Hide a service | Services → open → Status: Draft (or Archived) |
| Add a course | Courses → Add course. Modules: one per line. Status **Active** accepts enrollments |
| Stop enrollments for a course | Courses → open → Status: **Closed** (course stays visible) |
| Review course applications | Course applications → open → set status Approved / Rejected / Completed, add internal notes |
| Download enrollments | Course applications → filter by course → Export CSV |
| Answer a service inquiry | Service requests → open → Reply by email, then set status Replied |
| Answer a contact message | Messages → open → Reply by email, then set status Replied |
| Write a blog post | Blog → Add blog post. Body accepts HTML. Status Published + date in the future = scheduled |
| Publish a newsletter issue | Newsletter → Add → Status: Published (it appears in the archive) |
| See subscribers | Subscribers → Export CSV to import into your mailing tool |
| Put a banner on every page | Site banner → Add banner → set dates → Published |
| Upload images | Images & files → Upload |
| Preview an unpublished page | Open the record → **View on site** (only logged-in staff see drafts) |
| Undo a change | Open the record → History → Restore |
| Sell a course online | Courses → open → **Online Academy**: tick *Sold in the online Academy*, set price and access period |
| Add lessons to an online course | Lessons → Add section → add lessons below (title + video link). Notes and downloads: Lessons → open |
| Confirm a student's payment | Payments → open the order → check the transaction ID against your bank/JazzCash/Easypaisa → **Confirm payment & give access** (or tick several → bulk action) |
| Give a course without payment | Course access → Add → pick student and course |
| Take access away | Payments → set Refunded, or Course access → Remove access |
| Revoke a certificate | Certificates → tick → Revoke |
| Change phone, email, WhatsApp, address or opening hours | Settings → Website settings → Contact details |
| Add social media links | Settings → Website settings → Social media (empty boxes are hidden) |
| Edit the mission / vision text | Settings → Website settings → Homepage & About page |
| Edit the Privacy Policy or Terms | Settings → Website settings → Privacy policy & Terms |
| Set bank / JazzCash / Easypaisa details for checkout | Settings → Website settings → Academy payment details |
| Close the website for maintenance | Settings → Website settings → Maintenance → switch on (turn off to reopen) |

## Roles
| Role | Can do |
|---|---|
| Super Administrator | Everything, including administrators and roles |
| Administrator | All content and submissions; views analytics and the activity log |
| Editor | Services, courses, blog posts, newsletter issues, banners, media library |
| Course Manager | Courses and course enrollments |
| Sales & Support | Handles enrollments, service inquiries and contact messages (no deleting) |
| Viewer | Read-only access to content and submissions |

Super Administrators can change what each role may do under **Administration → Roles & permissions**.

## Security
* After 5 wrong passwords the login is blocked for 15 minutes.
* Turn on two-factor login under **My profile → Two-factor login** (set `REQUIRE_2FA=1` in Vercel to make it mandatory).
* Every change is recorded in **Administration → Activity log**.

## What is not in the dashboard
The page layouts, the homepage "process" and "philosophy" cards, the About page counters and values are in
`core/content.py` and `templates/pages/`. Change them there and redeploy. Everything else is in the dashboard.
