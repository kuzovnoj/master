import json
from django.http import Http404
from django.shortcuts import render
from django.db.models import Prefetch
from django.urls import reverse
from .models import WorkCategory, PriceItem
from .services import SERVICE_PAGES, SERVICE_PAGES_LIST
from kuzov.utils import DataMixin


def price_list_view(request):
    """Страница прайс-листа"""
    categories = WorkCategory.objects.filter(is_active=True).prefetch_related(
        Prefetch(
            'price_items',
            queryset=PriceItem.objects.filter(is_active=True).select_related('part').order_by('part__order'),
            to_attr='items'
        )
    ).order_by('order')

    mixin = DataMixin()
    mixin.extra_context['description'] = (
        'Цены на кузовной ремонт в Улан-Удэ: стоимость покраски деталей, рихтовки, '
        'сварочных работ и ремонта после ДТП. Прайс-лист Кузовного мастера.'
    )
    base_context = mixin.extra_context

    context = {
        'title': 'Прайс-лист',
        'categories': categories,
        'service_pages': SERVICE_PAGES_LIST,
    }

    union_context = {**base_context, **context}

    return render(request, 'works/price_list.html', union_context)


def service_detail_view(request, slug):
    """SEO-страница отдельной услуги"""
    page = SERVICE_PAGES.get(slug)
    if not page:
        raise Http404('Услуга не найдена')

    mixin = DataMixin()
    mixin.extra_context['description'] = page['meta_description']
    base_context = mixin.extra_context

    related_pages = [
        SERVICE_PAGES[related_slug]
        for related_slug in page.get('related', [])
        if related_slug in SERVICE_PAGES
    ]

    site_url = request.build_absolute_uri('/').rstrip('/')
    page_url = request.build_absolute_uri(request.path)
    price_list_url = request.build_absolute_uri(reverse('works:price_list'))

    schema = {
        '@context': 'https://schema.org',
        '@graph': [
            {
                '@type': 'Service',
                'name': page['h1'],
                'description': page['meta_description'],
                'url': page_url,
                'areaServed': {
                    '@type': 'City',
                    'name': 'Улан-Удэ',
                },
                'provider': {
                    '@type': 'AutoRepair',
                    'name': 'Кузовной мастер',
                    'telephone': '+7-993-737-15-95',
                    'url': site_url + '/',
                    'address': {
                        '@type': 'PostalAddress',
                        'streetAddress': 'ул. Жердева, 10в, к1',
                        'addressLocality': 'Улан-Удэ',
                        'addressRegion': 'Республика Бурятия',
                        'addressCountry': 'RU',
                    },
                },
            },
            {
                '@type': 'BreadcrumbList',
                'itemListElement': [
                    {'@type': 'ListItem', 'position': 1, 'name': 'Главная', 'item': site_url + '/'},
                    {'@type': 'ListItem', 'position': 2, 'name': 'Услуги и цены', 'item': price_list_url},
                    {'@type': 'ListItem', 'position': 3, 'name': page['h1'], 'item': page_url},
                ],
            },
            {
                '@type': 'FAQPage',
                'mainEntity': [
                    {
                        '@type': 'Question',
                        'name': item['q'],
                        'acceptedAnswer': {
                            '@type': 'Answer',
                            'text': item['a'],
                        },
                    }
                    for item in page.get('faq', [])
                ],
            },
        ],
    }
    schema_json = json.dumps(schema, ensure_ascii=False).replace('</', '<\\/')

    context = {
        'title': page['h1'],
        'page': page,
        'related_pages': related_pages,
        'schema_json': schema_json,
    }

    union_context = {**base_context, **context}

    return render(request, 'works/service_detail.html', union_context)
