const char = document.getElementById("char");
const box = document.getElementById("box");
const bubble = document.getElementById("bubble");
let drag = null;
let interactive = false;
let busy = false;
let moveMode = false;

function setInteractive(over) {
  if (interactive === over) return;
  interactive = over;
  window.api.hover(over);
}

function updateHover(event) {
  const element = document.elementFromPoint(event.clientX, event.clientY);
  setInteractive(Boolean(moveMode || element?.closest(".hit")));
}

// Electron forwards mouse moves while the desktop receives clicks.
window.addEventListener("mousemove", updateHover);
document.documentElement.addEventListener("mouseleave", () => {
  if (!moveMode) setInteractive(false);
});

char.addEventListener("pointerdown", (event) => {
  if (!moveMode || event.button !== 0 || drag) return;
  event.preventDefault();
  drag = { id: event.pointerId, x: event.screenX, y: event.screenY };
  setInteractive(true);
  char.setPointerCapture(event.pointerId);
  char.classList.add("dragging");
});

char.addEventListener("pointermove", (event) => {
  if (drag?.id !== event.pointerId) return;
  const dx = Math.trunc(event.screenX - drag.x);
  const dy = Math.trunc(event.screenY - drag.y);
  if (dx || dy) {
    window.api.move(dx, dy);
    drag.x += dx;
    drag.y += dy;
  }
});

function endMove() {
  moveMode = false;
  char.classList.remove("move-ready");
  setInteractive(false);
  if (!drag) return;
  const pointerId = drag.id;
  drag = null;
  char.classList.remove("dragging");
  if (char.hasPointerCapture(pointerId)) char.releasePointerCapture(pointerId);
  window.api.save();
}

window.api.onToggleMove(() => {
  if (moveMode) return endMove();
  moveMode = true;
  char.classList.add("move-ready");
  setInteractive(true);
});

function finishDrag(event) {
  if (drag?.id !== event.pointerId) return;
  endMove();
  updateHover(event);
}
char.addEventListener("pointerup", finishDrag);
char.addEventListener("pointercancel", finishDrag);
char.addEventListener("lostpointercapture", finishDrag);

window.api.onTalk(() => {
  if (moveMode) endMove();
  if (busy) return;
  box.hidden = false;
  box.focus();
});

box.addEventListener("keydown", async (event) => {
  if (event.isComposing || event.key !== "Enter" || busy) return;
  const text = box.value.trim();
  if (!text) return;
  busy = true;
  box.value = "";
  box.hidden = true;
  bubble.hidden = false;
  bubble.textContent = "…";
  try {
    bubble.textContent = await window.api.chat(text);
  } catch (error) {
    console.error(error);
    bubble.textContent = "Chat failed. Check the server on localhost:8000.";
  } finally {
    busy = false;
  }
});

const kill = document.getElementById("kill");
const show = on => { kill.textContent = on ? "▶ resume" : "⛔ stop"; kill.style.background = on ? "#fbb" : "#fff"; };
api.stopState().then(show);
kill.onclick = () => api.stopToggle().then(show);
api.onStop(show);
