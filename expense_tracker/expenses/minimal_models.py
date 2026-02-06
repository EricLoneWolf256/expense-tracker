from django.db import models
from django.contrib.auth.models import User

class MinimalBudget(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    month = models.PositiveSmallIntegerField()
    year = models.PositiveIntegerField()

class MinimalBudgetAlert(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    budget = models.ForeignKey(MinimalBudget, on_delete=models.CASCADE)
    alert_type = models.CharField(max_length=10)
    threshold = models.DecimalField(max_digits=5, decimal_places=2)
