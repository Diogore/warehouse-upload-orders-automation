"""Local fictional XML upload gateway with validation and SQLite audit trail."""
from __future__ import annotations

import argparse
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
from datetime import datetime,timezone

from orders import parse_xml,to_xml

PAGE="""<!doctype html>
<html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Order Lab</title>
<style>
*{box-sizing:border-box}body{margin:0;font:16px system-ui,sans-serif;background:#f3f6f8;color:#142e40}
header{background:#132d40;color:white;padding:22px max(24px,calc((100vw - 900px)/2));font-weight:700;font-size:20px}
main{max-width:900px;margin:40px auto;padding:0 24px}h1{font-size:28px;margin-bottom:6px}.sub{color:#5b6b78;margin-top:0}
section{background:white;border:1px solid #dae3e8;border-radius:10px;padding:24px;margin:24px 0}
label{font-weight:600;display:block;margin-bottom:8px}input,button{font:inherit;padding:10px;border:1px solid #b8c8d3;border-radius:6px;margin:0 10px 8px 0}
button{background:#097a76;color:white;border-color:#097a76;cursor:pointer}button:disabled{opacity:.55}
#result{padding:14px;background:#edf4f5;border-left:4px solid #097a76;display:none;white-space:pre-wrap}
.quiet{color:#5b6b78;font-size:13px}
</style><header>Order Lab</header><main><h1>Importação de ordens</h1>
<p class="sub">Gateway local para validar e receber lotes XML fictícios.</p>
<section><form id="uploadForm"><label for="xmlFile">Arquivo XML</label><input id="xmlFile" type="file" accept=".xml,text/xml,application/xml" required>
<button id="upload" type="submit">Importar lote</button></form><div id="result" role="status"></div></section>
<p class="quiet">Dados fictícios · Validação, deduplicação por conteúdo e auditoria SQLite</p></main>
<script>
const form=document.getElementById('uploadForm'), result=document.getElementById('result'), button=document.getElementById('upload');
form.addEventListener('submit',async e=>{
e.preventDefault(); const file=document.getElementById('xmlFile').files[0]; if(!file)return;
button.disabled=true; result.style.display='block'; result.dataset.state='PENDING'; result.textContent='Validando…';
try {
 const response=await fetch('/api/upload',{method:'POST',headers:{'Content-Type':'application/xml'},body:file});
 const data=await response.json(); result.dataset.state=data.status; result.textContent=data.message;
} catch(error){result.dataset.state='ERROR';result.textContent='Falha na comunicação.';}
finally{button.disabled=false;}
});
</script></html>"""

class Registry:
    def __init__(self, path: Path):
        self.path=path
        path.parent.mkdir(parents=True,exist_ok=True)
        with sqlite3.connect(path) as con:
            con.execute("""CREATE TABLE IF NOT EXISTS batches(
                checksum TEXT PRIMARY KEY, orders INTEGER NOT NULL, lines INTEGER NOT NULL, imported_at TEXT NOT NULL
            )""")
    def accept(self, payload: bytes) -> dict:
        lines=parse_xml(payload)
        # Canonical XML makes different whitespace or order of elements deduplicate alike.
        checksum=sha256(to_xml(lines)).hexdigest()
        unique_orders=len({line.order_id for line in lines})
        with sqlite3.connect(self.path,timeout=10) as con:
            inserted=con.execute(
                "INSERT OR IGNORE INTO batches(checksum,orders,lines,imported_at) VALUES(?,?,?,?)",
                (checksum,unique_orders,len(lines),datetime.now(timezone.utc).isoformat())
            ).rowcount
        return {
            "status":"IMPORTED" if inserted else "DUPLICATE",
            "message":f"{unique_orders} ordens e {len(lines)} linhas importadas." if inserted else "Lote já importado. Nenhuma duplicação.",
            "orders":unique_orders,"lines":len(lines),"checksum":checksum
        }

def make_handler(registry: Registry):
    class Handler(BaseHTTPRequestHandler):
        def send_payload(self,body: bytes,status: int,kind: str):
            self.send_response(status)
            self.send_header("Content-Type",kind)
            self.send_header("Content-Length",str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def send_json(self,body: dict,status=200):
            return self.send_payload(json.dumps(body,ensure_ascii=False).encode(),status,"application/json; charset=utf-8")
        def do_GET(self):
            if self.path=="/":
                self.send_payload(PAGE.encode(),200,"text/html; charset=utf-8")
            else:
                self.send_json({"status":"ERROR","message":"Rota inexistente."},404)
        def do_POST(self):
            if self.path!="/api/upload":
                return self.send_json({"status":"ERROR","message":"Rota inexistente."},404)
            if self.headers.get("Content-Type","").split(";")[0]!="application/xml":
                return self.send_json({"status":"ERROR","message":"Envie application/xml."},415)
            try:
                length=int(self.headers.get("Content-Length","0"))
            except ValueError:
                length=0
            if not 0<length<=256_000:
                return self.send_json({"status":"ERROR","message":"Conteúdo vazio ou acima do limite."},400)
            try:
                result=registry.accept(self.rfile.read(length))
            except ValueError as exc:
                return self.send_json({"status":"ERROR","message":str(exc)},400)
            self.send_json(result)
    return Handler

def make_server(database: Path,port=8766):
    return ThreadingHTTPServer(("127.0.0.1",port),make_handler(Registry(database)))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database",type=Path,default=Path("runtime/orders.db"))
    parser.add_argument("--port",type=int,default=8766)
    args=parser.parse_args()
    with make_server(args.database,args.port) as server:
        print(f"Gateway disponível em http://127.0.0.1:{args.port}",flush=True)
        try: server.serve_forever()
        except KeyboardInterrupt: pass
if __name__=="__main__":
    main()
