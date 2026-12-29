"""The plain reporting functions also run outside the application registry."""
if __name__ != 'pb_payai_reports':
    from . import models
