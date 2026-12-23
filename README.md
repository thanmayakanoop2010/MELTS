# MELTS Website

The GitHub Pages entry point is `index.html`, a static version of the Flask app's welcome screen. Its destination buttons open the static marketing content in `explore.html`.

## Stage 1

The current implementation includes:

- Responsive homepage and navigation
- Pastel jelly-world visual system
- About MELTS mission and vision
- Five department previews
- Monthly interdisciplinary theme presentation
- MELTS World house preview with room selection
- Founding-team recruitment and Google Form link
- Partnership opportunity information
- Ask MELTS demo chat with grade-level switching and suggested prompts
- Accessible navigation and reduced-motion support

## Project Structure

```text
MELTS/
├── index.html       # GitHub Pages welcome screen
├── about.html       # Standalone GitHub Pages About page
├── explore.html     # Standalone MELTS divisions page
├── team.html        # Standalone Our Team page
├── impact.html      # Standalone Impact page
├── workshops.html   # Standalone Workshops page
├── quiz.html        # Career discovery quiz (elementary, middle, high school)
├── my-list.html     # Saved careers (hearts) from the division pages
├── universe.html    # Legacy interactive MELTS Universe experience
├── styles.css       # Static marketing page styles
├── app.js           # Static marketing page interactions
├── app.py           # Flask application
├── templates/       # Flask page templates
└── static/          # Flask styles, scripts, and image assets
```

## Static Site and Flask App

GitHub Pages serves static files only. It displays the welcome screen and marketing content but cannot run the database-backed Flask routes. To use registration, profiles, admin tools, and other Flask features, run `app.py` on a Python-capable web host.

## Host the Flask App (accounts, saved careers, quiz results)

`render.yaml` sets up the Flask app and a PostgreSQL database on [Render](https://render.com): New > Blueprint > choose this repo.

Settings the app reads:

| Setting | What it does |
|---|---|
| `SECRET_KEY` | Signs login cookies. Render generates one. |
| `DATABASE_URL` | Database address. Render fills it in from `melts-db`. |
| `MELTS_OFFICER_EMAIL`, `MELTS_OFFICER_PASSWORD` | Creates the first officer account. Never put these in the code. |
| `SESSION_COOKIE_SECURE` | `true` on the live HTTPS site. |

Students who register are logged in right away and can heart careers and save quiz results. Other account types wait for an officer to approve them.

## Run Locally

```powershell
py -3 -m http.server 4173
```

Then open `http://localhost:4173`.

## Future Services

Character customization, learning progress, and unlocked items can initially use browser `localStorage`. Accounts, cross-device progress, moderation records, or school/admin features require a server-side database such as PostgreSQL plus authenticated APIs.

The Ask MELTS chatbot should eventually call a server endpoint rather than embed an API key in browser code. That endpoint should:

- Validate input size and output length
- Apply age-appropriate system instructions and content filters
- Avoid collecting names, addresses, school records, or unnecessary student data
- Require parental consent and obtain school or guardian approval where applicable
- Keep provider secrets, moderation logs, and personal data under organizational control
- Preserve a clear distinction between educational guidance and professional medical, legal, or mental-health advice

MELTS is an emerging initiative. The site does not claim launched workshops, confirmed partnerships, secured funding, completed participation, or approved chapters.

## Accounts and what each one can do

| Account | Access |
| --- | --- |
| Student | My List (saved careers and quiz results). No approval needed. |
| Executive | My List, team chat, and adding photos, videos, slideshows and activities to every department. |
| Outreach | My List and team chat. |
| Department | My List and team chat (plus their department's chat room). |
| Officer (only the account from `MELTS_OFFICER_EMAIL`) | Everything: approvals, monthly theme, workshop and students-impacted numbers, impact numbers, all department content. |

Executive, Outreach and Department sign-ups use a student account until the officer approves them on the **Approvals** tab. Team accounts must add a photo of their face on the Profile page before they can use the chat.

## MELTS Study

`/study` has practice questions for each career field and SAT-style practice, with stats, saved questions and a mistakes list. Starter questions live in `study_questions.py`.

Teacher accounts (approved by the officer) create classes. Each class gets a join code that students type into "Join a class". Only the class's teacher and the officer can see who is in a class.

The team chat is switched off for now. To turn it back on, set the environment variable `MELTS_CHAT=on` on Render. Old messages and groups are kept.

## Contact form email

Messages from the contact form are always saved in the officer's **Messages** inbox. To also have them emailed to `melts.program@gmail.com`:

1. Make a free account at resend.com using the MELTS Gmail address, and create an API key.
2. In Render, open the MELTS service, go to **Environment**, and add `RESEND_API_KEY` with that key.

(Render's free plan blocks normal email (SMTP), which is why an email API is used. On a paid plan you can instead set `SMTP_HOST`, `SMTP_USER` and `SMTP_PASSWORD`, for example with a Gmail app password.)
