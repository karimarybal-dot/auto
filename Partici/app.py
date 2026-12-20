import ui
import logging
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from core import ROOT, Limits, Cancelled
from live import run, post_url
from dolphin import probe

class App:
    def __init__(self, root):
        self.root = root
        self.profiles = {}
        self.limits = Limits()
        self.events = queue.Queue()
        self.stop = threading.Event()
        self.active = self.closing = False
        ui.build(self,root)
        d=self.directory
        self.controls=(self.check,self.launch,self.profile,self.search,self.url,self.api_key,d.key,d.update,d.remove)
        self.profile.bind("<<ComboboxSelected>>",self.refresh)
        self.profile.bind("<KeyRelease>",self.refresh)
        self.profile.configure(postcommand=lambda: root.after_idle(self.paint))
        root.after(30000,self.tick)
        self.refresh()
        root.protocol("WM_DELETE_WINDOW",self.close)
        root.after(100,self.poll)
        self.directory.restore()

    def pid(self,p):
        return str(p["id"])

    def selected(self):
        val = self.profile.get().strip()
        return self.profiles.get(val) or next((p for p in self.profiles.values() if str(p["id"])==val),None)

    def paint(self):
        # Стандартный выпадающий список Tk 8.6 содержит Listbox.
        try:
            t = self.root.tk
            pop = t.call("ttk::combobox::PopdownWindow",str(self.profile))
            lb = str(pop)+".f.l"
            for i,(name,p) in enumerate(self.profiles.items()):
                pid = self.pid(p)
                color = ui.MUTED if pid in self.limits.data else ui.FG
                t.call(lb,"itemconfigure",i,"-foreground",color)
        except tk.TclError:
            pass

    def tick(self):
        self.refresh()
        self.root.after(30000,self.tick)

    def refresh(self,*_):
        p = self.selected()
        if not p:
            if not self.active:
                self.button.configure(state="disabled")
            self.info.configure(text="Выберите профиль из списка")
            return
        pid = self.pid(p)
        label = "Обработан" if pid in self.limits.data else "Готов"
        self.info.configure(text=label)
        self.profile.configure(foreground=ui.MUTED if pid in self.limits.data else ui.FG)
        if not self.active:
            self.button.configure(state="disabled" if not self.directory.verified else "normal")

    def log(self,line):
        logging.info(line)
        self.events.put(line)

    def toggle(self):
        if self.active:
            self.stop.set()
            self.status.configure(text="●   Остановка",fg=ui.AMBER)
            self.button.configure(text="Остановка…",state="disabled")
            return
        try:
            p = self.selected()
            if not p:
                raise ValueError("Неизвестный профиль")
            count=100
            delay=0
            use_df = (getattr(self, "deepface_var", None) and self.deepface_var.get() == "on")
            msg = ""
            if getattr(self, "message", None) is not None:
                msg = self.message.get("1.0", "end-1c")
            args=(post_url(self.url.get()),str(p["id"]),count,delay,self.limits,self.stop,self.events.put,self.events.put,self.api_key.get(), use_df, msg)
        except ValueError as exc:
            messagebox.showerror("Ввод",str(exc))
            return
        self.begin(run,args)

    def verify(self,launch):
        if self.active:return
        p=self.selected()
        if not p or not self.directory.verified:
            self.log("Выберите профиль после обновления списка Dolphin")
            return
        self.begin(probe,(str(p["id"]),launch,self.stop,self.log))

    def begin(self,action,args):
        self.active = True
        self.stop.clear()
        self.button.configure(text="■   Стоп",style="Stop.TButton")
        self.status.configure(text="●   Выполняется",fg=ui.MINT)
        for w in self.controls:
            w.configure(state="disabled")
        threading.Thread(target=self.worker,args=(action,*args),daemon=True).start()

    def worker(self,action,*args):
        try:
            action(*args)
            self.log("Завершено")
        except Cancelled:
            self.log("Остановлено")
        except (ValueError,RuntimeError) as exc:
            self.log("Ошибка · "+str(exc)[:200])
        except Exception as exc:
            self.log(f"Ошибка · {type(exc).__name__}: {str(exc)[:400]}")
        finally:
            self.events.put(None)

    def close(self):
        self.closing = True
        self.stop.set()
        if not self.active:
            self.root.destroy()

    def poll(self):
        while not self.events.empty():
            line = self.events.get()
            if isinstance(line,int):
                self.hint.configure(text=f"До следующей анкеты   {line//60:02d}:{line%60:02d}",fg=ui.MINT)
                continue
            if line is None:
                self.hint.configure(text="До следующей анкеты   00:00",fg=ui.MUTED)
                self.active = False
                if self.closing:
                    self.root.destroy()
                    return
                self.button.configure(text="▶   Старт",state="normal",style="Go.TButton")
                self.status.configure(text="●   Готово к запуску",fg=ui.MINT)
                for w in self.controls:
                    w.configure(state="readonly" if w is self.profile else "normal")
                self.refresh()
            else:
                ui.append(self,line)
                self.refresh()
        self.root.after(100,self.poll)

if __name__ == "__main__":
    logging.basicConfig(filename=ROOT/"lite.log",level=logging.INFO,encoding="utf-8",
                        format="%(asctime)s %(message)s")
    root = tk.Tk()
    try:
        App(root)
    except Exception as e:
        messagebox.showerror("Ошибка запуска",str(e))
        root.destroy()
    else:
        root.mainloop()
