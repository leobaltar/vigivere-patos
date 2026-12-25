"""Coleta dados do SAPL de Patos de Minas e grava em dados/."""
import json, os, subprocess, time, urllib.parse

BASE = "https://sapl.patosdeminas.mg.leg.br/api/"
# Do cadastro de parlamentares só fica o necessário (sem contatos pessoais).
PUBLICOS = ("id", "nome_completo", "nome_parlamentar", "ativo", "fotografia")

def pagina(url):
    for _ in range(3):
        r = subprocess.run(["curl", "-sSfL", "--max-time", "60", "-A",
                            "vigivere-patos (coleta de dados publicos)", url],
                           capture_output=True)
        if r.returncode == 0:
            return json.loads(r.stdout)
        time.sleep(5)
    raise RuntimeError(r.stderr.decode(errors="replace"))

def tudo(caminho, **filtros):
    itens, n = [], 1
    while n:
        q = urllib.parse.urlencode({**filtros, "page": n, "page_size": 100})
        d = pagina(f"{BASE}{caminho}/?{q}")
        itens += d["results"]
        n = d["pagination"]["next_page"]
        time.sleep(0.3)
    print(caminho, len(itens))
    return itens

resumo = {}
os.makedirs("dados", exist_ok=True)

def guardar(nome, funcao):
    try:
        itens = funcao()
    except Exception as e:
        resumo[nome] = {"falha": str(e)[:300]}
        print("FALHOU", nome, e)
        return []
    with open(f"dados/{nome}.json", "w", encoding="utf-8") as f:
        json.dump(itens, f, ensure_ascii=False, separators=(",", ":"))
    resumo[nome] = {"total": len(itens), "amostra": itens[:2]}
    return itens

guardar("parlamentares", lambda: [{k: p.get(k) for k in PUBLICOS}
                                  for p in tudo("parlamentares/parlamentar")])
for nome, caminho in [("legislaturas", "parlamentares/legislatura"),
                      ("mandatos", "parlamentares/mandato"),
                      ("autores", "base/autor"),
                      ("tipos", "materia/tipomaterialegislativa")]:
    guardar(nome, lambda: tudo(caminho))

materias = guardar("materias", lambda: [m for ano in (2025, 2026)
                   for m in tudo("materia/materialegislativa", ano=ano)])
sessoes = guardar("sessoes", lambda: [s for s in tudo("sessao/sessaoplenaria")
                  if str(s.get("data_inicio", "")) >= "2025"])

def recorte(caminho, campo, itens_base):
    ids = {i["id"] for i in itens_base}
    return [i for i in tudo(caminho) if i.get(campo) in ids]

guardar("autorias", lambda: recorte("materia/autoria", "materia", materias))
guardar("presencas", lambda: recorte("sessao/sessaoplenariapresenca", "sessao_plenaria", sessoes))
registros = guardar("registros_votacao", lambda: recorte("sessao/registrovotacao", "materia", materias))
guardar("votos", lambda: recorte("sessao/votoparlamentar", "votacao", registros))

with open("dados/resumo.json", "w", encoding="utf-8") as f:
    json.dump(resumo, f, ensure_ascii=False, indent=1)
