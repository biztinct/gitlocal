"""Only the server's addon namespace needs the model registry."""
if __name__ != 'biz_report_kit':
    from . import models
