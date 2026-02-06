from django import template

register = template.Library()

@register.filter(name='abs')
def absolute_value(value):
    """Return the absolute value of the input."""
    try:
        return abs(float(value))
    except (ValueError, TypeError):
        return value
