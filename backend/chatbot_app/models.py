from django.db import models
from django.contrib.auth.models import User

class Property(models.Model):
    PROPERTY_TYPES = [
        ('Residential', 'Residential'),
        ('Commercial', 'Commercial'),
        ('Industrial', 'Industrial'),
    ]

    ZONES = [
        ('Zone A', 'Zone A'),
        ('Zone B', 'Zone B'),
        ('Zone C', 'Zone C'),
    ]

    property_id = models.CharField(max_length=20, unique=True, db_index=True)
    owner_name = models.CharField(max_length=100)
    address = models.TextField()
    property_type = models.CharField(max_length=20, choices=PROPERTY_TYPES)
    zone = models.CharField(max_length=10, choices=ZONES)
    area_sqft = models.DecimalField(max_digits=10, decimal_places=2)
    construction_year = models.IntegerField()
    annual_rental_value = models.DecimalField(max_digits=12, decimal_places=2, default=0.0)
    owner_user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='owned_properties')

    class Meta:
        verbose_name_plural = "Properties"

    def __str__(self):
        return f"{self.property_id} - {self.owner_name}"


class TaxRecord(models.Model):
    STATUS_CHOICES = [
        ('Paid', 'Paid'),
        ('Unpaid', 'Unpaid'),
        ('Partially Paid', 'Partially Paid'),
    ]

    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name='tax_records')
    year = models.IntegerField()
    tax_amount = models.DecimalField(max_digits=10, decimal_places=2)
    due_amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Unpaid')
    due_date = models.DateField()

    class Meta:
        unique_together = ('property', 'year')
        ordering = ['-year']

    def __str__(self):
        return f"{self.property.property_id} - Year {self.year} ({self.status})"


class PaymentHistory(models.Model):
    STATUS_CHOICES = [
        ('Success', 'Success'),
        ('Failed', 'Failed'),
    ]

    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name='payments')
    tax_record = models.ForeignKey(TaxRecord, on_delete=models.CASCADE, related_name='payments')
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2)
    payment_date = models.DateTimeField(auto_now_add=True)
    transaction_id = models.CharField(max_length=50, unique=True)
    payment_method = models.CharField(max_length=30)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Success')

    class Meta:
        verbose_name_plural = "Payment Histories"
        ordering = ['-payment_date']

    def __str__(self):
        return f"Txn {self.transaction_id} - {self.amount_paid} ({self.status})"


class ChatConversation(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, related_name='conversations')
    session_id = models.CharField(max_length=100, null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        owner = self.user.username if self.user else f"Guest ({self.session_id[:8] if self.session_id else 'unknown'})"
        return f"Chat with {owner} - {self.created_at.strftime('%Y-%m-%d %H:%M')}"


class ChatMessage(models.Model):
    SENDER_CHOICES = [
        ('User', 'User'),
        ('Bot', 'Bot'),
    ]

    conversation = models.ForeignKey(ChatConversation, on_delete=models.CASCADE, related_name='messages')
    sender = models.CharField(max_length=10, choices=SENDER_CHOICES)
    message = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['timestamp']

    def __str__(self):
        return f"{self.sender}: {self.message[:50]}"
