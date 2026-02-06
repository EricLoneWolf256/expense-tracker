import os
import uuid
from datetime import datetime, date, timedelta
from calendar import month_name
from django.db import models
from django.contrib.auth.models import User
from django.db.models import Sum, Q, F
from django.core.validators import MinValueValidator, FileExtensionValidator
from django.utils.translation import gettext_lazy as _
from django.core.exceptions import ValidationError
from django.conf import settings

# Use string reference for Budget model to avoid circular imports

def user_directory_path(instance, filename):
    # File will be uploaded to MEDIA_ROOT/user_<id>/<filename>
    ext = filename.split('.')[-1]
    filename = f"{uuid.uuid4()}.{ext}"
    return f"user_{instance.user.id}/{filename}"

class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    phone = models.CharField(max_length=20, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    country = models.CharField(max_length=100, blank=True, null=True)
    postal_code = models.CharField(max_length=20, blank=True, null=True)
    currency = models.CharField(max_length=3, default='USD')
    profile_picture = models.ImageField(
        upload_to=user_directory_path,
        null=True,
        blank=True,
        validators=[
            FileExtensionValidator(allowed_extensions=['jpg', 'jpeg', 'png'])
        ]
    )
    email_notifications = models.BooleanField(default=True)
    push_notifications = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username}'s Profile"

    @property
    def full_address(self):
        return f"{self.address}, {self.city}, {self.country} {self.postal_code}"

    class Meta:
        verbose_name = _('User Profile')
        verbose_name_plural = _('User Profiles')

