import os
from datetime import datetime, timezone
from functools import wraps
from flask import Flask, jsonify, request, send_from_directory
from dotenv import load_dotenv
from supabase import create_client, Client, ClientOptions

# Load environment variables from .env file (if present)
load_dotenv()

app = Flask(__name__, static_folder="static")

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
            return jsonify({
                "success": False,
                "message": f"Authentication verification failed: {str(e)}",
            }), 401

    return decorated_function


# -----------------------------------------------------------------------------
# Static & Public Routes
# -----------------------------------------------------------------------------
@app.route("/")
def index():
    """Main landing page (Web App, Windows, Android, Legal links)."""
    return send_from_directory("static", "landing.html")


@app.route("/app")
def web_app():
    """Protected Web App (Auth + Dashboard)."""
    return send_from_directory("static", "index.html")


@app.route("/landing")
@app.route("/home")
def landing_page():
    """Serves the public landing page."""
    return send_from_directory("static", "landing.html")


@app.route("/privacy-policy")
def privacy_policy_page():
    """Serves the public privacy policy page."""
    return send_from_directory("static", "privacy-policy.html")


@app.route("/terms")
def terms_page():
    """Serves the public terms page."""
    return send_from_directory("static", "terms.html")


@app.route("/copyright")
def copyright_page():
    """Serves the public copyright page."""
    return send_from_directory("static", "copyright.html")


@app.route("/static/<path:filename>")
def serve_static(filename):
    """Serves CSS, JavaScript, and other static assets."""
    return send_from_directory("static", filename)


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
        return jsonify({
            "success": False,
            "message": f"Database error recording income: {str(e)}",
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
        return jsonify({
            "success": False,
            "message": f"Database error recording expense: {str(e)}",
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
        return jsonify({
            "success": False,
            "message": f"Failed to retrieve transactions: {str(e)}",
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
        return jsonify({
            "success": False,
            "message": f"Failed to delete transaction: {str(e)}",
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
        return jsonify({
            "success": False,
            "message": f"Failed to calculate balance: {str(e)}",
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
        return jsonify({
            "success": False,
            "message": f"Failed to calculate category summary: {str(e)}",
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
        return jsonify({
            "success": False,
            "message": f"Failed to calculate monthly summary: {str(e)}",
        }), 500


if __name__ == "__main__":
    print("Personal Finance Tracker is running on http://127.0.0.1:5000")
    app.run(host="127.0.0.1", port=5000, debug=True)