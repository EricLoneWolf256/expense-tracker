"""
This is a minimal shim for the 'cgi' module that was removed in Python 3.13.
This is a temporary workaround until Django officially supports Python 3.13.
"""
import sys

# Minimal implementation of the cgi module that Django needs
class FieldStorage:
    def __init__(self, *args, **kwargs):
        pass

# Create a minimal module
class CgiModule:
    FieldStorage = FieldStorage

# Add the module to sys.modules
sys.modules['cgi'] = CgiModule()

# Also add it as an attribute of this module
FieldStorage = FieldStorage
