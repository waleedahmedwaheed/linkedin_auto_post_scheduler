# LinkedIn Auto Poster

A local Windows-friendly application to schedule and publish LinkedIn personal account posts using Python, FastAPI, Playwright, SQLite, and APScheduler.

## Features

- Web dashboard for managing posts (draft, schedule, publish, cancel)
- Persistent Playwright browser profile — log into LinkedIn once manually
- APScheduler checks for due posts every 30 seconds
- Optional AI post generation via Cursor SDK
- Duplicate publish prevention
- Timezone-aware scheduling (default: Asia/Karachi)
- Screenshot capture on automation errors

## Requirements

- Python 3.11+
- Windows 10/11 (also works on macOS/Linux)
- Chromium (installed via Playwright)

## Installation

### 1. Install Python

Download and install Python 3.11+ from [python.org](https://www.python.org/downloads/). Enable "Add Python to PATH" during installation.

### 2. Create virtual environment

```powershell
cd linkedin-auto-poster
python -m venv venv
```

### 3. Activate virtual environment

**Windows:**

```powershell
venv\Scripts\activate
```

**macOS/Linux:**

```bash
source venv/bin/activate
```

### 4. Install requirements

```powershell
pip install -r requirements.txt
```

### 5. Install Playwright browsers

If browsers are already on `E:\playwright-browsers`, set in `.env`:

```env
APP_PLAYWRIGHT_BROWSERS_PATH=E:\playwright-browsers
```

Otherwise install to E: drive:

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH="E:\playwright-browsers"
playwright install chromium
```

### 6. Configure environment

Copy the example env file and edit as needed:

```powershell
copy .env.example .env
```

Edit `.env`:

```env
APP_HOST=127.0.0.1
APP_PORT=8000
APP_TIMEZONE=Asia/Karachi

CURSOR_API_KEY=
CURSOR_MODEL=composer-2.5-fast

LINKEDIN_HEADLESS=false
```

> **Note:** `LINKEDIN_HEADLESS=false` is recommended so you can complete manual login, MFA, and CAPTCHA challenges.

## Running the Application

```powershell
python run.py
```

Open the dashboard at: **http://127.0.0.1:8000**

Health check: **http://127.0.0.1:8000/health**

## Connect LinkedIn

1. Start the application (`python run.py`)
2. Go to **Settings** → click **Connect LinkedIn**
3. A Chromium browser window opens to the LinkedIn login page
4. **Log in manually** with your credentials
5. Complete any MFA, CAPTCHA, or security verification yourself
6. Once logged in, the app detects the session and saves it to `browser/linkedin_profile/`
7. You should only need to do this once while the session remains valid

If your session expires, the dashboard shows **LinkedIn login required** — reconnect from Settings.

> Passwords are **never** stored in source code, `.env`, or the database.

## Create a Post

1. Click **Create New Post** on the dashboard
2. Fill in **Title** and **Post Content**
3. Optionally generate or upload an image (see [Local Image Generation](#local-image-generation))
4. Choose an action:
   - **Save Draft** — saves without scheduling
   - **Schedule Post** — set date/time and schedule
   - **Publish Now** — publishes immediately

## Local Image Generation

Generate professional LinkedIn post images **locally** with Pillow — no image API, no API key, and no internet connection required.

### Installation

Pillow is included in `requirements.txt`:

```powershell
pip install Pillow
```

### Workflow

```
Create Post
    ↓
Generate Image
    ↓
Preview
    ↓
Regenerate if needed
    ↓
Schedule / Publish
```

1. Open **Create New Post** or **Edit Post**
2. Enter a **Title** and **Post Content**
3. Choose an image **Style** (Professional, Technical, Minimal, Architecture, Comparison, AI)
4. Click **Generate Image**
5. Review the preview — use **Regenerate** or **Remove** as needed
6. Optionally **Upload a different image** instead
7. Save, schedule, or publish — the generated PNG is attached when posting to LinkedIn

Images are saved to `linkedin/images/{slug}.png` (1200×627 PNG). Each filename is derived from the post title slug plus post ID, e.g. `rag-vs-fine-tuning-1.png`. Regenerating replaces the existing file for that slug.

The generator analyzes your title and content locally (no LLM) and picks a layout such as comparison, process flow, architecture diagram, or headline card. It extracts a short headline and subtitle — it does **not** paste the full post text onto the image.

### Regenerate all images

From the project root with the virtual environment active:

```powershell
cd linkedin-auto-poster
venv\Scripts\python.exe scripts\generate_post_media.py
```

Options:

```powershell
# Modern AI/tech style (default)
venv\Scripts\python.exe scripts\generate_post_media.py --style ai

# Professional style
venv\Scripts\python.exe scripts\generate_post_media.py --style professional

# Regenerate one post only
venv\Scripts\python.exe scripts\generate_post_media.py --post-id 1
```

### Image API

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/images/generate/{post_id}` | Generate image for a post |
| POST | `/api/images/regenerate/{post_id}` | Regenerate with current or new style |
| DELETE | `/api/images/{post_id}` | Remove generated image |
| POST | `/api/images/preview` | Preview image before post is saved |

Example response:

```json
{
  "success": true,
  "image_path": "E:/.../uploads/generated/post_1_20260807_224130_123456.png",
  "image_url": "/uploads/generated/post_1_20260807_224130_123456.png"
}
```

## Schedule a Post

1. On the Create Post page, enter content
2. Set **Scheduled Date** and **Scheduled Time**
3. Click **Schedule Post**
4. The scheduler runs every 30 seconds and publishes due posts automatically

## Test Publish Now

1. Connect LinkedIn first (Settings)
2. Create a post with test content
3. Click **Publish Now**
4. Watch the browser automate posting (headed mode)
5. Check the dashboard — status should change to **published**

## AI Generation (Optional — Cursor)

1. Get an API key from [Cursor Dashboard → API Keys](https://cursor.com/dashboard/api)
2. Add to `.env`:

```env
CURSOR_API_KEY=your-cursor-api-key
CURSOR_MODEL=composer-2.5-fast
```

3. Use the **Generate with AI** button on create/edit post pages

The app works fully without a Cursor API key.

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Dashboard |
| GET | `/health` | Health check |
| GET | `/posts` | List posts (JSON) |
| GET | `/posts/{id}` | Get post |
| POST | `/posts` | Create post |
| PUT | `/posts/{id}` | Update post |
| DELETE | `/posts/{id}` | Delete post |
| POST | `/posts/{id}/publish` | Publish now |
| POST | `/posts/{id}/cancel` | Cancel scheduled post |
| POST | `/linkedin/connect` | Open LinkedIn login |
| GET | `/linkedin/status` | Check login status |
| POST | `/api/ai/generate` | Generate post with AI |
| POST | `/api/images/generate/{post_id}` | Generate post image locally |
| POST | `/api/images/regenerate/{post_id}` | Regenerate post image |
| DELETE | `/api/images/{post_id}` | Remove post image |
| POST | `/api/images/preview` | Preview image (create page) |

## Running Tests

```powershell
pytest tests/ -v
```

Tests mock the LinkedIn service — no real posting occurs during tests.

## Project Structure

```
linkedin-auto-poster/
├── app/                  # Application code
├── browser/linkedin_profile/  # Persistent browser session (gitignored)
├── data/linkedin.db      # SQLite database (gitignored)
├── linkedin/images/      # Slug-based generated LinkedIn PNGs (1200×627, gitignored)
├── uploads/              # Uploaded and preview images (gitignored)
│   └── generated/        # Create-page preview PNGs
├── logs/                 # Application logs (gitignored)
├── tests/                # Unit tests
├── run.py                # Entry point
└── requirements.txt
```

## LinkedIn Selectors

LinkedIn frequently updates its UI. Selectors are centralized in `app/services/linkedin.py` in the `LINKEDIN_SELECTORS` dictionary. If posting fails after a LinkedIn UI update, update selectors there.

Key selectors:
- `start_post_button` — opens the post composer
- `post_editor` — contenteditable text area
- `post_button` — publish button
- `file_input` — image upload input

## Troubleshooting

### "LinkedIn login required"
Go to Settings → Connect LinkedIn and log in manually.

### Browser doesn't open
Ensure `LINKEDIN_HEADLESS=false` in `.env` and run `playwright install chromium`.

### Post publishing fails
- Check `logs/linkedin.log` and `logs/screenshots/` for error details
- Verify you're logged into LinkedIn
- LinkedIn may have changed UI selectors — update `LINKEDIN_SELECTORS`

### Scheduler not publishing
- Confirm post status is `scheduled` and `scheduled_at` is in the past
- Check `logs/app.log` for scheduler activity
- Verify timezone in `.env` matches your intended schedule

### CAPTCHA / MFA / Security challenge
The app **does not** bypass security checks. Complete verification manually in the browser window, then retry.

### Port already in use
Change `APP_PORT` in `.env` or stop the process using port 8000.

## Security Notes

- Never commit `.env`, browser profiles, or database files
- No LinkedIn passwords are stored
- No CAPTCHA/MFA bypass
- No rate-limit evasion
- Screenshots on errors may contain page content — review before sharing

## License

MIT
