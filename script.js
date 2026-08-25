const form = document.getElementById("chatForm");
const input = document.getElementById("message");
const chat = document.getElementById("chat");
const statusEl = document.getElementById("status");
const sendBtn = document.getElementById("sendBtn");
const clearBtn = document.getElementById("clearBtn");

const userId = localStorage.getItem("nutrition_user_id") ||
  ("web-" + crypto.randomUUID());
localStorage.setItem("nutrition_user_id", userId);

function addMessage(type, text) {
  const div = document.createElement("div");
  div.className = "message " + type;
  const label = document.createElement("b");
  label.textContent = type === "user" ? "You: " : "Assistant: ";
  div.appendChild(label);
  div.appendChild(document.createTextNode(text));
  chat.appendChild(div);
  chat.scrollTop = chat.scrollHeight;
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const message = input.value.trim();
  if (!message) return;

  addMessage("user", message);
  input.value = "";
  sendBtn.disabled = true;
  statusEl.textContent = "Thinking...";

  try {
    const res = await fetch("/chat", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({message, user_id: userId})
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Request failed");
    addMessage("bot", data.reply);
    statusEl.textContent = "";
  } catch (err) {
    addMessage("bot", err.message);
    statusEl.textContent = "Please check your API/Firebase configuration.";
  } finally {
    sendBtn.disabled = false;
    input.focus();
  }
});

clearBtn.addEventListener("click", () => {
  chat.innerHTML = "";
  addMessage("bot", "Chat cleared. Ask me a nutrition-related question.");
});
