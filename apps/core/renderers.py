# apps/core/renderers.py

from rest_framework.renderers import BaseRenderer
from django.http import HttpResponse

class PDFRenderer(BaseRenderer):
    """Custom renderer for PDF responses"""
    media_type = 'application/pdf'
    format = 'pdf'
    charset = None
    render_style = 'binary'
    
    def render(self, data, media_type=None, renderer_context=None):
        # data is already PDF content bytes
        return data