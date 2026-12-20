import json
import hashlib
import queue
import re
import threading
import time
import tkinter as tk
from tkinter import ttk
from urllib.request import build_opener, HTTPRedirectHandler, Request
from urllib.error import HTTPError
from urllib.parse import urlsplit, parse_qs, urlencode
from ui import BG, PANEL, FG, FIELD, MINT, MUTED, EDGE, RED

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None

ENDPOINT="https://dolphin-anty-api.com/browser_profiles/list-cursor"

def fetch(token,cursor):
    params={"limit":50}
    if cursor:
        params["cursor"]=cursor
    url=ENDPOINT+"?"+urlencode(params)
    req=Request(url,headers={"Authorization":"Bearer "+token,"Accept":"application/json"})
    with build_opener(NoRedirect).open(req,timeout=20) as response:
        return json.load(response)

def load_all(token,progress,get=fetch):
    rows={}
    cursor=None
    seen=set()
    total=0
    page=1
    while True:
        payload=get(token,cursor)
        batch=payload["data"]
        meta=payload.get("meta") or payload.get("pagination") or payload
        if not isinstance(batch,list):
            raise ValueError()
        total=int(meta.get("total") or total)
        for item in batch:
            uid=str(item["id"])
            if not uid.isdecimal() or not isinstance(item["name"],str):
                raise ValueError()
            rows[uid]={"id":uid,"name":item["name"]}
        progress(page,len(rows))
        # Из ссылки используем только курсор. Токен уходит на фиксированный адрес.
        link=payload.get("next_page_url",meta.get("next_page_url"))
        cursor=payload.get("next_cursor") or meta.get("next_cursor")
        if link:
            cursor=parse_qs(urlsplit(link).query).get("cursor",[cursor])[0]
            if not cursor:
                raise RuntimeError("Dolphin не вернул курсор следующей страницы.")
        if not cursor:
            if len(rows)<total or (len(batch)>=50 and not total and not any(
                k in obj for obj in (meta,payload) for k in ("next_page_url","next_cursor"))):
                raise RuntimeError("Неполный список. Обновите ещё раз.")
            return list(rows.values())
        if cursor in seen:
            raise RuntimeError("Dolphin повторил страницу. Попробуйте обновить список.")
        seen.add(cursor)
        page+=1
        if get is fetch:
            time.sleep(.35)

def matches(row,query):
    q=query.strip().casefold()
    name=row["name"].casefold()
    if q.startswith("#"):
        # Цифры после личного префикса относятся к номеру профиля.
        return bool(re.search(re.escape(q)+(r"(?![^\W\d_])" if q[-1].isalpha() else ""),name))
    return q in name or q in row["id"]

import ctypes as c
from core import ROOT

TOKEN_FILE=ROOT/"dolphin.dpapi"
PLAIN_TOKEN_FILE=ROOT/"dolphin.token"

def cache_file():
    return TOKEN_FILE.with_name("dolphin-profiles.dpapi")

def store_encrypted(path,data):
    encrypted=protect(data)
    tmp=path.with_suffix(".tmp")
    tmp.write_bytes(encrypted)
    tmp.replace(path)

