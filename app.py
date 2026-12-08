"""Expense Tracker Application - A personal finance management system."""
import functools
import os
from flask import Flask, render_template, request, redirect, url_for, session, flash, g
from werkzeug.security import generate_password_hash, check_password_hash

from database import get_db, init_db, seed_db


# ------------------------------------------------------------------ #
# App Configuration                                                   #
# ------------------------------------------------------------------ #

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
app.config['DATABASE'] = 'database/expenses.db'


# ------------------------------------------------------------------ #
# Database Initialization                                             #
# ------------------------------------------------------------------ #

@app.teardown_appcontext
def close_db(exception):
    """Close database connection at end of request."""
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()


@app.before_request
def load_logged_in_user():
    """Load logged-in user into g at start of each request."""
    if 'user_id' in session:
        db = get_db()
        g.user = db.execute(
            'SELECT * FROM users WHERE id = ?', (session['user_id'],)
        ).fetchone()
    else:
        g.user = None


# ------------------------------------------------------------------ #
# Authentication Helpers                                              #
# ------------------------------------------------------------------ #

def login_required(view):
    """Decorator to require login for a route."""
    @functools.wraps(view)
    def wrapped_view(**kwargs):
        if g.user is None:
            flash('Please sign in to access this page.', 'error')
            return redirect(url_for('login'))
        return view(**kwargs)
    return wrapped_view


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    """Landing page - public."""
    return render_template("landing.html")


@app.route("/register", methods=['GET', 'POST'])
def register():
    """User registration page."""
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email'].lower()
        password = request.form['password']

        error = None
        db = get_db()

        # Validate inputs
        if not name or len(name.strip()) < 2:
            error = 'Name must be at least 2 characters.'
        elif not email or '@' not in email:
            error = 'Please enter a valid email address.'
        elif len(password) < 8:
            error = 'Password must be at least 8 characters.'
        else:
            # Check if email already exists
            existing = db.execute(
                'SELECT id FROM users WHERE email = ?', (email,)
            ).fetchone()
            if existing is not None:
                error = 'Email already registered. Please sign in.'

        if error is None:
            try:
                db.execute(
                    'INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)',
                    (name.strip(), email, generate_password_hash(password))
                )
                db.commit()
                flash('Account created successfully! Please sign in.', 'success')
                return redirect(url_for('login'))
            except db.Error:
                error = 'An error occurred. Please try again.'

        flash(error, 'error')

    return render_template("register.html")


@app.route("/login", methods=['GET', 'POST'])
def login():
    """User login page."""
    if request.method == 'POST':
        email = request.form['email'].lower()
        password = request.form['password']

        error = None
        db = get_db()

        user = db.execute(
            'SELECT * FROM users WHERE email = ?', (email,)
        ).fetchone()

        if user is None:
            error = 'Email not found.'
        elif not check_password_hash(user['password_hash'], password):
            error = 'Incorrect password.'

        if error is None:
            session.clear()
            session['user_id'] = user['id']
            flash(f"Welcome back, {user['name']}!", 'success')
            return redirect(url_for('profile'))

        flash(error, 'error')

    return render_template("login.html")


@app.route("/logout")
def logout():
    """User logout."""
    session.clear()
    flash('You have been signed out.', 'success')
    return redirect(url_for('landing'))


# ------------------------------------------------------------------ #
# Profile Routes                                                      #
# ------------------------------------------------------------------ #

@app.route("/profile")
@login_required
def profile():
    """User profile page."""
    db = get_db()

    # Get expenses summary
    expenses = db.execute(
        '''SELECT e.id, e.amount, e.description, e.date, c.name as category, c.icon
           FROM expenses e
           JOIN categories c ON e.category_id = c.id
           WHERE e.user_id = ?
           ORDER BY e.date DESC''',
        (g.user['id'],)
    ).fetchall()

    # Get monthly summary
    monthly_summary = db.execute(
        '''SELECT c.name as category, c.icon, SUM(e.amount) as total
           FROM expenses e
           JOIN categories c ON e.category_id = c.id
           WHERE e.user_id = ? AND strftime('%Y-%m', e.date) = strftime('%Y-%m', 'now')
           GROUP BY c.id
           ORDER BY total DESC''',
        (g.user['id'],)
    ).fetchall()

    return render_template("profile.html", user=g.user, expenses=expenses,
                          monthly_summary=monthly_summary)


