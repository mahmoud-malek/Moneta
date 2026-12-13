#!/usr/bin/python3

""" this is a module for the application,
it handles the routing process and serve dynamic content
"""

from flask import Flask, render_template, request, redirect, url_for, session
from flask import jsonify
from models import storage
from models.user import User
from models.category import Category
from models.transaction import Transaction
import hashlib
import hmac
import re
from werkzeug.security import generate_password_hash, check_password_hash
from flask_wtf.csrf import CSRFProtect
from sqlalchemy.exc import IntegrityError
import service
import json
import os
from datetime import datetime
from decimal import Decimal, InvalidOperation

secret_key = os.getenv('SECRET_KEY')
if not secret_key:
    raise RuntimeError('SECRET_KEY must be configured')

app = Flask(__name__)
is_production = os.getenv(
    'MONETA_ENV', os.getenv('FLASK_ENV', '')
).lower() == 'production'
secure_cookie = os.getenv('SESSION_COOKIE_SECURE')
app.config.update(
    SECRET_KEY=secret_key,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=(
        is_production if secure_cookie is None
        else secure_cookie.lower() in {'1', 'true', 'yes'}
    )
)
app.strict_slashes = False
csrf = CSRFProtect(app)


def hash_password(password):
    """ salted password hash (PBKDF2-SHA256) """
    return generate_password_hash(password, method='pbkdf2:sha256')


def is_legacy_hash(stored):
    """ old accounts stored an unsalted MD5 hex digest (32 hex chars) """
    if not isinstance(stored, str) or len(stored) != 32:
        return False
    return all(c in '0123456789abcdef' for c in stored.lower())


def verify_password(stored, password):
    """ check a password against a salted hash or a legacy MD5 hash """
    if not stored:
        return False
    if is_legacy_hash(stored):
        md5 = hashlib.md5(password.encode()).hexdigest()
        return hmac.compare_digest(md5, stored.lower())
    return check_password_hash(stored, password)


def _current_user():
    user_id = session.get('user')
    return storage.get_object(User, user_id) if user_id else None


def _json_payload(required_fields):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, (jsonify(success=False, message='Expected a JSON object'), 400)

    missing = [field for field in required_fields if field not in data]
    if missing:
        return None, (
            jsonify(success=False, message='Missing required fields',
                    fields=missing),
            400
        )
    return data, None


def _parse_amount(value):
    if isinstance(value, bool) or value is None:
        raise ValueError('Amount must be a number')
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as error:
        raise ValueError('Amount must be a number') from error

    if not amount.is_finite() or abs(amount) > Decimal('999999999999.999'):
        raise ValueError('Amount is outside the supported range')

    rounded = amount.quantize(Decimal('0.001'))
    if rounded != amount:
        raise ValueError('Amount can have at most three decimal places')
    return rounded


def _parse_date(value):
    if not isinstance(value, str):
        raise ValueError('Date must use YYYY-MM-DD format')
    try:
        return datetime.strptime(value, '%Y-%m-%d')
    except ValueError as error:
        raise ValueError('Date must use YYYY-MM-DD format') from error


def _json_error(message, status=400):
    return jsonify(success=False, message=message), status


@app.teardown_appcontext
def close_session(exception):
    """ close session """
    storage.close()


@app.route('/')
def index():
    """ index page """
    return render_template('index.html')


@app.route('/dashboard')
def dashboard():
    """ dashboard page """
    user = _current_user()
    if user is None:
        session.clear()
        return redirect(url_for('login'))

    categories = service.get_categoiries_for_user(user)
    transactions = service.transactions_for_user(user)
    return render_template('dashboard.html',
            user=user,
            categories=categories,
            transactions=transactions)


@app.route('/login', methods=['GET'])
def login():
    """ login page """
    if _current_user() is not None:
        return redirect(url_for('dashboard'))
    session.clear()

    return render_template('login.html')


@app.route('/login', methods=['POST'])
def login_post():
    """ login post """

    email = request.form.get('email', '').strip().lower()
    password = request.form.get('password', '')
    user = storage.get_user_by_email(email) if email else None
    if user and not verify_password(user.password, password):
        user = None

    if user:
        if is_legacy_hash(user.password):
            # upgrade an old MD5 hash to a salted hash on successful login
            user.password = hash_password(password)
            storage.save()
        session.clear()
        session['user'] = user.id
        return redirect(url_for('dashboard'))
    # if wrong credentials
    # return to login page with error message
    return render_template('login.html', error='Invalid email or password')


