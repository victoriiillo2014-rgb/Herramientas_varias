from __future__ import annotations
import json, os, shutil, subprocess, sys, time, tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
from core import CATEGORIES, RESOURCE_EXTENSIONS, atomic_json, export_project, import_project_zip, make_step, new_project, normalize_project, read_json, safe_name, validate_project
from recorder import InputRecorder, foreground_snapshot, window_snapshot_at, inspect_element_at, event_matches_click
from window_host import EmbeddedApplicationHost
from runtime_check import run_runtime_check

APP_NAME = "Generador de tutoriales"
APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
CONFIG_PATH = APP_DIR / "Configuracion" / "ajustes.json"
DEFAULT_PROJECTS, DEFAULT_TESTS, DEFAULT_BACKUPS = APP_DIR/"Proyectos", APP_DIR/"Carpeta de pruebas", APP_DIR/"Copias de seguridad"

def ensure_dirs(*folders):
    for folder in folders:
        Path(folder).mkdir(parents=True, exist_ok=True)
    (APP_DIR/"Diseños").mkdir(exist_ok=True)
    (APP_DIR/"Modelos_Prompts").mkdir(exist_ok=True)
    for category in CATEGORIES:
        (Path(folders[1])/category).mkdir(parents=True, exist_ok=True)

