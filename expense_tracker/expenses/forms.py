import datetime
import calendar
from django import forms
from django.contrib.auth.forms import UserCreationForm, UserChangeForm, PasswordChangeForm
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from .models import (
    Expense, Budget, Category, Profile, BudgetAlert
)

CURRENCY_CHOICES = [
    # Major Global Currencies
    ('USD', 'US Dollar ($)'),
    ('EUR', 'Euro (€)'),
    ('GBP', 'British Pound (£)'),
    
    # East African Community (EAC)
    ('KES', 'Kenyan Shilling (KSh)'),
    ('TZS', 'Tanzanian Shilling (TSh)'),
    ('UGX', 'Ugandan Shilling (USh)'),
    ('RWF', 'Rwandan Franc (RF)'),
    ('BIF', 'Burundian Franc (FBu)'),
    ('SSP', 'South Sudanese Pound (£)'),
    
    # West Africa
    ('NGN', 'Nigerian Naira (₦)'),
    ('GHS', 'Ghanaian Cedi (GH₵)'),
    ('XOF', 'West African CFA Franc (CFA)'),  # Benin, Burkina Faso, Côte d'Ivoire, etc.
    ('XAF', 'Central African CFA Franc (FCFA)'),  # Cameroon, Central African Republic, etc.
    
    # Southern Africa
    ('ZAR', 'South African Rand (R)'),
    ('BWP', 'Botswana Pula (P)'),
    ('NAD', 'Namibian Dollar (N$)'),
    ('ZMW', 'Zambian Kwacha (K)'),
    ('ZWL', 'Zimbabwean Dollar (Z$)'),
    ('MZN', 'Mozambican Metical (MT)'),
    ('MUR', 'Mauritian Rupee (₨)'),
    
    # North Africa
    ('EGP', 'Egyptian Pound (E£)'),
    ('MAD', 'Moroccan Dirham (MAD)'),
    ('DZD', 'Algerian Dinar (د.ج)'),
    ('TND', 'Tunisian Dinar (د.ت)'),
    ('LYD', 'Libyan Dinar (ل.د)'),
    
    # Other African Currencies
    ('ETB', 'Ethiopian Birr (Br)'),
    ('SDG', 'Sudanese Pound (ج.س)'),
    ('SOS', 'Somali Shilling (Sh.So.)'),
    ('MGA', 'Malagasy Ariary (Ar)'),
    ('MRO', 'Mauritanian Ouguiya (UM)'),
    ('GMD', 'Gambian Dalasi (D)'),
    ('GNF', 'Guinean Franc (FG)'),
    ('LRD', 'Liberian Dollar (L$)'),
    ('SLL', 'Sierra Leonean Leone (Le)'),
    
    # Other Major Currencies
    ('JPY', 'Japanese Yen (¥)'),
    ('AUD', 'Australian Dollar (A$)'),
    ('CAD', 'Canadian Dollar (C$)'),
    ('CHF', 'Swiss Franc (CHF)'),
    ('CNY', 'Chinese Yuan (¥)'),
    ('INR', 'Indian Rupee (₹)'),
]

class CurrencyUpdateForm(forms.ModelForm):
    currency = forms.ChoiceField(
        choices=CURRENCY_CHOICES,
        widget=forms.Select(attrs={
            'class': 'form-select',
            'onchange': 'this.form.submit()',  # Auto-submit on change
        }),
        label=_('Select Currency')
    )

    class Meta:
        model = Profile
        fields = ('currency',)

User = get_user_model()

class UserRegistrationForm(UserCreationForm):
    email = forms.EmailField(
        max_length=100,
        required=True,
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter your email',
            'autocomplete': 'email',
            'required': 'required'
        })
    )
    first_name = forms.CharField(
        max_length=30,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'First name',
            'required': 'required'
        })
    )
    last_name = forms.CharField(
        max_length=30,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Last name',
            'required': 'required'
        })
    )
    
    class Meta:
        model = User
        fields = ('username', 'email', 'first_name', 'last_name', 'password1', 'password2')
    
    def __init__(self, *args, **kwargs):
        # Handle exclude_fields parameter
        self.exclude_fields = kwargs.pop('exclude_fields', [])
        super().__init__(*args, **kwargs)
        
        # Update field attributes
        field_attrs = {
            'username': {
                'class': 'form-control',
                'placeholder': 'Choose a username',
                'required': 'required'
            },
            'password1': {
                'class': 'form-control',
                'placeholder': 'Create a password',
                'autocomplete': 'new-password',
                'required': 'required'
            },
            'password2': {
                'class': 'form-control',
                'placeholder': 'Confirm password',
                'autocomplete': 'new-password',
                'required': 'required'
            }
        }
        
        # Apply attributes to fields
        for field_name, attrs in field_attrs.items():
            if field_name in self.fields:
                self.fields[field_name].widget.attrs.update(attrs)
        
        # Remove excluded fields
        for field in self.exclude_fields:
            if field in self.fields:
                del self.fields[field]
    
    def clean_email(self):
        email = self.cleaned_data.get('email')
        # Skip email uniqueness check if we're updating an existing user
        if not self.instance.pk and User.objects.filter(email=email).exists():
            raise forms.ValidationError('This email is already in use. Please use a different email address.')
        return email
        
    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.first_name = self.cleaned_data['first_name']
        user.last_name = self.cleaned_data['last_name']
        
        if commit:
            user.save()
            # Only create profile for new users
            if not hasattr(user, 'profile'):
                Profile.objects.create(user=user, currency='UGX')  # Default currency
            
        return user