@app.route('/logout', methods=['POST'])
def logout():
    """ logout """
    session.clear()
    return redirect(url_for('index'))


@app.route('/register', methods=['GET'])
def register():
    """ register page """
    if _current_user() is not None:
        return redirect(url_for('dashboard'))
    session.clear()
    return render_template('register.html')


@app.route('/register', methods=['POST'])
def register_post():
    """ register post """

    email = request.form.get('email', '').strip().lower()
    password = request.form.get('password', '')
    password_confirmation = request.form.get('confirm_password', '')
    name = request.form.get('name', '').strip()

    if password != password_confirmation:
        return render_template('register.html',
                error='Password and confirmation do not match')

    if len(password) < 8:
        return render_template('register.html',
                error='Password must be at least 8 characters')

    if not name or len(name) > 128:
        return render_template('register.html',
                error='Name must be between 1 and 128 characters')

    if (len(email) > 128
            or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email)):
        return render_template('register.html', error='Invalid email')

    if service.check_email(email):
        return render_template('register.html', error='User already exists')

    password = hash_password(password)
    user = User(name=name, email=email, password=password)
    try:
        user.save()
    except IntegrityError:
        storage.rollback()
        if storage.get_user_by_email(email) is None:
            raise
        return render_template('register.html', error='User already exists')
    session.clear()
    session['user'] = user.id
    # message success on sign up and redirect to dashboard
    return render_template('register.html',
            success='User created successfully')


@app.route('/api/v1/categories', methods=['GET'])
def categories():
    """ categories page """
    user = _current_user()
    if user is None:
        session.clear()
        return _json_error('User not logged in', 401)

    categories = service.get_categoiries_for_user(user)
    headers = {'Content-Type': 'application/json'}
    body = {'categories': [service.to_dict(
     category) for category in categories]}
    body = json.dumps(body)
    return body, 200, headers


@app.route('/api/v1/transactions', methods=['GET'])
def transactions():
    """ transactions page """
    user = _current_user()
    if user is None:
        session.clear()
        return _json_error('User not logged in', 401)

    transactions = service.transactions_for_user(user)
    headers = {'Content-Type': 'application/json'}
    body = {
     'transactions': [service.to_dict(transaction) for transaction in transactions]
    }
    body = json.dumps(body)
    return body, 200, headers


@app.route('/api/v1/income-month', methods=['GET'])
def income_month():
    """ income month page """
    user = _current_user()
    if user is None:
        session.clear()
        return _json_error('User not logged in', 401)

    transactions = service.transactions_for_user(user)
    income = 0
    for transaction in transactions:
        if (transaction.amount > 0
          and transaction.created_at.month == datetime.now().month):
            income += transaction.amount
    headers = {'Content-Type': 'application/json'}
    body = {'income': str(income)}
    body = json.dumps(body)
    return body, 200, headers


@app.route('/api/v1/expenses-month', methods=['GET'])
def expense_month():
    """ expense month page """
    user = _current_user()
    if user is None:
        session.clear()
        return _json_error('User not logged in', 401)

    transactions = service.transactions_for_user(user)
    expense = 0
    for transaction in transactions:
        if (transaction.amount < 0
          and transaction.created_at.month == datetime.now().month):
            expense += transaction.amount
    headers = {'Content-Type': 'application/json'}
    body = {'expenses': str(expense)}
    body = json.dumps(body)
    return body, 200, headers


@app.route('/categories', methods=['GET'])
def category():
    """ category page """
    user = _current_user()
    if user is None:
        session.clear()
        return redirect(url_for('login'))

    return render_template('categories.html', user=user)


@app.route('/transactions', methods=['GET'])
def transaction():
    """ transaction page """
    user = _current_user()
    if user is None:
        session.clear()
        return redirect(url_for('login'))

    categories = service.get_categoiries_for_user(user)
    return render_template('transactions.html',
            user=user, categories=categories)


