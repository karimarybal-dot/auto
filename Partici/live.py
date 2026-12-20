import json, re, subprocess, threading, queue, time, math
from urllib.parse import urlsplit, parse_qs
from dolphin import connect
from screening import screen, by_photo
from core import HERE, pause
from filters import evaluate, norm
from phone_api import check_phone

def post_url(value):
    s=value.strip()
    u=urlsplit(s if '://' in s else 'https://'+s)
    if u.scheme in ('https','http') and re.fullmatch(r'(?:(?:www|m)\.)?vk\.(com|ru)',u.netloc.lower()):
        target=u.path.strip('/')
        if not target.startswith('wall'):
            target=parse_qs(u.query).get('w',[target])[0].split('?')[0]
        if re.fullmatch(r'wall-?[1-9][0-9]*_[1-9][0-9]*',target):
            return 'https://vk.'+u.hostname.split('.')[-1]+'/'+target
    raise ValueError('Вставьте ссылку на запись VK вида https://vk.com/wall-123_456')

def verdict(data):
    if data.get('error'):
        return 'Проверить вручную · '+data['error']
    p=dict(data)
    for key in ('sex','country','city','job','age','family'):
        if norm(p.get(key)) in ('','не указан','не указана','не указано','скрыто','скрыта','скрыт','—','-','нет данных'):
            p[key]=''
    try:
        status,details=evaluate(p,partial=True)
    except ValueError:
        return 'Проверить вручную · ошибка в возрасте или дате'
    info=details.replace('\nФото не выбрано','').replace('\n',' · ')
    return status+' · '+info

