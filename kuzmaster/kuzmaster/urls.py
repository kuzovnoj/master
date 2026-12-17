"""
URL configuration for kuzmaster project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.views.generic.base import RedirectView, TemplateView
from django.contrib.sitemaps.views import sitemap
from kuzov.views import page_not_found
from kuzmaster import settings
from django.conf.urls.static import static
from calculator.views import calculator_view
from .sitemaps import StaticViewSitemap, ServicePagesSitemap

from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView


urlpatterns = [
    path('admin/', admin.site.urls),
    path('', calculator_view, kwargs={'car_model_slug': 'sedan'}, name='home'),
    path('in_work/', include('kuzov.urls')),
    path('gallery/', include('gallery.urls')),
    path('works/', include('works.urls')), 
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path('users/', include('users.urls', namespace='users')),
    path(
        'sitemap.xml',
        sitemap,
        {'sitemaps': {'static': StaticViewSitemap, 'services': ServicePagesSitemap}},
        name='sitemap',
    ),
    path('robots.txt', TemplateView.as_view(template_name='robots.txt', content_type='text/plain'), name='robots'),
    path('calculator/<slug:car_model_slug>/', RedirectView.as_view(url='/', permanent=True)),
    path('calculator/', include('calculator.urls')),
]


handler404 = page_not_found


admin.site.site_header = 'Панель администрирования'
admin.site.index_title = 'Кузовной мастер'

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)