class HighlightOverlay:
    def __init__(self, master):
        self.window=tk.Toplevel(master); self.window.withdraw(); self.window.overrideredirect(True)
        self.window.attributes("-topmost", True); self.window.configure(bg="#ff00ff")
        try: self.window.attributes("-transparentcolor","#ff00ff")
        except tk.TclError: pass
        self.canvas=tk.Canvas(self.window,bg="#ff00ff",highlightthickness=0,bd=0); self.canvas.pack(fill="both",expand=True)
        self.window.geometry(f"{self.window.winfo_screenwidth()}x{self.window.winfo_screenheight()}+0+0")
        self.window.update_idletasks()
        if os.name=="nt":
            try:
                import win32con,win32gui
                hwnd=self.window.winfo_id(); ex=win32gui.GetWindowLong(hwnd,win32con.GWL_EXSTYLE)
                ex|=win32con.WS_EX_LAYERED|win32con.WS_EX_TRANSPARENT|win32con.WS_EX_TOOLWINDOW|win32con.WS_EX_NOACTIVATE
                win32gui.SetWindowLong(hwnd,win32con.GWL_EXSTYLE,ex)
            except Exception: pass
    def show(self, rect=None, dim=False, shape="rectangle", arrow_start=None):
        self.canvas.delete("all"); sw=self.window.winfo_screenwidth(); sh=self.window.winfo_screenheight()
        if dim: self.canvas.create_rectangle(0,0,sw,sh,fill="#111827",stipple="gray50",outline="")
        if rect:
            l,t,r,b=rect
            if r>l and b>t:
                fn=self.canvas.create_oval if shape=="circle" else self.canvas.create_rectangle
                fn(l-7,t-7,r+7,b+7,outline="#ffca55",width=5)
                if arrow_start:
                    self.canvas.create_line(arrow_start[0],arrow_start[1],(l+r)//2,(t+b)//2,fill="#ffca55",width=4,arrow="last",arrowshape=(14,18,7))
        self.window.deiconify(); self.window.lift()
    def close(self):
        try:self.window.destroy()
        except tk.TclError:pass

class PreviewPlacement:
    """Previsualización de la aplicación con el contenido real del paso que se está editando."""
    def __init__(self, master, style, on_apply, step):
        self.style=style; self.on_apply=on_apply; self.step=step or {}; self.drag=None
        self.win=tk.Toplevel(master); self.win.title("Vista previa · Colocar mensaje")
        self.win.geometry("1040x690"); self.win.minsize(820,560); self.win.configure(bg="#0d192c")
        ttk.Label(self.win,text="PREVISUALIZACIÓN DE COLOCACIÓN",font=("Segoe UI",13,"bold")).pack(anchor="w",padx=16,pady=(14,4))
        ttk.Label(self.win,text="Esta simulación usa el contenido real del paso. Arrastra la tarjeta y aplica la posición cuando no tape los controles.").pack(anchor="w",padx=16,pady=(0,10))
        self.canvas=tk.Canvas(self.win,bg="#26364b",highlightthickness=0)
        self.canvas.pack(fill="both",expand=True,padx=16,pady=8)
        self.canvas.bind("<Configure>",self.draw)
        self.card=None
        self.canvas.bind("<ButtonPress-1>",self.start_drag)
        self.canvas.bind("<B1-Motion>",self.drag_move)
        row=ttk.Frame(self.win,padding=12);row.pack(fill="x")
        ttk.Button(row,text="Cancelar",command=self.win.destroy).pack(side="right",padx=5)
        ttk.Button(row,text="Aplicar posición",command=self.apply).pack(side="right",padx=5)
        self.draw()
    def draw(self,event=None):
        self.canvas.delete("all")
        w=max(1,self.canvas.winfo_width());h=max(1,self.canvas.winfo_height())
        self.canvas.create_rectangle(12,12,w-12,h-12,fill="#e8edf4",outline="#91a5bd",width=2)
        self.canvas.create_rectangle(12,12,w-12,48,fill="#d4deea",outline="")
        self.canvas.create_text(28,30,text="Aplicación · Ventana de ejemplo",anchor="w",fill="#24364d",font=("Segoe UI",10,"bold"))
        self.canvas.create_rectangle(34,75,w-34,h-45,fill="#f7f9fc",outline="#c4cfdd")
        self.canvas.create_text(52,96,text="Área de trabajo de la aplicación",anchor="w",fill="#52647a",font=("Segoe UI",11))
        for i,label in enumerate(("PERSONA / BASE","ROPA","PEINADO","UÑAS","GENERAR")):
            x=55+(i%3)*150;y=145+(i//3)*76
            self.canvas.create_rectangle(x,y,x+125,y+42,fill="#e1e9f2",outline="#aebed0")
            self.canvas.create_text(x+62,y+21,text=label,fill="#30465e",font=("Segoe UI",8,"bold"))
        cw,ch=w-68,h-90
        px=float(self.style.get("x",.72));py=float(self.style.get("y",.18))
        card_w=min(max(250,int(self.style.get("width",420))),max(250,cw-24))
        card_h=min(max(150,int(self.style.get("height",250))),max(150,ch-24))
        x=34+int(px*max(0,cw-card_w));y=75+int(py*max(0,ch-card_h))
        self.card=(x,y,x+card_w,y+card_h)
        self.canvas.create_rectangle(*self.card,fill="#14243d",outline="#73d9ff",width=3,tags=("card",))
        font_size=max(8,min(28,int(self.style.get("font_size",11))))
        title=str(self.step.get("title") or "Paso del tutorial")
        message=str(self.step.get("message") or "Aquí aparecerá el mensaje que verá el usuario.")
        action=str(self.step.get("action") or "Sigue las indicaciones.")
        self.canvas.create_text(x+16,y+16,text="VICKIA · TUTORIAL",anchor="nw",fill="#73d9ff",font=("Segoe UI",9,"bold"),tags=("card",))
        self.canvas.create_text(x+16,y+43,text=title,anchor="nw",width=card_w-32,fill="#ffffff",font=("Segoe UI",max(10,font_size+2),"bold"),tags=("card",))
        self.canvas.create_text(x+16,y+76,text=message,anchor="nw",width=card_w-32,fill="#f0f5fb",font=("Segoe UI",font_size),tags=("card",))
        footer_y=max(y+card_h-48,y+112)
        self.canvas.create_text(x+16,footer_y,text="Acción: "+action,anchor="nw",width=card_w-32,fill="#a9bfdc",font=("Segoe UI",max(8,font_size-2)),tags=("card",))
        self.canvas.create_text(x+16,y+card_h-16,text="Anterior                                      Siguiente",anchor="sw",fill="#a9bfdc",font=("Segoe UI",9),tags=("card",))
    def start_drag(self,event):
        if self.card and self.card[0]<=event.x<=self.card[2] and self.card[1]<=event.y<=self.card[3]:
            self.drag=(event.x-self.card[0],event.y-self.card[1])
    def drag_move(self,event):
        if not self.drag:return
        w=max(1,self.canvas.winfo_width());h=max(1,self.canvas.winfo_height())
        cw,ch=w-68,h-90;card_w=self.card[2]-self.card[0];card_h=self.card[3]-self.card[1]
        x=max(34,min(34+cw-card_w,event.x-self.drag[0]));y=max(75,min(75+ch-card_h,event.y-self.drag[1]))
        self.style["x"]=round((x-34)/max(1,cw-card_w),4);self.style["y"]=round((y-75)/max(1,ch-card_h),4)
        self.draw()
    def apply(self):
        self.style["position"]="libre";self.on_apply(self.style);self.win.destroy()


class GuideWindow:
    def __init__(self, master, project):
        self.master,self.project=master,project; self.steps=project.get("steps",[]); self.index=0; self.listener=None; self.drag=None; self.timeout_job=None
        self.overlay=HighlightOverlay(master)
        self.window=tk.Toplevel(master); self.window.title("Tutorial guiado"); self.window.attributes("-topmost",True); self.window.configure(bg="#14243d")
        self.window.protocol("WM_DELETE_WINDOW",self.close)
        self.header=tk.Frame(self.window,bg="#102039",padx=12,pady=8); self.header.pack(fill="x")
        tk.Label(self.header,text="VICKIA · TUTORIAL",bg="#102039",fg="#73d9ff",font=("Segoe UI",9,"bold")).pack(side="left")
        tk.Button(self.header,text="×",command=self.close,bg="#102039",fg="white",relief="flat").pack(side="right")
        self.heading=tk.Label(self.window,bg="#14243d",fg="white",font=("Segoe UI",15,"bold"),justify="left",wraplength=390)
        self.heading.pack(anchor="w",padx=18,pady=(14,6))
        self.message=tk.Label(self.window,bg="#14243d",fg="#e7eef9",font=("Segoe UI",11),justify="left",wraplength=390)
        self.message.pack(fill="both",expand=True,anchor="w",padx=18)
        self.action=tk.Label(self.window,bg="#14243d",fg="#a9bfdc",font=("Segoe UI",9),justify="left",wraplength=390)
        self.action.pack(anchor="w",padx=18,pady=10)
        row=tk.Frame(self.window,bg="#14243d",padx=14,pady=12);row.pack(fill="x")
        self.back_btn=ttk.Button(row,text="Anterior",command=self.back);self.back_btn.pack(side="left")
        self.next_btn=ttk.Button(row,text="Siguiente",command=self.next);self.next_btn.pack(side="right")
        for w in (self.header,self.heading): w.bind("<ButtonPress-1>",self.drag_start);w.bind("<B1-Motion>",self.drag_move)
        self.render()
    def drag_start(self,e): self.drag=(e.x_root,e.y_root,self.window.winfo_x(),self.window.winfo_y())
    def drag_move(self,e):
        if self.drag:
            sx,sy,wx,wy=self.drag;self.window.geometry(f"+{wx+e.x_root-sx}+{wy+e.y_root-sy}")
    def stop_listener(self):
        if self.listener:
            try:self.listener.stop()
            except Exception:pass
            self.listener=None
    def render(self):
        self.stop_listener()
        if self.timeout_job:
            try:self.master.after_cancel(self.timeout_job)
            except Exception:pass
            self.timeout_job=None
        if not self.steps:self.close();return
        step=self.steps[self.index];style=step.get("style",{})
        width=max(300,min(900,int(style.get("width",420))));height=max(180,min(700,int(style.get("height",250))))
        self.window.geometry(f"{width}x{height}")
        self.heading.configure(text=f"{self.index+1}/{len(self.steps)} · {step.get('title','Paso')}")
        self.message.configure(text=step.get("message",""),wraplength=width-40,font=("Segoe UI",max(8,min(28,int(style.get("font_size",11))))))
        self.action.configure(text="Acción: "+(step.get("action") or "Sigue las indicaciones"))
        self.back_btn.configure(state="normal" if self.index else "disabled")
        self.next_btn.configure(text="Finalizar" if self.index==len(self.steps)-1 else "Siguiente")
        screen_w,screen_h=self.window.winfo_screenwidth(),self.window.winfo_screenheight()
        anchor=None
        event_id=step.get("condition",{}).get("event_id")
        anchor_event=next((e for e in step.get("events",[]) if e.get("id")==event_id),None)
        if anchor_event: anchor=(anchor_event.get("window") or {}).get("rect")
        pos=style.get("position","derecha")
        if anchor and len(anchor)==4:
            left,top,right,bottom=anchor
            if pos=="izquierda": x,y=left-width-14,top+35
            elif pos=="arriba": x,y=left+(right-left-width)//2,top-height-14
            elif pos=="abajo": x,y=left+(right-left-width)//2,bottom+14
            elif pos=="centro": x,y=left+(right-left-width)//2,top+(bottom-top-height)//2
            elif pos=="libre": x,y=left+int(float(style.get("x",.72))*max(0,right-left-width)),top+int(float(style.get("y",.18))*max(0,bottom-top-height))
            else:
                x,y=right+14,top+35
                if x+width>screen_w: x=left-width-14
        else:
            if pos=="izquierda": x,y=20,int(screen_h*.18)
            elif pos=="arriba": x,y=(screen_w-width)//2,20
            elif pos=="abajo": x,y=(screen_w-width)//2,screen_h-height-20
            elif pos=="centro": x,y=(screen_w-width)//2,(screen_h-height)//2
            elif pos=="libre": x,y=int(float(style.get("x",.72))*max(0,screen_w-width)),int(float(style.get("y",.18))*max(0,screen_h-height))
            else: x,y=screen_w-width-20,int(screen_h*.18)
        x=max(0,min(screen_w-width,x));y=max(0,min(screen_h-height,y))
        self.master.after(40,lambda:self.window.geometry(f"+{x}+{y}"))
        rect=None;cond=step.get("condition",{});eid=cond.get("event_id")
        event=next((e for e in step.get("events",[]) if e.get("id")==eid),None)
        if event and event.get("type")=="click":
            rect=(event.get("element") or {}).get("rect")
            if not rect and event.get("x") is not None: rect=(event["x"]-18,event["y"]-18,event["x"]+18,event["y"]+18)
        self.overlay.show(rect,bool(style.get("dim_background")),style.get("highlight","rectangle"),(x+width//2,y+height//2) if style.get("arrow") and rect else None)
        self.window.lift()
        branch_event_ids=[]
        for branch in step.get("branches",[]):
            when=str(branch.get("when","")).strip()
            candidate=str(branch.get("event_id") or (when[6:] if when.startswith("event:") else ""))
            if candidate:branch_event_ids.append(candidate)
        trigger_events=[e for e in step.get("events",[]) if e.get("type")=="click" and
                        ((cond.get("type")=="recorded_event" and e.get("id")==eid) or e.get("id") in branch_event_ids)]
        if trigger_events and step.get("advance") == "al detectar acción":
            try:
                from pynput import mouse
                def click(px,py,button,pressed):
                    if not pressed:return
                    actual=inspect_element_at(px,py)
                    current=window_snapshot_at(px,py,actual)
                    for candidate in trigger_events:
                        if not event_matches_click(candidate,px,py,current,actual):
                            continue
                        self.master.after(0,lambda selected=candidate["id"]:self.advance("event",selected))
                        break
                self.listener=mouse.Listener(on_click=click);self.listener.start()
            except Exception: self.listener=None
        try:timeout=max(0,int(cond.get("timeout_seconds",0) or 0))
        except (TypeError,ValueError):timeout=0
        if timeout and cond.get("timeout_action","avanzar") == "avanzar" and step.get("advance") == "al detectar acción":
            self.timeout_job=self.master.after(timeout*1000,lambda:self.advance("timeout"))
    def back(self): self.index=max(0,self.index-1);self.render()
    def next(self): self.advance("manual")
    def advance(self,trigger="manual",event_id=None):
        if not self.steps:return
        step=self.steps[self.index]
        branches=step.get("branches",[])
        chosen=None;fallback=None
        for branch in branches:
            when=str(branch.get("when","")).strip().lower()
            if when=="default" or branch.get("default") is True:fallback=branch
            elif when==trigger or (trigger=="event" and (when==f"event:{event_id}" or branch.get("event_id")==event_id)):
                chosen=branch;break
        destination=(chosen or fallback or {}).get("next_step","")
        if not destination:destination=step.get("next_step","")
        if not destination:
            if self.index>=len(self.steps)-1:self.close();return
            self.index+=1;self.render();return
        if str(destination).strip().lower() in {"fin","end"}:self.close();return
        target=next((i for i,item in enumerate(self.steps) if item.get("id")==destination),None)
        if target is None:
            messagebox.showwarning("Tutorial","El destino configurado ya no existe. Se continuará con el paso siguiente.")
            if self.index>=len(self.steps)-1:self.close();return
            target=self.index+1
        self.index=target;self.render()
    def close(self):
        self.stop_listener()
        if self.timeout_job:
            try:self.master.after_cancel(self.timeout_job)
            except Exception:pass
            self.timeout_job=None
        self.overlay.close()
        try:self.window.destroy()
        except tk.TclError:pass

class TutorialGenerator:
    def __init__(self,root):
        self.root=root;root.title(APP_NAME);root.geometry("1600x900");root.minsize(1280,760);root.configure(bg="#0d192c")
        self.config=read_json(CONFIG_PATH,{}) or {}
        self.projects_dir=Path(self.config.get("projects_dir",DEFAULT_PROJECTS)).expanduser()
        self.tests_dir=Path(self.config.get("tests_dir",DEFAULT_TESTS)).expanduser()
        self.backups_dir=Path(self.config.get("backups_dir",DEFAULT_BACKUPS)).expanduser()
        self.target_exe=self.config.get("target_exe","");self.project=None;self.project_path=None;self.selected_step=None;self.recorder=None
        self.embedded_host=None;self.app_path_var=tk.StringVar(value=self.target_exe);self._attach_attempts=0
        self.build_ui();ensure_dirs(self.projects_dir,self.tests_dir,self.backups_dir);self.status_text("Listo. Crea un tutorial o abre uno existente.")
    def build_ui(self):
        s=ttk.Style()
        try:s.theme_use("clam")
        except tk.TclError:pass
        s.configure("TFrame",background="#0d192c");s.configure("Panel.TFrame",background="#172944")
        s.configure("TLabel",background="#0d192c",foreground="#eaf2ff",font=("Segoe UI",10))
        s.configure("Panel.TLabel",background="#172944",foreground="#eaf2ff")
        s.configure("Title.TLabel",font=("Segoe UI",23,"bold"),foreground="white")
        s.configure("TButton",font=("Segoe UI",9),padding=7);s.configure("Accent.TButton",font=("Segoe UI",9,"bold"),padding=9)
        s.configure("Treeview",rowheight=27,font=("Segoe UI",9));s.configure("Treeview.Heading",font=("Segoe UI",9,"bold"))
        outer=ttk.Frame(self.root,padding=18);outer.pack(fill="both",expand=True)
        head=ttk.Frame(outer);head.pack(fill="x",pady=(0,12))
        ttk.Label(head,text=APP_NAME,style="Title.TLabel").pack(side="left")
        ttk.Label(head,text="Estudio visual · Carga la aplicación que quieras documentar").pack(side="left",padx=18,pady=(9,0))
        bar=ttk.Frame(outer);bar.pack(fill="x",pady=(0,12))
        for label,cmd,accent in [("Nuevo tutorial",self.new,1),("Abrir proyecto…",self.open_project,0),("Importar ZIP…",self.import_zip,0),("Guardar",self.save,0),("Probar como usuario",self.test,1)]:
            ttk.Button(bar,text=label,command=cmd,style="Accent.TButton" if accent else "TButton").pack(side="left",padx=(0,7))
        ttk.Button(bar,text="Preparar entrega ZIP",command=self.export).pack(side="right",padx=(7,0))
        ttk.Button(bar,text="Ajustes",command=self.settings).pack(side="right",padx=7)
        workspace=ttk.Panedwindow(outer,orient="horizontal");workspace.pack(fill="both",expand=True)
        app_panel=ttk.Frame(workspace,style="Panel.TFrame",padding=10)
        body=ttk.Frame(workspace)
        workspace.add(app_panel,weight=5);workspace.add(body,weight=6)
        ttk.Label(app_panel,text="APLICACIÓN DE TRABAJO",style="Panel.TLabel",font=("Segoe UI",10,"bold")).pack(anchor="w",pady=(0,7))
        app_tools=ttk.Frame(app_panel,style="Panel.TFrame");app_tools.pack(fill="x",pady=(0,7))
        ttk.Entry(app_tools,textvariable=self.app_path_var,state="readonly").pack(side="left",fill="x",expand=True)
        ttk.Button(app_tools,text="Elegir…",command=self.choose_application).pack(side="left",padx=(5,0))
        ttk.Button(app_tools,text="Abrir dentro",command=self.load_application).pack(side="left",padx=(5,0))
        ttk.Button(app_tools,text="Cerrar",command=self.close_embedded_application).pack(side="left",padx=(5,0))
        self.host_container=tk.Frame(app_panel,bg="#081321",bd=1,relief="sunken",highlightthickness=1,highlightbackground="#35506e")
        self.host_container.pack(fill="both",expand=True)
        self.host_status=ttk.Label(app_panel,text="Elige una aplicación .exe para cargarla aquí.",style="Panel.TLabel")
        self.host_status.pack(anchor="w",pady=(7,0))
        ttk.Label(app_panel,text="Puedes ajustar el espacio arrastrando el separador central.",style="Panel.TLabel").pack(anchor="w",pady=(3,0))
        left=ttk.Frame(body,style="Panel.TFrame",padding=12,width=285);left.pack(side="left",fill="y",padx=(0,12));left.pack_propagate(False)
        ttk.Label(left,text="SECUENCIA DEL TUTORIAL",style="Panel.TLabel",font=("Segoe UI",10,"bold")).pack(anchor="w")
        self.steps_list=tk.Listbox(left,bg="#102039",fg="#edf4ff",selectbackground="#176b91",activestyle="none",borderwidth=0,font=("Segoe UI",10))
        self.steps_list.pack(fill="both",expand=True,pady=10);self.steps_list.bind("<<ListboxSelect>>",self.select_step)
        row=ttk.Frame(left,style="Panel.TFrame");row.pack(fill="x")
        ttk.Button(row,text="+ Paso",command=self.add_step).pack(side="left",fill="x",expand=True)
        ttk.Button(row,text="Eliminar",command=self.delete_step).pack(side="left",fill="x",expand=True,padx=3)
        ttk.Button(row,text="↑",width=3,command=lambda:self.move_step(-1)).pack(side="left",padx=2)
        ttk.Button(row,text="↓",width=3,command=lambda:self.move_step(1)).pack(side="left")
        editor=ttk.Frame(body,style="Panel.TFrame",padding=14);editor.pack(side="left",fill="both",expand=True)
        ttk.Label(editor,text="EDITOR DEL PASO",style="Panel.TLabel",font=("Segoe UI",11,"bold")).pack(anchor="w",pady=(0,8))
        self.tabs=ttk.Notebook(editor);self.tabs.pack(fill="both",expand=True)
        self.content_tab=ttk.Frame(self.tabs,padding=14);self.behavior_tab=ttk.Frame(self.tabs,padding=14)
        self.style_tab=ttk.Frame(self.tabs,padding=14);self.events_tab=ttk.Frame(self.tabs,padding=14);self.resources_tab=ttk.Frame(self.tabs,padding=14)
        for tab,label in [(self.content_tab,"Contenido"),(self.behavior_tab,"Acciones y avance"),(self.style_tab,"Apariencia"),(self.events_tab,"Grabación"),(self.resources_tab,"Recursos")]:
            self.tabs.add(tab,text=label)
        self.build_content();self.build_behavior();self.build_style();self.build_events();self.build_resources()
        tools=ttk.Frame(outer);tools.pack(fill="x",pady=(9,0))
        ttk.Label(tools,text="HERRAMIENTAS RÁPIDAS").pack(side="left",padx=(0,10))
        for label,cmd in [("● Grabar clics",self.start_recording),("Pausar",self.toggle_recording),("Detener grabación",self.stop_recording),("+ Añadir paso",self.add_step),("Vista previa",self.preview_placement),("Guardar",self.save)]:
            ttk.Button(tools,text=label,command=cmd).pack(side="left",padx=3)
        self.status=ttk.Label(outer,text="",foreground="#9eb1ce");self.status.pack(anchor="w",pady=(7,0))
        self.root.protocol("WM_DELETE_WINDOW",self.close_app)
    def field(self,parent,label,var):
        ttk.Label(parent,text=label).pack(anchor="w",pady=(8,3));ttk.Entry(parent,textvariable=var).pack(fill="x")
    def combo(self,parent,label,var,values):
        ttk.Label(parent,text=label).pack(anchor="w",pady=(8,3));ttk.Combobox(parent,textvariable=var,values=values,state="readonly").pack(fill="x")
    def build_content(self):
        self.title_var=tk.StringVar();self.action_var=tk.StringVar();self.control_var=tk.StringVar()
        self.field(self.content_tab,"Nombre interno del paso",self.title_var)
        ttk.Label(self.content_tab,text="Mensaje exacto que verá el usuario").pack(anchor="w",pady=(12,4))
        self.message=tk.Text(self.content_tab,height=9,wrap="word",bg="#102039",fg="#edf4ff",insertbackground="white",relief="flat",padx=10,pady=9,font=("Segoe UI",10));self.message.pack(fill="x")
        self.field(self.content_tab,"Qué debe hacer el usuario",self.action_var)
        self.field(self.content_tab,"Nombre visible del control (opcional)",self.control_var)
    def build_behavior(self):
        self.advance_var=tk.StringVar(value="manual");self.condition_var=tk.StringVar(value="manual");self.next_var=tk.StringVar()
        self.auto_id=tk.StringVar();self.locator_name=tk.StringVar();self.control_type=tk.StringVar();self.class_name=tk.StringVar();self.timeout=tk.StringVar(value="0");self.timeout_action_var=tk.StringVar(value="avanzar")
        self.combo(self.behavior_tab,"Cómo avanza el tutorial",self.advance_var,("manual","al detectar acción"))
        self.combo(self.behavior_tab,"Condición de finalización",self.condition_var,("manual","clic en control grabado"))
        ttk.Label(self.behavior_tab,text="Al terminar este paso, continuar con").pack(anchor="w",pady=(8,3))
        self.next_choice=tk.StringVar(value="Continuar en orden")
        self.next_combo=ttk.Combobox(self.behavior_tab,textvariable=self.next_choice,state="readonly")
        self.next_combo.pack(fill="x")
        ttk.Separator(self.behavior_tab).pack(fill="x",pady=12)
        ttk.Label(self.behavior_tab,text="Selector de control (se rellena desde un evento grabado)").pack(anchor="w")
        ttk.Label(self.behavior_tab,text="Los datos técnicos del control se detectan y guardan automáticamente al grabar. No tienes que rellenarlos.",wraplength=620).pack(anchor="w",pady=6)
        self.field(self.behavior_tab,"Tiempo límite en segundos (0 = sin límite)",self.timeout)
        self.combo(self.behavior_tab,"Al vencer el tiempo",self.timeout_action_var,("avanzar","esperar"))
        ttk.Label(self.behavior_tab,text="Ramas del tutorial",font=("Segoe UI",10,"bold")).pack(anchor="w",pady=(10,4))
        self.branches_tree=ttk.Treeview(self.behavior_tab,columns=("condition","destination"),show="headings",height=4)
        self.branches_tree.heading("condition",text="Cuándo")
        self.branches_tree.heading("destination",text="Ir a")
        self.branches_tree.column("condition",width=230,anchor="w")
        self.branches_tree.column("destination",width=220,anchor="w")
        self.branches_tree.pack(fill="x")
        branch_buttons=ttk.Frame(self.behavior_tab);branch_buttons.pack(fill="x",pady=5)
        ttk.Button(branch_buttons,text="Añadir rama…",command=self.add_branch).pack(side="left")
        ttk.Button(branch_buttons,text="Editar…",command=self.edit_selected_branch).pack(side="left",padx=5)
        ttk.Button(branch_buttons,text="Eliminar",command=self.delete_branch).pack(side="left")
        ttk.Label(self.behavior_tab,text="Crea desvíos con menús: por tiempo, al detectar un clic o como alternativa. No necesitas escribir fórmulas ni código.").pack(anchor="w",pady=5)
        ttk.Label(self.behavior_tab,text="La detección automática se basa en el área del clic grabado; controles personalizados o ventanas cambiantes pueden requerir recalibración.").pack(anchor="w",pady=8)
    def build_style(self):
        self.position=tk.StringVar(value="derecha");self.x=tk.DoubleVar(value=.72);self.y=tk.DoubleVar(value=.18)
        self.width=tk.IntVar(value=420);self.height=tk.IntVar(value=250);self.font=tk.IntVar(value=11)
        self.dim=tk.BooleanVar(value=False);self.highlight=tk.StringVar(value="rectangle");self.arrow=tk.BooleanVar(value=False)
        self.combo(self.style_tab,"Posición inicial",self.position,("izquierda","derecha","arriba","abajo","centro","libre"))
        ttk.Label(self.style_tab,text="Posición horizontal (0–100 %)").pack(anchor="w",pady=(10,2));ttk.Scale(self.style_tab,from_=0,to=1,variable=self.x).pack(fill="x")
        ttk.Label(self.style_tab,text="Posición vertical (0–100 %)").pack(anchor="w",pady=(10,2));ttk.Scale(self.style_tab,from_=0,to=1,variable=self.y).pack(fill="x")
        row=ttk.Frame(self.style_tab);row.pack(fill="x",pady=10)
        for label,var,lo,hi in [("Anchura",self.width,300,900),("Altura",self.height,180,700),("Tamaño letra",self.font,8,28)]:
            cell=ttk.Frame(row);cell.pack(side="left",fill="x",expand=True,padx=(0,10));ttk.Label(cell,text=label).pack(anchor="w");ttk.Spinbox(cell,from_=lo,to=hi,textvariable=var,width=8).pack(anchor="w",pady=4)
        self.combo(self.style_tab,"Forma del resaltado",self.highlight,("rectangle","circle"))
        ttk.Checkbutton(self.style_tab,text="Oscurecer el resto de la pantalla",variable=self.dim).pack(anchor="w",pady=7)
        ttk.Checkbutton(self.style_tab,text="Mostrar flecha hacia el control resaltado",variable=self.arrow).pack(anchor="w",pady=4)
        ttk.Button(self.style_tab,text="Vista previa y colocar mensaje…",command=self.preview_placement).pack(anchor="w",pady=(10,4))
        ttk.Label(self.style_tab,text="La vista previa permite arrastrar la tarjeta y guardar su posición relativa a la ventana alojada.").pack(anchor="w",pady=8)
    def build_events(self):
        top=ttk.Frame(self.events_tab);top.pack(fill="x")
        self.record_keys=tk.BooleanVar(value=False)
        ttk.Button(top,text="● Iniciar grabación",command=self.start_recording).pack(side="left",padx=(0,6))
        ttk.Button(top,text="Pausar / reanudar",command=self.toggle_recording).pack(side="left",padx=6)
        ttk.Button(top,text="Detener",command=self.stop_recording).pack(side="left",padx=6)
        ttk.Checkbutton(top,text="Teclas especiales (nunca texto)",variable=self.record_keys).pack(side="left",padx=12)
        ttk.Label(self.events_tab,text="Se guardan clics, ventana activa, coordenadas relativas y, si Windows lo permite, Automation ID, nombre y tipo de control. Nunca se almacena el texto tecleado.").pack(anchor="w",pady=(8,10))
        self.events=ttk.Treeview(self.events_tab,columns=("type","time","window","target"),show="headings",height=12)
        for c,label,w in [("type","Evento",90),("time","Tiempo",80),("window","Ventana",230),("target","Control detectado",280)]:
            self.events.heading(c,text=label);self.events.column(c,width=w,anchor="w")
        self.events.pack(fill="both",expand=True)
        row=ttk.Frame(self.events_tab);row.pack(fill="x",pady=(8,0))
        ttk.Button(row,text="Usar evento seleccionado como condición",command=self.use_event).pack(side="left")
        ttk.Button(row,text="Eliminar evento",command=self.delete_event).pack(side="left",padx=8)
    def build_resources(self):
        row=ttk.Frame(self.resources_tab);row.pack(fill="x",pady=(0,8))
        ttk.Button(row,text="Añadir fotografías / archivos…",command=self.add_resources).pack(side="left")
        ttk.Button(row,text="Abrir carpeta de pruebas",command=self.open_tests).pack(side="left",padx=7)
        ttk.Button(row,text="Incluir / excluir del ZIP",command=self.toggle_resource).pack(side="left",padx=7)
        ttk.Button(row,text="Quitar del proyecto",command=self.remove_resource).pack(side="left",padx=7)
        ttk.Label(self.resources_tab,text="Doble clic para abrir un recurso. La columna ZIP indica si se incluirá en la entrega.").pack(anchor="w",pady=(0,8))
        self.resources=ttk.Treeview(self.resources_tab,columns=("category","name","zip"),show="headings",height=14)
        for c,label,w in [("category","Categoría",130),("name","Archivo",440),("zip","En ZIP",80)]:
            self.resources.heading(c,text=label);self.resources.column(c,width=w,anchor="w")
        self.resources.pack(fill="both",expand=True);self.resources.bind("<Double-1>",self.open_resource)
    def preview_placement(self):
        if not self.require():return
        self.commit_step()
        step=self.project["steps"][self.selected_step]
        def applied(style):
            step["style"].update(style)
            self.load_step(self.selected_step)
            self.status_text("Posición de la tarjeta aplicada al paso.")
        PreviewPlacement(self.root,dict(step.get("style",{})),applied,step)
    def status_text(self,text): self.status.configure(text=text)
    def require(self):
        if self.project is None:messagebox.showinfo(APP_NAME,"Crea un tutorial nuevo o abre un proyecto primero.");return False
        return True
    def new(self):
        if self.project and not messagebox.askyesno(APP_NAME,"¿Crear otro tutorial? Guarda antes los cambios que quieras conservar."):return
        name=simpledialog.askstring("Nuevo tutorial","Nombre del tutorial:",initialvalue="Mi primer tutorial")
        if not name or not name.strip():return
        self.project=new_project(name.strip());self.project["target_executable"]=self.target_exe
        self.project_path=None;self.selected_step=0;self.refresh_steps();self.load_step(0);self.status_text("Nuevo tutorial creado.")
    def open_project(self):
        p=filedialog.askopenfilename(title="Abrir proyecto",initialdir=self.projects_dir,filetypes=[("Proyecto JSON","*.json"),("Todos","*.*")])
        if not p:return
        try:self.project=normalize_project(read_json(Path(p)))
        except Exception as e:messagebox.showerror(APP_NAME,f"Proyecto no válido:\n{e}");return
        self.project_path=Path(p);self.target_exe=self.project.get("target_executable",self.target_exe)
        self.selected_step=0 if self.project["steps"] else None;self.refresh_steps()
        if self.selected_step is not None:self.load_step(0)
        self.refresh_resources();self.status_text(f"Proyecto abierto: {p}")
    def import_zip(self):
        p=filedialog.askopenfilename(title="Importar entrega",filetypes=[("Proyecto ZIP","*.zip")])
        if not p:return
        try:
            self.project_path=import_project_zip(Path(p),self.projects_dir);self.project=normalize_project(read_json(self.project_path))
            # Copia los recursos importados a la biblioteca configurada y evita sobrescribir archivos existentes.
            for item in self.project.get("resources",[]):
                rel=Path(item.get("path",""))
                source=self.project_path.parent/"recursos"/rel
                destination=self.tests_dir/rel
                if source.is_file():
                    destination.parent.mkdir(parents=True,exist_ok=True)
                    if destination.exists():
                        destination=destination.with_name(f"{destination.stem}_importado_{int(time.time()*1000)}{destination.suffix}")
                        new_rel=destination.relative_to(self.tests_dir).as_posix()
                        old_rel=item["path"];item["path"]=new_rel
                        for st in self.project.get("steps",[]):st["resources"]=[new_rel if x==old_rel else x for x in st.get("resources",[])]
                    shutil.copy2(source,destination)
            self.selected_step=0 if self.project["steps"] else None;self.refresh_steps()
            if self.selected_step is not None:self.load_step(0)
            self.refresh_resources();self.status_text("Proyecto importado y descomprimido.")
        except Exception as e:messagebox.showerror(APP_NAME,f"No se pudo importar:\n{e}")
    def refresh_steps(self):
        self.steps_list.delete(0,"end")
        if not self.project:return
        for i,s in enumerate(self.project["steps"],1):self.steps_list.insert("end",f"{i:02d}. {s.get('title') or 'Paso sin título'}")
        if self.selected_step is not None and self.selected_step<self.steps_list.size():self.steps_list.selection_set(self.selected_step);self.steps_list.activate(self.selected_step)
    def select_step(self,_=None):
        sel=self.steps_list.curselection()
        if not sel:return
        if self.recorder:self.stop_recording()
        self.commit_step();self.load_step(sel[0])
    def load_step(self,i):
        if not self.project or not 0<=i<len(self.project["steps"]):return
        self.selected_step=i;s=self.project["steps"][i]
        self.title_var.set(s.get("title",""));self.action_var.set(s.get("action",""));self.control_var.set(s.get("target_control",""))
        self.message.delete("1.0","end");self.message.insert("1.0",s.get("message",""))
        c=s.get("condition",{});self.advance_var.set(s.get("advance","manual"));self.condition_var.set("clic en control grabado" if c.get("type")=="recorded_event" else "manual")
        self.next_var.set(s.get("next_step",""));self.refresh_next_choices();loc=s.get("locator",{})
        self.auto_id.set(loc.get("automation_id",""));self.locator_name.set(loc.get("name",""));self.control_type.set(loc.get("control_type",""));self.class_name.set(loc.get("class_name",""))
        self.timeout.set(str(c.get("timeout_seconds",0)));self.timeout_action_var.set(c.get("timeout_action","avanzar"))
        self.branch_rows=list(s.get("branches",[]));self.refresh_branches()
        st=s.get("style",{})
        self.position.set(st.get("position","derecha"));self.x.set(float(st.get("x",.72)));self.y.set(float(st.get("y",.18)))
        self.width.set(int(st.get("width",420)));self.height.set(int(st.get("height",250)));self.font.set(int(st.get("font_size",11)))
        self.dim.set(bool(st.get("dim_background",False)));self.highlight.set(st.get("highlight","rectangle"));self.arrow.set(bool(st.get("arrow",False)))
        self.refresh_events();self.refresh_resources();self.refresh_steps()
    def commit_step(self):
        if not self.project or self.selected_step is None:return
        s=self.project["steps"][self.selected_step]
        try:timeout=max(0,int(self.timeout.get() or 0))
        except ValueError:timeout=0
        choice=self.next_choice.get() if hasattr(self,"next_choice") else "Continuar en orden"
        if choice=="Finalizar tutorial":self.next_var.set("fin")
        elif choice=="Continuar en orden":self.next_var.set("")
        else:self.next_var.set(self._next_choice_map.get(choice,""))
        s.update({"title":self.title_var.get().strip(),"message":self.message.get("1.0","end-1c"),"action":self.action_var.get().strip(),
        "target_control":self.control_var.get().strip(),"advance":self.advance_var.get(),"next_step":self.next_var.get().strip(),
        "condition":{"type":"recorded_event" if self.condition_var.get()=="clic en control grabado" else "manual",
        "event_id":s.get("condition",{}).get("event_id",""),"timeout_seconds":timeout,"timeout_action":self.timeout_action_var.get()},
        "branches":self._read_branches(s),
        "locator":{"automation_id":self.auto_id.get().strip(),"name":self.locator_name.get().strip(),"control_type":self.control_type.get().strip(),"class_name":self.class_name.get().strip()},
        "style":{"position":self.position.get(),"x":float(self.x.get()),"y":float(self.y.get()),"width":int(self.width.get()),"height":int(self.height.get()),
        "font_size":int(self.font.get()),"dim_background":bool(self.dim.get()),"highlight":self.highlight.get(),"arrow":bool(self.arrow.get())}})
        self.refresh_steps()
    def refresh_next_choices(self):
        if not hasattr(self,"next_combo") or not self.project:return
        options=["Continuar en orden","Finalizar tutorial"];mapping={}
        for i,item in enumerate(self.project.get("steps",[]),1):
            title=f"{i:02d} · {item.get('title') or 'Paso sin título'}"
            options.append(title);mapping[title]=item.get("id","")
        self._next_choice_map=mapping
        self.next_combo.configure(values=options)
        current=self.next_var.get().strip()
        if current.lower() in {"fin","end"}:self.next_choice.set("Finalizar tutorial")
        elif not current:self.next_choice.set("Continuar en orden")
        else:
            label=next((name for name,step_id in mapping.items() if step_id==current),"Continuar en orden")
            self.next_choice.set(label)

    def _read_branches(self,step):
        return list(getattr(self,"branch_rows",step.get("branches",[])))

    def refresh_branches(self):
        if not hasattr(self,"branches_tree"):return
        self.branches_tree.delete(*self.branches_tree.get_children())
        rows=getattr(self,"branch_rows",[])
        if not self.project:return
        for index,branch in enumerate(rows):
            when=str(branch.get("when",""))
            if when=="timeout":condition="Al vencer el tiempo"
            elif when=="default" or branch.get("default"):condition="En cualquier otro caso"
            elif when.startswith("event:"):
                eid=when[6:]
                event=next((e for e in self.project["steps"][self.selected_step].get("events",[]) if e.get("id")==eid),{})
                el=event.get("element",{})
                condition="Al pulsar: "+(el.get("name") or el.get("automation_id") or "control grabado")
            else:condition=when or "Condición"
            destination=str(branch.get("next_step",""))
            if destination.lower() in {"fin","end"}:destination="Finalizar tutorial"
            else:
                target=next((x for x in self.project["steps"] if x.get("id")==destination),None)
                destination=target.get("title","Paso no encontrado") if target else "Paso no encontrado"
            self.branches_tree.insert("","end",iid=str(index),values=(condition,destination))

    def add_branch(self):
        self.edit_branch(None)

    def edit_selected_branch(self):
        selection=self.branches_tree.selection()
        if selection:self.edit_branch(int(selection[0]))

    def edit_branch(self,index=None):
        if not self.require() or self.selected_step is None:return
        win=tk.Toplevel(self.root);win.title("Configurar desvío");win.geometry("520x330");win.transient(self.root);win.grab_set()
        frame=ttk.Frame(win,padding=16);frame.pack(fill="both",expand=True)
        existing=self.branch_rows[index] if index is not None and index<len(self.branch_rows) else {}
        old_when=str(existing.get("when",""))
        kind=tk.StringVar(value="Tiempo" if old_when=="timeout" else "Alternativa" if old_when=="default" else "Clic grabado" if old_when.startswith("event:") else "Tiempo")
        ttk.Label(frame,text="¿Cuándo debe utilizarse este desvío?").pack(anchor="w")
        kind_box=ttk.Combobox(frame,textvariable=kind,state="readonly",values=("Tiempo","Clic grabado","Alternativa"));kind_box.pack(fill="x",pady=(4,10))
        event_values=[];event_map={}
        for event in self.project["steps"][self.selected_step].get("events",[]):
            element=event.get("element",{});label=element.get("name") or element.get("automation_id") or element.get("control_type") or f"Clic {event.get('t','')}"
            label=f"{label} · {event.get('t','')} s";event_values.append(label);event_map[label]=event.get("id")
        old_event=old_when[6:] if old_when.startswith("event:") else ""
        selected_event=next((label for label,eid in event_map.items() if eid==old_event),event_values[0] if event_values else "")
        event_var=tk.StringVar(value=selected_event)
        ttk.Label(frame,text="Control grabado (si eliges clic)").pack(anchor="w")
        event_box=ttk.Combobox(frame,textvariable=event_var,state="readonly",values=event_values);event_box.pack(fill="x",pady=(4,10))
        destinations=["Siguiente paso","Finalizar tutorial"]+[str(x.get("title") or "Paso") for x in self.project["steps"] if x.get("id")!=self.project["steps"][self.selected_step].get("id")]
        dest_var=tk.StringVar()
        old_dest=str(existing.get("next_step",""))
        selected_dest="Finalizar tutorial" if old_dest.lower() in {"fin","end"} else next((x.get("title") for x in self.project["steps"] if x.get("id")==old_dest),"Siguiente paso")
        dest_var.set(selected_dest)
        ttk.Label(frame,text="¿A dónde debe continuar?").pack(anchor="w")
        dest_box=ttk.Combobox(frame,textvariable=dest_var,state="readonly",values=destinations);dest_box.pack(fill="x",pady=(4,12))
        def save_branch():
            choice=kind.get()
            if choice=="Clic grabado":
                eid=event_map.get(event_var.get())
                if not eid:messagebox.showwarning(APP_NAME,"Primero graba y selecciona un clic para utilizarlo en una rama.",parent=win);return
                when="event:"+eid
            elif choice=="Alternativa":when="default"
            else:when="timeout"
            dest=dest_var.get()
            if dest=="Finalizar tutorial":next_step="fin"
            elif dest=="Siguiente paso":next_step=""
            else:
                target=next((x for x in self.project["steps"] if x.get("title")==dest),None)
                next_step=target.get("id","") if target else ""
            row={"when":when,"next_step":next_step}
            if index is None:self.branch_rows.append(row)
            else:self.branch_rows[index]=row
            self.refresh_branches();self.commit_step();win.destroy()
        buttons=ttk.Frame(frame);buttons.pack(fill="x",side="bottom")
        ttk.Button(buttons,text="Cancelar",command=win.destroy).pack(side="right",padx=4)
        ttk.Button(buttons,text="Guardar desvío",command=save_branch).pack(side="right",padx=4)

    def delete_branch(self):
        selection=self.branches_tree.selection()
        if not selection:return
        index=int(selection[0])
        if 0<=index<len(self.branch_rows):
            self.branch_rows.pop(index);self.refresh_branches();self.commit_step()
    def add_step(self):
        if not self.require():return
        self.commit_step();n=len(self.project["steps"])+1;self.project["steps"].append(make_step(n,f"Paso {n}","",""))
        self.refresh_steps();self.load_step(n-1)
    def delete_step(self):
        if not self.require() or self.selected_step is None:return
        if not messagebox.askyesno(APP_NAME,"¿Eliminar este paso y sus eventos?"):return
        self.project["steps"].pop(self.selected_step);self.selected_step=min(self.selected_step,len(self.project["steps"])-1) if self.project["steps"] else None
        self.refresh_steps()
        if self.selected_step is None:self.message.delete("1.0","end")
        else:self.load_step(self.selected_step)
    def move_step(self,d):
        if not self.require() or self.selected_step is None:return
        self.commit_step();j=self.selected_step+d
        if not 0<=j<len(self.project["steps"]):return
        a=self.project["steps"];a[self.selected_step],a[j]=a[j],a[self.selected_step];self.refresh_steps();self.load_step(j)
    def start_recording(self):
        if not self.require() or self.selected_step is None:return
        if self.recorder:messagebox.showinfo(APP_NAME,"Ya hay una grabación activa.");return
        self.commit_step()
        try:
            self.recorder=InputRecorder(lambda e:self.root.after(0,self.record_event,e),record_keys=self.record_keys.get());self.recorder.start()
            self.status_text("Grabando clics. El texto escrito nunca se registra.")
        except Exception as e:self.recorder=None;messagebox.showerror(APP_NAME,str(e))
    def record_event(self,e):
        if not (self.recorder and self.project and self.selected_step is not None):return
        # En el espacio integrado, ignora los clics sobre los paneles del propio Generador.
        if self.embedded_host and self.embedded_host.process:
            accepted_pids=self.embedded_host.process_ids()
            window_pid=(e.get("window") or {}).get("process_id")
            element_pid=(e.get("element") or {}).get("process_id")
            if window_pid not in accepted_pids and element_pid not in accepted_pids:return
        self.project["steps"][self.selected_step].setdefault("events",[]).append(e);self.refresh_events()
    def toggle_recording(self):
        if not self.recorder:return
        if self.recorder.paused:self.recorder.resume();self.status_text("Grabación reanudada.")
        else:self.recorder.pause();self.status_text("Grabación pausada.")
    def stop_recording(self):
        if self.recorder:self.recorder.stop();self.recorder=None;self.status_text("Grabación detenida.");self.refresh_events()
    def refresh_events(self):
        if not hasattr(self,"events"):return
        self.events.delete(*self.events.get_children())
        if not self.project or self.selected_step is None:return
        for e in self.project["steps"][self.selected_step].get("events",[]):
            el=e.get("element",{});self.events.insert("","end",iid=e["id"],values=(e.get("type"),e.get("t"),e.get("window",{}).get("title",""),el.get("name") or el.get("automation_id") or el.get("control_type","")))
    def use_event(self):
        if not self.require() or self.selected_step is None:return
        sel=self.events.selection()
        if not sel:return
        eid=sel[0];s=self.project["steps"][self.selected_step];e=next((x for x in s.get("events",[]) if x.get("id")==eid),None)
        if not e:return
        el=e.get("element",{});self.auto_id.set(el.get("automation_id",""));self.locator_name.set(el.get("name",""))
        self.control_type.set(el.get("control_type",""));self.class_name.set(el.get("class_name",""))
        self.condition_var.set("clic en control grabado");self.advance_var.set("al detectar acción");s.setdefault("condition",{})["event_id"]=eid
        self.commit_step();self.status_text("Evento asociado a la condición de avance.")
    def delete_event(self):
        if not self.require() or self.selected_step is None:return
        sel=self.events.selection()
        if not sel:return
        eid=sel[0];s=self.project["steps"][self.selected_step];s["events"]=[e for e in s.get("events",[]) if e.get("id")!=eid]
        if s.get("condition",{}).get("event_id")==eid:s["condition"].update({"type":"manual","event_id":""})
        self.refresh_events()
    def add_resources(self):
        if not self.require():return
        paths=filedialog.askopenfilenames(title="Añadir fotografías y recursos",filetypes=[("Imágenes y documentos","*.jpg *.jpeg *.png *.webp *.bmp *.gif *.tif *.tiff *.heic *.heif *.avif *.pdf *.txt"),("Todos","*.*")])
        if not paths:return
        cat=simpledialog.askstring("Categoría","Categoría para los archivos:",initialvalue="BASE")
        if not cat:return
        cat=cat.strip().upper()
        if cat not in CATEGORIES:messagebox.showerror(APP_NAME,"Categoría no reconocida.");return
        folder=self.tests_dir/cat;folder.mkdir(parents=True,exist_ok=True)
        for raw in paths:
            src=Path(raw)
            if src.suffix.lower() not in RESOURCE_EXTENSIONS:continue
            dst=folder/src.name
            if src.resolve()!=dst.resolve():
                if dst.exists():dst=folder/f"{src.stem}_{int(time.time()*1000)}{src.suffix}"
                shutil.copy2(src,dst)
            rel=dst.relative_to(self.tests_dir).as_posix()
            if not any(r.get("path")==rel for r in self.project.setdefault("resources",[])):
                self.project["resources"].append({"id":f"recurso-{len(self.project['resources'])+1:04d}","category":cat,"path":rel,"include_in_export":True})
            if self.selected_step is not None:
                refs=self.project["steps"][self.selected_step].setdefault("resources",[])
                if rel not in refs:refs.append(rel)
        self.refresh_resources();self.status_text(f"Recursos añadidos a {cat}.")
    def refresh_resources(self):
        if not hasattr(self,"resources"):return
        self.resources.delete(*self.resources.get_children())
        if self.project:
            for r in self.project.get("resources",[]):
                p=r.get("path","");self.resources.insert("","end",iid=p,values=(r.get("category","OTROS"),Path(p).name,"Sí" if r.get("include_in_export",True) else "No"))
    def toggle_resource(self):
        if not self.require():return
        sel=self.resources.selection()
        if not sel:return
        for r in self.project.get("resources",[]):
            if r.get("path")==sel[0]:r["include_in_export"]=not r.get("include_in_export",True)
        self.refresh_resources()
    def remove_resource(self):
        if not self.require():return
        sel=self.resources.selection()
        if not sel:return
        p=sel[0];self.project["resources"]=[r for r in self.project.get("resources",[]) if r.get("path")!=p]
        for s in self.project["steps"]:s["resources"]=[x for x in s.get("resources",[]) if x!=p]
        self.refresh_resources()
    def open_resource(self,_=None):
        sel=self.resources.selection()
        if sel:
            p=self.tests_dir/sel[0]
            if p.is_file():
                try:os.startfile(p)
                except Exception:messagebox.showinfo(APP_NAME,str(p))
    def open_tests(self):
        self.tests_dir.mkdir(parents=True,exist_ok=True)
        try:os.startfile(self.tests_dir)
        except Exception:messagebox.showinfo(APP_NAME,str(self.tests_dir))
    def backup(self):
        if self.project_path and self.project_path.is_file():
            self.backups_dir.mkdir(parents=True,exist_ok=True)
            stamp=datetime.now().strftime("%Y%m%d-%H%M%S")
            shutil.copy2(self.project_path,self.backups_dir/f"{self.project_path.stem}_{stamp}.json")
    def save(self):
        if not self.require():return
        self.commit_step()
        if self.project_path is None:
            p=filedialog.asksaveasfilename(title="Guardar proyecto editable",initialdir=self.projects_dir,initialfile=safe_name(self.project.get("name","tutorial"))+".json",defaultextension=".json",filetypes=[("Proyecto JSON","*.json")])
            if not p:return
            self.project_path=Path(p)
        self.backup();self.project["updated_at"]=datetime.now().astimezone().isoformat(timespec="seconds");self.project["target_executable"]=self.target_exe
        atomic_json(self.project_path,self.project);self.status_text(f"Guardado: {self.project_path}")
    def settings(self):
        win=tk.Toplevel(self.root);win.title("Ajustes del Generador");win.geometry("820x360");win.transient(self.root)
        frame=ttk.Frame(win,padding=18);frame.pack(fill="both",expand=True)
        vs={"projects_dir":tk.StringVar(value=str(self.projects_dir)),"tests_dir":tk.StringVar(value=str(self.tests_dir)),"backups_dir":tk.StringVar(value=str(self.backups_dir)),"target_exe":tk.StringVar(value=self.target_exe)}
        for key,label in [("projects_dir","Carpeta de proyectos"),("tests_dir","Carpeta de pruebas"),("backups_dir","Copias de seguridad")]:
            row=ttk.Frame(frame);row.pack(fill="x",pady=7);ttk.Label(row,text=label,width=23).pack(side="left")
            ttk.Entry(row,textvariable=vs[key]).pack(side="left",fill="x",expand=True,padx=8)
            ttk.Button(row,text="Elegir…",command=lambda v=vs[key]:v.set(filedialog.askdirectory() or v.get())).pack(side="right")
        row=ttk.Frame(frame);row.pack(fill="x",pady=7);ttk.Label(row,text="Aplicación a cargar (.exe)",width=23).pack(side="left")
        ttk.Entry(row,textvariable=vs["target_exe"],state="readonly").pack(side="left",fill="x",expand=True,padx=8)
        ttk.Button(row,text="Buscar…",command=lambda:vs["target_exe"].set(filedialog.askopenfilename(filetypes=[("Ejecutable","*.exe")]) or vs["target_exe"].get())).pack(side="right")
        def save_settings():
            self.projects_dir=Path(vs["projects_dir"].get()).expanduser();self.tests_dir=Path(vs["tests_dir"].get()).expanduser()
            self.backups_dir=Path(vs["backups_dir"].get()).expanduser();self.target_exe=vs["target_exe"].get().strip();self.app_path_var.set(self.target_exe)
            atomic_json(CONFIG_PATH,{k:v.get() for k,v in vs.items()});ensure_dirs(self.projects_dir,self.tests_dir,self.backups_dir)
            if self.project:self.project["target_executable"]=self.target_exe
            win.destroy();self.status_text("Ajustes guardados.")
        ttk.Button(frame,text="Guardar ajustes",command=save_settings).pack(anchor="e",pady=(12,0))
    def choose_application(self):
        chosen=filedialog.askopenfilename(title="Elegir aplicación para el tutorial",filetypes=[("Aplicaciones de Windows","*.exe"),("Todos los archivos","*.*")])
        if chosen:
            self.app_path_var.set(chosen);self.target_exe=chosen
            self.status_text(f"Aplicación seleccionada: {Path(chosen).name}")

    def load_application(self):
        path=self.app_path_var.get().strip()
        if not path:
            self.choose_application();path=self.app_path_var.get().strip()
        if not path:return
        if os.name!="nt":
            messagebox.showwarning(APP_NAME,"La carga integrada está disponible en Windows. Puedes seguir editando tutoriales en este equipo.");return
        self.close_embedded_application()
        try:
            self.embedded_host=EmbeddedApplicationHost(self.host_container)
            self.embedded_host.launch(path)
            self.target_exe=path;self.app_path_var.set(path);self._attach_attempts=0
            self.host_status.configure(text=f"Abriendo {Path(path).name}…")
            self.root.after(100,self._try_attach_application)
        except Exception as exc:
            self.embedded_host=None;self.host_status.configure(text="No se pudo cargar la aplicación.")
            messagebox.showerror(APP_NAME,f"No se pudo abrir la aplicación:\n{exc}")

    def _try_attach_application(self):
        host=self.embedded_host
        if not host:return
        try:
            hwnd=host.find_main_window()
            if hwnd:
                host.attach(hwnd)
                self.host_status.configure(text=f"Aplicación cargada dentro del Generador: {Path(self.target_exe).name}")
                self.status_text("Aplicación integrada. Ya puedes trabajar y grabar sus controles desde aquí.")
                return
            self._attach_attempts+=1
            # Algunos ejecutables actúan como lanzadores y terminan tras abrir
            # la interfaz en un proceso hijo. Sigue buscando mientras quede algún hijo.
            # Mantiene la búsqueda durante 30 s incluso si el EXE actúa como
            # lanzador de una instancia ya abierta y termina inmediatamente.
            # En ese caso la ventana puede pertenecer a un PID ajeno al árbol
            # recién creado, pero sí al mismo ejecutable local.
            if self._attach_attempts<300:
                self.host_status.configure(
                    text=f"Siguiendo PID y buscando la ventana real… ({self._attach_attempts}/300)"
                )
                self.root.after(250,self._try_attach_application);return
            report = host.window_scan_report() if hasattr(host,"window_scan_report") else ""
            detail = (
                "Windows no ha proporcionado una ventana principal integrable tras 30 segundos. "
                "Puede que la aplicación use un proceso auxiliar, una instancia única o privilegios distintos."
            )
            if report:
                detail += "\n\n" + report
            raise RuntimeError(detail)
        except Exception as exc:
            # Un fallo de acoplamiento no debe dejar Cambiador abierto como
            # ventana independiente ni aparentar que la carga ha terminado.
            detail = str(exc)
            if host and getattr(host, "last_window_scan", None):
                report = host.window_scan_report()
                if report and report not in detail:
                    detail += "\n\n" + report
            if host:
                try:
                    host.close(terminate=True)
                except Exception as cleanup_error:
                    detail += f"\\n\\nNo se pudo cerrar por completo el proceso iniciado: {cleanup_error}"
                finally:
                    self.embedded_host = None
            self.host_status.configure(text="No se pudo integrar. La aplicación iniciada se ha cerrado; puedes volver a intentarlo.")
            messagebox.showwarning(APP_NAME,detail)

    def close_embedded_application(self):
        if self.embedded_host:
            self.embedded_host.close(terminate=True);self.embedded_host=None
        if hasattr(self,"host_status"):
            self.host_status.configure(text="No hay ninguna aplicación cargada.")

    def test(self):
        if not self.require():return
        self.commit_step();errors,warnings=validate_project(self.project)
        if errors:messagebox.showerror("No se puede probar","\n".join(errors));return
        if warnings and not messagebox.askyesno("Avisos","Hay avisos:\n\n"+"\n".join(warnings)+"\n\n¿Probar igualmente?"):return
        target=self.target_exe or self.project.get("target_executable","")
        already_loaded=bool(self.embedded_host and self.embedded_host.hwnd)
        if target and not already_loaded:
            p=Path(target)
            if p.is_file():
                try:subprocess.Popen([str(p)],cwd=str(p.parent))
                except Exception as e:messagebox.showerror(APP_NAME,f"No se pudo abrir la aplicación:\n{e}");return
            else:messagebox.showwarning(APP_NAME,"La ruta de la aplicación no existe. Se abrirá solo el panel de prueba.")
        GuideWindow(self.root,self.project)
    def export(self):
        if not self.require():return
        self.commit_step()
        if self.recorder:self.stop_recording()
        errors,warnings=validate_project(self.project)
        if errors:messagebox.showerror("No se puede exportar","\n".join(errors));return
        if warnings and not messagebox.askyesno("Avisos","Hay avisos:\n\n"+"\n".join(warnings)+"\n\n¿Exportar igualmente?"):return
        out=filedialog.asksaveasfilename(title="Preparar entrega",initialdir=self.projects_dir,initialfile=safe_name(self.project.get("name","tutorial"))+"_entrega.zip",defaultextension=".zip",filetypes=[("Proyecto ZIP","*.zip")])
        if not out:return
        try:export_project(self.project,self.tests_dir,Path(out));self.status_text(f"ZIP creado: {out}");messagebox.showinfo(APP_NAME,f"ZIP creado correctamente:\n{out}\n\nEl proyecto original no se modifica.")
        except Exception as e:messagebox.showerror(APP_NAME,f"No se pudo exportar:\n{e}")
    def close_app(self):
        if self.recorder:self.stop_recording()
        self.close_embedded_application()
        self.root.destroy()

if __name__=="__main__":
    if "--self-check" in sys.argv:
        raise SystemExit(run_runtime_check())
    root=tk.Tk();app=TutorialGenerator(root);root.mainloop()
