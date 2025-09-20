// ---------- Variables ----------
const history = [];
let historyIndex = -1;

// List of common shell commands for auto-completion
const commands = ["ls", "pwd", "cd", "mkdir", "rm", "echo", "cat", "touch", "clear"];

// ---------- Unified Input Handler ----------
async function handleInput() {
  const input = document.getElementById("terminal-input");
  const message = input.value.trim();
  if (!message) return;

  // Add to history
  history.push(message);
  historyIndex = history.length;

  const box = document.getElementById("terminal-box");
  box.innerHTML += `<div class="user-msg">${message}</div>`;
  input.value = "";

  // Determine if message is a shell command
  const cmdRegex = /^(ls|pwd|cd|mkdir|rm|echo|cat|touch|clear)\b/;
  const endpoint = cmdRegex.test(message) ? "/command" : "/chat";
  const payload = cmdRegex.test(message) ? { cmd: message } : { message };

  try {
    const response = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });

    const data = await response.json();
    const reply = data.output || data.reply || data.error || "⚠️ Error";
    box.innerHTML += `<div class="ai-msg">${reply}</div>`;
    box.scrollTop = box.scrollHeight;
  } catch (error) {
    box.innerHTML += `<div class="ai-msg">⚠️ ${error}</div>`;
  }
}

// ---------- Command History & Auto-Completion ----------
document.getElementById("terminal-input").addEventListener("keydown", function(e) {
  if (e.key === "ArrowUp") {
    if (historyIndex > 0) {
      historyIndex--;
      this.value = history[historyIndex];
    }
    e.preventDefault();
  } else if (e.key === "ArrowDown") {
    if (historyIndex < history.length - 1) {
      historyIndex++;
      this.value = history[historyIndex];
    } else {
      historyIndex = history.length;
      this.value = "";
    }
    e.preventDefault();
  } else if (e.key === "Tab") {
    e.preventDefault();
    const partial = this.value.trim();
    const match = commands.find(c => c.startsWith(partial));
    if (match) this.value = match;
  }
});
