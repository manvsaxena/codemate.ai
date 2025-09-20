#!/usr/bin/env python3
"""
pyterminal.py - Improved Python terminal REPL
Features:
- Builtins: ls, cd, pwd, mkdir, rm, touch, cat, mv, cp, ps, status, clear, history, help, exit
- Error handling
- Tab completion & history persistence
- Basic output redirection: > and >> (for builtins only)
- Tiny NL parser (create/copy/move/remove)
- Logging to ~/.pyterminal.log
- Optional psutil integration for ps/status
"""
import os, sys, shlex, shutil, subprocess, readline, atexit, re, time, pathlib
try:
    import psutil
    HAS_PSUTIL = True
except Exception:
    HAS_PSUTIL = False

HOME = pathlib.Path.home()
HISTORY_FILE = str(HOME / ".pyterminal_history")
LOG_FILE = str(HOME / ".pyterminal.log")

# history load/save
def save_history():
    try: readline.write_history_file(HISTORY_FILE)
    except Exception: pass
def load_history():
    try: readline.read_history_file(HISTORY_FILE)
    except Exception: pass
load_history(); atexit.register(save_history)

# logging helper
def log(msg):
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} - {msg}\n")
    except Exception:
        pass

# safe print with optional stream write (for redirection)
def write_output(lines, out_path=None, append=False):
    if out_path:
        mode = "a" if append else "w"
        try:
            with open(out_path, mode, encoding="utf-8") as f:
                for ln in lines:
                    f.write(ln + "\n")
        except Exception as e:
            print(f"redirect-write-error: {e}")
    else:
        for ln in lines:
            print(ln)

# builtin commands implementations (they return list[str] as output)
def cmd_ls(args):
    path = args[0] if args else "."
    try:
        names = os.listdir(path)
        return sorted(names)
    except FileNotFoundError:
        return [f"ls: cannot access '{path}': No such file or directory"]
    except NotADirectoryError:
        return [path]
    except PermissionError:
        return [f"ls: permission denied: '{path}'"]

def cmd_pwd(args):
    return [os.getcwd()]

def cmd_cd(args):
    target = args[0] if args else str(HOME)
    try:
        os.chdir(os.path.expanduser(target))
        return []
    except FileNotFoundError:
        return [f"cd: no such file or directory: {target}"]
    except NotADirectoryError:
        return [f"cd: not a directory: {target}"]
    except PermissionError:
        return [f"cd: permission denied: {target}"]

def cmd_mkdir(args):
    if not args:
        return ["mkdir: missing operand"]
    out=[]
    for d in args:
        try:
            os.makedirs(d, exist_ok=False)
        except FileExistsError:
            out.append(f"mkdir: cannot create directory '{d}': File exists")
        except PermissionError:
            out.append(f"mkdir: cannot create directory '{d}': Permission denied")
    return out

def cmd_rm(args):
    if not args:
        return ["rm: missing operand"]
    recursive=False
    targets=[]
    for a in args:
        if a in ("-r","-rf","--recursive"):
            recursive=True
        else:
            targets.append(a)
    out=[]
    for path in targets:
        if not os.path.exists(path):
            out.append(f"rm: cannot remove '{path}': No such file or directory")
            continue
        try:
            if os.path.isdir(path) and not os.path.islink(path):
                if recursive:
                    shutil.rmtree(path)
                else:
                    os.rmdir(path)
            else:
                os.remove(path)
        except Exception as e:
            out.append(f"rm: failed to remove '{path}': {e}")
    return out

def cmd_touch(args):
    if not args:
        return ["touch: missing file operand"]
    out=[]
    for f in args:
        try:
            open(f,"a").close()
            os.utime(f, None)
        except Exception as e:
            out.append(f"touch: cannot touch '{f}': {e}")
    return out

def cmd_cat(args):
    if not args:
        return ["cat: missing file operand"]
    out=[]
    for f in args:
        try:
            with open(f,'r',encoding='utf-8',errors='replace') as fh:
                out.extend([line.rstrip("\n") for line in fh])
        except FileNotFoundError:
            out.append(f"cat: {f}: No such file or directory")
        except IsADirectoryError:
            out.append(f"cat: {f}: Is a directory")
        except PermissionError:
            out.append(f"cat: {f}: Permission denied")
    return out

def cmd_mv(args):
    if len(args)<2:
        return ["mv: missing file operand"]
    srcs=args[:-1]; dst=args[-1]
    try:
        if len(srcs)>1:
            if not os.path.isdir(dst):
                return ["mv: target is not a directory"]
            for s in srcs:
                shutil.move(s,dst)
        else:
            shutil.move(srcs[0], dst)
    except Exception as e:
        return [f"mv: error: {e}"]
    return []

def cmd_cp(args):
    if len(args)<2:
        return ["cp: missing file operand"]
    srcs=args[:-1]; dst=args[-1]
    try:
        if len(srcs)>1:
            if not os.path.isdir(dst):
                return ["cp: target is not a directory"]
            for s in srcs:
                if os.path.isdir(s):
                    shutil.copytree(s, os.path.join(dst, os.path.basename(s)))
                else:
                    shutil.copy2(s, dst)
        else:
            s=srcs[0]
            if os.path.isdir(s):
                if os.path.exists(dst) and os.path.isdir(dst):
                    shutil.copytree(s, os.path.join(dst, os.path.basename(s)))
                else:
                    shutil.copytree(s, dst)
            else:
                shutil.copy2(s, dst)
    except Exception as e:
        return [f"cp: error: {e}"]
    return []

