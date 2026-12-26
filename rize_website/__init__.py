import base64

from odoo.tools import file_open

from . import controllers


def set_website_favicon(env):
    website = env.ref('website.default_website')
    with file_open('rize_website/static/src/img/rize_favicon.png', 'rb') as icon:
        website.favicon = base64.b64encode(icon.read())
from . import careers_look
