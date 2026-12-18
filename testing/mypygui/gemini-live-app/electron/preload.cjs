const{contextBridge,ipcRenderer}=require('electron');contextBridge.exposeInMainWorld('electronAPI',{close:()=>ipcRenderer.send('window:close'),listFonts:()=>ipcRenderer.invoke('fonts:list')});
