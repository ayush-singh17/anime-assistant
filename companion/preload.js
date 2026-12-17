const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("api", {
  hover: (over) => ipcRenderer.send("hover", over),
  move: (dx, dy) => ipcRenderer.send("move", dx, dy),
  save: () => ipcRenderer.send("save"),
  onToggleMove: (fn) => ipcRenderer.on("toggle-move", () => fn()),
  onTalk: (fn) => ipcRenderer.on("talk", () => fn()),
  chat: (text) => ipcRenderer.invoke("chat", text),
  token: () => ipcRenderer.invoke("token"),
  idle: () => ipcRenderer.invoke("idle"),
  stopState: () => ipcRenderer.invoke("stop-state"),
  stopToggle: () => ipcRenderer.invoke("stop-toggle"),
  onStop: (fn) => ipcRenderer.on("stop", (_, on) => fn(on)),
  onStopSpeech: (fn) => ipcRenderer.on("stop-speech", fn),
  micAccess: () => ipcRenderer.invoke("mic"),
  onMic: (fn) => ipcRenderer.on("mic-toggle", () => fn()),
  peek: () => ipcRenderer.send("peek"),
  fit: (h) => ipcRenderer.send("fit", h),
});
