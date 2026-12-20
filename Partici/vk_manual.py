"""Single-profile, user-initiated lookup. No access to ParticipantLab events."""
import http.client
import json
import queue
import re
import secrets
import threading
import tkinter as tk
from tkinter import ttk
from ui import BG, PANEL, FIELD, EDGE, FG, MUTED, MINT, RED

def profile(text):
    m = re.fullmatch(r'(?:(?:https?://)?(?:(?:www|m)\.)?vk\.(?:ru|com)/)?(id[1-9][0-9]{0,18})/?(?:[?#][^\s]*)?', text.strip(), re.I)
    return m[1].lower() if m else ''

class Notice(Exception):
    pass

def request(key, uid='', token=''):
    headers={'X-Api-Key':key}
    body=None
    if uid:
        headers.update({'Content-Type':'application/json','Idempotency-Key':token})
        body=json.dumps({'type':'vk','query':uid}).encode()
    conn=http.client.HTTPSConnection('gs-api.arnoldtokenbot.app',timeout=30)
    try:
        conn.request('POST' if uid else 'GET','/api/external/'+('social' if uid else 'me'),body,headers)
        response=conn.getresponse()
        raw=response.read(65537)
        code=response.status
    finally:
        conn.close()
    if code!=200:
        detail=''
        try:
            obj=json.loads(raw)
            msg=obj.get('message') or obj.get('detail') or obj.get('status')
            if isinstance(msg,str):
                detail=' '.join(msg.replace(key,'[скрыто]').split())[:180]
        except (ValueError,AttributeError):
            pass
        text={401:'Проверьте ключ.',403:'Нет доступа.',409:'Конфликт запроса.',429:'Лимит запросов.'}
        raise Notice(('Поиск' if uid else 'Проверка ключа')+f' · HTTP {code} '+text.get(code,'')+'\n'+detail)
    obj=json.loads(raw)
    if not isinstance(obj,dict) or len(raw)>65536:
        raise ValueError()
    return obj

class Manual:
    def __init__(self):
        self.pending={}

    def run(self,key,text,search):
        key=key.strip()
        if not re.fullmatch(r'[!-~]+',key):
            raise Notice('Введите личный ключ без пробелов.')
        uid=profile(text)
        if search and not uid:
            raise Notice('Введите ссылку вида vk.ru/id123 или числовой ID с префиксом id.')
        pair=key,uid
        if not search or pair not in self.pending:
            data=request(key)
            if data.get('phones') is not True:
                raise Notice('Проверьте право на получение номеров.')
            left=data.get('remaining','')
            if left is not None:
                if type(left) is not int:
                    raise Notice('Сервис не подтвердил остаток запросов.')
                if left<=0:
                    raise Notice('Лимит исчерпан.')
            if not search:
                return 'Ключ действителен. '+('Без лимита.' if left is None else f'Осталось запросов — {left}.')
            self.pending[pair]=secrets.token_hex(16)
        for attempt in range(2):
            try:
                data=request(key,uid,self.pending[pair])
                break
            except (OSError,http.client.HTTPException):
                if attempt:
                    raise Notice('Связь прервана. Повторите с теми же данными в этом окне, чтобы сохранить идентификатор запроса.')
        status=data.get('status')
        messages={'busy':'Клиент занят. Попробуйте позже.','already_checked':'Клиент проверялся ранее.',
                  'not_found':'Номер не найден.','quota':'Лимит исчерпан.','denied':'Нет доступа.'}
        if status in messages:
            del self.pending[pair]
            return messages[status]
        if status!='found':
            raise Notice('Неизвестный ответ сервиса.')
        if data.get('repeat') is True:
            del self.pending[pair]
            return messages['already_checked']
        numbers=data.get('phones')
        if not isinstance(numbers,list) or not numbers or not all(isinstance(n,str) and re.fullmatch(r'[+0-9 ()-]{5,32}',n) for n in numbers):
            raise Notice('Сервис не вернул корректный список номеров.')
        del self.pending[pair]
        return '\n'.join(numbers)

def build(page):
    client=Manual()
    results=queue.Queue()
    card=tk.Frame(page,bg=PANEL,padx=28,pady=22,highlightbackground=EDGE,highlightthickness=1)
    card.pack(fill='both',expand=True,padx=24,pady=22)
    card.columnconfigure(0,weight=1)
    card.rowconfigure(8,weight=1)
    def label(row,text,size=10,color=MUTED):
        tk.Label(card,text=text,bg=PANEL,fg=color,font=('Segoe UI',size,'bold' if size>11 else 'normal')).grid(row=row,column=0,columnspan=2,sticky='w',pady=(6,4))
    label(0,'Ручная проверка ВК',17,FG)
    label(1,'Global Search  ·  Проверяйте только профили с разрешения владельца. Один поиск может расходовать один запрос.')
    label(2,'Личный ключ API')
    key=ttk.Entry(card,show='•',exportselection=False)
    key.grid(row=3,column=0,sticky='ew',padx=(0,12))
    label(4,'Ссылка или ID профиля   ·   vk.ru/id334543')
    link=ttk.Entry(card,exportselection=False)
    link.grid(row=5,column=0,sticky='ew',padx=(0,12))
    label(7,'Результат',12,FG)
    output=tk.Text(card,height=4,width=40,wrap='word',bg=FIELD,fg=FG,relief='flat',padx=15,pady=12,state='disabled')
    output.grid(row=8,column=0,columnspan=2,sticky='nsew')
    label(9,'Профили из ParticipantLab сюда не передаются. Ключ и результаты не записываются на диск.')
    def show(text,color=FG):
        output.configure(state='normal',fg=color)
        output.delete('1.0','end')
        output.insert('end',text)
        output.configure(state='disabled')
    def poll():
        try:
            result,color=results.get_nowait()
        except queue.Empty:
            card.after(100,poll)
            return
        show(result,color)
        for w in controls:
            w.configure(state='normal')
    def start(search):
        args=key.get(),link.get(),search
        for w in controls:
            w.configure(state='disabled')
        show('Проверяем…',MUTED)
        def work():
            try:
                results.put((client.run(*args),MINT))
            except Notice as e:
                results.put((str(e),RED))
            except Exception:
                results.put(('Не удалось получить ответ. Проверьте соединение и повторите запрос.',RED))
        threading.Thread(target=work,daemon=True).start()
        card.after(100,poll)
    check=tk.Button(card,text='Проверить ключ',bg=FIELD,fg=FG,activebackground=EDGE,activeforeground=MINT,relief='flat',command=lambda:start(False))
    check.grid(row=3,column=1,sticky='nsew',pady=4)
    find=ttk.Button(card,text='Найти номер',style='Go.TButton',command=lambda:start(True),width=18)
    find.grid(row=5,column=1,sticky='ew',pady=6)
    controls=(key,link,check,find)
    variables=[tk.StringVar(card),tk.StringVar(card)]
    for entry,var in zip((key,link),variables):
        entry.configure(textvariable=var)
        var.trace_add('write',lambda *_:show(''))
    def clear():
        for var in variables:
            var.set('')
        show('')
    reset=tk.Button(card,text='Очистить поля',bg=PANEL,fg=MUTED,activebackground=EDGE,activeforeground=FG,relief='flat',bd=0,command=clear)
    reset.grid(row=7,column=1,sticky='e')
    controls=controls+(reset,)
    return controls,output