@app.route('/api/v1/transactions', methods=['POST'])
def transaction_post():
    """ transaction post """
    user = _current_user()
    if user is None:
        session.clear()
        return _json_error('User not logged in', 401)

    data, error = _json_payload(
        ('amount', 'type', 'category_id', 'date'))
    if error:
        return error

    amount_type = data['type']
    if not isinstance(amount_type, str) or amount_type not in {
            'Income', 'Expense'}:
        return _json_error('Type must be Income or Expense')
    try:
        amount = _parse_amount(data['amount'])
        date = _parse_date(data['date'])
    except ValueError as error:
        return _json_error(str(error))

    category = storage.get_object(Category, data['category_id'])
    if category is None or category.user_id != user.id:
        return _json_error('Category not found', 404)

    if amount_type == 'Income':
        amount = abs(amount)
    else:
        amount = -abs(amount)

    transaction = Transaction(amount=amount, created_at=date)
    if user.add_transaction(transaction, category) is None:
        return _json_error('Could not add transaction')
    storage.save()

    return jsonify({
     'success': True,
     'transaction': {
      'id': transaction.id,
      'date': transaction.created_at,
      'amount': str(transaction.amount),
      'category': category.name,
      'type': amount_type,
      'created_at': transaction.created_at,
      'name': category.name,
      'category_id': category.id
     }
    })


@app.route('/api/v1/transactions/<transaction_id>', methods=['PUT'])
def transaction_put(transaction_id):
    """ transaction put """
    user = _current_user()
    if user is None:
        session.clear()
        return _json_error('User not logged in', 401)

    transaction = storage.get_object(Transaction, transaction_id)
    if transaction is None:
        return _json_error('Transaction not found', 404)
    if transaction.user_id != user.id:
        return _json_error('Transaction does not belong to user', 403)

    data, error = _json_payload(
        ('amount', 'type', 'category_id', 'date'))
    if error:
        return error

    amount_type = data['type']
    if not isinstance(amount_type, str) or amount_type not in {
            'Income', 'Expense'}:
        return _json_error('Type must be Income or Expense')
    try:
        amount = _parse_amount(data['amount'])
        date = _parse_date(data['date'])
    except ValueError as error:
        return _json_error(str(error))

    category = storage.get_object(Category, data['category_id'])
    if category is None or category.user_id != user.id:
        return _json_error('Category not found', 404)

    if amount_type == 'Income':
        amount = abs(amount)
    else:
        amount = -abs(amount)

    transaction.update_transaction(
        amount=amount, category=category, created_at=date)
    storage.save()

    return jsonify({
     'success': True,
     'transaction': {
      'id': transaction.id,
      'date': transaction.created_at,
      'amount': str(transaction.amount),
      'category': category.name,
      'type': amount_type,
      'created_at': transaction.created_at,
      'name': category.name,
      'category_id': category.id
     }
    })


@app.route('/api/v1/transactions/<transaction_id>', methods=['DELETE'])
def transaction_delete(transaction_id):
    """ transaction delete """
    user = _current_user()
    if user is None:
        session.clear()
        return _json_error('User not logged in', 401)

    transaction = storage.get_object(Transaction, transaction_id)
    if transaction is None:
        return _json_error('Transaction not found', 404)
    if transaction.user_id != user.id:
        return _json_error('Transaction does not belong to user', 403)

    user.delete_transaction(transaction)
    storage.save()

    return jsonify({
     'success': True,
     'message': 'Transaction deleted successfully'
    })


@app.route('/api/v1/categories', methods=['POST'])
def category_post():
    """ category post """
    user = _current_user()
    if user is None:
        session.clear()
        return _json_error('User not logged in', 401)

    data, error = _json_payload(('name', 'date'))
    if error:
        return error

    name = data['name'].strip() if isinstance(data['name'], str) else ''
    description = data.get('description') or ''
    if not name or len(name) > 128:
        return _json_error('Category name must be between 1 and 128 characters')
    if not isinstance(description, str) or len(description) > 255:
        return _json_error('Description must be at most 255 characters')
    try:
        date = _parse_date(data['date'])
        current_balance = _parse_amount(data.get('balance') or 0)
    except ValueError as error:
        return _json_error(str(error))

    category = Category(
        name=name,
        created_at=date,
        current_balance=current_balance,
        description=description
    )
    user.add_category(category)
    storage.save()

    return jsonify({
     'success': True,
     'category': {
      'id': category.id,
      'name': category.name,
      'created_at': category.created_at,
      'transaction_count': category.transaction_count,
      'current_balance': category.current_balance,
      'description': category.description
     }
    })


@app.route('/api/v1/categories/<category_id>', methods=['DELETE'])
def category_delete(category_id):
    """ category delete """
    user = _current_user()
    if user is None:
        session.clear()
        return _json_error('User not logged in', 401)

    category = storage.get_object(Category, category_id)
    if category is None:
        return _json_error('Category not found', 404)
    if category.user_id != user.id:
        return _json_error('Category does not belong to user', 403)

    user.delete_category(category)
    storage.save()

    return jsonify({
     'success': True,
     'message': 'Category deleted successfully'
    })


