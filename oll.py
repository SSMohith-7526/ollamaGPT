# ollama_app.py
import subprocess
import shlex
import json
from flask import Flask, request, jsonify, render_template_string

# ======= CONFIG =======
DEFAULT_MODEL = "gemma:2b"      # recommended
FALLBACK_MODELS = ["phi3:mini", "tinydolphin"]  # used if default fails
OLLAMA_TIMEOUT = 60             # seconds for model response

# ======= FLASK APP =======
app = Flask(__name__, static_url_path="/static")

# ======= SIMPLE FRONTEND (single-file) =======
HTML = """
<!doctype html>
<html>
<head>
  <meta charset="utf-8"/>
  <title>Local Ollama Assistant</title>
  <meta name="viewport" content="width=device-width,initial-scale=1"/>
  <style>
    body { font-family: Inter, Arial, sans-serif; background:#0b1020; color:#e6eef8; margin:0; display:flex; flex-direction:column; align-items:center; }
    header { margin:20px 0; text-align:center; }
    .container { width:92%; max-width:900px; }
    .controls { display:flex; gap:10px; align-items:center; margin-bottom:10px; flex-wrap:wrap; }
    select, input[type="text"], textarea { padding:10px; border-radius:8px; border:1px solid #222; background:#0f1724; color:#e6eef8; }
    button { padding:10px 14px; border-radius:8px; border:none; background:#2563eb; color:white; cursor:pointer; }
    button:disabled{opacity:0.6;cursor:not-allowed}
    #chat { background:#071028; border-radius:12px; padding:12px; min-height:300px; max-height:58vh; overflow:auto; }
    .msg { margin:8px 0; padding:10px 12px; border-radius:10px; max-width:85%; white-space:pre-wrap; line-height:1.4; }
    .user { margin-left:auto; background:#134e8a; }
    .bot  { margin-right:auto; background:#0f1724; border:1px solid #1f2937; }
    .actions { display:flex; gap:8px; margin-top:8px; flex-wrap:wrap; }
    footer { margin:20px 0 40px 0; color:#94a3b8; }
    textarea { width:100%; height:120px; resize:vertical; }
    .row { display:flex; gap:10px; }
    @media(max-width:720px){ .controls { flex-direction:column; align-items:stretch } .row{flex-direction:column} }
  </style>
</head>
<body>
  <header>
    <h1>Local Ollama Assistant</h1>
    <div style="color:#94a3b8">Model runner: Ollama — choose model and action</div>
  </header>

  <div class="container">
    <div class="controls">
      <label for="model">Model</label>
      <select id="model">
        <option value="gemma:2b">gemma:2b (recommended)</option>
        <option value="phi3:mini">phi3:mini</option>
        <option value="tinydolphin">tinydolphin</option>
        <option value="llama3:instruct">llama3:instruct</option>
        <option value="mistral:latest">mistral:latest</option>
      </select>

      <label for="task">Task</label>
      <select id="task">
        <option value="chat">Chat</option>
        <option value="summarize">Summarize</option>
        <option value="analyze">Analyze Claim (Approve/Reject)</option>
        <option value="quiz">Generate Quiz</option>
        <option value="learning_path">Generate Learning Path</option>
      </select>

      <button id="sendBtn">Run</button>
      <button id="clearBtn">Clear</button>
    </div>

    <div>
      <textarea id="input" placeholder="Paste policy text, claim description, or instruction here..."></textarea>
    </div>

    <div class="actions">
      <div style="flex:1">
        <input id="short_input" type="text" placeholder="Short prompt / question (optional)"/>
      </div>
      <div style="display:flex;gap:8px">
        <button id="example1">Example: Summarize policy</button>
        <button id="example2">Example: Approve/Reject</button>
        <button id="example3">Example: Quiz</button>
      </div>
    </div>

    <div id="chat" aria-live="polite"></div>

    <div style="margin-top:12px" id="status"></div>
  </div>

  <footer>
    Tip: set <code>OLLAMA_NUM_GPU=0</code> if your machine has limited GPU RAM.
  </footer>

<script>
const sendBtn = document.getElementById("sendBtn");
const clearBtn = document.getElementById("clearBtn");
const modelSel = document.getElementById("model");
const taskSel = document.getElementById("task");
const inputArea = document.getElementById("input");
const shortInput = document.getElementById("short_input");
const chat = document.getElementById("chat");
const status = document.getElementById("status");

function appendUser(text){
  const d = document.createElement("div"); d.className = "msg user"; d.textContent = text; chat.appendChild(d); chat.scrollTop = chat.scrollHeight;
}
function appendBot(text){
  const d = document.createElement("div"); d.className = "msg bot"; d.textContent = text; chat.appendChild(d); chat.scrollTop = chat.scrollHeight;
}
function setStatus(t){ status.textContent = t; }

sendBtn.onclick = async () => {
  const model = modelSel.value;
  const task = taskSel.value;
  const body = (inputArea.value || "").trim();
  const short = (shortInput.value || "").trim();

  if(!body && !short){ alert("Please provide text or a short prompt."); return; }

  let prompt = short ? short + (body ? "\\n\\n" + body : "") : body;

  appendUser(`(${task}) ${prompt}`);
  appendBot("⏳ Thinking..."); setStatus("Running model...");

  sendBtn.disabled = true;

  try {
    const res = await fetch("/api/run", {
      method:"POST",
      headers:{"Content-Type":"application/json"},
      body: JSON.stringify({model, task, prompt})
    });
    const j = await res.json();
    // replace last bot "thinking..." with actual output
    const bots = document.querySelectorAll(".msg.bot");
    if(bots.length) bots[bots.length-1].textContent = j.output;
    setStatus("Done.");
  } catch(err){
    const bots = document.querySelectorAll(".msg.bot");
    if(bots.length) bots[bots.length-1].textContent = "⚠️ Error: " + err.message;
    setStatus("Error occurred");
  } finally {
    sendBtn.disabled = false;
  }
};

clearBtn.onclick = () => { chat.innerHTML = ""; setStatus(""); };

document.getElementById("example1").onclick = () => {
  taskSel.value = "summarize";
  inputArea.value = "This policy covers vehicle damage, theft and third-party liability. Exclusions: intentional acts, racing, driving under influence. Claims must be filed within 30 days.";
  shortInput.value = "Summarize the policy in 3 bullet points.";
};
document.getElementById("example2").onclick = () => {
  taskSel.value = "analyze";
  inputArea.value = "Policy covers accidental injury during normal driving. Case: Claimant reports injuries sustained during an illegal street race.";
  shortInput.value = "Decide Approve or Reject with brief reason and clause reference.";
};
document.getElementById("example3").onclick = () => {
  taskSel.value = "quiz";
  inputArea.value = "";
  shortInput.value = "Create 5 multiple-choice questions about insurance policy exclusions (with answers).";
};
</script>

</body>
</html>
"""

