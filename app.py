from flask import Flask, request, jsonify, render_template
import subprocess
import os
import shutil

app = Flask(__name__)

# Serve frontend
@app.route("/")
def index():
    return render_template("index.html")

# Terminal shell commands
@app.route("/command", methods=["POST"])
def command():
    cmd = request.json.get("cmd", "").strip()
    if not cmd:
        return jsonify({"output": "❌ No command provided"})
    try:
        # Handle cd separately
        if cmd.startswith("cd"):
            parts = cmd.split(maxsplit=1)
            if len(parts) < 2:
                return jsonify({"output": "❌ No directory specified"})
            target = parts[1].strip()
            try:
                os.chdir(target)
                return jsonify({"output": f"✅ Changed directory to {os.getcwd()}"})
            except FileNotFoundError:
                return jsonify({"output": f"❌ Directory '{target}' does not exist"})
        else:
            # Run shell command
            result = subprocess.run(cmd, shell=True, text=True, capture_output=True)
            output = result.stdout.strip()
            error = result.stderr.strip()
            if output:
                return jsonify({"output": output})
            elif error:
                return jsonify({"output": f"❌ {error}"})
            else:
                return jsonify({"output": f"✅ Command '{cmd}' executed successfully"})
    except Exception as e:
        return jsonify({"output": f"❌ {str(e)}"})

# AI natural language commands
@app.route("/chat", methods=["POST"])
def chat():
    message = request.json.get("message", "").strip()
    if not message:
        return jsonify({"reply": "❌ No message provided"})

    msg = message.lower()
    try:
        # ---- CREATE FOLDER ----
        if any(k in msg for k in ["create folder", "created folder", "mkdir", "create a folder named"]):
            words = msg.split()
            folder = words[words.index("named")+1] if "named" in words else words[-1]
            os.makedirs(folder, exist_ok=True)
            return jsonify({"reply": f"✅ Folder '{folder}' created"})

        # ---- CREATE FILE ----
        elif any(k in msg for k in ["create file", "touch", "create a file named"]):
            words = msg.split()
            filename = words[words.index("named")+1] if "named" in words else words[-1]
            open(filename, "w").close()
            return jsonify({"reply": f"✅ File '{filename}' created"})

        # ---- WRITE TO FILE ----
        elif "write" in msg and "in" in msg:
            text = msg.split("write")[1].split("in")[0].strip().strip('"')
            filename = msg.split("in")[1].strip()
            with open(filename, "w") as f:
                f.write(text)
            return jsonify({"reply": f"✅ Written to '{filename}'"})

        # ---- APPEND TO FILE ----
        elif "append" in msg and "to" in msg:
            text = msg.split("append")[1].split("to")[0].strip().strip('"')
            filename = msg.split("to")[1].strip()
            with open(filename, "a") as f:
                f.write(text)
            return jsonify({"reply": f"✅ Appended to '{filename}'"})

        # ---- MOVE FILE ----
        elif "move" in msg and "to" in msg:
            parts = msg.split("move")[1].split("to")
            file_name = parts[0].strip()
            target = parts[1].strip()
            if not os.path.exists(file_name):
                return jsonify({"reply": f"❌ File '{file_name}' does not exist"})
            os.makedirs(target, exist_ok=True)
            shutil.move(file_name, target)
            return jsonify({"reply": f"✅ Moved '{file_name}' to '{target}'"})

        # ---- DELETE FILE/FOLDER ----
        elif "delete" in msg or "remove" in msg:
            filename = msg.split()[-1]
            if os.path.isdir(filename):
                shutil.rmtree(filename)
                return jsonify({"reply": f"✅ Folder '{filename}' deleted"})
            elif os.path.isfile(filename):
                os.remove(filename)
                return jsonify({"reply": f"✅ File '{filename}' deleted"})
            else:
                return jsonify({"reply": f"❌ '{filename}' does not exist"})

        else:
            return jsonify({"reply": "❌ Cannot interpret command yet."})

    except Exception as e:
        return jsonify({"reply": f"❌ {str(e)}"})

if __name__ == "__main__":
    app.run(debug=True)
