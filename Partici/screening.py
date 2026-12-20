"""Сначала кнопка сообщения, затем фильтры. DeepFace — опционально."""
import base64
import math
from photo_deepface import estimate_age_from_images

def screen(profile, available, evaluate, use_deepface=True):
    if not available:
        return 'skip', 'Пропуск · нет доступной кнопки сообщения'
    reason = evaluate(profile)
    if not reason.startswith('Подходит'):
        return 'skip', reason
    has_age = bool(profile.get('birth') or str(profile.get('age', '')).strip().isdecimal())
    if has_age:
        return 'chat', reason
    # Возраста нет
    if use_deepface:
        return 'photo', ''
    return 'skip', 'Пропуск · возраст не указан (DeepFace выключен)'

def by_photo(image=None, images=None):
    photos = []
    if images and isinstance(images, list):
        photos = [p for p in images if p]
    elif image:
        photos = [image]
    if not photos:
        return 'skip', 'Проверить вручную · фото на странице не найдены'

    last_err = ''
    for i, b64 in enumerate(photos):
        try:
            raw = base64.b64decode(b64, validate=True)
        except Exception as e:
            last_err = f'base64 битый · {e}'
            continue
        try:
            result = estimate_age_from_images([raw])
        except Exception as e:
            last_err = f'{type(e).__name__}: {e}'
            continue
        faces = result.get('faces', 0)
        if faces == 0:
            last_err = 'лицо не найдено'
            continue
        if faces != 1:
            last_err = 'несколько лиц'
            continue
        try:
            age = float(result['age'])
            if not math.isfinite(age) or not 0 <= age <= 120:
                raise ValueError()
            age = math.floor(age + 0.5)
        except Exception:
            last_err = 'возраст не определён'
            continue
        device = result.get('device') or 'CPU'
        note = f' · по фото #{i+1} около {age} лет · {device}'
        if 25 <= age <= 59:
            return 'chat', 'Подходит' + note
        return 'skip', 'Не подходит' + note

    return 'skip', 'Проверить вручную · ' + (last_err or 'лицо не найдено ни на одном фото')