def run(url,pid,count,delay,limits,event,log,tick,api_key="",use_deepface=True,message=""):
    url=post_url(url)
    # count без ограничения
    if count<1:raise ValueError('Укажите количество профилей > 0')
    log(f"Старт · запись {url} · до {count} профилей · DeepFace {'вкл' if use_deepface else 'выкл'}")
    endpoint=connect(pid,True,event,log)
    log("Подключение к Dolphin установлено")
    script = HERE / "vk.cjs"
    if not script.is_file():
        raise RuntimeError(f"Не найден файл скрипта: {script}")
    bundled = HERE / "node" / "node.exe"
    if bundled.is_file():
        node_cmd = str(bundled)
    else:
        node_cmd = "node"
    log(f"Запуск Node · {node_cmd}")
    try:
        proc = subprocess.Popen(
            [node_cmd, str(script)],
            cwd=str(HERE),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except FileNotFoundError:
        raise RuntimeError(
            "Не найден Node.js (node.exe). Установите с https://nodejs.org/ "
            "и отметьте Add to PATH, либо положите node\\node.exe рядом со скриптами. "
            f"Искали: {bundled} и команду 'node' в PATH."
        ) from None
    inbox=queue.Queue()
    def read():
        for line in proc.stdout:inbox.put(line)
        inbox.put(None)
    threading.Thread(target=read,daemon=True).start()
    def send(obj):
        proc.stdin.write((json.dumps(obj)+'\n').encode())
        proc.stdin.flush()

    n = opened = 0
    skipped_filter = skipped_api = skipped_photo = skipped_other = 0
    decision = reason = None
    last_profile_url = ""

    try:
        send(dict(endpoint=endpoint,url=url,count=count,message=message or ""))
        while True:
            pause(event)
            try:
                line = inbox.get(timeout=.2)
            except queue.Empty:
                continue
            if line is None:
                raise RuntimeError('Соединение прервано. Проверьте Node.js, Playwright и Dolphin.')
            msg = json.loads(line)
            if 'error' in msg:
                raise RuntimeError(msg['error'])
            if 'log' in msg:
                log(msg['log'])
            if 'done' in msg:
                log("-" * 40)
                log(f"Итог · проверено {n} из {count}")
                log(f"  открыто диалогов     · {opened}")
                log(f"  пропуск по фильтрам  · {skipped_filter}")
                log(f"  пропуск по API       · {skipped_api}")
                log(f"  пропуск по аватару   · {skipped_photo}")
                log(f"  прочие пропуски      · {skipped_other}")
                log("-" * 40)
                return
            if 'next' in msg:
                if n >= count:
                    raise RuntimeError('Достигнуто заданное число профилей')
                if n and delay > 0:
                    end = time.monotonic() + delay
                    while (left := end - time.monotonic()) > 0:
                        tick(math.ceil(left))
                        pause(event, min(1, left))
                    tick(0)
                pause(event)
                limits.save(pid, True)
                log(f"-> Открываю следующую анкету ({n + 1}/{count})")
                send({'open': True})
            if 'profile' in msg:
                n += 1
                last_profile_url = msg.get('url', '')
                log(f"  [{n}/{count}] Загружена анкета · {last_profile_url}")
                decision, reason = screen(msg['profile'], msg['available'], verdict, use_deepface=use_deepface)

                if decision == 'skip':
                    skipped_filter += 1
                    log(f"  x Фильтр · {reason}")
                    pause(event)
                    send({'skip': True})
                elif decision == 'photo':
                    log("  · Возраст не указан · снимаю аватар для оценки")
                    pause(event)
                    send({'photo': True})
                elif decision == 'chat':
                    log(f"  · Анкета подходит · проверяю номер через API ({last_profile_url})")
                    pause(event)
                    try:
                        ok, phones_or_reason = check_phone(api_key, last_profile_url)
                    except Exception as e:
                        ok, phones_or_reason = False, f"Неожиданная ошибка API · {type(e).__name__}: {e}"
                    if ok:
                        reason = reason + " · Телефоны:\n" + phones_or_reason
                        log("  · Номер найден · открываю диалог")
                        send({'chat': True})
                    else:
                        decision = 'skip'
                        skipped_api += 1
                        reason = "Пропуск · " + phones_or_reason
                        log(f"  x API · {phones_or_reason}")
                        send({'skip': True})
                else:
                    pause(event)
                    send({decision: True})

            elif 'image' in msg or 'images' in msg:
                images = msg.get('images') or []
                single = msg.get('image')
                if single and not images:
                    images = [single]
                log(f"  · Фото для DeepFace · {len(images)} шт. · оцениваю возраст")
                decision, reason = by_photo(image=single, images=images)
                if decision == 'chat':
                    log(f"  · {reason} · проверяю номер через API")
                    pause(event)
                    try:
                        ok, phones_or_reason = check_phone(api_key, last_profile_url)
                    except Exception as e:
                        ok, phones_or_reason = False, f"Неожиданная ошибка API · {type(e).__name__}: {e}"
                    if ok:
                        reason = reason + " · Телефоны:\n" + phones_or_reason
                        log("  · Номер найден · открываю диалог")
                        send({'chat': True})
                    else:
                        decision = 'skip'
                        skipped_api += 1
                        reason = "Пропуск · " + phones_or_reason
                        log(f"  x API · {phones_or_reason}")
                        send({'skip': True})
                else:
                    skipped_photo += 1
                    log(f"  x Аватар · {reason}")
                    pause(event)
                    send({'skip': True})

            elif 'result' in msg:
                if msg.get('sent'):
                    opened += 1
                    reason = (reason or "") + ' · сообщение отправлено'
                    log(f"  + Сообщение отправлено · {msg.get('url','')}")
                elif msg.get('opened'):
                    opened += 1
                    reason = (reason or "") + ' · диалог открыт (текст пуст)'
                    log(f"  + Диалог открыт · {msg.get('url','')}")
                elif decision == 'chat':
                    skipped_other += 1
                    reason = 'Пропуск · не удалось открыть диалог или набрать текст'
                    log(f"  x Не удалось написать · {msg.get('url','')}")
                log(f"  Итог по анкете · {reason}")
    finally:
        try:
            proc.stdin.close()
        except OSError:
            pass
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        proc.stdout.close()
