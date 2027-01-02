import os
import time
from datetime import datetime, timezone
from functools import wraps
from flask import Flask, g, jsonify, make_response, redirect, request, send_from_directory
from dotenv import load_dotenv
from supabase import create_client, Client, ClientOptions
from werkzeug.exceptions import HTTPException

# Load environment variables from .env file (if present)
load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__, static_folder="static", static_url_path="/static")
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0 if os.environ.get("FLASK_DEBUG") == "1" else 3600


@app.before_request
def _start_request_timer():
    g._req_start = time.perf_counter()


@app.after_request
def _attach_timing_headers(response):
    start = getattr(g, "_req_start", None)
    if start is not None:
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        response.headers["X-Response-Time-Ms"] = f"{elapsed_ms:.1f}"
    return response


# -----------------------------------------------------------------------------
# Configuration & Supabase Initialization
# -----------------------------------------------------------------------------
SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "")

EXPENSE_CATEGORIES = [
    "Food",
    "Education",
    "Transport",
    "Shopping",
    "Entertainment",
    "Other",
]

INCOME_CATEGORIES = [
    "Salary",
    "Freelance",
    "Investment",
    "Business",
    "Gift",
    "Other",
]

supabase_base: Client | None = None
if SUPABASE_URL and SUPABASE_KEY and SUPABASE_URL.startswith("http"):
    try:
        supabase_base = create_client(SUPABASE_URL, SUPABASE_KEY)
    except Exception as e:
        print(f"Warning: Failed to initialize Supabase client: {e}")


def normalize_tx_type(raw_type: str | None) -> str:
    """Normalizes transaction type strings like 'income'/'INCOME' to 'Income'."""
    val = (raw_type or "").strip().lower()
    if val == "income":
        return "Income"
    if val == "expense":
        return "Expense"
    return (raw_type or "").strip().capitalize()


def get_user_supabase_client(token: str) -> Client:
    """
    Creates a scoped Supabase client with the user's JWT access token.
    Enforces PostgreSQL Row Level Security (RLS) for auth.uid().
    """
    opts = ClientOptions(headers={"Authorization": f"Bearer {token}"})
    return create_client(SUPABASE_URL, SUPABASE_KEY, options=opts)