def fingerprint(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()

class Blob(c.Structure):
    _fields_=[("size",c.c_uint32),("data",c.c_void_p)]

def protect(data,decode=False):
    # DPAPI привязывает зашифрованные данные к учётной записи Windows.
    buf=c.create_string_buffer(data)
    source=Blob(len(data),c.addressof(buf))
    out=Blob()
    crypt=c.windll.crypt32
    fn=crypt.CryptUnprotectData if decode else crypt.CryptProtectData
    if not fn(c.byref(source),None,None,None,None,1,c.byref(out)):
        raise c.WinError()
    try:
        return c.string_at(out.data,out.size)
    finally:
        c.windll.kernel32.LocalFree(c.c_void_p(out.data))

class Directory:
    def __init__(self,app,panel,label):
        self.app,self.panel=app,panel
        self.rows=[]
        self.events=queue.Queue()
        self.busy=False
        header=tk.Frame(panel,bg=PANEL)
        header.pack(fill="x")
        label(header,"Dolphin Anty",FG,14,True).pack(side="left")
        self.remove=tk.Button(header,text="Удалить токен",command=self.clear,bg=PANEL,fg=MUTED,
            activebackground=PANEL,activeforeground=RED,cursor="hand2",relief="flat",bd=0)
        self.remove.pack(side="right")
        label(panel,"API-токен",MUTED).pack(anchor="w",pady=(10,5))
        line=tk.Frame(panel,bg=PANEL)
        line.pack(fill="x")
        self.update=ttk.Button(line,text="Сохранить",style="Go.TButton",command=self.start)
        self.update.pack(side="right",padx=(8,0))
        self.key=ttk.Entry(line,show="●",exportselection=False,width=10)
        self.key.pack(side="left",fill="x",expand=True)
        self.key.bind("<Return>",lambda e:self.start())
        self.key.bind("<Control-KeyPress>",self.hotkey)
        self.key.bind("<Button-3>",self.paste)
        self.status=label(panel,"Введите токен для автоматической загрузки профилей.",MUTED,9)
        self.status.pack(anchor="w",pady=(8,0))
        tk.Frame(panel,bg=EDGE,height=1).pack(fill="x",pady=16)
        self.app.search.bind("<KeyRelease>",lambda e:self.render())
        self.app.search.bind("<<Paste>>",lambda e:panel.after_idle(self.render))
        self.owner=None
        self.verified=False

    def restore(self):
        saved = ""
        # 1) Простой текстовый файл dolphin.token рядом с программой
        if PLAIN_TOKEN_FILE.exists():
            try:
                saved = PLAIN_TOKEN_FILE.read_text(encoding="utf-8").strip()
                saved = re.sub(r"^Bearer\s+", "", saved, flags=re.I)
            except Exception:
                saved = ""
        # 2) Или зашифрованный dolphin.dpapi
        if not saved and TOKEN_FILE.exists():
            try:
                saved = protect(TOKEN_FILE.read_bytes(), True).decode("ascii").strip()
                saved = re.sub(r"^Bearer\s+", "", saved, flags=re.I)
            except Exception:
                self.status.configure(text="Введите токен заново для этой учётной записи.", fg=RED)
                return
        if not saved:
            return
        self.key.delete(0, "end")
        self.key.insert(0, saved)
        self.owner = fingerprint(saved)
        try:
            cache = json.loads(protect(cache_file().read_bytes(), True))
            if cache["owner"] == self.owner:
                self.rows = [{"id": str(p["id"]), "name": str(p["name"])} for p in cache["rows"]]
        except Exception:
            self.rows = []
        self.start()

    def hotkey(self,e):
        if e.keycode==86:
            return self.paste()
        if e.keycode==65:
            self.key.selection_range(0,"end")
            return "break"

    def paste(self,*_):
        if not self.busy and not self.app.active:
            try:
                text=self.key.clipboard_get().strip()
                if text:
                    self.key.delete(0,"end")
                    self.key.insert(0,text)
            except tk.TclError:
                self.status.configure(text="В буфере обмена нет текста.",fg=RED)
        return "break"

    def clear(self):
        if self.busy or self.app.active:return
        try:
            cache_file().unlink(missing_ok=True)
            TOKEN_FILE.unlink(missing_ok=True)
        except OSError:
            self.status.configure(text="Не удалось удалить токен.",fg=RED)
            return
        self.key.delete(0,"end")
        self.owner=None
        self.verified=False
        self.rows=[]
        self.render()
        self.status.configure(text="Токен удалён.",fg=MUTED)
        self.update.configure(text="Сохранить")

    def render(self):
        a=self.app
        q=a.search.get()
        a.profiles={str(x["id"])+" · "+x["name"]:x for x in self.rows if matches(x,q)}
        a.profile.configure(values=list(a.profiles))
        if a.profile.get() not in a.profiles:
            a.profile.set(next(iter(a.profiles)) if len(a.profiles)==1 else "")
        a.matches.configure(text=f"{len(a.profiles)} из {len(self.rows)}")
        a.refresh()

    def start(self):
        if self.busy or self.app.active:return
        token=re.sub(r"^Bearer\s+","",self.key.get().strip(),flags=re.I)
        if not token or not token.isascii() or any(c.isspace() for c in token):
            self.status.configure(text="Проверьте API-токен Dolphin.",fg=RED)
            return
        self.busy=True
        self.verified=False
        self.pending=token
        if fingerprint(token)!=self.owner:
            self.rows=[]
        self.remove.configure(state="disabled")
        self.update.configure(state="disabled",text="Загрузка…")
        self.key.configure(state="disabled")
        self.status.configure(text=f"Сохранено {len(self.rows)}  ·  Обновление…" if self.rows else "Запрашиваю список…",fg=MUTED)
        self.render()
        threading.Thread(target=self.worker,args=(token,),daemon=True).start()
        self.panel.after(80,self.poll)

    def worker(self,token):
        try:
            rows=load_all(token,lambda p,n:self.events.put(("progress",f"Страница {p}  ·  Загружено {n}")))
            self.events.put(("done",rows))
        except HTTPError as e:
            msg={401:"Проверьте токен.",403:"Проверьте доступ к профилям.",
                 404:"Уточните доступ к list-cursor у поддержки Dolphin.",
                 410:"Dolphin отключил этот метод API.",429:"Повторите позже."}
            self.events.put(("denied" if e.code in (401,403) else "error",f"Dolphin HTTP {e.code}  ·  "+msg.get(e.code,"Ошибка запроса.")))
        except RuntimeError as e:
            self.events.put(("error",str(e)))
        except Exception:
            self.events.put(("error","Проверьте подключение и формат ответа Dolphin."))

    def poll(self):
        while not self.events.empty():
            state,value=self.events.get()
            if state=="progress":
                self.status.configure(text=("Обновление  ·  " if self.rows else "")+value)
                continue
            self.busy=False
            token,self.pending=self.pending,None
            self.remove.configure(state="normal")
            self.key.configure(state="normal")
            self.update.configure(state="normal",text="Обновить")
            if state=="done":
                self.verified=True
                self.owner=fingerprint(token)
                self.rows=value
                self.render()
                try:
                    store_encrypted(TOKEN_FILE,token.encode("ascii"))
                except Exception:
                    self.status.configure(text="Профили загружены. Не удалось сохранить токен.",fg=RED)
                    return
                try:
                    data=json.dumps(dict(owner=self.owner,rows=value),ensure_ascii=False).encode("utf8")
                    store_encrypted(cache_file(),data)
                    self.status.configure(text=f"Токен сохранён  ·  Профилей сохранено {len(value)}",fg=MINT)
                except Exception:
                    self.status.configure(text="Токен сохранён. Не удалось сохранить список.",fg=RED)
            else:
                if state=="denied" and self.owner==fingerprint(token):
                    self.rows=[]
                    self.render()
                    try:
                        cache_file().unlink(missing_ok=True)
                    except OSError:
                        pass
                self.status.configure(text=value+("  ·  Данные из кэша" if self.rows else ""),fg=RED)
            return
        self.panel.after(80,self.poll)
