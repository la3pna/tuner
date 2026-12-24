"""Local calibration wizard for Focus tuners and LibreVNA."""
from __future__ import annotations

import argparse
import queue
import threading
from pathlib import Path
try:
    import tkinter as tk
    from tkinter import ttk, messagebox, filedialog
except ImportError:
    tk = None

from local_calibration import (PRESET_MHZ, STATE_MODES, HISTORICAL_MODE, HISTORICAL_MHZ, Cancelled, characterize,
    frequencies, make_plan, test_connections)
from config_loader import load_config


class CalibrationWindow:
    def __init__(self, root, config):
        self.root = root
        root.title("Focus tuner — calibration")
        root.geometry("940x610")
        root.minsize(750, 530)
        self.config = tk.StringVar(value=str(Path(config).resolve()))
        self.tuner = tk.StringVar()
        self.freq = tk.StringVar(value=PRESET_MHZ)
        self.density = tk.StringVar(value="Standard")
        self.port = tk.StringVar(value="")
        self.confirm = tk.BooleanVar()
        self.status = tk.StringVar(value="Select the connected tuner and DUT-facing VNA port.")
        self.summary = tk.StringVar()
        self.endpoint = tk.StringVar()
        self.events = queue.Queue()
        self.stop = threading.Event()
        self.worker = None
        self.controls = []
        body = ttk.Frame(root, padding=16)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=3)
        body.columnconfigure(1, weight=2)
        body.rowconfigure(1, weight=1)
        ttk.Label(body, text="Tuner characterization", font=("TkDefaultFont", 16, "bold")).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0,14))
        setup = ttk.LabelFrame(body, text="Setup", padding=12)
        setup.grid(row=1,column=0,sticky="nsew",padx=(0,10))
        setup.columnconfigure(1,weight=1)
        def label(text,row):
            ttk.Label(setup,text=text).grid(row=row,column=0,sticky="w",pady=5,padx=(0,10))
        label("Configuration",0)
        cfg = ttk.Entry(setup,textvariable=self.config)
        cfg.grid(row=0,column=1,sticky="ew")
        browse = ttk.Button(setup,text="Browse…",command=self.browse)
        browse.grid(row=0,column=2,padx=(6,0))
        self.controls += [(cfg,"normal"),(browse,"normal")]
        cfg.bind("<Return>",lambda e:self.refresh_profiles())
        label("Tuner",1)
        self.combo = ttk.Combobox(setup,textvariable=self.tuner,state="readonly")
        self.combo.grid(row=1,column=1,columnspan=2,sticky="ew")
        self.combo.bind("<<ComboboxSelected>>",lambda e:self.refresh_preview())
        self.controls.append((self.combo,"readonly"))
        ttk.Label(setup,textvariable=self.endpoint,wraplength=405).grid(row=2,column=0,columnspan=3,sticky="w",pady=(0,4))
        label("Port facing DUT",3)
        port = ttk.Combobox(setup,textvariable=self.port,values=("1","2"),state="readonly",width=8)
        port.grid(row=3,column=1,sticky="w")
        self.controls.append((port,"readonly"))
        label("Frequencies (MHz)",4)
        freq = ttk.Entry(setup,textvariable=self.freq)
        freq.grid(row=4,column=1,columnspan=2,sticky="ew")
        self.controls.append((freq,"normal"))
        preset = ttk.Button(setup,text="Restore frequency preset",command=lambda:self.freq.set(PRESET_MHZ))
        preset.grid(row=5,column=1,sticky="w",pady=3)
        archived = ttk.Button(setup,text="Archived frequencies",command=self.use_archived)
        archived.grid(row=5,column=2,sticky="e",pady=3)
        self.controls += [(preset,"normal"),(archived,"normal")]
        label("State density",6)
        density = ttk.Combobox(setup,textvariable=self.density,values=STATE_MODES,state="readonly")
        density.grid(row=6,column=1,columnspan=2,sticky="ew")
        self.controls.append((density,"readonly"))
        ttk.Label(setup,textvariable=self.summary,wraplength=405,justify="left").grid(row=7,column=0,columnspan=3,sticky="w",pady=10)
        confirm = ttk.Checkbutton(setup,text="VNA calibrated over all selected sweeps; correct tuner,\nRF orientation and mechanical limits verified.",variable=self.confirm)
        confirm.grid(row=8,column=0,columnspan=3,sticky="w",pady=8)
        self.controls.append((confirm,"normal"))
        buttons = ttk.Frame(setup)
        buttons.grid(row=9,column=0,columnspan=3,sticky="ew",pady=8)
        self.test_button=ttk.Button(buttons,text="Test connections",command=self.test)
        self.start_button=ttk.Button(buttons,text="Start calibration",command=self.start)
        self.cancel_button=ttk.Button(buttons,text="Stop after current command",command=self.cancel,state="disabled")
        self.test_button.pack(side="left")
        self.start_button.pack(side="left",padx=5)
        self.cancel_button.pack(side="left")
        self.controls += [(self.test_button,"normal"),(self.start_button,"normal")]
        chart = ttk.LabelFrame(body,text="Measured reflection coefficient (matched opposite port)",padding=8)
        chart.grid(row=1,column=1,sticky="nsew")
        self.canvas=tk.Canvas(chart,bg="white",width=320,height=320,highlightthickness=0)
        self.canvas.pack(fill="both",expand=True)
        self.points=[]
        self.canvas.bind("<Configure>",lambda e:self.draw())
        self.progress=ttk.Progressbar(body,mode="determinate",maximum=100)
        self.progress.grid(row=2,column=0,columnspan=2,sticky="ew",pady=(12,4))
        ttk.Label(body,textvariable=self.status,wraplength=850).grid(row=3,column=0,columnspan=2,sticky="w")
        self.log=tk.Text(body,height=5,wrap="word",state="disabled")
        self.log.grid(row=4,column=0,columnspan=2,sticky="ew",pady=(8,0))
        self.freq.trace_add("write",lambda *_:self.refresh_preview())
        self.density.trace_add("write",lambda *_:self.refresh_preview())
        self.port.trace_add("write",lambda *_:self.confirm.set(False))
        self.config.trace_add("write",lambda *_:self.confirm.set(False))
        self.refresh_profiles()
        root.protocol("WM_DELETE_WINDOW",self.close)
        root.after(100,self.poll)

    def use_archived(self):
        self.freq.set(HISTORICAL_MHZ)
        self.density.set(HISTORICAL_MODE)

    def browse(self):
        path=filedialog.askopenfilename(filetypes=[("JSON configuration","*.json"),("All files","*")])
        if path:
            self.config.set(path)
            self.refresh_profiles()

    def refresh_profiles(self):
        try:
            cfg=load_config(self.config.get())
            names=[p["name"] for p in cfg["tuners"]]
            self.combo["values"]=names
            if self.tuner.get() not in names:
                self.tuner.set(next((p["name"] for p in cfg["tuners"] if p.get("enabled",True)),names[0]))
            self.refresh_preview()
        except Exception as exc:
            self.summary.set(str(exc))

    def refresh_preview(self):
        self.confirm.set(False)
        try:
            cfg,profile,plan,limits=make_plan(self.config.get(),self.tuner.get(),frequencies(self.freq.get()),self.density.get())
            mode=profile.get("transport","tcp")
            conn=profile.get(mode,{})
            ep=conn.get("port") if mode=="serial" else f"{conn.get('host')}:{conn.get('port')}"
            scpi=cfg["vna"].get("scpi",{})
            self.endpoint.set(f"Tuner: {mode} {ep} | LibreVNA: {scpi.get('host','127.0.0.1')}:{scpi.get('port',19542)}")
            self.summary.set(f"{len(plan)} frequencies • {sum(map(len,plan.values()))} measurements\n"
                             f"X {limits[0]}–{limits[1]} / Y {limits[2]}–{limits[3]} steps\n" +
                             ("Historical positions are scaled into the current X/Y limits."
                              if self.density.get() == HISTORICAL_MODE
                              else "Each frequency saves automatically in a new tuner/port/run folder."))
        except Exception as exc:
            self.summary.set(str(exc))

    def add_log(self,text):
        self.log.configure(state="normal")
        self.log.insert("end",text+"\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def busy(self,active):
        for widget,state in self.controls:
            widget.configure(state="disabled" if active else state)
        self.cancel_button.configure(state="normal" if active else "disabled")

    def launch(self,task):
        self.stop.clear()
        self.busy(True)
        def worker():
            try:
                task()
            except Cancelled as exc:
                self.events.put({"type":"finished","message":str(exc)})
            except Exception as exc:
                self.events.put({"type":"finished","message":f"Error: {exc}"})
        self.worker=threading.Thread(target=worker)
        self.worker.start()

    def test(self):
        config,name=self.config.get(),self.tuner.get()
        self.status.set("Testing instrument identities (no motion)...")
        def task():
            results=test_connections(config,name,notify=lambda message:self.events.put({"type":"diagnostic","message":message}))
            passed=sum(ok for ok,_ in results)
            self.events.put({"type":"finished","message":f"Connection checks: {passed}/{len(results)} passed. See log for details."})
        self.launch(task)

    def start(self):
        try:
            config,name,port,density=self.config.get(),self.tuner.get(),int(self.port.get()),self.density.get()
            fs=frequencies(self.freq.get())
            make_plan(config,name,fs,density)
            if not self.confirm.get():
                raise ValueError("Confirm calibration, RF orientation and mechanical limits first.")
        except Exception as exc:
            messagebox.showerror("Check setup",str(exc))
            return
        self.points=[]
        self.draw()
        self.progress["value"]=0
        self.status.set("Connecting...")
        def task():
            path=characterize(config,name,port,fs,density,cancel=self.stop,notify=self.events.put)
            self.events.put({"type":"finished","message":f"Calibration complete: {path}"})
        self.launch(task)

    def cancel(self):
        self.stop.set()
        self.status.set("Stop requested. Waiting for current instrument command.")
        self.cancel_button.configure(state="disabled")

    def close(self):
        if self.worker and self.worker.is_alive():
            self.cancel()
            messagebox.showinfo("Calibration active","Wait for the current command to finish before closing.")
        else:
            self.root.destroy()

    def draw(self):
        c=self.canvas
        c.delete("all")
        w,h=c.winfo_width(),c.winfo_height()
        r=max(1,min(w,h)/2-12)
        cx,cy=w/2,h/2
        c.create_oval(cx-r,cy-r,cx+r,cy+r,outline="#64748b")
        c.create_line(cx-r,cy,cx+r,cy,fill="#cbd5e1")
        c.create_line(cx,cy-r,cx,cy+r,fill="#cbd5e1")
        for v in (.25,.5,.75):
            c.create_oval(cx-r*v,cy-r*v,cx+r*v,cy+r*v,outline="#e2e8f0")
        for z in self.points:
            x,y=cx+r*z.real,cy-r*z.imag
            c.create_oval(x-2,y-2,x+2,y+2,fill="#1677a2",outline="")

    def poll(self):
        try:
            while True:
                e=self.events.get_nowait()
                kind=e["type"]
                if kind=="run":
                    self.add_log(e["path"])
                elif kind=="frequency":
                    self.points=[]
                    self.draw()
                    self.add_log(f"Frequency {e['frequency']/1e6:g} MHz: {e['count']} states")
                elif kind=="point":
                    self.points.append(e["gamma"])
                    self.draw()
                    self.progress["value"]=100*e["done"]/e["total"]
                    remaining=e["elapsed"]/e["done"]*(e["total"]-e["done"])
                    self.status.set(f"{e['frequency']/1e6:g} MHz | {e['index']}/{e['count']} | Total {e['done']}/{e['total']} | ETA {remaining/60:.1f} min")
                elif kind=="diagnostic":
                    self.status.set(e["message"])
                    self.add_log(e["message"])
                elif kind=="status":
                    self.status.set(e["message"])
                elif kind=="finished":
                    self.status.set(e["message"])
                    self.add_log(e["message"])
                    self.busy(False)
        except queue.Empty:
            pass
        self.root.after(100,self.poll)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config",default=str(Path(__file__).with_name("config.json")))
    ap.add_argument("--tuner")
    ap.add_argument("--dut-port",type=int,choices=(1,2))
    ap.add_argument("--frequencies",default=PRESET_MHZ,help="MHz, comma-separated")
    ap.add_argument("--density",choices=STATE_MODES,default="Standard")
    ap.add_argument("--test-connections",action="store_true",help="Test all configured endpoints independently, without motion")
    ap.add_argument("--plan",action="store_true",help="Show state counts without connecting")
    ap.add_argument("--confirm",action="store_true",help="Confirm physical setup and VNA calibration for headless operation")
    args=ap.parse_args()
    if args.test_connections:
        if not args.tuner:
            ap.error("--test-connections requires --tuner")
        results=test_connections(args.config,args.tuner)
        raise SystemExit(0 if all(ok for ok,_ in results) else 1)
    if args.tuner or args.plan:
        if not args.tuner:
            ap.error("--tuner is required")
        fs=frequencies(args.frequencies)
        _,_,plan,limits=make_plan(args.config,args.tuner,fs,args.density)
        print("Reference travel limits:",limits)
        for f,states in plan.items():
            print(f"{f/1e6:g} MHz: {len(states)} states")
        print("Total:",sum(map(len,plan.values())))
        if args.plan:
            return
        if not args.confirm or not args.dut_port:
            ap.error("Actual calibration requires --confirm and --dut-port")
        def progress(e):
            if e["type"]=="point":
                print(f"{e['frequency']/1e6:g} MHz {e['index']}/{e['count']} ({e['done']}/{e['total']})",flush=True)
            else:
                print(e,flush=True)
        print(characterize(args.config,args.tuner,args.dut_port,fs,args.density,notify=progress))
    else:
        if tk is None:
            ap.error("Tkinter is required for GUI mode; use --tuner for headless mode")
        root=tk.Tk()
        CalibrationWindow(root,args.config)
        root.mainloop()


if __name__=="__main__":
    main()