# ======= HELPERS =======
def run_ollama(prompt: str, model: str, timeout: int = OLLAMA_TIMEOUT) -> str:
    """
    Run ollama model via subprocess and return stdout (text).
    Uses UTF-8 decoding and ignores invalid chars to avoid Windows cp1252 issues.
    Falls back automatically on smaller models if the chosen model errors.
    """
    models_to_try = [model] + [m for m in FALLBACK_MODELS if m != model]
    last_err = None

    for m in models_to_try:
        try:
            # build command as list to avoid shell issues
            cmd = ["ollama", "run", m, prompt]
            proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore", timeout=timeout)
            if proc.returncode == 0 and proc.stdout and proc.stdout.strip():
                return proc.stdout.strip()
            # if stderr indicates memory/GPU issues, capture and try fallback
            stderr = (proc.stderr or "").strip()
            if stderr:
                last_err = f"Model '{m}' error: {stderr}"
            else:
                last_err = f"Model '{m}' returned no output."
        except subprocess.TimeoutExpired:
            last_err = f"Model '{m}' timed out after {timeout}s."
        except Exception as e:
            last_err = f"Model '{m}' exception: {str(e)}"
    # all models failed
    return f"⚠️ All models failed. Last error: {last_err}"

def build_prompt(task: str, prompt_text: str) -> str:
    """
    Create a structured prompt for different tasks so the LLM responds in the expected format.
    """
    if task == "chat":
        return prompt_text
    if task == "summarize":
        return f"Please provide a concise, structured summary (3-6 bullet points) of the following text:\\n\\n{prompt_text}"
    if task == "analyze":
        # produce a short decision: Approve/Reject plus reason and matched clause
        return (
            "You are an insurance policy analyst. Given the policy text and case description, output a short JSON ONLY with keys: "
            "\"decision\" (Approved/Rejected), \"reason\" (one sentence), \"matched_clause\" (exact clause text), \"clause_ref\" (Page/Section if available). "
            f"Context and case:\\n{prompt_text}"
        )
    if task == "quiz":
        return f"Create 5 multiple-choice questions (4 options each) based on the following content or topic. Mark the correct answer with (Correct).\\n\\n{prompt_text}"
    if task == "learning_path":
        return f"Design a learning path for a learner based on the following brief: {prompt_text}\\nProvide week-by-week topics, suggested resources, and a 3-project plan."
    # default fallback
    return prompt_text

# ======= FLASK ROUTES =======
@app.route("/")
def index():
    return render_template_string(HTML)

@app.route("/api/run", methods=["POST"])
def api_run():
    data = request.get_json() or {}
    model = data.get("model") or DEFAULT_MODEL
    task = data.get("task") or "chat"
    prompt_text = (data.get("prompt") or "").strip()
    if not prompt_text:
        return jsonify({"error":"Prompt is empty", "output":""}), 400

    structured_prompt = build_prompt(task, prompt_text)
    output = run_ollama(structured_prompt, model)
    # For 'analyze', try to cleanly parse JSON from response; otherwise return raw
    if task == "analyze":
        # try to extract JSON block
        import re
        m = re.search(r"\{.*\}", output, re.DOTALL)
        if m:
            try:
                parsed = json.loads(m.group())
                # normalize keys if possible
                return jsonify({"output": json.dumps(parsed, indent=2)})
            except Exception:
                # return raw if JSON fails
                return jsonify({"output": output})
        else:
            return jsonify({"output": output})
    return jsonify({"output": output})

# ======= RUN SERVER =======
if __name__ == "__main__":
    print("Starting Ollama Assistant (Flask) — default model:", DEFAULT_MODEL)
    print("Open http://127.0.0.1:5000 in your browser.")
    app.run(host="0.0.0.0", port=5000, debug=True)
