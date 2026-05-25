const { app, BrowserWindow, Tray, Menu, ipcMain, Notification, nativeImage } = require('electron');
const path = require('path');

let win;
let tray;

function createTrayIcon() {
  const size = 32;
  const buf = Buffer.alloc(size * size * 4, 0);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const cx = size / 2, cy = size / 2;
      const r = Math.sqrt((x - cx) ** 2 + (y - cy) ** 2);
      const i = (y * size + x) * 4;
      if (r < size / 2 - 1.5) {
        buf[i] = 60; buf[i+1] = 76; buf[i+2] = 204; buf[i+3] = 255;
      } else if (r < size / 2) {
        const a = Math.round((size/2 - r) * 255);
        buf[i] = 60; buf[i+1] = 76; buf[i+2] = 204; buf[i+3] = Math.max(0, a);
      }
    }
  }
  const icon = nativeImage.createFromBitmap(buf, { width: size, height: size });
  tray = new Tray(icon.resize({ width: 16, height: 16 }));
  const ctx = Menu.buildFromTemplate([
    { label: 'Show/Hide', click: () => win.isVisible() ? win.hide() : win.show() },
    { type: 'separator' },
    { label: 'Always on Top', type: 'checkbox', checked: true, click: (item) => win.setAlwaysOnTop(item.checked) },
    { type: 'separator' },
    { label: 'Quit', click: () => { app.isQuitting = true; app.quit(); } }
  ]);
  tray.setContextMenu(ctx);
  tray.setToolTip('Pomodoro Timer');
}

function createWindow() {
  const { screen } = require('electron');
  const { width: sw } = screen.getPrimaryDisplay().workAreaSize;
  const ww = 340, wh = 460;

  win = new BrowserWindow({
    width: ww, height: wh,
    x: sw - ww - 24, y: 48,
    frame: false,
    resizable: false,
    alwaysOnTop: true,
    skipTaskbar: true,
    transparent: true,
    webPreferences: { nodeIntegration: false, contextIsolation: true, preload: path.join(__dirname, 'preload.js') }
  });

  win.loadFile('index.html');
  win.setVisibleOnAllWorkspaces(true);

  createTrayIcon();
}

ipcMain.on('set-always-on-top', (_e, flag) => win.setAlwaysOnTop(flag));

ipcMain.on('notify', (_e, { title, body }) => {
  if (Notification.isSupported()) {
    new Notification({ title, body }).show();
  }
});

ipcMain.on('close', () => {
  win.hide();
});

app.whenReady().then(createWindow);

app.on('before-quit', () => { app.isQuitting = true; });

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit();
});
