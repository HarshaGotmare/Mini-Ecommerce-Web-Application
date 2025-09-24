from flask import Blueprint, render_template, request, redirect, url_for, flash, session
import pandas as pd
import os
from openpyxl import Workbook

users_bp = Blueprint("users", __name__, template_folder="../templates/users")

# ------------------ File paths ------------------ #
DATA_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../data")
if not os.path.exists(DATA_FOLDER):
    os.makedirs(DATA_FOLDER)

DATA_FILE = os.path.join(DATA_FOLDER, "users.xlsx")
SHEET_NAME = "Users"

# ------------------ Excel Helper Functions ------------------ #

def load_data():
    if not os.path.exists(DATA_FILE) or os.path.getsize(DATA_FILE) == 0:
        # Return empty DataFrame with correct columns
        return pd.DataFrame(columns=["UserID", "Username", "Password", "Email", "Role"])
    df = pd.read_excel(DATA_FILE, sheet_name=SHEET_NAME, engine="openpyxl")
    if "Role" not in df.columns:
        df["Role"] = "Customer"
    return df

def save_data(df):
    # If file doesn't exist, create it with workbook and Users sheet
    if not os.path.exists(DATA_FILE):
        wb = Workbook()
        ws = wb.active
        ws.title = SHEET_NAME
        wb.save(DATA_FILE)
    # Save/update the Users sheet
    with pd.ExcelWriter(DATA_FILE, engine="openpyxl", mode="a", if_sheet_exists="replace") as writer:
        df.to_excel(writer, sheet_name=SHEET_NAME, index=False)

# ------------------ ROUTES ------------------ #

@users_bp.route("/registration", methods=["GET", "POST"])
def registration():
    if request.method == "POST":
        df = load_data()  # Load existing users
        new_id = 1 if df.empty else df["UserID"].max() + 1

        new_user = {
            "UserID": new_id,
            "Username": request.form["username"],
            "Password": request.form["password"],
            "Email": request.form["email"],
            "Role": request.form.get("role", "Customer")  # default role is Customer
        }

        df = pd.concat([df, pd.DataFrame([new_user])], ignore_index=True)
        save_data(df)

        flash("User registered successfully!", "success")
        return redirect(url_for("users.login"))

    return render_template("users/register.html")

@users_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        df = load_data()
        user = df[(df["Username"] == username) & (df["Password"] == password)]

        if not user.empty:
            # Store user info in session
            session["user"] = {
                "id": int(user.iloc[0]["UserID"]),
                "username": user.iloc[0]["Username"],
                "role": user.iloc[0]["Role"]
            }
            flash(f"Welcome, {user.iloc[0]['Username']}!", "success")
            
            # Redirect based on role
            role = user.iloc[0]["Role"]
            if role == "Admin":
                return redirect(url_for("products.details"))  # You can create admin dashboard route later
            elif role == "Seller":
                return redirect(url_for("products.details"))  # Update as needed
            else:  # Customer
                return redirect(url_for("products.details"))
        else:
            flash("Invalid username or password", "danger")

    return render_template("users/login.html")

@users_bp.route("/logout")
def logout():
    session.pop("user", None)
    flash("Logged out successfully.", "info")
    return redirect(url_for("users.login"))


@users_bp.route("/list")
def list_users():
    # Only allow Admins
    if not session.get("user") or session["user"]["role"] != "Admin":
        flash("Access denied!", "danger")
        return redirect(url_for("users.login"))

    df = load_data()  # Load all users
    users = df.to_dict(orient="records")  # Convert to list of dicts for template
    return render_template("users/list.html", users=users)

# ---edit and delete---#
@users_bp.route("/edit/<int:user_id>", methods=["GET", "POST"])
def edit_user(user_id):
    # Only allow Admins
    if not session.get("user") or session["user"]["role"] != "Admin":
        flash("Access denied!", "danger")
        return redirect(url_for("users.login"))

    df = load_data()
    user_row = df[df["UserID"] == user_id]

    if user_row.empty:
        flash("User not found!", "danger")
        return redirect(url_for("users.list_users"))

    if request.method == "POST":
        df.loc[df["UserID"] == user_id, "Username"] = request.form["username"]
        df.loc[df["UserID"] == user_id, "Email"] = request.form["email"]
        df.loc[df["UserID"] == user_id, "Role"] = request.form["role"]
        # Optional: update password if provided
        if request.form["password"]:
            df.loc[df["UserID"] == user_id, "Password"] = request.form["password"]

        save_data(df)
        flash("User updated successfully!", "success")
        return redirect(url_for("users.list_users"))

    user = user_row.iloc[0].to_dict()
    return render_template("users/edit.html", user=user)
#-----------#
@users_bp.route("/delete/<int:user_id>")
def delete_user(user_id):
    # Only allow Admins
    if not session.get("user") or session["user"]["role"] != "Admin":
        flash("Access denied!", "danger")
        return redirect(url_for("users.login"))

    df = load_data()
    if user_id not in df["UserID"].values:
        flash("User not found!", "danger")
    else:
        df = df[df["UserID"] != user_id]
        save_data(df)
        flash("User deleted successfully!", "success")

    return redirect(url_for("users.list_users"))
