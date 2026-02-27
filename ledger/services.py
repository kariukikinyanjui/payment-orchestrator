from decimal import Decimal
from django.db import transaction as db_transaction
from django.core.exceptions import ValidationError
from .models import Account, Transaction, LedgerEntry


def record_transaction(reference: str, description: str, postings: list[dict], status: str = Transaction.Status.PENDING) -> Transaction:
    """
    Safely records a financial transaction.
    `postings` is a list of dicts: [{'account'; Account, 'amount': Decimal}, ...]
    """
    # Validate Double-Entry Rule before hitting the DB
    total = Decimal('0.00')
    for item in postings:
        if item['amount'] == Decimal('0.00'):
            raise ValidationError("Ledger entry amount cannot be zero.")
        total += item['amount']

    if total != Decimal('0.00'):
        raise ValidationError(f"Transaction postings must sum to zero. Current sum: {total}")

    # Open an atomic database transaction
    with db_transaction.atomic():

        # Create the parent Transaction record
        tx = Transaction.objects.create(
            reference=reference,
            description=description,
            status=status
        )

        # Lock the accounts to prevent race conditions during concurrent requests
        account_ids = [item['account'].id for item in postings]
        # select_for_update() is the magic that prevents two concurrent requests
        # from modifying the same balance simultaneously
        locked_accounts = Account.objects.select_for_update().filter(id__in=account_ids)

        # Ensure all accounts exist
        if len(locked_accounts) != len(set(account_ids)):
            raise ValidationError("One or more accounts in the postings do not exist.")

        # Create the Ledger Entries
        for posting in postings:
            LedgerEntry.objects.create(
                transaction=tx,
                account=posting['account'],
                amount=posting['amount']
            )

        return tx
