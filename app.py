import io
import csv
import os
import math
from functools import wraps
from typing import Dict, List, Tuple

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    session,
)


app = Flask(__name__)
# For production, set environment variable SECRET_KEY; locally this fallback is OK.
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key")


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() == "csv"


def _mean(xs: List[float]) -> float:
    return sum(xs) / len(xs)


def _sample_variance(xs: List[float]) -> float:
    if len(xs) <= 1:
        raise ValueError("Not enough observations to compute sample variance.")
    mu = _mean(xs)
    return sum((x - mu) ** 2 for x in xs) / (len(xs) - 1)


def _sample_covariance(xs: List[float], ys: List[float]) -> float:
    if len(xs) != len(ys):
        raise ValueError("Covariance inputs must have the same length.")
    if len(xs) <= 1:
        raise ValueError("Not enough paired observations to compute sample covariance.")
    mx = _mean(xs)
    my = _mean(ys)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (len(xs) - 1)


def _pearson_correlation(xs: List[float], ys: List[float]) -> float:
    cov = _sample_covariance(xs, ys)
    sx = math.sqrt(_sample_variance(xs))
    sy = math.sqrt(_sample_variance(ys))
    if sx == 0 or sy == 0:
        raise ValueError("Cannot compute correlation when a series has zero variance.")
    return cov / (sx * sy)


def parse_stock_csv(file_storage) -> Dict:
    """
    Expected CSV format (fixed):
      Date,Adj Close
      2025-01-01,13.09
    Rules:
      - Header required
      - At least 2 data rows
      - Date not empty
      - Adj Close not empty, numeric, positive
      - Data sorted by Date ascending (old -> new)
    """
    text_stream = io.StringIO(file_storage.stream.read().decode("utf-8-sig"))
    reader = csv.DictReader(text_stream)
    if not reader.fieldnames:
        raise ValueError("Row 1 must be a header.")

    fieldnames = [name.strip() for name in reader.fieldnames if name is not None]
    if "Date" not in fieldnames or "Adj Close" not in fieldnames:
        raise ValueError('Header must include exactly these columns: "Date" and "Adj Close" (case-sensitive).')

    rows: List[Tuple[str, float]] = []
    for idx, row in enumerate(reader, start=2):
        date_value = (row.get("Date") or "").strip()
        price_raw = (row.get("Adj Close") or "").strip()

        if not date_value:
            raise ValueError(f"Row {idx}: Date cannot be empty.")
        if not price_raw:
            raise ValueError(f"Row {idx}: Adj Close cannot be empty.")

        try:
            price = float(price_raw)
        except ValueError:
            raise ValueError(f"Row {idx}: Adj Close is not a number: {price_raw}")

        if price <= 0:
            raise ValueError(f"Row {idx}: Adj Close must be positive.")

        rows.append((date_value, price))

    if len(rows) < 2:
        raise ValueError("At least 2 data rows are required to compute returns.")

    dates = [d for d, _ in rows]
    if dates != sorted(dates):
        raise ValueError("Data must be sorted by Date ascending (oldest to newest).")

    prices = [p for _, p in rows]

    # Returns r_t are defined from the 2nd price onward.
    returns: List[float] = []
    return_dates: List[str] = []
    for i in range(1, len(prices)):
        prev_p = prices[i - 1]
        cur_p = prices[i]
        returns.append((cur_p - prev_p) / prev_p)
        return_dates.append(dates[i])

    m = len(returns)  # m = n - 1
    sum_returns = sum(returns)
    expected_return = sum_returns / m

    if m <= 1:
        raise ValueError("Need at least 2 return observations to compute sample variance and standard deviation.")

    squared_diff_sum = sum((r - expected_return) ** 2 for r in returns)
    variance = squared_diff_sum / (m - 1)
    standard_deviation = math.sqrt(variance)

    return {
        "symbol": (file_storage.filename or "uploaded.csv"),
        "count_prices": len(prices),
        "count_returns": m,
        "dates": dates,
        "prices": prices,
        "return_dates": return_dates,
        "returns": returns,
        "sum_returns": sum_returns,
        "expected_return": expected_return,
        "squared_diff_sum": squared_diff_sum,
        "variance": variance,
        "standard_deviation": standard_deviation,
        "returns_by_date": {d: r for d, r in zip(return_dates, returns)},
    }


def login_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)

    return wrapped


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        password = request.form.get("password", "")
        # Fixed password: AIT2209084
        if password == "AIT2209084":
            session["logged_in"] = True
            flash("Login successful.")
            return redirect(url_for("index"))
        else:
            flash("Incorrect password. Please try again.")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out.")
    return redirect(url_for("login"))


@app.route("/", methods=["GET", "POST"])
@login_required
def index():
    result = None

    if request.method == "POST":
        files = request.files.getlist("files")

        if not files or all((not f) or (f.filename == "") for f in files):
            flash("Please choose exactly 2 CSV files (one for each stock).")
            return redirect(url_for("index"))

        valid_files = [f for f in files if f and f.filename != ""]

        if len(valid_files) != 2:
            flash(f"Please upload exactly 2 CSV files (you uploaded {len(valid_files)}).")
            return redirect(url_for("index"))

        for f in valid_files:
            if not allowed_file(f.filename):
                flash(f"File '{f.filename}' is not a CSV file.")
                return redirect(url_for("index"))

        try:
            assets = []
            for f in valid_files:
                assets.append(parse_stock_csv(f))

            # Hardcode 50%-50% equal weights for this assignment
            weights = [0.5, 0.5]

            # Portfolio expected return: E(r_p) = sum_i w_i * E(r_i)
            portfolio_expected_return = sum(w * a["expected_return"] for w, a in zip(weights, assets))

            # Portfolio variance & std using covariance matrix
            a0 = assets[0]
            a1 = assets[1]

            # Find overlapping dates
            common_dates = sorted(set(a0["returns_by_date"].keys()) & set(a1["returns_by_date"].keys()))

            if len(common_dates) <= 1:
                raise ValueError(
                    f"Not enough overlapping return observations between the two stocks "
                    f"to compute portfolio risk (correlation)."
                )

            r0 = [a0["returns_by_date"][d] for d in common_dates]
            r1 = [a1["returns_by_date"][d] for d in common_dates]

            cov_01 = _sample_covariance(r0, r1)
            corr_01 = _pearson_correlation(r0, r1)

            # Portfolio variance: w0^2*var0 + w1^2*var1 + 2*w0*w1*cov01
            portfolio_variance = (
                weights[0] ** 2 * a0["variance"] +
                weights[1] ** 2 * a1["variance"] +
                2 * weights[0] * weights[1] * cov_01
            )
            portfolio_std = math.sqrt(portfolio_variance)

            result = {
                "assets": assets,
                "weights": weights,
                "portfolio_expected_return": portfolio_expected_return,
                "portfolio_variance": portfolio_variance,
                "portfolio_standard_deviation": portfolio_std,
                "common_dates_count": len(common_dates),
                "cov_01": cov_01,
                "corr_01": corr_01,
            }

            flash("Computation completed.")
        except Exception as e:
            flash(f"Error: {e}")

    return render_template("index.html", result=result)


if __name__ == "__main__":
    # For production, set debug=False
    app.run(debug=True)
