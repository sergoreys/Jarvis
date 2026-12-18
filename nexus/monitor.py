def dialog(app):
    import tkinter as tk
    import psutil, torch
    from collections import deque
    w=tk.Toplevel(app.root); w.title('Мониторинг ресурсов')
    label=tk.Label(w,justify='left'); label.pack()
    canvas=tk.Canvas(w,width=420,height=180,bg='white');canvas.pack()
    proc=psutil.Process(); psutil.cpu_percent(); history=deque(maxlen=60)
    def tick():
        if not w.winfo_exists():return
        cpu=psutil.cpu_percent();vm=psutil.virtual_memory();history.append((cpu,vm.percent))
        lines=[f'CPU: {cpu:.0f}% | RAM: {vm.percent}% | NEXUS RSS: {proc.memory_info().rss/2**30:.2f} GB']
        try:
            import pynvml as nv
            nv.nvmlInit()
            try:
                for i in range(nv.nvmlDeviceGetCount()):
                    h=nv.nvmlDeviceGetHandleByIndex(i);lines.append(f'GPU {i}: {nv.nvmlDeviceGetTemperature(h,nv.NVML_TEMPERATURE_GPU)} C')
            finally:nv.nvmlShutdown()
        except Exception:lines.append('GPU temperature unavailable')
        label.config(text='\n'.join(lines));canvas.delete('all')
        for j,color in enumerate(('blue','green')):
            pts=[v for i,p in enumerate(history) for v in (i*7,180-p[j]*1.8)]
            if len(pts)>=4:canvas.create_line(*pts,fill=color,width=2)
        w.after(1000,tick)
    tick()