# ------------------------------------------------------------------ #
# Expense Routes                                                      #
# ------------------------------------------------------------------ #

@app.route("/expenses/add", methods=['GET', 'POST'])
@login_required
def add_expense():
    """Add a new expense."""
    if request.method == 'POST':
        category_id = request.form.get('category_id')
        amount = request.form.get('amount')
        description = request.form.get('description', '')
        date = request.form.get('date')

        error = None

        if not category_id:
            error = 'Please select a category.'
        elif not amount or float(amount) <= 0:
            error = 'Please enter a valid amount.'
        elif not date:
            error = 'Please select a date.'

        if error is None:
            try:
                db = get_db()
                db.execute(
                    'INSERT INTO expenses (user_id, category_id, amount, description, date) VALUES (?, ?, ?, ?, ?)',
                    (g.user['id'], int(category_id), float(amount), description.strip(), date)
                )
                db.commit()
                flash('Expense added successfully!', 'success')
                return redirect(url_for('profile'))
            except Exception:
                error = 'Failed to add expense. Please try again.'

        flash(error, 'error')

    # Get categories for dropdown
    db = get_db()
    categories = db.execute(
        'SELECT id, name, icon FROM categories ORDER BY name'
    ).fetchall()

    return render_template("add_expense.html", categories=categories)


@app.route("/expenses/<int:expense_id>/edit", methods=['GET', 'POST'])
@login_required
def edit_expense(expense_id):
    """Edit an existing expense."""
    db = get_db()

    # Get the expense (must belong to current user)
    expense = db.execute(
        'SELECT * FROM expenses WHERE id = ? AND user_id = ?',
        (expense_id, g.user['id'])
    ).fetchone()

    if expense is None:
        flash('Expense not found.', 'error')
        return redirect(url_for('profile'))

    categories = db.execute(
        'SELECT id, name, icon FROM categories ORDER BY name'
    ).fetchall()

    if request.method == 'POST':
        category_id = request.form.get('category_id')
        amount = request.form.get('amount')
        description = request.form.get('description', '')
        date = request.form.get('date')

        error = None

        if not category_id:
            error = 'Please select a category.'
        elif not amount or float(amount) <= 0:
            error = 'Please enter a valid amount.'
        elif not date:
            error = 'Please select a date.'

        if error is None:
            try:
                db.execute(
                    '''UPDATE expenses
                       SET category_id = ?, amount = ?, description = ?, date = ?
                       WHERE id = ? AND user_id = ?''',
                    (int(category_id), float(amount), description.strip(), date, expense_id, g.user['id'])
                )
                db.commit()
                flash('Expense updated successfully!', 'success')
                return redirect(url_for('profile'))
            except Exception:
                error = 'Failed to update expense. Please try again.'

        flash(error, 'error')

    # Pre-fill form with current expense data
    return render_template("edit_expense.html", expense=expense, categories=categories)


@app.route("/expenses/<int:expense_id>/delete", methods=['POST'])
@login_required
def delete_expense(expense_id):
    """Delete an expense."""
    db = get_db()

    result = db.execute(
        'DELETE FROM expenses WHERE id = ? AND user_id = ?',
        (expense_id, g.user['id'])
    )

    if result.rowcount > 0:
        db.commit()
        flash('Expense deleted successfully!', 'success')
    else:
        flash('Expense not found.', 'error')

    return redirect(url_for('profile'))


# ------------------------------------------------------------------ #
# Application Entry Point                                             #
# ------------------------------------------------------------------ #

if __name__ == "__main__":
    # Initialize database on first run
    init_db()
    seed_db()
    app.run(debug=True, port=5001)