"""
Serializers for the expenses app.

This module contains serializers for the Expense, Category, Budget, and Profile models.
These serializers are used to convert model instances to JSON and vice versa.
"""
from rest_framework import serializers
from django.contrib.auth.models import User
from django.utils.translation import gettext_lazy as _

from .models import Expense, Category, Budget, Profile


class UserSerializer(serializers.ModelSerializer):
    """Serializer for the User model."""
    class Meta:
        model = User
        fields = ['id', 'username', 'first_name', 'last_name', 'email']
        read_only_fields = ['id']


class CategorySerializer(serializers.ModelSerializer):
    """Serializer for the Category model."""
    class Meta:
        model = Category
        fields = ['id', 'name', 'description', 'color', 'icon', 'user']
        read_only_fields = ['id', 'user']
    
    def create(self, validated_data):
        """Set the user to the current user when creating a category."""
        validated_data['user'] = self.context['request'].user
        return super().create(validated_data)


class ExpenseSerializer(serializers.ModelSerializer):
    """Serializer for the Expense model."""
    category_name = serializers.CharField(source='category.name', read_only=True)
    category_color = serializers.CharField(source='category.color', read_only=True)
    
    class Meta:
        model = Expense
        fields = [
            'id', 'amount', 'description', 'date', 'category', 
            'category_name', 'category_color', 'receipt', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'user']
        extra_kwargs = {
            'category': {'required': True, 'allow_null': False}
        }
    
    def validate_amount(self, value):
        """Validate that the amount is positive."""
        if value <= 0:
            raise serializers.ValidationError(_("Amount must be greater than zero."))
        return value
    
    def create(self, validated_data):
        """Set the user to the current user when creating an expense."""
        validated_data['user'] = self.context['request'].user
        return super().create(validated_data)


class BudgetSerializer(serializers.ModelSerializer):
    """Serializer for the Budget model."""
    category_name = serializers.CharField(source='category.name', read_only=True)
    spent = serializers.DecimalField(
        max_digits=10, decimal_places=2, read_only=True, default=0
    )
    remaining = serializers.DecimalField(
        max_digits=10, decimal_places=2, read_only=True, default=0
    )
    percentage_used = serializers.FloatField(read_only=True, default=0)
    
    class Meta:
        model = Budget
        fields = [
            'id', 'amount', 'category', 'category_name', 'start_date', 'end_date',
            'description', 'spent', 'remaining', 'percentage_used', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'user']
        extra_kwargs = {
            'category': {'required': True, 'allow_null': False}
        }
    
    def validate(self, data):
        """Validate the budget data."""
        # Check that start_date is before end_date
        if data['start_date'] > data['end_date']:
            raise serializers.ValidationError({
                'end_date': _('End date must be after start date.')
            })
        
        # Check for overlapping budgets for the same category and user
        user = self.context['request'].user
        instance = self.instance
        
        overlapping_budgets = Budget.objects.filter(
            user=user,
            category=data['category'],
            start_date__lte=data['end_date'],
            end_date__gte=data['start_date']
        )
        
        if instance:
            overlapping_budgets = overlapping_budgets.exclude(pk=instance.pk)
        
        if overlapping_budgets.exists():
            raise serializers.ValidationError({
                'category': _('A budget for this category already exists for the selected date range.')
            })
        
        return data
    
    def create(self, validated_data):
        """Set the user to the current user when creating a budget."""
        validated_data['user'] = self.context['request'].user
        return super().create(validated_data)


class UserProfileSerializer(serializers.ModelSerializer):
    """Serializer for the User Profile model."""
    user = UserSerializer(read_only=True)
    
    class Meta:
        model = Profile
        fields = [
            'id', 'user', 'currency', 'language', 'timezone', 'theme',
            'monthly_budget', 'notifications_enabled', 'profile_picture',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'user', 'created_at', 'updated_at']
    
    def update(self, instance, validated_data):
        """Update the user profile."""
        # Update the user data if provided
        user_data = validated_data.pop('user', None)
        if user_data:
            user = instance.user
            for attr, value in user_data.items():
                setattr(user, attr, value)
            user.save()
        
        # Update the profile data
        return super().update(instance, validated_data)