@app.route('/api/v1/categories/<category_id>', methods=['PUT'])
def update_category(category_id):
    """ a function to update category """

    user = _current_user()
    if user is None:
        session.clear()
        return _json_error('User not logged in', 401)

    category = storage.get_object(Category, category_id)
    if category is None:
        return _json_error('Category not found', 404)
    if category.user_id != user.id:
        return _json_error('Category does not belong to user', 403)

    data, error = _json_payload(('name', 'balance', 'description', 'date'))
    if error:
        return error

    name = data['name'].strip() if isinstance(data['name'], str) else ''
    description = data['description']
    if not name or len(name) > 128:
        return _json_error('Category name must be between 1 and 128 characters')
    if not isinstance(description, str) or len(description) > 255:
        return _json_error('Description must be at most 255 characters')
    try:
        balance = _parse_amount(data['balance'])
        date = _parse_date(data['date'])
    except ValueError as error:
        return _json_error(str(error))

    category.name = name
    category.current_balance = balance
    category.description = description
    category.created_at = date
    storage.save()

    return jsonify({
     'success': True,
     'message': 'Category updated successfully',
     'category': {
      'id': category.id,
      'name': category.name,
      'created_at': category.created_at,
      'transaction_count': category.transaction_count,
      'current_balance': category.current_balance,
      'description': category.description
     }
    })


@app.route('/profile', methods=['GET'])
def profile():
    """ profile page """
    user = _current_user()
    if user is None:
        session.clear()
        return redirect(url_for('login'))

    return render_template('profile.html', user=user)


@app.route('/api/v1/change-password', methods=['PUT'])
def change_password():
    """ change password """
    user = _current_user()
    if user is None:
        session.clear()
        return _json_error('User not logged in', 401)

    data, error = _json_payload(('old_password', 'new_password'))
    if error:
        return error

    old_password = data['old_password']
    new_password = data['new_password']
    if not isinstance(old_password, str) or not isinstance(new_password, str):
        return _json_error('Passwords must be strings')
    if len(new_password) < 8:
        return _json_error('Password must be at least 8 characters')

    if not verify_password(user.password, old_password):
        return _json_error('Old password is incorrect', 401)

    user.password = hash_password(new_password)
    storage.save()

    return jsonify({
     'success': True,
     'message': 'Password updated successfully'
    })


@app.route('/api/v1/edit-profile', methods=['PUT'])
def edit_profile():
    """ edit profile """
    user = _current_user()
    if user is None:
        session.clear()
        return _json_error('User not logged in', 401)

    data, error = _json_payload(())
    if error:
        return error
    allowed_fields = {'name', 'email', 'current_balance'}
    if not data or not data.keys() & allowed_fields:
        return _json_error('No supported profile fields were provided')

    if 'name' in data:
        name = data['name'].strip() if isinstance(data['name'], str) else ''
        if not name or len(name) > 128:
            return _json_error('Name must be between 1 and 128 characters')
        user.name = name
    if 'email' in data:
        email = data['email'].strip().lower() \
            if isinstance(data['email'], str) else ''
        if (len(email) > 128
                or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email)):
            return _json_error('Invalid email')
        existing_user = storage.get_user_by_email(email)
        if existing_user is not None and existing_user.id != user.id:
            return _json_error('User already exists', 409)
        user.email = email
    if 'current_balance' in data:
        try:
            user.current_balance = _parse_amount(data['current_balance'])
        except ValueError as error:
            return _json_error(str(error))

    storage.save()

    return jsonify({
     'success': True,
     'message': 'Profile updated successfully'
    })


@app.route('/api/v1/delete-account', methods=['DELETE'])
def delete_account():
	""" delete account """
	user = _current_user()
	if user is None:
		session.clear()
		return _json_error('User not logged in', 401)

	storage.delete(user)
	storage.save()
	session.clear()

	return jsonify({
	 'success': True,
	 'message': 'Account deleted successfully'
	})

# Error handler for Method Not Allowed
@app.errorhandler(405)
def method_not_allowed(e):
    # You can return a custom message or JSON response
    return jsonify({'error': 'Method Not Allowed'}), 405


if __name__ == '__main__':
    app.run(host='0.0.0.0')
