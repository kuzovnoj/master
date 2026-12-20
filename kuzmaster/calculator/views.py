import logging
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.urls import reverse
from django.utils.http import urlencode
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import ensure_csrf_cookie
from django.contrib.sessions.models import Session
from django.template.loader import render_to_string
import json
from kuzov.utils import DataMixin
from .models import CarModel, Projection, Service, BodyPart, CalculationSession, SelectedPart, PartService
from .forms import AppointmentForm, CallbackForm
from .telegram_bot import send_telegram_message, format_appointment_message, format_callback_message

logger = logging.getLogger(__name__)


def _is_ajax(request):
    return request.headers.get('X-Requested-With') == 'XMLHttpRequest'


def _selection_json(request, calculation_session, message=''):
    selected_parts = list(
        calculation_session.selected_parts.select_related('part', 'service').all()
    )
    services = Service.objects.filter(is_active=True)
    total_price = calculation_session.get_total_price()
    html = render_to_string(
        'calculator/_selected_parts.html',
        {
            'selected_parts': selected_parts,
            'services': services,
            'total_price': total_price,
        },
        request=request,
    )
    return JsonResponse({
        'success': True,
        'message': message,
        'html': html,
        'total_price': str(total_price),
        'has_selected': bool(selected_parts),
    })


def _ajax_error(message, status=400):
    return JsonResponse({'success': False, 'message': message}, status=status)

@ensure_csrf_cookie
def calculator_view(request, car_model_slug):
    """Основная страница калькулятора"""
    # Получаем модель авто
    car_model = get_object_or_404(CarModel, slug=car_model_slug)
    
    # Получаем или создаем сессию расчета
    if not request.session.session_key:
        request.session.save()
    
    session_key = request.session.session_key
    calculation_session, created = CalculationSession.objects.get_or_create(
        session_key=session_key,
        car_model=car_model
    )
    
    # Получаем все проекции для этой модели
    projections = car_model.projections.all()
    
    # Получаем все детали, сгруппированные по проекциям
    parts_by_projection = {}
    for projection in projections:
        parts_by_projection[projection.id] = projection.parts.filter(is_active=True)
    
    # Получаем все активные услуги
    services = Service.objects.filter(is_active=True)
    
    # Получаем выбранные детали для текущей сессии
    selected_parts = calculation_session.selected_parts.select_related('part', 'service').all()
    
    # Подготавливаем данные для JavaScript (координаты деталей и доступные услуги с ценами)
    parts_data = []
    for projection in projections:
        for part in projection.parts.filter(is_active=True):
            # Получаем доступные услуги для этой детали с их ценами
            part_services = part.part_services.filter(is_active=True).select_related('service')
            services_for_part = []
            for ps in part_services:
                services_for_part.append({
                    'id': ps.service.id,
                    'name': ps.service.name,
                    'price': str(ps.price),
                    'color': ps.service.color  # ДОБАВЛЯЕМ ЦВЕТ
                })
            
            parts_data.append({
                'id': part.id,
                'name': part.name,
                'projection_id': projection.id,
                'coordinates': part.coordinates,
                'services': services_for_part
            })
    
    mixin = DataMixin()
    mixin.extra_context['description'] = (
        'Кузовной ремонт в Улан-Удэ: онлайн-калькулятор стоимости покраски, рихтовки '
        'и ремонта автомобиля. Кузовной мастер на Жердева, 10в, к1 — запись на осмотр.'
    )
    base_context = mixin.extra_context
    
    context = {
        'title': 'Главная',
        'car_model': car_model,
        'projections': projections,
        'parts_by_projection': parts_by_projection,
        'services': services,
        'selected_parts': selected_parts,
        'total_price': calculation_session.get_total_price(),
        'parts_data_json': json.dumps(parts_data, ensure_ascii=False),
        'calculation_session': calculation_session,
    }

    union_context = {**base_context, **context}

    return render(request, 'calculator/calculator.html', union_context)