class Category(models.Model):
    CATEGORY_COLORS = [
        ('#1A237E', 'Dark Blue'),
        ('#0D47A1', 'Blue'),
        ('#1565C0', 'Light Blue'),
        ('#00796B', 'Teal'),
        ('#2E7D32', 'Green'),
        ('#F9A825', 'Yellow'),
        ('#EF6C00', 'Orange'),
        ('#C62828', 'Red'),
        ('#6A1B9A', 'Purple'),
        ('#AD1457', 'Pink'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='categories')
    name = models.CharField(max_length=50)
    description = models.TextField(blank=True, null=True)
    color = models.CharField(max_length=7, choices=CATEGORY_COLORS, default='#1A237E')
    icon = models.CharField(max_length=50, default='fas fa-tag')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name_plural = 'Categories'
        ordering = ['name']
        unique_together = ['user', 'name']

class Expense(models.Model):
    PAYMENT_METHODS = [
        ('cash', 'Cash'),
        ('credit_card', 'Credit Card'),
        ('debit_card', 'Debit Card'),
        ('bank_transfer', 'Bank Transfer'),
        ('digital_wallet', 'Digital Wallet'),
        ('other', 'Other'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='expenses')
    amount = models.DecimalField(
        max_digits=12, 
        decimal_places=2,
        validators=[MinValueValidator(0.01)]
    )
    currency = models.CharField(
        max_length=3,
        default='USD',
        help_text='Currency code (e.g., USD, EUR, KES)'
    )
    category = models.ForeignKey(
        Category, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='expenses'
    )
    date = models.DateField(default=date.today)
    description = models.TextField(blank=True, null=True)
    payment_method = models.CharField(
        max_length=20, 
        choices=PAYMENT_METHODS, 
        default='cash'
    )
    is_recurring = models.BooleanField(default=False)
    recurring_period = models.CharField(
        max_length=20, 
        choices=[
            ('daily', 'Daily'),
            ('weekly', 'Weekly'),
            ('monthly', 'Monthly'),
            ('yearly', 'Yearly'),
        ],
        blank=True,
        null=True
    )
    receipt = models.FileField(
        upload_to='receipts/',
        null=True,
        blank=True,
        validators=[
            FileExtensionValidator(allowed_extensions=['jpg', 'jpeg', 'png', 'pdf'])
        ]
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username} - {self.get_category_display() if self.category else 'Uncategorized'} - {self.amount} on {self.date}"

    class Meta:
        ordering = ['-date', '-created_at']
        indexes = [
            models.Index(fields=['user', 'date']),
            models.Index(fields=['user', 'category']),
            models.Index(fields=['date']),
        ]

    def clean(self):
        if self.amount <= 0:
            raise ValidationError({'amount': 'Amount must be greater than zero.'})
        
        if self.date > date.today():
            raise ValidationError({'date': 'Expense date cannot be in the future.'})

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def receipt_filename(self):
        if self.receipt:
            return os.path.basename(self.receipt.name)
        return None

    @property
    def is_receipt_image(self):
        if self.receipt:
            ext = os.path.splitext(self.receipt.name)[1].lower()
            return ext in ['.jpg', '.jpeg', '.png']
        return False

    @property
    def is_receipt_pdf(self):
        if self.receipt:
            return self.receipt.name.lower().endswith('.pdf')
        return False

class Budget(models.Model):
    user = models.ForeignKey(
        User, 
        on_delete=models.CASCADE, 
        related_name='budgets'
    )
    amount = models.DecimalField(
        max_digits=12, 
        decimal_places=2,
        validators=[MinValueValidator(0.01)]
    )
    currency = models.CharField(
        max_length=3,
        default='USD',
        help_text='Currency code (e.g., USD, EUR, KES)'
    )
    month = models.PositiveSmallIntegerField(
        choices=[(i, month_name[i]) for i in range(1, 13)]
    )
    year = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ['user', 'month', 'year']
        ordering = ['-year', '-month']

    def __str__(self):
        return f"{self.user.username}'s {self.get_month_display()} {self.year} Budget: {self.amount}"

    def clean(self):
        if self.month < 1 or self.month > 12:
            raise ValidationError({'month': 'Month must be between 1 and 12'})
        
        current_year = datetime.now().year
        if self.year < 2000 or self.year > current_year + 5:
            raise ValidationError({'year': f'Year must be between 2000 and {current_year + 5}'})
        
        if self.amount <= 0:
            raise ValidationError({'amount': 'Budget amount must be greater than zero'})
            
        # Ensure currency is in uppercase and valid
        if self.currency:
            self.currency = self.currency.upper()
            # Add any additional currency validation if needed

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def start_date(self):
        return date(self.year, self.month, 1)

    @property
    def end_date(self):
        if self.month == 12:
            return date(self.year, 12, 31)
        return date(self.year, self.month + 1, 1) - timedelta(days=1)

    @property
    def total_expenses(self):
        return self.user.expenses.filter(
            date__year=self.year,
            date__month=self.month
        ).aggregate(total=Sum('amount'))['total'] or 0

    @property
    def remaining(self):
        return self.amount - self.total_expenses

    @property
    def percentage_used(self):
        if self.amount == 0:
            return 0
        return (self.total_expenses / self.amount) * 100

    @property
    def days_remaining(self):
        today = date.today()
        if today < self.start_date:
            return (self.end_date - self.start_date).days + 1
        if today > self.end_date:
            return 0
        return (self.end_date - today).days

    @property
    def daily_budget(self):
        if self.days_remaining == 0:
            return 0
        return self.remaining / self.days_remaining

    @classmethod
    def get_user_budget(cls, user, year=None, month=None):
        if year is None:
            year = date.today().year
        if month is None:
            month = date.today().month
        
        try:
            return cls.objects.get(user=user, year=year, month=month)
        except cls.DoesNotExist:
            return None

class BudgetAlert(models.Model):
    ALERT_TYPES = [
        ('percentage', 'Percentage of Budget'),
        ('amount', 'Fixed Amount'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='budget_alerts')
    budget = models.ForeignKey('Budget', on_delete=models.CASCADE, related_name='alerts')
    alert_type = models.CharField(max_length=10, choices=ALERT_TYPES)
    threshold = models.DecimalField(max_digits=5, decimal_places=2)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.get_alert_type_display()} Alert for {self.budget}"

    class Meta:
        ordering = ['-created_at']

    def clean(self):
        if self.alert_type == 'percentage' and (self.threshold <= 0 or self.threshold > 100):
            raise ValidationError({'threshold': 'Percentage must be between 0 and 100'})
        elif self.alert_type == 'amount' and self.threshold <= 0:
            raise ValidationError({'threshold': 'Amount must be greater than zero'})
            
    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)
