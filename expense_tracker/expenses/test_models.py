from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.core.exceptions import ValidationError
from datetime import date

class Budget(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='budgets')
    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0.01)])
    month = models.PositiveSmallIntegerField(choices=[(i, i) for i in range(1, 13)])
    year = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ['user', 'month', 'year']
        ordering = ['-year', '-month']

    def __str__(self):
        return f"{self.user.username}'s {self.month}/{self.year} Budget"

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

    def is_triggered(self):
        if self.alert_type == 'percentage':
            return self.budget.percentage_used >= self.threshold
        return self.budget.total_expenses >= self.threshold
            
    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)
