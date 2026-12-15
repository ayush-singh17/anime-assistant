const { app, BrowserWindow, globalShortcut, ipcMain, powerMonitor, screen } = require("electron");
const fs = require("node:fs");
const path = require("node:path");

let win;
const posFile = path.join(app.getPath("userData"), "pos.json");

function initialPosition() {
  try {
    const { x, y } = JSON.parse(fs.readFileSync(posFile, "utf8"));
    if (Number.isInteger(x) && Number.isInteger(y)) {
      const visible = screen.getAllDisplays().some(({ workArea: a }) =>
        x >= a.x && x < a.x + a.width && y >= a.y && y < a.y + a.height
      );
      if (visible) return { x, y };
    }
  } catch (error) {
    if (error.code !== "ENOENT") console.warn("Could not read saved position:", error.message);
  }
  const area = screen.getPrimaryDisplay().workArea;
  return { x: area.x + area.width - 340, y: area.y + 200 };
}

app.whenReady().then(() => {
  const token = fs.readFileSync(path.join(__dirname, "..", "data", ".token"), "utf8").trim();
  ipcMain.handle("token", () => token);
  ipcMain.handle("idle", () => powerMonitor.getSystemIdleTime());

  win = new BrowserWindow({
    width: 320, height: 420, ...initialPosition(),
    transparent: true, frame: false, hasShadow: false, resizable: false,
    alwaysOnTop: true,
    webPreferences: { preload: path.join(__dirname, "preload.js"), contextIsolation: true }
  });

  function setInteractive(over) {
    if (over) win.setIgnoreMouseEvents(false);
    else win.setIgnoreMouseEvents(true, { forward: true });
  }

  win.setAlwaysOnTop(true, "screen-saver");
  win.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
  setInteractive(false);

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
});

app.on("window-all-closed", () => app.quit());
app.on("will-quit", () => globalShortcut.unregisterAll());
