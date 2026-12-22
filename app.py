import http.server
import json
import subprocess
import urllib.parse
import os

CONTAINER = os.environ.get("TS_CONTAINER", "0006-tailscale")
PORT = int(os.environ.get("PORT", "8099"))

HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Tailscale Serve 可视化面板</title>
<style>
  body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #0f172a; color: #e2e8f0; max-width: 760px; margin: 40px auto; padding: 0 16px; }
  h1 { font-size: 22px; display: flex; align-items: center; gap: 8px; }
  .card { background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 18px; margin-bottom: 18px; }
  .row { display: flex; gap: 10px; flex-wrap: wrap; align-items: flex-end; }
  label { display: block; font-size: 12px; color: #94a3b8; margin-bottom: 4px; }
  input { background: #0f172a; border: 1px solid #475569; color: #f8fafc; padding: 8px 10px; border-radius: 6px; font-size: 14px; }
  input:focus { outline: none; border-color: #38bdf8; }
  button { background: #0284c7; color: #fff; border: none; padding: 8px 16px; border-radius: 6px; cursor: pointer; font-size: 14px; }
  button:hover { background: #0369a1; }
  button.del { background: #dc2626; padding: 5px 10px; font-size: 12px; }
  button.del:hover { background: #b91c1c; }
  table { width: 100%; border-collapse: collapse; margin-top: 8px; font-size: 14px; }
  th, td { text-align: left; padding: 10px 8px; border-bottom: 1px solid #334155; }
  th { color: #94a3b8; font-weight: 500; font-size: 12px; }
  a { color: #38bdf8; text-decoration: none; }
  a:hover { text-decoration: underline; }
  .msg { font-size: 13px; margin-top: 10px; color: #4ade80; min-height: 18px; }
  .msg.err { color: #f87171; }
  .preset { font-size: 12px; color: #94a3b8; margin-top: 10px; }
  .preset span { background: #0f172a; border: 1px solid #334155; padding: 2px 8px; border-radius: 4px; cursor: pointer; margin-right: 6px; display: inline-block; margin-top: 4px; }
  .preset span:hover { border-color: #38bdf8; color: #e2e8f0; }
</style>
</head>
<body>
  <h1>🔒 Tailscale Serve 端口反代管理</h1>

  <div class="card">
    <div class="row">
      <div>
        <label>对外 HTTPS 端口</label>
        <input id="httpsPort" type="number" placeholder="例如 8445" style="width: 110px;">
      </div>
      <div style="flex: 1; min-width: 220px;">
        <label>本机目标地址 (Target)</label>
        <input id="target" type="text" placeholder="http://127.0.0.1:3002" style="width: 100%; box-sizing: border-box;">
      </div>
      <div>
        <button onclick="addRule()">添加 / 更新</button>
      </div>
    </div>
    <div class="preset">
      快捷填入：
      <span onclick="fill(8443, 'http://127.0.0.1:5001')">Dockge (5001)</span>
      <span onclick="fill(8444, 'http://127.0.0.1:5230')">Memos (5230)</span>
      <span onclick="fill(8445, 'http://127.0.0.1:3002')">Sun-Panel (3002)</span>
      <span onclick="fill(8446, 'http://127.0.0.1:8085')">FileBrowser (8085)</span>
      <span onclick="fill(8447, 'http://127.0.0.1:8090')">UpSnap (8090)</span>
    </div>
    <div id="msg" class="msg"></div>
  </div>

  <div class="card">
    <div style="display:flex; justify-content:space-between; align-items:center;">
      <strong>当前生效的代理规则</strong>
      <button onclick="loadRules()" style="background:#334155; padding:4px 10px; font-size:12px;">刷新</button>
    </div>
    <table>
      <thead><tr><th>Tailscale HTTPS 入口</th><th>转发目标</th><th style="width:70px;">操作</th></tr></thead>
      <tbody id="list"><tr><td colspan="3" style="color:#94a3b8;">加载中...</td></tr></tbody>
    </table>
  </div>

<script>
function fill(p, t) {
  document.getElementById('httpsPort').value = p;
  document.getElementById('target').value = t;
}
function showMsg(txt, isErr) {
  const el = document.getElementById('msg');
  el.textContent = txt;
  el.className = isErr ? 'msg err' : 'msg';
}
async function loadRules() {
  const res = await fetch('/api/status');
  const data = await res.json();
  const tbody = document.getElementById('list');
  if (!data.rules || data.rules.length === 0) {
    tbody.innerHTML = '<tr><td colspan="3" style="color:#94a3b8;">暂无规则</td></tr>';
    return;
  }
  tbody.innerHTML = data.rules.map(r => `
    <tr>
      <td><a href="${r.url}" target="_blank">${r.url}</a></td>
      <td>${r.target}</td>
      <td><button class="del" onclick="delRule('${r.port}')">删除</button></td>
    </tr>
  `).join('');
}
async function addRule() {
  const port = document.getElementById('httpsPort').value.trim();
  const target = document.getElementById('target').value.trim();
  if (!port || !target) return showMsg('请填写端口和目标地址', true);
  showMsg('正在应用规则...');
  const res = await fetch('/api/add', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({port, target})
  });
  const data = await res.json();
  if (data.ok) { showMsg('已生效: ' + data.output); loadRules(); }
  else { showMsg('失败: ' + data.error, true); }
}
async function delRule(port) {
  if (!confirm('确认关闭 HTTPS 端口 ' + port + ' 的反代？')) return;
  showMsg('正在关闭...');
  const res = await fetch('/api/del', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({port})
  });
  const data = await res.json();
  if (data.ok) { showMsg('已关闭端口 ' + port); loadRules(); }
  else { showMsg('失败: ' + data.error, true); }
}
loadRules();
</script>
</body>
</html>
"""

def run_cmd(args):
    p = subprocess.run(args, capture_output=True, text=True, timeout=15)
    return p.returncode, (p.stdout + p.stderr).strip()

def get_rules():
    code, out = run_cmd(["docker", "exec", CONTAINER, "tailscale", "serve", "status", "--json"])
    if code != 0 or not out:
        return []
    try:
        data = json.loads(out)
    except Exception:
        return []
    rules = []
    web = data.get("Web", {})
    for host_port, cfg in web.items():
        if ":" in host_port:
            host, port = host_port.rsplit(":", 1)
        else:
            host, port = host_port, "443"
        handlers = cfg.get("Handlers", {})
        for path, h in handlers.items():
            proxy = h.get("Proxy", "")
            if proxy:
                rules.append({
                    "port": port,
                    "url": f"https://{host_port}{path}" if port != "443" else f"https://{host}{path}",
                    "target": proxy
                })
    return rules

class Handler(http.server.BaseHTTPRequestHandler):
    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/" or self.path == "/index.html":
            body = HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/api/status":
            self.send_json({"ok": True, "rules": get_rules()})
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        data = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        if self.path == "/api/add":
            port = str(data.get("port", "")).strip()
            target = str(data.get("target", "")).strip()
            if not port.isdigit() or not (1 <= int(port) <= 65535):
                return self.send_json({"ok": False, "error": "端口无效"})
            if not (target.startswith("http://") or target.startswith("https://")):
                return self.send_json({"ok": False, "error": "目标地址需以 http:// 或 https:// 开头"})
            code, out = run_cmd([
                "docker", "exec", CONTAINER,
                "tailscale", "serve", "--bg", f"--https={port}", target
            ])
            return self.send_json({"ok": code == 0, "output": f"{port} -> {target}", "error": out})
        elif self.path == "/api/del":
            port = str(data.get("port", "")).strip()
            if not port.isdigit():
                return self.send_json({"ok": False, "error": "端口无效"})
            code, out = run_cmd([
                "docker", "exec", CONTAINER,
                "tailscale", "serve", f"--https={port}", "off"
            ])
            return self.send_json({"ok": code == 0, "error": out})
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        pass

if __name__ == "__main__":
    print(f"Serving on 0.0.0.0:{PORT}")
    http.server.HTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
