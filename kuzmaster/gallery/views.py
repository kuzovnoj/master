from django.shortcuts import render
from django.http import JsonResponse
from .models import CarBrand, CarModel, GalleryImage
from .forms import FilterForm
from kuzov.utils import DataMixin

def gallery_view(request):
    """Главная страница галереи"""
    # Получаем параметры фильтрации
    brand_id = request.GET.get('brand')
    model_id = request.GET.get('model')
    
    # Базовый queryset
    images = GalleryImage.objects.filter(is_active=True).select_related(
        'car_model', 'car_model__brand'
    )
    
    # Применяем фильтры
    if model_id:
        images = images.filter(car_model_id=model_id)
    elif brand_id:
        images = images.filter(car_model__brand_id=brand_id)
    
    images = images.order_by(
        'car_model__brand__order',
        'car_model__brand__name',
        'car_model__order',
        'car_model__name',
        '-created_at',
    )
    
    # Группируем работы по модели автомобиля для горизонтальных лент
    groups = []
    by_model = {}
    for image in images:
        model = image.car_model
        if model.pk not in by_model:
            group = {
                'model': model,
                'brand': model.brand,
                'images': [],
            }
            by_model[model.pk] = group
            groups.append(group)
        by_model[model.pk]['images'].append(image)
    
    for index, group in enumerate(groups, start=1):
        group['index'] = index
    
    photo_count = sum(len(group['images']) for group in groups)
    
    # Форма фильтрации
    form = FilterForm(request.GET or None)
    
    mixin = DataMixin()
    mixin.extra_context['description'] = (
        'Фотографии работ по кузовному ремонту автомобилей в Улан-Удэ: примеры до и после '
        'покраски, рихтовки и ремонта после ДТП. Галерея Кузовного мастера.'
    )
    base_context = mixin.extra_context

    context = {
        'title': 'Галерея работ',
        'groups': groups,
        'model_count': len(groups),
        'photo_count': photo_count,
        'form': form,
        'selected_brand': brand_id,
        'selected_model': model_id,
    }

    union_context = {**base_context, **context}

    return render(request, 'gallery/gallery.html', union_context)

def load_models(request):
    """AJAX запрос для загрузки моделей по выбранной марке"""
    brand_id = request.GET.get('brand_id')
    if brand_id:
        models = CarModel.objects.filter(brand_id=brand_id).order_by('name')
        data = [{'id': model.id, 'name': model.name} for model in models]
        return JsonResponse(data, safe=False)
    return JsonResponse([], safe=False)