# Portfolio Return & Risk (CSV Upload)

This is a simple Flask web app for coursework/demo:

- Upload one or multiple stock CSV files (fixed format)
- Compute each asset's monthly returns, expected return, sample variance, and standard deviation
- Enter portfolio weights (optional; defaults to equal weights)
- Compute portfolio expected return and portfolio risk (standard deviation) using the sample covariance matrix

## 1) Local run (Windows / PowerShell)

1. Install Python (3.10+ recommended).
2. Open PowerShell and go to the project folder:

```bash
cd "C:\Users\35135\Desktop\lowapp"
```

3. Install dependencies:

```bash
pip install -r requirements.txt
```

4. Run the app:

```bash
python app.py
```

5. Open in browser:

- `http://127.0.0.1:5000/login`
- Password: `AIT2209084`

## 2) CSV format (fixed)

Your CSV must have a header and include these columns (case-sensitive):

- `Date`
- `Adj Close`

Example:

```text
Date,Adj Close
2025-01-01,13.09
2025-02-01,13.09
```

Rules enforced by the app:

- Header is required
- At least 2 data rows
- `Date` cannot be empty
- `Adj Close` cannot be empty, must be numeric, must be positive
- Data must be sorted by `Date` ascending (oldest → newest)

## 3) Deploy for free (Render)

Render deploys from a GitHub repository.

### A) Push this project to GitHub

From the `lowapp` directory:

```bash
git init
git add .
git commit -m "Initial commit: portfolio return & risk app"
git branch -M main
git remote add origin https://github.com/<your-username>/<your-repo>.git
git push -u origin main
```

### B) Create a Render Web Service

- Environment: Python
- Build Command: `pip install -r requirements.txt`
- Start Command: `gunicorn app:app`

Recommended environment variable:

- `SECRET_KEY`: set to a random string (for session security)

After deployment, Render will provide a URL like:

- `https://xxxx.onrender.com`

