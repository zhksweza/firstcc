const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('pomodoro', {
  setAlwaysOnTop: (flag) => ipcRenderer.send('set-always-on-top', flag),
  notify: (opts) => ipcRenderer.send('notify', opts),
  close: () => ipcRenderer.send('close')
});
