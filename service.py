#!/usr/bin/python3

""" this is a module for the application,
handles services needed """

from decimal import Decimal
from models import storage
from models.user import User
from models.category import Category
from models.transaction import Transaction


def check_email(email):
	""" check if email exists """
	return storage.get_user_by_email(email) is not None


def get_user(email, password):
	""" get user by email and password """
	user = storage.get_user_by_email(email)
	return user if user and user.password == password else None


def get_categoiries_for_user(user=None, id=None):
	""" get categories for user """
	if user is None and id is None:
		return []

	if user is None and id is not None:
		user = storage.get_object(User, id)
		return user.categories
	if user:
		return user.categories

	return []


def transactions_for_user(user=None, id=None):
	""" get transactions for user """
	if user is None and id is None:
		return []

	if user is None and id is not None:
		user = storage.get_object(User, id)
		return user.transactions
	if user:
		return user.transactions

	return []


def to_dict(obj):
	"""Convert object to dictionary."""
	if obj is None or not isinstance(obj, (User, Category, Transaction)):
		return None

	result = {}
	for key, value in obj.__dict__.items():
		if key.startswith('_'):
			continue
		if key in {'created_at', 'modified_at'} and value is not None:
			result[key] = value.isoformat()
		elif isinstance(value, Decimal):
			result[key] = str(value)
		else:
			result[key] = value
	return result
