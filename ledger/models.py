import uuid
from decimal import Decimal
from django.db import models
from django.core.exceptions import ValidationError


class Account(models.Model):
    """Represents a store of value. This could be a User's wallet,
    a holiding account, or an external provider's representation.
    """

    class AccountType(models.TextChoices):
        USER = 'USER', 'User Wallet'
        SYSTEM = 'SYSTEM', 'System Holding/Escrow'
        PROVIDER = 'PROVIDER', 'External Provider (Daraja/Airtel)'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100)
    account_type = models.CharField(max_length=20, choices=AccountType.choices)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} ({self.account_type})"

    @property
    def balance(self):
        # Calcuate balance dynamically to ensure absolute accuracy.
        # For high-frequency systems, this is often materialized/cached with strict row locks.
        aggregate = self.entries.aggregate(
            total=models.Sum('amount')
        )
        return aggregate['total'] or Decimal('0.00')


class Transaction(models.Model):
    """
    The business event that groups ledger entries.
    Matches the 'Saga' state (Pending, Completed, Reversed).
    """
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending Provider Comfirmation'
        COMPLETED = 'COMPLETED', 'Completed Successfully'
        FAILED = 'FAILED', 'Failed'
        REVERSED = 'REVERSED', 'Reversed (Compensated)'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference = models.CharField(max_length=100, unique=True, help_text="External provider referance")
    description = models.TextField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Tx: {self.reference} - {self.status}"


class LedgerEntry(models.Model):
    """
    A single debit or credit line. Positive amount = Credit, Negative amount = Debit.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    transaction = models.ForeignKey(Transaction, on_delete=models.PROTECT, related_name='entries')
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name='entries', null=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.account.name}. {self.amount}"

    def clean(self):
        if self.amount == Decimal('0.00'):
            raise ValidationError("Ledger entry amount cannot be zero.")
