"""Data-bound project graph: rotate, zoom and select actual source identities."""
import math
import tkinter as tk

class ProjectGraph(tk.Canvas):
    def __init__(self,parent,select):
        super().__init__(parent,bg='#091722',highlightthickness=0,height=230)
        self.select=select;self.data={'nodes':[],'edges':[]};self.angle=0.;self.zoom=1.;self.anchor=None
        self.bind('<Configure>',lambda e:self.draw())
        self.bind('<ButtonPress-1>',self.down);self.bind('<B1-Motion>',self.drag)
        self.bind('<MouseWheel>',self.wheel)
    def set_data(self,data):self.data=data;self.draw()
    def down(self,event):
        self.anchor=event.x
        tags=self.gettags('current')
        for tag in tags:
            if tag.startswith('source:'):self.select(tag[7:])
    def drag(self,event):
        if self.anchor is not None:self.angle+=(event.x-self.anchor)/160;self.anchor=event.x;self.draw()
    def wheel(self,event):self.zoom=max(.5,min(2.,self.zoom*(1.1 if event.delta>0 else .9)));self.draw()
    def draw(self):
        self.delete('all');nodes=self.data['nodes']
        if not nodes:return
        w,h=max(10,self.winfo_width()),max(10,self.winfo_height());positions={}
        for i,node in enumerate(nodes):
            if i==0:x=y=z=0
            else:
                a=2*math.pi*(i-1)/max(1,len(nodes)-1)+self.angle
                x=math.cos(a);z=math.sin(a);y=math.sin(a*2)*.35
            perspective=1/(1.6-z*.3)
            positions[node['id']]=(w/2+x*min(w*.35,230)*self.zoom*perspective,h/2+y*h*.6*self.zoom*perspective,z)
        for a,b in self.data['edges']:
            self.create_line(*positions[a][:2],*positions[b][:2],fill='#315b70')
        for node in sorted(nodes,key=lambda n:positions[n['id']][2]):
            x,y,z=positions[node['id']];r=8+(z+1)*2
            tags=('source:'+node['id'],) if node['kind']=='source' else ()
            self.create_oval(x-r,y-r,x+r,y+r,fill='#65d8bc' if tags else '#92c6ff',outline='',tags=tags)
            self.create_text(x,y+22,text=node['label'][:26],fill='#d8ebf4',font=('Segoe UI',9),tags=tags)
        self.create_text(8,8,anchor='nw',text='Actual project → sources • drag to rotate • wheel to zoom • select a source',fill='#8da5b4',font=('Segoe UI',8))
