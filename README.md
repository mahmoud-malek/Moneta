# Moneta

Moneta is a sleek, user-friendly expense tracker designed to help individuals manage their finances with ease. Built with a focus on simplicity and efficiency, Moneta offers a range of features that make tracking expenses and income straightforward and intuitive.

## Features

- **Expense and Income Tracking**: Keep tabs on your financial activity, categorize transactions, and monitor your spending habits over time.
- **Budget Setting**: Create custom budgets for different categories to ensure you stay on track with your financial goals.
- **Detailed Reports**: Gain insights into your financial health with detailed reports and visualizations of your income, expenses, and savings.
- **User-Friendly Dashboard**: Navigate through the app with ease thanks to a clean, intuitive dashboard that puts all your financial information at your fingertips.
- **Privacy**: Passwords are hashed. Financial records are stored in the database without application-level field encryption; configure and verify the hosting provider's encryption and access controls before using real financial data.

## Technologies Used

- **Frontend**: HTML, CSS, JavaScript
- **Styling**: Font Awesome, Google Fonts
- **Backend**: Python with Flask
- **Database**: SQLite for local development; MySQL or PostgreSQL in production
- **Deployment**: Render or PythonAnywhere; Gunicorn

## Getting Started

To get a local copy up and running follow these simple steps.

### Prerequisites

- Python 3.9+
- SQLite (included with Python) for local development

### Installation

1. Clone the repo

   ```sh
   git clone https://github.com/your_username_/moneta.git
   ```

2. Go to the project directory

   ```sh
   cd Moneta
   ```

3. Install dependencies

   ```sh
   pip install -r requirements.txt
   ```

4. Set a local session secret:

   ```sh
   export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
   export MONETA_DATABASE_URL="sqlite:///moneta.db"
   ```

   In PowerShell, use:

   ```powershell
   $env:SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"
   $env:MONETA_DATABASE_URL = "sqlite:///moneta.db"
   ```

5. Start the development server

   ```sh
   flask --app web.app run --debug
   ```

## Deployment options

The Render Blueprint below is the primary managed deployment path. For a
PythonAnywhere deployment, see [`docs/pythonanywhere.md`](docs/pythonanywhere.md).
The legacy `run` script configures an HTTP-only Nginx server; production session
cookies require HTTPS, so configure and verify TLS before making that VM setup
public.

## Free-tier deployment

The included `render.yaml` configures a free Render web service and asks for an
external PostgreSQL connection string; it does not create a Render database.
For a free demo, use a free PostgreSQL project from
[Supabase](https://supabase.com/pricing). The app supports PostgreSQL through
SQLAlchemy and `psycopg2`.

1. Create a Supabase project on its free plan and copy its PostgreSQL connection
   string. Keep the string private; it contains the database password.
2. Push the repository to GitHub and connect it to [Render](https://render.com).
3. In the Render dashboard, choose **New + → Blueprint** and select this
   repository. Render reads `render.yaml` and creates the `moneta-web` service.
4. When prompted, set `MONETA_DATABASE_URL` to the Supabase connection string.
   `SECRET_KEY` is generated automatically, and `MONETA_DB_DRIVER` is set to
   `postgresql+psycopg2`.
5. Apply the Blueprint. Render installs `requirements.txt` and starts the app
   with `gunicorn wsgi:application`.

Free tiers have availability and storage limits: Render spins down an idle free
web service after 15 minutes, while Supabase's free database has a 500 MB limit
and pauses after a week without activity. Use this setup for a demo, not for
real financial records or a service that needs guaranteed uptime and backups.
Render's own free PostgreSQL databases expire after 30 days, so this Blueprint
intentionally uses an external database.

### Data Migrations

The SQLAlchemy models create missing tables on startup, but do not alter existing tables. Before upgrading an existing database, follow the email-index migration instructions in `docs/database-migrations.md`. If you need sample data, add it through the web dashboard or run a custom script against the database using the `MONETA_DATABASE_URL` connection string.

### Running Ad-hoc Commands

For database initialization or one-off scripts, use Render Shell (available under the service’s **Shell** tab) or run a background job with the same build command and environment variables.

### Production Notes

- Store sensitive credentials as Render environment variables rather than hard-coding them.
- Rotate any credentials that were ever committed to Git. Removing them from the current files does not remove them from Git history.
- Set a strong `SECRET_KEY` and database credentials in the hosting provider's secret manager; do not copy credentials from repository history.
- Move to a paid database and web-service plan with backups before accepting real financial data.
- Monitor logs in the Render dashboard under **Logs**.
- Enable automatic deploys so pushes to the `main` branch redeploy the service.

## Contributing

Contributions are what make the open-source community such an amazing place to learn, inspire, and create. Any contributions you make are greatly appreciated.

Fork the Project
Create your Feature Branch (git checkout -b feature/AmazingFeature)
Commit your Changes (git commit -m 'Add some AmazingFeature')
Push to the Branch (git push origin feature/AmazingFeature)
Open a Pull Request

## Story & Inspiration

The inspiration behind Moneta came from the need for a simple and easy-to-use expense tracker that helps people manage their finances. I Was inspired to create Moneta after struggling with Excel spreadsheets, word documents, and papers to track my expenses and income.

I wanted to create a tool that would make it easy for people to track their finances and make better financial decisions. as a result, Moneta was born. I worked on Moneta alone, and it took me about 3 weeks to design and develop the application.

I used HTML, CSS, and JavaScript for the front-end, and Python with Flask for the back-end.
I also used MySQl as the database. I chose these technologies because I am familiar with them and have experience working with them. I also wanted to keep the application simple and lightweight, so I avoided using complex frameworks and libraries.

## Screenshots

### From Web

![App Screenshot](https://i.imgur.com/LrIeMNe.png)

### From Phone

![App Screenshot](https://imgur.com/Ha2WnGD.png)

## Authors

- [@mahmoud-malek](https://www.github.com/mahmoud-malek)
