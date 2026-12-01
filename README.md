# Personal Portfolio Website

A personal portfolio website built with Flask. It presents professional experience, education, skills, projects, research publications, events, and contact links.

**Live site:** [be1e.pythonanywhere.com](https://be1e.pythonanywhere.com/)

## Features

- Portfolio pages for work history, academic background, trainings, capabilities, projects, and research papers
- Events and activities page
- Contact details, social profiles, and CV download
- Password-protected admin area for managing portfolio entries, events, social links, and the published CV
- SQLite database and file uploads stored in the Flask `instance` directory by default

## Technology

- Python 3
- Flask
- SQLite
- HTML and CSS
- Waitress for local production-style serving

## Run locally

Create and activate a virtual environment:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies and run the development server:

```bash
pip install -r requirements.txt
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000).

For production-style local hosting, configure the admin credentials and a persistent secret key, then start Waitress:

```powershell
$env:ADMIN_USERNAME = "your-admin-name"
$env:ADMIN_PASSWORD = "use-a-long-unique-password"
$env:SECRET_KEY = (python -c "import secrets; print(secrets.token_hex(32))")
python -m waitress --listen=127.0.0.1:8080 app:app
```

The admin area is at `/admin/login`. Configure `ADMIN_USERNAME` and either `ADMIN_PASSWORD` or `ADMIN_PASSWORD_HASH` to enable sign-in. Set a stable, random `SECRET_KEY` for deployments; set `SESSION_COOKIE_SECURE=1` when using HTTPS.

Optional `PORTFOLIO_DATABASE` and `PORTFOLIO_UPLOAD_FOLDER` environment variables can point to persistent storage locations. Back up the database and uploads together. For PythonAnywhere deployment details, see [README_deploy_local.txt](README_deploy_local.txt).

## License

This project is licensed under the MIT License.

## Contact

- Email: [bekemuler3@gmail.com](mailto:bekemuler3@gmail.com)
- Website: [be1e.pythonanywhere.com](https://be1e.pythonanywhere.com/)