def require_auth(f):
    """
    Authentication Decorator:
    Verifies Bearer JWT token with Supabase Auth and passes authenticated
    `user` and scoped `user_client` to the route handler.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not supabase_base:
            return jsonify({
                "success": False,
                "message": "Supabase credentials are not configured. Please check your .env file.",
            }), 500

        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return jsonify({
                "success": False,
                "message": "Authorization token is missing. Please log in.",
            }), 401

        token = auth_header.split(" ", 1)[1].strip()
        if not token:
            return jsonify({
                "success": False,
                "message": "Empty authorization token. Please log in again.",
            }), 401

        try:
            user_response = supabase_base.auth.get_user(token)
            if not user_response or not user_response.user:
                return jsonify({
                    "success": False,
                    "message": "Invalid or expired session. Please log in again.",
                }), 401

            user = user_response.user
            user_client = get_user_supabase_client(token)
            return f(user=user, user_client=user_client, *args, **kwargs)

        except Exception as e:
            print(f"Auth verification error: {e}")
            return jsonify({
                "success": False,
                "message": "Authentication verification failed. Please log in again.",
            }), 401

    return decorated_function


def _send_html(filename: str, status_code: int = 200):
    response = make_response(send_from_directory("static", filename), status_code)
    response.headers["Content-Type"] = "text/html; charset=utf-8"
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return response


# -----------------------------------------------------------------------------
# Static & Public Routes
# -----------------------------------------------------------------------------
@app.route("/<filename>")
def google_verification_file(filename):
    """Serves root Google Search Console HTML verification files."""
    if (
        filename.startswith("google")
        and filename.endswith(".html")
        and "/" not in filename
        and "\\" not in filename
    ):
        root_file = os.path.join(BASE_DIR, filename)
        if os.path.isfile(root_file):
            response = make_response(send_from_directory(BASE_DIR, filename), 200)
            response.headers["Content-Type"] = "text/html; charset=utf-8"
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            return response
    return handle_not_found(404)


@app.route("/")
@app.route("/landing")
@app.route("/home")
def index():
    """Main landing page (Web App, Windows, Android, Legal links)."""
    return _send_html("landing.html")


@app.route("/static/landing.html")
def legacy_landing_redirect():
    """Redirects direct /static/landing.html hits to canonical / route."""
    return redirect("/", code=302)


@app.route("/app")
@app.route("/app/")
def web_app():
    """Protected Web App (Auth + Dashboard)."""
    return _send_html("index.html")


@app.route("/privacy-policy")
def privacy_policy_page():
    """Serves the public privacy policy page."""
    return _send_html("privacy-policy.html")


@app.route("/terms")
def terms_page():
    """Serves the public terms page."""
    return _send_html("terms.html")


@app.route("/copyright")
def copyright_page():
    """Serves the public copyright page."""
    return _send_html("copyright.html")


@app.route("/faqs")
@app.route("/faq")
def faqs_page():
    """Serves the public FAQs page."""
    return _send_html("faqs.html")


@app.route("/health", methods=["GET"])
def health_check():
    """Lightweight health probe for hosting & uptime monitors."""
    return jsonify({"status": "ok"}), 200


@app.route("/api/ready", methods=["GET"])
def api_ready():
    """Real backend & Supabase configuration check for loader telemetry."""
    started = time.perf_counter()
    configured = bool(SUPABASE_URL and SUPABASE_KEY and supabase_base is not None)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
    return jsonify({
        "ok": configured,
        "supabase_configured": configured,
        "latency_ms": latency_ms,
    }), (200 if configured else 503)


@app.route("/api/config", methods=["GET"])
def get_config():
    """Provides public Supabase configuration and category lists to the frontend."""
    return jsonify({
        "supabase_url": SUPABASE_URL,
        "supabase_anon_key": SUPABASE_KEY,
        "expense_categories": EXPENSE_CATEGORIES,
        "income_categories": INCOME_CATEGORIES,
    })


# -----------------------------------------------------------------------------
# Feature 1: Add Income
# -----------------------------------------------------------------------------
@app.route("/api/income", methods=["POST"])
@require_auth
def add_income(user, user_client):
    data = request.get_json(silent=True) or {}
    raw_amount = data.get("amount")
    category = (data.get("category") or "Other").strip()
    description = (data.get("description") or "").strip()
    date_str = (data.get("date") or "").strip()

    try:
        income = float(raw_amount)
    except (ValueError, TypeError):
        return jsonify({"success": False, "message": "Please enter numbers only"}), 400

    if income <= 0:
        return jsonify({
            "success": False,
            "message": "Wrong amount\nPlease enter correct amount",
        }), 400

    if category not in INCOME_CATEGORIES:
        category = "Other"

    if date_str:
        try:
            datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            return jsonify({"success": False, "message": "Invalid date format. Use YYYY-MM-DD"}), 400
    else:
        date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    try:
        payload = {
            "user_id": str(user.id),
            "type": "Income",
            "amount": income,
            "category": category,
            "description": description,
            "date": date_str,
        }
        res = user_client.table("transactions").insert(payload).execute()
        return jsonify({
            "success": True,
            "message": f"Income of ₹{income:g} recorded successfully!",
            "record": res.data[0] if res.data else payload,
        }), 200

    except Exception as e:
        print(f"DB error recording income: {e}")
        return jsonify({
            "success": False,
            "message": "Database error recording income.",
        }), 500


# -----------------------------------------------------------------------------
# Feature 2: Add Expense
# -----------------------------------------------------------------------------
@app.route("/api/expense", methods=["POST"])
@require_auth
def add_expense(user, user_client):
    data = request.get_json(silent=True) or {}
    raw_amount = data.get("amount")
    category = (data.get("category") or "").strip()
    description = (data.get("description") or "").strip()
    date_str = (data.get("date") or "").strip()

    try:
        expense = float(raw_amount)
    except (ValueError, TypeError):
        return jsonify({"success": False, "message": "Please enter numbers only"}), 400

    if expense <= 0:
        return jsonify({
            "success": False,
            "message": "Wrong amount\nPlease enter correct amount",
        }), 400

    if category not in EXPENSE_CATEGORIES:
        return jsonify({"success": False, "message": "Invalid Category"}), 400

    if date_str:
        try:
            datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            return jsonify({"success": False, "message": "Invalid date format. Use YYYY-MM-DD"}), 400
    else:
        date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    try:
        payload = {
            "user_id": str(user.id),
            "type": "Expense",
            "amount": expense,
            "category": category,
            "description": description,
            "date": date_str,
        }
        res = user_client.table("transactions").insert(payload).execute()
        return jsonify({
            "success": True,
            "message": f"Expense of ₹{expense:g} recorded successfully!",
            "record": res.data[0] if res.data else payload,
        }), 200

    except Exception as e:
        print(f"DB error recording expense: {e}")
        return jsonify({
            "success": False,
            "message": "Database error recording expense.",
        }), 500


# -----------------------------------------------------------------------------
# Feature 3: View Transactions (with Filtering & Type Normalization)
# -----------------------------------------------------------------------------
@app.route("/api/transactions", methods=["GET"])
@require_auth
def get_transactions(user, user_client):
    raw_type_param = request.args.get("type", "all").strip().lower()
    date_from = request.args.get("date_from", "").strip()
    date_to = request.args.get("date_to", "").strip()

    try:
        query = (
            user_client.table("transactions")
            .select("*")
            .eq("user_id", str(user.id))
        )

        if raw_type_param in ("income", "expense"):
            target_type = normalize_tx_type(raw_type_param)
            query = query.ilike("type", target_type)

        if date_from:
            query = query.gte("date", date_from)

        if date_to:
            query = query.lte("date", date_to)

        query = query.order("date", desc=True).order("created_at", desc=True)

        res = query.execute()
        records = []
        for row in (res.data or []):
            if str(row.get("user_id")) != str(user.id):
                continue
            item = dict(row)
            item["type"] = normalize_tx_type(item.get("type"))
            records.append(item)

        return jsonify({
            "success": True,
            "total_count": len(records),
            "transactions": records,
        }), 200

    except Exception as e:
        print(f"DB error retrieving transactions: {e}")
        return jsonify({
            "success": False,
            "message": "Failed to retrieve transactions.",
        }), 500


# -----------------------------------------------------------------------------
# Feature 4: Delete Transaction
# -----------------------------------------------------------------------------
@app.route("/api/transactions/<tx_id>", methods=["DELETE"])
@require_auth
def delete_transaction(user, user_client, tx_id):
    try:
        res = (
            user_client.table("transactions")
            .delete()
            .eq("id", tx_id)
            .eq("user_id", str(user.id))
            .execute()
        )
        if not res.data:
            return jsonify({
                "success": False,
                "message": "Transaction not found or already deleted",
            }), 404

        return jsonify({
            "success": True,
            "message": "Transaction deleted successfully",
        }), 200

    except Exception as e:
        print(f"DB error deleting transaction: {e}")
        return jsonify({
            "success": False,
            "message": "Failed to delete transaction.",
        }), 500


# -----------------------------------------------------------------------------
# Feature 5: View Balance (Strict User Isolation + Normalized Type)
# -----------------------------------------------------------------------------
@app.route("/api/balance", methods=["GET"])
@require_auth
def get_balance(user, user_client):
    try:
        res = (
            user_client.table("transactions")
            .select("user_id, type, amount")
            .eq("user_id", str(user.id))
            .execute()
        )
        records = res.data or []

        total_income = 0.0
        total_expense = 0.0

        for row in records:
            if str(row.get("user_id")) != str(user.id):
                continue
            amount = float(row.get("amount", 0.0) or 0.0)
            tx_type = normalize_tx_type(row.get("type"))
            if tx_type == "Income":
                total_income += amount
            elif tx_type == "Expense":
                total_expense += amount

        balance = total_income - total_expense

        return jsonify({
            "success": True,
            "total_income": total_income,
            "total_expense": total_expense,
            "balance": balance,
        }), 200

    except Exception as e:
        print(f"DB error calculating balance: {e}")
        return jsonify({
            "success": False,
            "message": "Failed to calculate balance.",
        }), 500


# -----------------------------------------------------------------------------
# Feature 6: Category Summary (Strict User Isolation + Normalized Type)
# -----------------------------------------------------------------------------
@app.route("/api/categories", methods=["GET"])
@require_auth
def get_category_summary(user, user_client):
    try:
        res = (
            user_client.table("transactions")
            .select("user_id, type, amount, category")
            .eq("user_id", str(user.id))
            .execute()
        )
        records = res.data or []

        category_totals = {cat: 0.0 for cat in EXPENSE_CATEGORIES}
        has_expenses = False

        for row in records:
            if str(row.get("user_id")) != str(user.id):
                continue
            if normalize_tx_type(row.get("type")) != "Expense":
                continue
            amount = float(row.get("amount", 0.0) or 0.0)
            cat = (row.get("category") or "Other").strip()
            if cat not in category_totals:
                cat = "Other"
            category_totals[cat] = category_totals.get(cat, 0.0) + amount
            if amount > 0:
                has_expenses = True

        return jsonify({
            "success": True,
            "has_expenses": has_expenses,
            "categories": EXPENSE_CATEGORIES,
            "totals": category_totals,
        }), 200

    except Exception as e:
        print(f"DB error calculating category summary: {e}")
        return jsonify({
            "success": False,
            "message": "Failed to calculate category summary.",
        }), 500


# -----------------------------------------------------------------------------
# Feature 7: Monthly Summary (Strict User Isolation + Normalized Type)
# -----------------------------------------------------------------------------
@app.route("/api/summary/monthly", methods=["GET"])
@require_auth
def get_monthly_summary(user, user_client):
    try:
        res = (
            user_client.table("transactions")
            .select("user_id, type, amount, date")
            .eq("user_id", str(user.id))
            .order("date", desc=True)
            .execute()
        )
        records = res.data or []

        monthly_data = {}

        for row in records:
            if str(row.get("user_id")) != str(user.id):
                continue
            date_val = str(row.get("date", "") or "")
            month_key = date_val[:7] if len(date_val) >= 7 else "Unknown"
            amount = float(row.get("amount", 0.0) or 0.0)
            tx_type = normalize_tx_type(row.get("type"))

            if month_key not in monthly_data:
                monthly_data[month_key] = {
                    "month": month_key,
                    "income": 0.0,
                    "expense": 0.0,
                    "savings": 0.0,
                }

            if tx_type == "Income":
                monthly_data[month_key]["income"] += amount
            elif tx_type == "Expense":
                monthly_data[month_key]["expense"] += amount

        for m in monthly_data.values():
            m["savings"] = m["income"] - m["expense"]

        sorted_months = sorted(monthly_data.values(), key=lambda x: x["month"], reverse=True)

        return jsonify({
            "success": True,
            "monthly_summary": sorted_months,
        }), 200

    except Exception as e:
        print(f"DB error calculating monthly summary: {e}")
        return jsonify({
            "success": False,
            "message": "Failed to calculate monthly summary.",
        }), 500


# -----------------------------------------------------------------------------
# Error Handlers
# -----------------------------------------------------------------------------
@app.errorhandler(404)
def handle_not_found(error):
    if request.path.startswith("/api/"):
        return jsonify({
            "success": False,
            "message": "Endpoint not found.",
        }), 404

    not_found_path = os.path.join(app.static_folder, "404.html")
    if os.path.isfile(not_found_path):
        response = make_response(send_from_directory("static", "404.html"), 404)
        response.headers["Content-Type"] = "text/html; charset=utf-8"
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        return response

    return jsonify({"success": False, "message": "404 — Page Not Found"}), 404


@app.errorhandler(HTTPException)
def handle_http_exception(error):
    if request.path.startswith("/api/"):
        return jsonify({
            "success": False,
            "message": error.description or error.name,
        }), error.code or 500
    if error.code == 404:
        return handle_not_found(error)
    return error


if __name__ == "__main__":
    print("Personal Finance Tracker is running on http://127.0.0.1:5000")
    app.run(host="127.0.0.1", port=5000, debug=True)