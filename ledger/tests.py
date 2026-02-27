from django.test import TestCase
from decimal import Decimal
from django.core.exceptions import ValidationError
from .models import Account, Transaction, LedgerEntry
from .services import record_transaction


class LedgerServicesTest(TestCase):
    def setUp(self):
        """Set up the foundational accounts before each test."""
        self.system_account = Account.objects.create(
            name="M-Pesa Escrow",
            account_type=Account.AccountType.SYSTEM
        )
        self.user_account = Account.objects.create(
            name="User Wallet",
            account_type=Account.AccountType.USER
        )

    def test_balanced_transaction_succeeds(self):
        """A transaction where debits and credits sum to exactly zero should succeed."""
        postings = [
            {'account': self.system_account, 'amount': Decimal('-500.00')}, # Debit the system
            {'account': self.user_account, 'amount': Decimal('500.00')}, # Credit the user
        ]

        tx = record_transaction(
            reference="TXN_12345_HAPPY",
            description="Successful STK Push initiation",
            postings=postings
        )

        # Assert the transaction and entires were created
        self.assertEqual(tx.status, Transaction.Status.PENDING)
        self.assertEqual(tx.entries.count(), 2)

        # Assert the balances update dynamically
        self.assertEqual(self.system_account.balance, Decimal('-500.00'))
        self.assertEqual(self.user_account.balance, Decimal('500.00'))

    def test_imbalanced_transaction_fails(self):
        """A transaction that does not sum to zero must raise a ValidationError and rollback."""
        postings = [
            {'account': self.system_account, 'amount': Decimal('-500.00')},
            {'account': self.user_account, 'amount': Decimal('499.00')},
        ]

        # Assert that the service raises our custom validation error
        with self.assertRaisesMessage(ValidationError, "Transaction postings must sum to zero"):
            record_transaction(
                reference="TXN_99999_FAIL",
                description="Imbalanced hack attempt",
                postings=postings
            )

        # CRITICAL: Assert that the database rolled back and nothing was saved
        self.assertFalse(Transaction.objects.filter(reference="TXN_99999_FAIL").exists())
        self.assertEqual(self.system_account.balance, Decimal('0.00'))
        self.assertEqual(self.user_account.balance, Decimal('0.00'))

    def test_zero_amount_entry_fails(self):
        """A ledger entry with an amount of exactly 0.00 should be rejected."""
        postings = [
            {'account': self.system_account, 'amount': Decimal('0.00')},
            {'account': self.user_account, 'amount': Decimal('0.00')},
        ]

        with self.assertRaises(ValidationError):
            record_transaction(
                reference="TXN_00000_ZERO",
                description="Zero amount test",
                postings=postings
            )
