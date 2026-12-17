from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from works.services import SERVICE_PAGES_LIST


class StaticViewSitemap(Sitemap):
    protocol = 'https'
    limit = 500

    def items(self):
        return ['home', 'gallery:gallery', 'works:price_list']

    def location(self, item):
        return reverse(item)

    def priority(self, item):
        if item == 'home':
            return 1.0
        return 0.8

    def changefreq(self, item):
        if item == 'home':
            return 'weekly'
        return 'monthly'


class ServicePagesSitemap(Sitemap):
    protocol = 'https'
    changefreq = 'monthly'
    priority = 0.7

    def items(self):
        return SERVICE_PAGES_LIST

    def location(self, item):
        return reverse('works:service_detail', args=[item['slug']])
