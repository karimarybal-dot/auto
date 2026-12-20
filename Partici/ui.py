"""Оформление главного окна и журнала."""
import tkinter as tk
from tkinter import ttk
from time import strftime

BG, PANEL, FIELD = "#08090b", "#121417", "#1b1e22"
EDGE, FG, MUTED = "#30343a", "#f4f6f7", "#a3acb7"
MINT, RED, AMBER = "#60edbd", "#ff808b", "#f8c679"


def build(a, root):
    root.title("ParticipantLab")
    root.configure(bg=BG)
    root.minsize(935, 590)
    root.geometry("1060x760")
    root.option_add("*Font", "{Segoe UI} 10")
    for k,v in dict(background=FIELD, foreground=FG, selectBackground="#29594e",
                    selectForeground=FG, relief="flat", borderWidth=0).items():
        root.option_add("*TCombobox*Listbox."+k,v)
    style = ttk.Style(root)
    style.theme_use("clam")
    for name in ("TCombobox","TEntry"):
        style.configure(name, fieldbackground=FIELD, background=FIELD, foreground=FG,
                        bordercolor=EDGE, lightcolor=FIELD, darkcolor=FIELD,
                        arrowcolor=MUTED, arrowsize=14, padding=8, insertcolor=FG,
                        selectbackground="#29594e", selectforeground=FG)
        style.map(name, fieldbackground=[("readonly",FIELD),("disabled",PANEL)],
                  background=[("active",EDGE),("readonly",FIELD)],
                  bordercolor=[("focus",MINT),("active","#525961")],
                  foreground=[("disabled",MUTED)])
    for name,base,hover in (("Go",MINT,"#84f6d1"),("Stop",RED,"#ff9da5")):
        key = name+".TButton"
        style.configure(key,font=("Segoe UI",11,"bold"), foreground=BG,
                        padding=10,relief="flat",borderwidth=0,background=base)
        style.map(key,background=[("disabled",EDGE),("pressed",base),("active",hover)],
                  foreground=[("disabled",MUTED)])
    style.configure("Vertical.TScrollbar",background=EDGE,troughcolor=PANEL,
                    bordercolor=PANEL,lightcolor=EDGE,darkcolor=EDGE,arrowcolor=MUTED,
                    arrowsize=11)
    style.map("Vertical.TScrollbar",background=[("active","#484e56")])
    style.configure("Horizontal.TProgressbar",background=MINT,troughcolor=EDGE,
                    borderwidth=0,bordercolor=EDGE,lightcolor=MINT,darkcolor=MINT)

    def label(parent,text,color=FG,size=10,bold=False):
        return tk.Label(parent,text=text,bg=parent["bg"],fg=color,bd=0,padx=0,pady=0,
                        font=("Segoe UI",size,"bold" if bold else "normal"))

    main = tk.Frame(root, bg=BG)
    main.pack(fill="both", expand=True)
    top = tk.Frame(main,bg=BG)
    top.pack(fill="x",padx=24,pady=(19,17))
    mark = tk.Canvas(top,width=36,height=36,bg=BG,highlightthickness=0)
    mark.pack(side="left",padx=(0,10))
    for x,h in ((5,10),(13,24),(21,16),(29,8)):
        mark.create_line(x,18-h/2,x,18+h/2,width=5,capstyle="round",fill=MINT)
    label(top,"ParticipantLab",FG,17,True).pack(side="left")
    a.status = label(top,"●   Готово к запуску",MINT)
    a.status.pack(side="right")
    body = tk.Frame(main,bg=BG)
    from directory import Directory
    def check_button(title,launch):
        b=tk.Button(top,text=title,bg=FIELD,fg=FG,activebackground=EDGE,activeforeground=MINT,
                    relief="flat",bd=0,padx=9,pady=6,cursor="hand2",command=lambda:a.verify(launch))
        b.pack(side="left",padx=(14,0))
        return b
    a.check=check_button("Проверить подключение",False)
    a.launch=check_button("Запустить и проверить",True)
    body.pack(fill="both",expand=True,padx=24,pady=(0,22))
    body.rowconfigure(0,weight=1)
    for col in (0,1):
        body.columnconfigure(col,weight=1,uniform="panel")
    def panel(col):
        f = tk.Frame(body,bg=PANEL,padx=20,pady=17,highlightthickness=1,
                     highlightbackground="#23262b")
        f.grid(row=0,column=col,sticky="nsew",padx=(0,8) if not col else (8,0))
        return f
    left,right = panel(0),panel(1)
    left.columnconfigure(0,weight=1,uniform="form")
    left.columnconfigure(1,weight=1,uniform="form")
    left.rowconfigure(12,weight=1)
    from forms import open_form
    label(left,"Проверка VK",FG,14,True).grid(row=0,column=0,sticky="w")
    tk.Button(left,text="Проверить анкету",bg=FIELD,fg=MINT,activebackground=EDGE,
        activeforeground=MINT,relief="flat",cursor="hand2",padx=10,pady=5,
        command=lambda:open_form(root)).grid(row=0,column=1,sticky="e")
    def field(row,col,title,values=None,editable=False,span=1):
        pos = dict(column=col,columnspan=span,sticky="ew",
                   padx=0 if span==2 else ((7,0) if col else (0,7)))
        caption = label(left,title,MUTED)
        caption.configure(anchor="w")
        caption.grid(row=row,pady=(11,5),**pos)
        if values is None:
            w = ttk.Entry(left,width=1)
        else:
            w = ttk.Combobox(left,values=values,width=1,height=10,
                             state="normal" if editable else "readonly")
            if values:
                w.current(0)
        w.grid(row=row+1,**pos)
        return w
    a.search=field(1,0,"Поиск по #тегу, названию или ID",span=2)
    a.matches=label(left,"0 из 0",MINT,9)
    a.matches.grid(row=1,column=1,sticky="e",pady=(11,5))
    a.profile=field(3,0,"Профиль",[],False,2)
    a.url=field(5,0,"Запись VK · https://vk.com/wall-123_456",span=2)
    a.api_key=field(7,0,"API-ключ (проверка номера)",span=2)
    a.api_key.configure(show="•")
    # DeepFace on/off
    label(left,"Оценка возраста по фото (DeepFace)",MUTED).grid(row=9,columnspan=2,sticky="w",pady=(14,4))
    df = tk.Frame(left, bg=PANEL)
    df.grid(row=10, columnspan=2, sticky="w")
    a.deepface_var = tk.StringVar(value="on")
    style_rb = dict(bg=PANEL, fg=FG, activebackground=PANEL, activeforeground=MINT,
                    selectcolor=FIELD, highlightthickness=0, font=("Segoe UI", 10))
    tk.Radiobutton(df, text="Включен — без возраста смотреть фото", variable=a.deepface_var,
                   value="on", **style_rb).pack(anchor="w")
    tk.Radiobutton(df, text="Выключен — без возраста пропускать", variable=a.deepface_var,
                   value="off", **style_rb).pack(anchor="w")
    # Скрытые заглушки для совместимости
    a.count = ttk.Combobox(left, values=["100"], state="disabled")
    a.count.set("100")
    a.clock = ttk.Entry(left)
    a.clock.insert(0, "00:00")
    a.minus = tk.Label(left)
    a.plus = tk.Label(left)
    label(left,"Текст сообщения (смайлики можно)",MUTED).grid(row=11,columnspan=2,sticky="w",pady=(12,4))
    msg_frame = tk.Frame(left, bg=FIELD, highlightbackground=EDGE, highlightthickness=1)
    msg_frame.grid(row=12, columnspan=2, sticky="nsew", pady=(0,4))
    left.rowconfigure(12, weight=1)
    a.message = tk.Text(msg_frame, height=5, width=1, wrap="word", bg=FIELD, fg=FG,
                        insertbackground=FG, relief="flat", bd=0, padx=10, pady=8,
                        font=("Segoe UI", 10))
    a.message.pack(fill="both", expand=True)
    label(left,"Все реакции · 25–59 лет",FG,11,True).grid(row=13,columnspan=2,sticky="w",pady=(10,3))
    note=label(left,"После всех проверок сообщение набирается «от руки» (не вставкой) и отправляется. DeepFace — по радиокнопке выше.",MUTED,10)
    note.configure(justify="left",wraplength=380)
    note.grid(row=14,columnspan=2,sticky="nw")
    a.button = ttk.Button(left,text="▶   Старт",style="Go.TButton",command=a.toggle,cursor="hand2")
    a.button.grid(row=15,columnspan=2,sticky="ew",pady=(16,0))

    a.directory=Directory(a,right,label)
    a.info = label(right,"",MUTED)
    a.info.pack(anchor="w",pady=(0,8))
    # Невидимая заглушка meter (app.py может обращаться)
    a.meter = tk.Frame(right, height=0, bg=PANEL)
    tk.Frame(right,bg=EDGE,height=1).pack(fill="x",pady=(0,16))
    bar = tk.Frame(right,bg=PANEL)
    bar.pack(fill="x",pady=(0,12))
    label(bar,"Журнал событий",FG,13,True).pack(side="left")
    clear = label(bar,"Очистить",MUTED)
    clear.configure(cursor="hand2")
    clear.pack(side="right")
    clear.bind("<Enter>",lambda e:clear.configure(fg=MINT))
    clear.bind("<Leave>",lambda e:clear.configure(fg=MUTED))
    def erase(event):
        a.output.configure(state="normal")
        a.output.delete("1.0","end")
        a.output.configure(state="disabled")
    clear.bind("<Button-1>",erase)
    log = tk.Frame(right,bg=BG)
    log.pack(fill="both",expand=True)
    scroll = ttk.Scrollbar(log)
    scroll.pack(side="right",fill="y")
    a.output = tk.Text(log,width=1,height=1,bg=BG,fg=FG,bd=0,highlightthickness=0,
                       padx=12,pady=10,wrap="word",spacing1=4,spacing3=5,state="disabled",
                       yscrollcommand=scroll.set,selectbackground="#29594e")
    a.output.pack(fill="both",expand=True)
    scroll.configure(command=a.output.yview)
    for tag,color in (("time","#8b95a2"),("ok",MINT),("warn",AMBER),("error",RED)):
        a.output.tag_configure(tag,foreground=color)
    a.output.tag_configure("time",font=("Consolas",10))
    append(a,"Откройте сеанс VK в Dolphin. Вставьте ссылку на запись и нажмите «Старт». Результаты видны только в этом окне.")
    a.hint = label(right,"До следующей анкеты   00:00",MUTED,10)
    a.hint.pack(anchor="w",pady=(12,0))
    root.update_idletasks()
    root.minsize(935,max(590,left.winfo_reqheight()+150))
    # Тёмная системная рамка на поддерживаемых версиях Windows.
    if root.tk.call("tk","windowingsystem") == "win32":
        import ctypes as c
        flag = c.c_int(1)
        hwnd = c.windll.user32.GetParent(root.winfo_id())
        c.windll.dwmapi.DwmSetWindowAttribute(hwnd,20,c.byref(flag),4)


def append(a,line):
    tag = "normal"
    if line.startswith(("Ошибка","Лимит исчерпан")):
        tag = "error"
    elif line.startswith(("Пропуск","Остановлено","Ожидание")):
        tag = "warn"
    elif line.startswith(("Завершено","Демо · имитация","Подходит","Приложение","Нажата")):
        tag = "ok"
    a.output.configure(state="normal")
    a.output.insert("end",strftime("%H:%M:%S  "),"time")
    a.output.insert("end",line+"\n",tag)
    a.output.see("end")
    a.output.configure(state="disabled")

def clock_seconds(text):
    import re
    match=re.fullmatch(r"([0-9]{2}):([0-5][0-9])",text.strip())
    if not match:
        raise ValueError("Введите интервал в формате ММ:СС, например 01:15")
    return int(match[1])*60+int(match[2])