class ProfileForm(forms.ModelForm):
    currency = forms.ChoiceField(
        choices=CURRENCY_CHOICES,
        widget=forms.Select(attrs={
            'class': 'form-select',
            'required': 'required'
        }),
        required=True,
        initial='UGX',  # Default to UGX for Uganda
        help_text='Select your preferred currency for displaying amounts.'
    )
    
    class Meta:
        model = Profile
        fields = ('phone', 'address', 'city', 'country', 'postal_code', 'currency', 
                 'profile_picture', 'email_notifications', 'push_notifications')
        widgets = {
            'phone': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '+1 (555) 123-4567'
            }),
            'address': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'Enter your address'
            }),
            'city': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'City'
            }),
            'country': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Country'
            }),
            'postal_code': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Postal/ZIP code'
            }),
            'currency': forms.Select(attrs={'class': 'form-select'}),
            'profile_picture': forms.FileInput(attrs={
                'class': 'form-control',
                'accept': 'image/*'
            }),
            'email_notifications': forms.CheckboxInput(attrs={
                'class': 'form-check-input',
                'role': 'switch'
            }),
            'push_notifications': forms.CheckboxInput(attrs={
                'class': 'form-check-input',
                'role': 'switch'
            }),
        }

class CustomPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['old_password'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Current password',
            'autocomplete': 'current-password'
        })
        self.fields['new_password1'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'New password',
            'autocomplete': 'new-password'
        })
        self.fields['new_password2'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Confirm new password',
            'autocomplete': 'new-password'
        })

class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ('name', 'description', 'color', 'icon', 'is_active')
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Category name'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'Optional description'
            }),
            'color': forms.Select(attrs={'class': 'form-select'}),
            'icon': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g., fas fa-utensils'
            }),
            'is_active': forms.CheckboxInput(attrs={
                'class': 'form-check-input',
                'role': 'switch'
            }),
        }

class ExpenseForm(forms.ModelForm):
    date = forms.DateField(
        widget=forms.DateInput(
            attrs={
                'type': 'date',
                'class': 'form-control',
                'max': datetime.date.today().isoformat()
            },
            format='%Y-%m-%d'
        ),
        initial=timezone.now().date()
    )
    
    currency = forms.ChoiceField(
        choices=CURRENCY_CHOICES,
        initial='UGX',  # Set UGX as default
        widget=forms.Select(attrs={
            'class': 'form-select',
            'id': 'expense-currency'
        })
    )
    
    class Meta:
        model = Expense
        fields = ['amount', 'currency', 'category', 'date', 'description', 'payment_method', 'is_recurring', 'recurring_period', 'receipt']
        widgets = {
            'amount': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'min': '0.01',
                'placeholder': '0.00'
            }),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'Optional description or notes'
            }),
            'payment_method': forms.Select(attrs={'class': 'form-select'}),
            'is_recurring': forms.CheckboxInput(attrs={
                'class': 'form-check-input',
                'role': 'switch'
            }),
            'recurring_period': forms.Select(attrs={
                'class': 'form-select',
                'disabled': 'disabled'
            }),
            'receipt': forms.FileInput(attrs={
                'class': 'form-control',
                'accept': 'image/*,.pdf'
            }),
        }
    
    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        if user:
            self.fields['category'].queryset = Category.objects.filter(user=user, is_active=True)
            # Set user's preferred currency as default
            try:
                profile = user.profile
                self.fields['currency'].initial = profile.currency
            except Profile.DoesNotExist:
                self.fields['currency'].initial = 'UGX'
        
        # Set initial date to today if not set
        if 'date' not in self.initial:
            self.initial['date'] = timezone.now().date()
        
        # Add form-control class to all fields
        for field_name, field in self.fields.items():
            if field_name not in ['is_recurring', 'currency']:
                field.widget.attrs['class'] = field.widget.attrs.get('class', '') + ' form-control'
    
    def save(self, commit=True):
        instance = super().save(commit=False)
        if self.user:
            instance.user = self.user
        
        # Set the currency from the form data
        instance.currency = self.cleaned_data.get('currency', 'UGX')
        
        if commit:
            instance.save()
            self.save_m2m()  # Save many-to-many relationships if any
        return instance
    
    def clean_amount(self):
        amount = self.cleaned_data.get('amount')
        if amount <= 0:
            raise ValidationError(_("Amount must be greater than zero."))
        return amount
    
    def clean_date(self):
        date = self.cleaned_data.get('date')
        if date > timezone.now().date():
            raise ValidationError(_("Expense date cannot be in the future."))
        return date

