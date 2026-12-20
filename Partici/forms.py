import threading,queue
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog
from filters import evaluate,age_of
from photo import analyze
from ui import FG,FIELD,PANEL,MUTED,MINT,RED,AMBER,BG

def open_form(root):
    w=tk.Toplevel(root,bg=BG)
    w.title("Проверка анкеты")
    w.transient(root)
    w.grab_set()
    box=tk.Frame(w,bg=PANEL,padx=22,pady=16)
    box.pack(padx=12,pady=12,fill="both",expand=True)
    box.columnconfigure((0,1),weight=1,uniform="form")
    def label(text,color=MUTED,size=10):
        return tk.Label(box,bg=PANEL,fg=color,text=text,font=("Segoe UI",size),anchor="w",justify="left")
    label("Локальная анкета",FG,15).grid(row=0,columnspan=2,sticky="w")
    fields={}
    def field(name,title,row,col,values=None,span=1):
        pos=dict(column=col,columnspan=span,sticky="ew",padx=(0,8) if not col else (8,0))
        label(title).grid(row=row,pady=(8,3),**pos)
        entry=ttk.Combobox(box,width=24,values=values,state="readonly") if values else ttk.Entry(box,width=24)
        if values:entry.current(0)
        entry.grid(row=row+1,**pos)
        fields[name]=entry
    field("sex","Пол в анкете",1,0,["Не указан","Женский","Мужской"])
    field("family","Семейное положение",1,1,["Не указано","Не замужем","Замужем","Другое"])
    field("age","Возраст",3,0)
    field("birth","Или дата рождения · ГГГГ-ММ-ДД",3,1)
    field("country","Страна",5,0)
    field("city","Город",5,1)
    field("job","Занятие или статус",7,0,span=2)
    photo=tk.StringVar()
    caption=label("Без фотографии")
    caption.grid(row=9,column=1,sticky="w")
    def choose():
        path=filedialog.askopenfilename(parent=w,filetypes=[("Фото","*.jpg *.jpeg *.png *.webp")])
        if path:
            photo.set(path)
            caption.configure(text=Path(path).name[:25])
            pick.configure(text="Убрать фото",command=remove)
            reset()
    def remove():
        photo.set("")
        caption.configure(text="Без фотографии")
        pick.configure(text="Выбрать фото",command=choose)
        reset()
    pick=tk.Button(box,bg=FIELD,fg=MINT,activebackground=BG,activeforeground=MINT,
        text="Выбрать фото",command=choose,relief="flat",cursor="hand2")
    pick.grid(row=9,column=0,sticky="ew",padx=(0,10),pady=12)
    label("Фото обрабатывается локально. Модель уже включена в приложение.\nОценка возраста приблизительна и не подтверждает дату рождения.",MUTED,9).grid(row=10,columnspan=2,sticky="w")
    result=label("Заполните анкету и нажмите «Проверить».",FG)
    result.configure(wraplength=480,height=6)
    result.grid(row=11,columnspan=2,sticky="ew")
    def reset(*_):result.configure(text="Параметры изменены. Повторите проверку.",fg=MUTED)
    for widget in fields.values():
        widget.bind("<<ComboboxSelected>>",reset)
        widget.bind("<KeyRelease>",reset)
    events=queue.Queue()
    def worker(path):
        try:events.put(analyze(path))
        except (ValueError,RuntimeError) as e:events.put({"error":str(e)})
        except Exception:events.put({"error":"Ошибка чтения снимка или модели."})
    def values():return {k:v.get().strip() for k,v in fields.items()}
    def show(p,estimate=None):
        status,details=evaluate(p,estimate)
        result.configure(text=status+"\n"+details,fg={"Подходит":MINT,"Не подходит":RED}.get(status,AMBER))
    def poll(p):
        try:estimate=events.get_nowait()
        except queue.Empty:
            w.after(120,lambda:poll(p))
            return
        start.configure(state="normal")
        pick.configure(state="normal")
        if p==values():show(p,estimate)
        else:reset()
    def check():
        p=values()
        try:
            if p["birth"] and p["age"]:raise ValueError("Заполните только возраст или только дату рождения.")
            age_of(p)
        except ValueError as exc:
            result.configure(text=str(exc),fg=RED)
            return
        if not photo.get():
            show(p)
            return
        start.configure(state="disabled")
        pick.configure(state="disabled")
        result.configure(text="Подготовка модели и обработка фотографии…",fg=MINT)
        threading.Thread(target=worker,args=(photo.get(),),daemon=True).start()
        w.after(120,lambda:poll(p))
    start=ttk.Button(box,text="Проверить",command=check,style="Go.TButton")
    start.grid(row=12,columnspan=2,sticky="ew")
    return w
