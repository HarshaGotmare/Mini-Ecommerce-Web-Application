from flask import Flask, redirect, url_for
from routes.users import users_bp  # updated users blueprint
from routes.products import products_bp
from routes.orders import orders_bp
from flask_debugtoolbar import DebugToolbarExtension

# 1️⃣ Create Flask app first
app = Flask(__name__)
app.secret_key = "supersecretkey"
app.debug = True

# 2️⃣ Enable Debug Toolbar AFTER creating app
toolbar = DebugToolbarExtension(app)
app.config['DEBUG_TB_INTERCEPT_REDIRECTS'] = False  # prevent toolbar from blocking redirects

# 3️⃣ Register blueprints
app.register_blueprint(users_bp, url_prefix="/users")
app.register_blueprint(products_bp, url_prefix="/products")
app.register_blueprint(orders_bp, url_prefix="/orders")

@app.route("/")
def home():
    return redirect(url_for("users.login"))   # default route to login page

if __name__ == "__main__":
    print("\nRegistered routes:")
    with app.test_request_context():
        for rule in app.url_map.iter_rules():
            print(rule)
    print("\nServer running at: http://127.0.0.1:5000\n")
    app.run(debug=True)
