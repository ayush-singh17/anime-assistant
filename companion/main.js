const { app, BrowserWindow, globalShortcut, ipcMain, powerMonitor, screen, session, systemPreferences } = require("electron");
const fs = require("node:fs");
const path = require("node:path");
const { execFile } = require("child_process");

let win;
const posFile = path.join(app.getPath("userData"), "pos.json");

function initialPosition() {
  const b = screen.getPrimaryDisplay().bounds;   // full screen, including the Dock strip
  return { x: b.x + b.width - 250, y: b.y + b.height - 375 };
}

app.whenReady().then(() => {
  const token = fs.readFileSync(path.join(__dirname, "..", "data", ".token"), "utf8").trim();
  ipcMain.handle("token", () => token);
  ipcMain.handle("idle", () => powerMonitor.getSystemIdleTime());

  win = new BrowserWindow({
    width: 240, height: 375, ...initialPosition(),
    transparent: true, frame: false, hasShadow: false, resizable: false,
    alwaysOnTop: true, enableLargerThanScreen: true,
    webPreferences: { preload: path.join(__dirname, "preload.js"), contextIsolation: true }
  });

  function setInteractive(over) {
    if (over) win.setIgnoreMouseEvents(false);
    else win.setIgnoreMouseEvents(true, { forward: true });
  }

  win.setAlwaysOnTop(true, "screen-saver");
  win.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
  setInteractive(false);

  ipcMain.on("fit", (_, h) => {
    const b = win.getBounds();
    const height = Math.min(Math.max(Math.round(h), 375), 660);
    if (height !== b.height)   // keep the bottom edge where it is
      win.setBounds({ x: b.x, y: b.y + b.height - height, width: b.width, height });
  });

  let videoOn = false, shotOn = false, peekUntil = 0, hidden = false;
  const VIDEO = /^\s*pid \d+\((?!caffeinate|Electron).*(NoDisplaySleepAssertion|PreventUserIdleDisplaySleep) named/m;
  function update() {
    const hide = shotOn || (videoOn && Date.now() > peekUntil);
    if (hide && !hidden && win.isVisible()) { win.hide(); hidden = true; }
    else if (!hide && hidden) { win.showInactive(); hidden = false; }
  }
  function peek() { peekUntil = Date.now() + 60000; update(); }
  ipcMain.on("peek", peek);
  setInterval(() => execFile("pmset", ["-g", "assertions"], (err, out) => {
    if (!err) { videoOn = VIDEO.test(out); update(); }
  }), 3000);

  session.defaultSession.setPermissionRequestHandler((wc, perm, cb, d) =>
    cb(wc === win.webContents && perm === "media" && !!d.mediaTypes?.every(t => t === "audio")));
  ipcMain.handle("mic", () => systemPreferences.askForMediaAccess("microphone"));
  globalShortcut.register("Control+Alt+V", () => { peek(); win.webContents.send("mic-toggle"); });

  ipcMain.on("hover", (_, over) => setInteractive(over === true));
  ipcMain.on("move", (_, dx, dy) => {
    if (!Number.isSafeInteger(dx) || !Number.isSafeInteger(dy)) return;
    const [x, y] = win.getPosition();
    win.setPosition(x + dx, y + dy, false);
  });
  ipcMain.on("save", () => {
    const [x, y] = win.getPosition();
    try {
      fs.writeFileSync(posFile, JSON.stringify({ x, y }));
    } catch (error) {
      console.warn("Could not save position:", error.message);
    }
  });

  ipcMain.handle("chat", async (_, text) => {
    const response = await fetch("http://localhost:8000/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Token": token },
      body: JSON.stringify({ text })
    });
    if (!response.ok) throw new Error("Chat server returned HTTP " + response.status);
    const data = await response.json();
    if (typeof data.reply !== "string") throw new Error("Chat response is missing reply");
    return data.reply;
  });

  const moveRegistered = globalShortcut.register("CommandOrControl+Shift+M", () => {
    if (win.isDestroyed()) return;
    win.webContents.send("toggle-move");
  });
  if (!moveRegistered) console.warn("The move shortcut is already in use.");

  win.loadFile(path.join(__dirname, "index.html"));
  const registered = globalShortcut.register("CommandOrControl+Shift+Space", () => {
    if (win.isDestroyed()) return;
    peek();
    win.show();
    win.focus();
    win.webContents.send("talk");
  });
  if (!registered) console.warn("The talk shortcut is already in use.");

  const STOP = path.join(__dirname, "..", "data", "STOP");
  const toggleStop = () => {
    if (fs.existsSync(STOP)) fs.unlinkSync(STOP); else fs.writeFileSync(STOP, "");
    return fs.existsSync(STOP);
  };
  ipcMain.handle("stop-state", () => fs.existsSync(STOP));
  ipcMain.handle("stop-toggle", () => toggleStop());
  globalShortcut.register("CommandOrControl+Shift+K", () => win.webContents.send("stop", toggleStop()));
  globalShortcut.register("Control+Alt+S", () => win.webContents.send("stop-speech"));
  globalShortcut.register("Control+Alt+Q", () => app.quit());
});

app.on("window-all-closed", () => app.quit());
app.on("will-quit", () => globalShortcut.unregisterAll());