class BudgetForm(forms.ModelForm):
    currency = forms.ChoiceField(
        choices=CURRENCY_CHOICES,
        initial='UGX',  # Default to UGX
        required=True,
        widget=forms.Select(attrs={
            'class': 'form-select',
            'id': 'budget-currency',
            'required': 'required'
        })
    )
    
    class Meta:
        model = Budget
        fields = ['amount', 'currency', 'month', 'year']
        widgets = {
            'amount': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'min': '0.01',
                'required': True
            }),
            'month': forms.Select(attrs={
                'class': 'form-select',
                'required': True
            }),
        }
    
    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        # Set current year as default if not set
        current_year = timezone.now().year
        if 'year' not in self.initial:
            self.initial['year'] = current_year
        
        # Add year field with proper widget
        self.fields['year'] = forms.IntegerField(
            initial=current_year,
            min_value=2000,
            max_value=2100,
            widget=forms.NumberInput(attrs={
                'class': 'form-control',
                'min': '2000',
                'max': '2100',
                'required': 'required'
            })
        )
        
        # Set user's preferred currency as default
        currency_initial = 'UGX'  # Default currency
        
        if self.user:
            try:
                profile = self.user.profile
                currency_initial = profile.currency or 'UGX'
            except Profile.DoesNotExist:
                # Create profile if it doesn't exist
                profile = Profile.objects.create(user=self.user, currency='UGX')
                currency_initial = 'UGX'
        
        # Set initial value for currency field
        self.fields['currency'].initial = currency_initial
        
        # Set month choices
        self.fields['month'].choices = [
            (i, calendar.month_name[i]) for i in range(1, 13)
        ]
        
        # Set current month as default if not set
        if 'month' not in self.initial:
            self.initial['month'] = timezone.now().month
    
    def clean(self):
        cleaned_data = super().clean()
        
        # Check if we have all required fields
        if not all(field in cleaned_data for field in ['amount', 'month', 'year', 'currency']):
            return cleaned_data
        
        amount = cleaned_data.get('amount')
        month = cleaned_data.get('month')
        year = cleaned_data.get('year')
        currency = cleaned_data.get('currency')
        
        # Validate amount
        if amount is not None and amount <= 0:
            self.add_error('amount', _('Amount must be greater than zero.'))
        
        # Check for existing budget for the same month and year
        if self.user and month and year:
            existing_budgets = Budget.objects.filter(
                user=self.user,
                month=month,
                year=year
            )
            
            # If updating an existing budget, exclude it from the check
            if hasattr(self, 'instance') and self.instance and self.instance.pk:
                existing_budgets = existing_budgets.exclude(pk=self.instance.pk)
                
            if existing_budgets.exists():
                self.add_error(None, _('A budget already exists for the selected month and year.'))
        
        return cleaned_data

class DateRangeForm(forms.Form):
    start_date = forms.DateField(
        required=True,
        widget=forms.DateInput(attrs={
            'type': 'date',
            'class': 'form-control',
            'required': 'required'
        })
    )
    end_date = forms.DateField(
        required=True,
        widget=forms.DateInput(attrs={
            'type': 'date',
            'class': 'form-control',
            'required': 'required'
        })
    )
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Set default date range to current month
        today = timezone.now().date()
        first_day = today.replace(day=1)
        last_day = (first_day + timezone.timedelta(days=32)).replace(day=1) - timezone.timedelta(days=1)
        
        self.fields['start_date'].initial = first_day
        self.fields['end_date'].initial = last_day
    
    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')
        
        if start_date and end_date and start_date > end_date:
            raise ValidationError(_("End date must be after start date"))
        
        return cleaned_data

class ExportDataForm(forms.Form):
    EXPORT_FORMATS = [
        ('csv', 'CSV (Excel)'),
        ('pdf', 'PDF'),
        ('json', 'JSON'),
    ]
    
    format = forms.ChoiceField(
        choices=EXPORT_FORMATS,
        widget=forms.Select(attrs={'class': 'form-select'}),
        initial='csv'
    )
    
    include_categories = forms.BooleanField(
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={
            'class': 'form-check-input',
            'role': 'switch'
        })
    )
    
    include_receipts = forms.BooleanField(
        required=False,
        initial=False,
        widget=forms.CheckboxInput(attrs={
            'class': 'form-check-input',
            'role': 'switch'
        })
    )