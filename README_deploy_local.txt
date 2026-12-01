Local Deployment Instructions for Flask App
-------------------------------------------

1. Open a command prompt in the project directory (f:/project/mysite).

2. Create a virtual environment:
   python -m venv venv

3. Activate the virtual environment:
   venv\Scripts\activate

4. Install dependencies:
   pip install -r requirements.txt

5. Run the Flask app with Waitress:
   python -m waitress --listen=0.0.0.0:8080 app:app

6. Open your browser and navigate to http://localhost:8080 to see the app running.

Notes:
- To stop the server, press Ctrl+C in the command prompt.
- Ensure Python is installed and added to your system PATH.

Admin dashboard and content management
--------------------------------------

The app creates a SQLite database at instance\portfolio.sqlite3 and keeps uploaded
files in instance\uploads by default. Existing portfolio content and social links
are inserted once when the database is first created. Back up the database and
uploads folder together.

Configure these environment variables before starting the app:

- ADMIN_USERNAME: the administrator login name.
- ADMIN_PASSWORD: a long, unique administrator password. Alternatively set
  ADMIN_PASSWORD_HASH to a Werkzeug password hash instead. Generate one with
  `python -c "from getpass import getpass; from werkzeug.security import generate_password_hash; print(generate_password_hash(getpass()))"`.
- SECRET_KEY: a long, random secret used to sign login sessions.
- SESSION_COOKIE_SECURE: set to 1 when serving the site over HTTPS.
- PORTFOLIO_DATABASE and PORTFOLIO_UPLOAD_FOLDER: optional persistent paths,
  useful when deploying to a host that replaces application files.

Example PowerShell setup for local development:

    $env:ADMIN_USERNAME = "your-admin-name"
    $env:ADMIN_PASSWORD = "use-a-long-unique-password"
    $env:SECRET_KEY = (python -c "import secrets; print(secrets.token_hex(32))")
    python -m waitress --listen=0.0.0.0:8080 app:app

Open /admin/login to sign in and manage portfolio sections, events, social
profiles, the public CV, and messages submitted through the footer form. The CV
and event images are limited to PDF and common raster image formats respectively;
individual uploads may not exceed 8 MB.

On PythonAnywhere, set the same environment variables in the WSGI configuration
before importing app, and place the database and upload folder in persistent,
writable directories. Set SESSION_COOKIE_SECURE=1 when HTTPS is enabled. Never
enable Flask debug mode on a public deployment.
