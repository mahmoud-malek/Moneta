import os

import pytest

os.environ['MONETA_DATABASE_URL'] = 'sqlite://'
os.environ['SECRET_KEY'] = 'test-secret-key'
os.environ['FLASK_ENV'] = 'testing'
os.environ['SESSION_COOKIE_SECURE'] = 'false'


@pytest.fixture(autouse=True)
def clear_test_database():
    from models import storage
    from models.category import Category
    from models.transaction import Transaction
    from models.user import User

    for model in (User, Category, Transaction):
        for obj in storage.all(model).values():
            storage.delete(obj)
    yield
    storage.close()
