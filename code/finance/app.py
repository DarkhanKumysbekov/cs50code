import os

from cs50 import SQL
from flask import Flask, flash, redirect, render_template, request, session
from flask_session import Session
from werkzeug.security import check_password_hash, generate_password_hash

from helpers import apology, login_required, lookup, usd

# Configure application
app = Flask(__name__)

# Ensure templates are auto-reloaded
app.config["TEMPLATES_AUTO_RELOAD"] = True

# Custom filter
app.jinja_env.filters["usd"] = usd

# Configure session to use filesystem
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_TYPE"] = "filesystem"
Session(app)

# Configure CS50 Library to use SQLite database
db = SQL("sqlite:///finance.db")

# Make sure API key is set
if not os.environ.get("API_KEY"):
    raise RuntimeError("API_KEY not set")


@app.after_request
def after_request(response):
    """Ensure responses aren't cached"""
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Expires"] = 0
    response.headers["Pragma"] = "no-cache"
    return response


@app.route("/")
@login_required
def index():
    """Show portfolio of stocks"""

    user_id = session["user_id"]

    rows = db.execute(
        "SELECT symbol, SUM(shares) as shares "
        "FROM transactions WHERE user_id = ? "
        "GROUP BY symbol HAVING shares > 0",
        user_id
    )

    cash = db.execute(
        "SELECT cash FROM users WHERE id = ?",
        user_id
    )[0]["cash"]

    total = cash

    for row in rows:
        stock = lookup(row["symbol"])
        row["name"] = stock["name"]
        row["price"] = stock["price"]
        row["total"] = row["shares"] * stock["price"]
        total += row["total"]

    return render_template("index.html", portfolio=rows, cash=cash, total=total)


@app.route("/buy", methods=["GET", "POST"])
@login_required
def buy():
    """Buy shares of stock"""

    if request.method == "POST":
        symbol = request.form.get("symbol")
        shares = request.form.get("shares")

        if not symbol:
            return apology("must provide symbol")

        if not shares or not shares.isdigit() or int(shares) <= 0:
            return apology("must provide positive integer shares")

        stock = lookup(symbol)
        if stock is None:
            return apology("invalid symbol")

        cost = int(shares) * stock["price"]

        cash = db.execute(
            "SELECT cash FROM users WHERE id = ?",
            session["user_id"]
        )[0]["cash"]

        if cash < cost:
            return apology("can't afford")

        db.execute(
            "UPDATE users SET cash = ? WHERE id = ?",
            cash - cost,
            session["user_id"]
        )

        db.execute(
            "INSERT INTO transactions (user_id, symbol, shares, price) "
            "VALUES (?, ?, ?, ?)",
            session["user_id"],
            stock["symbol"],
            shares,
            stock["price"]
        )

        flash("Bought!")
        return redirect("/")

    else:
        return render_template("buy.html")


@app.route("/sell", methods=["GET", "POST"])
@login_required
def sell():
    """Sell shares of stock"""

    user_id = session["user_id"]

    if request.method == "POST":
        symbol = request.form.get("symbol")
        shares = request.form.get("shares")

        if not symbol:
            return apology("must provide symbol")

        if not shares or not shares.isdigit() or int(shares) <= 0:
            return apology("must provide positive integer shares")

        owned = db.execute(
            "SELECT SUM(shares) as shares FROM transactions "
            "WHERE user_id = ? AND symbol = ? ",
            user_id,
            symbol
        )[0]["shares"]

        if owned < int(shares):
            return apology("too many shares")

        stock = lookup(symbol)
        revenue = int(shares) * stock["price"]

        cash = db.execute(
            "SELECT cash FROM users WHERE id = ?",
            user_id
        )[0]["cash"]

        db.execute(
            "UPDATE users SET cash = ? WHERE id = ?",
            cash + revenue,
            user_id
        )

        db.execute(
            "INSERT INTO transactions (user_id, symbol, shares, price) "
            "VALUES (?, ?, ?, ?)",
            user_id,
            stock["symbol"],
            -int(shares),
            stock["price"]
        )

        flash("Sold!")
        return redirect("/")

    else:
        symbols = db.execute(
            "SELECT symbol FROM transactions "
            "WHERE user_id = ? "
            "GROUP BY symbol HAVING SUM(shares) > 0",
            user_id
        )
        return render_template("sell.html", symbols=[row["symbol"] for row in symbols])


@app.route("/add_cash", methods=["GET", "POST"])
@login_required
def add_cash():
    """Add cash"""

    if request.method == "POST":
        amount = request.form.get("amount")

        if not amount or float(amount) <= 0:
            return apology("must provide positive amount")

        user_id = session["user_id"]
        current_cash = db.execute("SELECT cash FROM users WHERE id = ?", user_id)[0]["cash"]

        db.execute("UPDATE users SET cash = ? WHERE id = ?",
                  current_cash + float(amount), user_id)

        flash("Cash added!")
        return redirect("/")

    else:
        return render_template("add_cash.html")


@app.route("/history")
@login_required
def history():
    """Show history of transactions"""

    rows = db.execute(
        "SELECT symbol, shares, price, transacted "
        "FROM transactions WHERE user_id = ? "
        "ORDER BY transacted DESC",
        session["user_id"]
    )
    return render_template("history.html", rows=rows)


@app.route("/quote", methods=["GET", "POST"])
@login_required
def quote():
    """Get stock quote"""

    if request.method == "POST":
        symbol = request.form.get("symbol")

        if not symbol:
            return apology("must provide symbol")

        stock = lookup(symbol)
        if stock is None:
            return apology("invalid symbol")

        return render_template("quoted.html", stock=stock)

    else:
        return render_template("quote.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    """Log user in"""

    session.clear()

    if request.method == "POST":

        if not request.form.get("username"):
            return apology("must provide username", 403)

        if not request.form.get("password"):
            return apology("must provide password", 403)

        rows = db.execute(
            "SELECT * FROM users WHERE username = ?",
            request.form.get("username")
        )

        if len(rows) != 1 or not check_password_hash(
            rows[0]["hash"], request.form.get("password")
        ):
            return apology("invalid username and/or password", 403)

        session["user_id"] = rows[0]["id"]
        return redirect("/")

    else:
        return render_template("login.html")


@app.route("/logout")
def logout():
    """Log user out"""
    session.clear()
    return redirect("/")


@app.route("/register", methods=["GET", "POST"])
def register():
    """Register user"""

    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        confirmation = request.form.get("confirmation")

        if not username or not password or not confirmation:
            return apology("must fill all fields")

        if password != confirmation:
            return apology("passwords do not match")

        hash_ = generate_password_hash(password)

        try:
            user_id = db.execute(
                "INSERT INTO users (username, hash) VALUES (?, ?)",
                username,
                hash_
            )
        except:
            return apology("username already exists")

        session["user_id"] = user_id
        return redirect("/")

    else:
        return render_template("register.html")


if __name__ == "__main__":
    app.run()