def cmd_ps(args):
    out=[]
    if HAS_PSUTIL:
        for p in psutil.process_iter(['pid','name','username']):
            info=p.info
            out.append(f"{info['pid']:>6} {info['username'] or '':15} {info['name']}")
    else:
        try:
            if os.name=='nt':
                out.append("ps: psutil not installed; fallback not supported on Windows in this demo.")
            else:
                res = subprocess.run(["ps","aux"], capture_output=True, text=True, check=False)
                out.extend(res.stdout.splitlines())
        except Exception as e:
            out.append(f"ps: failed: {e}")
    return out

def cmd_status(args):
    if HAS_PSUTIL:
        cpu = psutil.cpu_percent(interval=0.2)
        mem = psutil.virtual_memory()
        return [f"CPU: {cpu:.1f}%  MEM: {mem.percent:.1f}%  total={mem.total:,} bytes"]
    else:
        return ["status: psutil not installed. pip install psutil"]

def cmd_clear(args):
    os.system('cls' if os.name=='nt' else 'clear')
    return []

def cmd_history(args):
    out=[]
    ln = readline.get_current_history_length()
    for i in range(1, ln+1):
        out.append(f"{i}: {readline.get_history_item(i)}")
    return out

def show_help():
    return ["""
Supported: ls cd pwd mkdir rm touch cat mv cp ps status clear history help exit
Redirection: use > file  or >> file (only for builtins)
Natural examples: "create folder logs and move err.txt into logs"
""".strip()]

DISPATCH = {
    "ls": cmd_ls, "pwd": cmd_pwd, "cd": cmd_cd, "mkdir": cmd_mkdir, "rm": cmd_rm,
    "touch": cmd_touch, "cat": cmd_cat, "mv": cmd_mv, "cp": cmd_cp,
    "ps": cmd_ps, "status": cmd_status, "clear": cmd_clear, "history": cmd_history,
    "help": lambda a: show_help()
}

# tab completion
BUILTIN_CMDS = list(DISPATCH.keys()) + ["exit"]
def completer(text, state):
    line = readline.get_line_buffer().lstrip()
    if not line or (len(line.split())==1 and not line.endswith(" ")):
        cands = [c for c in BUILTIN_CMDS if c.startswith(text)] + [f for f in os.listdir('.') if f.startswith(text)]
    else:
        dirname = os.path.dirname(text) or '.'
        base = os.path.basename(text)
        try:
            items = os.listdir(dirname)
            cands = [os.path.join(dirname, i) for i in items if i.startswith(base)]
        except Exception:
            cands=[]
    cands = sorted(set(cands))
    return cands[state] if state < len(cands) else None

readline.set_completer(completer); readline.parse_and_bind("tab: complete")

# simple NL handler (chain actions)
def nl_parser(s):
    s = s.strip()
    s_low = s.lower()
    actions=[]
    # create/make dir NAME
    for m in re.finditer(r"(create|make)\s+(a\s+)?(dir|director?y|folder)\s+([A-Za-z0-9_\-\.]+)", s_low):
        actions.append(("mkdir",[m.group(4)]))
    # move X into Y (multiple)
    for m in re.finditer(r"move\s+([A-Za-z0-9_\-\.]+)\s+(?:into|to)\s+([A-Za-z0-9_\-\.]+)", s_low):
        actions.append(("mv",[m.group(1), m.group(2)]))
    # copy X into Y
    for m in re.finditer(r"copy\s+([A-Za-z0-9_\-\.]+)\s+(?:into|to)\s+([A-Za-z0-9_\-\.]+)", s_low):
        actions.append(("cp",[m.group(1), m.group(2)]))
    # remove X
    for m in re.finditer(r"(remove|delete|rm)\s+([A-Za-z0-9_\-\.]+)", s_low):
        actions.append(("rm",[m.group(2)]))
    return actions

# basic parse for redirection: detect final > or >> target
def parse_redirection(tokens):
    if len(tokens) < 3:
        return tokens, None, False
    if tokens[-2] == '>' :
        return tokens[:-2], tokens[-1], False
    if tokens[-2] == '>>':
        return tokens[:-2], tokens[-1], True
    return tokens, None, False

# denylist to avoid shell execution
DENY_SHELL = {"!","`",";","&&","|","/bin/sh","/bin/bash"}

def execute(cmd, args):
    if cmd in DISPATCH:
        try:
            return DISPATCH[cmd](args)
        except Exception as e:
            return [f"{cmd}: internal error: {e}"]
    elif cmd == "exit":
        raise EOFError
    else:
        return [f"Unknown command: {cmd}. Type help."]

def repl():
    print("Python Terminal — type 'help'. Ctrl-D to exit.")
    while True:
        try:
            cwd = os.getcwd()
            line = input(f"[pyterm]{cwd}$ ").strip()
            if not line: continue
            log(f"CMD: {line}")
            # quick deny shelly characters
            if any(tok in line for tok in DENY_SHELL):
                print("Input contains prohibited tokens.")
                continue
            # natural-language attempt
            if re.search(r"\b(create|make|move|copy|remove|delete)\b", line, re.I) and not line.split()[0] in DISPATCH:
                actions = nl_parser(line)
                if actions:
                    for c,a in actions:
                        out = execute(c,a)
                        if out: write_output(out)
                    continue
            # normal parse
            try:
                toks = shlex.split(line)
            except ValueError as e:
                print("parse error:", e); continue
            toks, out_path, append = parse_redirection(toks)
            cmd = toks[0]; args = toks[1:]
            out_lines = execute(cmd, args)
            if out_path:
                write_output(out_lines, out_path, append)
            else:
                write_output(out_lines)
        except EOFError:
            print("\nExiting."); break
        except KeyboardInterrupt:
            print(""); continue
        except Exception as e:
            print("Internal error:", e)
            log(f"ERR: {e}")

if __name__ == "__main__":
    repl()
