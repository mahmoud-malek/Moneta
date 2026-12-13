#!/usr/bin/python3

""" this is a transaction module that defines a transaction class """

import models
from models.base import BaseModel, Base
from sqlalchemy import Column, String, Integer, DECIMAL, ForeignKey
from sqlalchemy.orm import relationship
from decimal import Decimal


class Transaction(BaseModel, Base):
    """ the transaction class """

    __tablename__ = 'transactions'
    id = Column(String(36), primary_key=True)
    user_id = Column(String(36), ForeignKey('users.id'), nullable=False)
    category_id = Column(String(36),
                         ForeignKey('categories.id'),
                         nullable=False)
    amount = Column(DECIMAL(15, 3), nullable=False)
    description = Column(String(255))

    def __init__(self, *args, **kwargs):
        """ constractor method to initialize the transaction object """
        super().__init__(*args, **kwargs)

    def create_transaction(self, user_id, category_id, amount, description):
        """ method to create a new transaction """
        self.user_id = user_id
        self.category_id = category_id
        self.amount = amount
        self.description = description
        return self

    def delete_transaction(self):
        """ method to delete a transaction """
        # check if transaction exists
        if models.storage.get_object(Transaction, self.id):
            self.delete()
        return None

    def update_transaction(self, **kwargs):
        """ method to update a transaction """
        old_amount = Decimal(str(self.amount))
        new_amount = Decimal(str(kwargs.pop('amount', old_amount)))
        old_category = self.category
        new_category = kwargs.pop('category', old_category)

        if new_category is None:
            raise ValueError('A transaction must belong to a category')

        if 'category_id' in kwargs:
            if kwargs.pop('category_id') != new_category.id:
                raise ValueError('Pass the category object when changing category')

        if new_category is not old_category:
            if old_category is not None:
                old_category.current_balance -= old_amount
                old_category.transaction_count -= 1
            new_category.current_balance += new_amount
            new_category.transaction_count += 1
        elif old_category is not None:
            old_category.current_balance += new_amount - old_amount

        if self.user is not None:
            self.user.current_balance += new_amount - old_amount

        self.amount = new_amount
        self.category = new_category
        self.category_id = new_category.id

        if kwargs:
            for key, value in kwargs.items():
                if key in {'created_at', 'description'}:
                    setattr(self, key, value)
        return self