@require_POST
def add_part_view(request):
    """Добавление детали в расчет"""
    part_id = request.POST.get('part_id')
    service_id = request.POST.get('service_id')

    if not part_id or not service_id:
        if _is_ajax(request):
            return _ajax_error('Не выбрана деталь или услуга')
        messages.error(request, 'Не выбрана деталь или услуга')
        return redirect(request.META.get('HTTP_REFERER', '/'))

    # Получаем сессию
    if not request.session.session_key:
        request.session.save()

    session_key = request.session.session_key

    try:
        part = BodyPart.objects.get(id=part_id, is_active=True)

        # Получаем цену из PartService, а не из базовой услуги
        try:
            part_service = PartService.objects.get(
                part=part,
                service_id=service_id,
                is_active=True
            )
            price = part_service.price
            service = part_service.service
        except PartService.DoesNotExist:
            if _is_ajax(request):
                return _ajax_error('Услуга не доступна для этой детали')
            messages.error(request, 'Услуга не доступна для этой детали')
            return redirect('home')

        # Получаем сессию расчета
        calculation_session, created = CalculationSession.objects.get_or_create(
            session_key=session_key,
            car_model=part.projection.car_model
        )

        # Создаем или обновляем выбранную деталь
        selected_part, created = SelectedPart.objects.update_or_create(
            session=calculation_session,
            part=part,
            defaults={
                'service': service,
                'price': price  # Используем цену из PartService
            }
        )

        if created:
            message = f'Деталь "{part.name}" добавлена в расчет'
        else:
            message = f'Услуга для детали "{part.name}" обновлена'

        if _is_ajax(request):
            return _selection_json(request, calculation_session, message)

        messages.success(request, message)
        return redirect('home')

    except BodyPart.DoesNotExist:
        if _is_ajax(request):
            return _ajax_error('Деталь не найдена', status=404)
        messages.error(request, 'Деталь не найдена')
    except Exception as e:
        if _is_ajax(request):
            return _ajax_error(f'Ошибка: {str(e)}', status=500)
        messages.error(request, f'Ошибка: {str(e)}')

    return redirect(request.META.get('HTTP_REFERER', '/'))


@require_POST
def remove_part_view(request, selected_part_id):
    """Удаление детали из расчета"""
    try:
        selected_part = SelectedPart.objects.get(id=selected_part_id)
        part_name = selected_part.part.name
        calculation_session = selected_part.session

        # Проверяем, принадлежит ли деталь текущей сессии
        if request.session.session_key and calculation_session.session_key == request.session.session_key:
            selected_part.delete()
            message = f'Деталь "{part_name}" удалена из расчета'
            if _is_ajax(request):
                return _selection_json(request, calculation_session, message)
            messages.success(request, message)
        else:
            if _is_ajax(request):
                return _ajax_error('Нет прав для удаления этой детали', status=403)
            messages.error(request, 'Нет прав для удаления этой детали')

    except SelectedPart.DoesNotExist:
        if _is_ajax(request):
            return _ajax_error('Деталь не найдена', status=404)
        messages.error(request, 'Деталь не найдена')

    return redirect('home')


@require_POST
def update_service_view(request, selected_part_id):
    """Обновление услуги для выбранной детали"""
    service_id = request.POST.get('service_id')

    if not service_id:
        if _is_ajax(request):
            return _ajax_error('Не выбрана услуга')
        messages.error(request, 'Не выбрана услуга')
        return redirect(request.META.get('HTTP_REFERER', 'home'))

    try:
        selected_part = SelectedPart.objects.get(id=selected_part_id)
        service = Service.objects.get(id=service_id, is_active=True)

        # Проверяем, принадлежит ли деталь текущей сессии
        if request.session.session_key and selected_part.session.session_key == request.session.session_key:
            selected_part.service = service
            selected_part.price = service.price
            selected_part.save()
            message = f'Услуга для детали "{selected_part.part.name}" обновлена'
            if _is_ajax(request):
                return _selection_json(request, selected_part.session, message)
            messages.success(request, message)
        else:
            if _is_ajax(request):
                return _ajax_error('Нет прав для изменения этой детали', status=403)
            messages.error(request, 'Нет прав для изменения этой детали')

    except (SelectedPart.DoesNotExist, Service.DoesNotExist):
        if _is_ajax(request):
            return _ajax_error('Ошибка при обновлении услуги', status=404)
        messages.error(request, 'Ошибка при обновлении услуги')

    return redirect('home')

@csrf_exempt
def create_appointment(request):
    """Создание записи на осмотр"""
    if request.method == 'POST':
        form = AppointmentForm(request.POST)
        if form.is_valid():
            appointment = form.save()
            
            # Отправка в Telegram
            message = format_appointment_message(appointment)
            send_telegram_message(message)
            
            return JsonResponse({
                'success': True,
                'message': 'Вы успешно записаны! Мы перезвоним для подтверждения.'
            })
        else:
            return JsonResponse({
                'success': False,
                'errors': form.errors
            })
    return JsonResponse({'success': False, 'message': 'Метод не разрешен'})

@csrf_exempt
def create_callback(request):
    """Заказ звонка"""
    if request.method == 'POST':
        form = CallbackForm(request.POST)
        if form.is_valid():
            callback = form.save()
            
            # Отправка в Telegram
            message = format_callback_message(callback)
            send_telegram_message(message)
            
            return JsonResponse({
                'success': True,
                'message': 'Заявка принята! Мы перезвоним в ближайшее время.'
            })
        else:
            return JsonResponse({
                'success': False,
                'errors': form.errors
            })
    return JsonResponse({'success': False, 'message': 'Метод не разрешен'})