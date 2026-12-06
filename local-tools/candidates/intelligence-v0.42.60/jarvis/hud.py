"""Low-cost, state-driven orbital view of registered knowledge locations."""
from __future__ import annotations
import math,tkinter as tk
BG="#081724";CYAN="#71d8f1";MUTED="#8aa7ba"
PALETTE=("#59ccb9","#8badf0","#d6a0f2","#e3b277","#72c6e8")
class CoreCanvas(tk.Canvas):
    def __init__(self,parent,groups,on_group,status,low_motion,**kw):
        super().__init__(parent,bg=BG,highlightthickness=1,highlightbackground="#244459",height=214,**kw)
        self.groups=list(groups.items());self.on_group=on_group;self.status=status;self.low_motion=low_motion
        self.angle=0.4;self.hits=[];self.bind("<Configure>",lambda _:self.draw());self.bind("<Button-1>",self.pick);self.bind("<Motion>",self.hover)
        self.after(100,self.tick)
    def pick(self,e):
        for x,y,r,name in reversed(self.hits):
            if (e.x-x)**2+(e.y-y)**2<=(r+14)**2:self.on_group(name);return
    def hover(self,e):
        self.configure(cursor="hand2" if any((e.x-x)**2+(e.y-y)**2<=(r+14)**2 for x,y,r,_ in self.hits) else "")
    def tick(self):
        if self.winfo_ismapped() and not self.low_motion():
            self.angle=(self.angle+.025)%(2*math.pi);self.draw()
        self.after(125 if not self.low_motion() else 500,self.tick)
    def draw(self):
        w=max(360,self.winfo_width());h=max(205,self.winfo_height())
        self.delete("all");self.hits=[]
        phase,brain=self.status()
        color={"READY":CYAN,"REVIEW":"#ebc183","REQUEST ACTIVE":"#b6a2f4","LISTENING":"#67ddbb","SPEAKING":"#67ddbb","CHECKING":"#9bbefa","HELD":"#f2ac78"}.get(phase,CYAN)
        cx=w/2;cy=h*.49;r=min(54,h*.25)
        for x in range(0,int(w),35):self.create_line(x,0,x,h,fill="#0d2333")
        for y in range(0,int(h),35):self.create_line(0,y,w,y,fill="#0d2333")
        self.create_line(cx-24,cy,cx+24,cy,fill="#244758")
        self.create_text(15,13,anchor="nw",text="INTELLIGENCE CORE  /  LIVE INTERFACE STATE",fill=MUTED,font=("Segoe UI",9,"bold"))
        self.create_text(w-15,13,anchor="ne",text="REGISTERED MODEL LOCATIONS",fill=MUTED,font=("Segoe UI",9))
        rx=max(r+45,w*.34);ry=max(39,h*.26)
        self.create_oval(cx-rx,cy-ry,cx+rx,cy+ry,outline="#203d50",dash=(5,5))
        self.create_oval(cx-rx*.73,cy-ry*.66,cx+rx*.73,cy+ry*.66,outline="#142f42")
        nodes=[]
        for i,(name,n) in enumerate(self.groups):
            a=self.angle+i*2*math.pi/max(1,len(self.groups));depth=math.sin(a);x=cx+rx*math.cos(a);y=cy+ry*depth
            nodes.append((depth,x,y,name,n,PALETTE[i%len(PALETTE)]))
        def node(v):
            dep,x,y,name,n,c=v;size=9+(dep+1)*3.6
            self.create_line(cx,cy,x,y,fill="#173449",dash=(3,6))
            self.create_oval(x-size-4,y-size-4,x+size+4,y+size+4,outline=c,stipple="gray50")
            self.create_oval(x-size,y-size,x+size,y+size,fill="#123547",outline=c,width=1)
            self.create_oval(x-size*.46,y-size*.46,x+size*.46,y+size*.46,fill=c,outline="")
            label={"HF cache":"Hugging Face","AI Models":"AI Models","LM Studio":"LM Studio","ComfyUI main":"ComfyUI","ComfyUI Trellis":"Trellis"}.get(name,name)
            # Label is deliberately outside the node. Keep all text inside the canvas.
            ly=y+size+8 if dep>=0 else y-size-8
            self.create_text(max(45,min(w-45,x)),ly,text=f"{label} · {n}",fill="#b8d2e0",font=("Segoe UI",8),anchor="n" if dep>=0 else "s")
            self.hits.append((x,y,size,name))
        for v in sorted(nodes):
            if v[0]<0:node(v)
        # Layered central core, segmented rings and slowly moving markers. Canvas, not a GPU-heavy 3D engine.
        for j in range(6,0,-1):
            rr=r+j*3
            self.create_oval(cx-rr,cy-rr,cx+rr,cy+rr,outline="#163448" if j>2 else "#28536a",width=1)
        for i,rr in enumerate((r+11,r+2,r-7)):
            for k in range(4):
                start=(self.angle*90*(1 if i%2==0 else -1)+k*90+i*17)%360
                self.create_arc(cx-rr,cy-rr,cx+rr,cy+rr,start=start,extent=62-i*7,style="arc",outline=color,width=2 if i==0 else 1)
        for i in range(8):
            a=i*math.pi/4+self.angle*.4;rr=r+15
            self.create_line(cx+rr*math.cos(a),cy+rr*math.sin(a),cx+(rr+5)*math.cos(a),cy+(rr+5)*math.sin(a),fill=color)
        self.create_oval(cx-r+15,cy-r+15,cx+r-15,cy+r-15,fill="#0e3044",outline="#40748b",width=1)
        self.create_oval(cx-19,cy-19,cx+19,cy+19,fill="#1f5367",outline=color,width=2)
        self.create_oval(cx-8,cy-8,cx+8,cy+8,fill=color,outline="")
        self.create_text(cx,cy+35,text="J.A.R.V.I.S.",fill="#e1f2f7",font=("Segoe UI",8,"bold"))
        for v in sorted(nodes):
            if v[0]>=0:node(v)
        self.create_rectangle(cx-110,h-31,cx+110,h-8,fill="#0b1f2d",outline="#26495b")
        self.create_text(cx,h-19,text=phase+"  ·  "+brain,fill=color,font=("Segoe UI",9,"bold"))
        self.create_text(14,h-13,anchor="sw",text="Select an orbit to browse its catalogue.",fill=MUTED,font=("Segoe UI",8))
