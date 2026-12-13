import re
import unittest
from datetime import datetime
from decimal import Decimal

from models import storage
from models.category import Category
from models.transaction import Transaction
from models.user import User
from service import to_dict
from web.app import app


class TestTransactionApi(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        for existing_user in storage.all(User).values():
            storage.delete(existing_user)

        self.user = User(
            name='Owner',
            email='owner@example.com',
            password='hashed-password'
        )
        self.old_category = Category(name='Food')
        self.new_category = Category(name='Travel')
        self.user.add_category(self.old_category)
        self.user.add_category(self.new_category)
        self.transaction = Transaction(
            amount=Decimal('100.000'),
            created_at=datetime(2024, 1, 1)
        )
        self.user.add_transaction(self.transaction, self.old_category)
        self.user.save()

        other_user = User(
            name='Other',
            email='other@example.com',
            password='hashed-password'
        )
        self.foreign_category = Category(name='Private')
        other_user.add_category(self.foreign_category)
        other_user.save()

        with self.client.session_transaction() as browser_session:
            browser_session['user'] = self.user.id

        page = self.client.get('/transactions')
        match = re.search(
            r'<meta name="csrf-token" content="([^"]+)"',
            page.get_data(as_text=True)
        )
        self.assertIsNotNone(match)
        self.csrf_token = match.group(1)

    def tearDown(self):
        storage.close()

    def test_update_changes_category_and_balances(self):
        response = self.client.put(
            f'/api/v1/transactions/{self.transaction.id}',
            json={
                'amount': '25.750',
                'type': 'Expense',
                'category_id': self.new_category.id,
                'date': '2024-02-03'
            },
            headers={'X-CSRFToken': self.csrf_token}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json()['transaction']['category_id'],
            self.new_category.id
        )
        updated_transaction = storage.get_object(
            Transaction, self.transaction.id)
        updated_user = storage.get_object(User, self.user.id)
        old_category = storage.get_object(Category, self.old_category.id)
        new_category = storage.get_object(Category, self.new_category.id)

        self.assertEqual(updated_transaction.category_id, new_category.id)
        self.assertEqual(updated_user.current_balance, Decimal('-25.750'))
        self.assertEqual(old_category.current_balance, Decimal('0.000'))
        self.assertEqual(old_category.transaction_count, 0)
        self.assertEqual(new_category.current_balance, Decimal('-25.750'))
        self.assertEqual(new_category.transaction_count, 1)

    def test_serialization_preserves_orm_state(self):
        state = self.transaction.__dict__['_sa_instance_state']

        serialized = to_dict(self.transaction)

        self.assertIs(self.transaction.__dict__['_sa_instance_state'], state)
        self.assertEqual(serialized['amount'], '100.000')

    def test_update_rejects_another_users_category(self):
        response = self.client.put(
            f'/api/v1/transactions/{self.transaction.id}',
            json={
                'amount': '25',
                'type': 'Expense',
                'category_id': self.foreign_category.id,
                'date': '2024-02-03'
            },
            headers={'X-CSRFToken': self.csrf_token}
        )

        self.assertEqual(response.status_code, 404)
        unchanged = storage.get_object(Transaction, self.transaction.id)
        self.assertEqual(unchanged.category_id, self.old_category.id)
        self.assertEqual(unchanged.amount, Decimal('100.000'))

    def test_update_rejects_invalid_amount_and_missing_csrf(self):
        payload = {
            'amount': 'NaN',
            'type': 'Expense',
            'category_id': self.old_category.id,
            'date': '2024-02-03'
        }
        invalid_amount = self.client.put(
            f'/api/v1/transactions/{self.transaction.id}',
            json=payload,
            headers={'X-CSRFToken': self.csrf_token}
        )
        missing_csrf = self.client.put(
            f'/api/v1/transactions/{self.transaction.id}',
            json={**payload, 'amount': '25'}
        )

        self.assertEqual(invalid_amount.status_code, 400)
        self.assertEqual(missing_csrf.status_code, 400)

    def test_update_rejects_non_string_type(self):
        response = self.client.put(
            f'/api/v1/transactions/{self.transaction.id}',
            json={
                'amount': '25',
                'type': [],
                'category_id': self.old_category.id,
                'date': '2024-02-03'
            },
            headers={'X-CSRFToken': self.csrf_token}
        )

        self.assertEqual(response.status_code, 400)

    def test_login_clears_stale_session(self):
        with self.client.session_transaction() as browser_session:
            browser_session['user'] = 'missing-user'

        response = self.client.get('/login')

        self.assertEqual(response.status_code, 200)
        with self.client.session_transaction() as browser_session:
            self.assertNotIn('user', browser_session)
