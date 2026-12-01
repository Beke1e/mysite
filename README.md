# Bekele Mulat Enyew — Personal Portfolio

A Flask-powered personal portfolio showcasing professional experience, education, technical skills, projects, research publications, and events.

**Live website:** [https://be1e.pythonanywhere.com](https://be1e.pythonanywhere.com)

## What’s included

- Public portfolio pages for work history, education, trainings, capabilities, projects, and research papers
- Events and activities, including upcoming and past events
- Contact details, social links, and CV viewing/downloading
- Password-protected administration for portfolio entries, events, social links, and CV uploads
- SQLite storage for portfolio content and settings
- Responsive layout with light/dark theme support

## Built with

- Python 3
- Flask and SQLite
- Jinja templates, HTML, and CSS
- Waitress for production-style serving

## Run locally

### 1. Get the code

```bash
git clone https://github.com/Beke1e/mysite.git
cd mysite
```

### 2. Create and activate a virtual environment

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Linux / macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies and start the development server

```bash
python -m pip install -r requirements.txt
python app.py
```

Visit [http://127.0.0.1:5000](http://127.0.0.1:5000).

## Administrator setup

Set the administrator username, password, and a persistent random Flask secret key before starting the app. Without administrator credentials, sign-in is disabled.

**Windows PowerShell**

```powershell
$env:ADMIN_USERNAME = "your-admin-name"
$env:ADMIN_PASSWORD = "choose-a-long-unique-password"
$env:SECRET_KEY = (python -c "import secrets; print(secrets.token_hex(32))")
python -m waitress --listen=127.0.0.1:8080 app:app
```

**Linux / macOS**

```bash
export ADMIN_USERNAME="your-admin-name"
export ADMIN_PASSWORD="choose-a-long-unique-password"
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
python -m waitress --listen=127.0.0.1:8080 app:app
```

Then open [http://127.0.0.1:8080/admin/login](http://127.0.0.1:8080/admin/login). Alternatively, configure `ADMIN_PASSWORD_HASH` with a Werkzeug password hash instead of `ADMIN_PASSWORD`.

For HTTPS deployments, set `SESSION_COOKIE_SECURE=1`. Keep credentials and the secret key out of source control. For hosting and persistent-storage guidance, see [README_deploy_local.txt](README_deploy_local.txt).

## Data and uploads

By default, the app creates its SQLite database at `instance/portfolio.sqlite3` and stores uploaded files in `instance/uploads/`. The initial portfolio content is seeded when the database is first created. Back up the database and uploads directory together.

Optional environment variables:

| Variable | Purpose |
| --- | --- |
| `PORTFOLIO_DATABASE` | Use a custom path for the SQLite database |
| `PORTFOLIO_UPLOAD_FOLDER` | Use a custom directory for uploaded files |
| `SECRET_KEY` | Set a persistent secret for signed sessions |
| `SESSION_COOKIE_SECURE` | Set to `1` when serving over HTTPS |
| `ADMIN_USERNAME` | Administrator sign-in name |
| `ADMIN_PASSWORD` | Administrator password |
| `ADMIN_PASSWORD_HASH` | Werkzeug password hash; use instead of `ADMIN_PASSWORD` |

Uploads are limited to 8 MB. CV uploads must be PDFs; project and event images support JPG, PNG, WebP, and GIF.

## License

This project is licensed under the MIT License.

## Contact

- **Email:** [bekemuler3@gmail.com](mailto:bekemuler3@gmail.com)
- **Website:** [be1e.pythonanywhere.com](https://be1e.pythonanywhere.com)
