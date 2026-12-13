const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("api", {
  hover: (over) => ipcRenderer.send("hover", over),
  move: (dx, dy) => ipcRenderer.send("move", dx, dy),
  save: () => ipcRenderer.send("save"),
  onToggleMove: (fn) => ipcRenderer.on("toggle-move", () => fn()),
  onTalk: (fn) => ipcRenderer.on("talk", () => fn()),
  chat: (text) => ipcRenderer.invoke("chat", text)
});
