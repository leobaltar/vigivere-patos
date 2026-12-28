"""Lê a chamada inicial das atas e grava dados/presenca_atas.json."""
import json, re, subprocess, unicodedata

def L(n): return json.load(open(f"dados/{n}.json", encoding="utf-8"))
def sem(s): return " ".join(unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().lower().split())

def chamada(texto, membros):
    """membros: {id: nome completo}. Devolve (ausentes, erro)."""
    m = re.search(r"chamada inicial:?(.{0,900}?)(horario de inicio|abertura:)", sem(texto))
    if not m: return None, "sem chamada inicial"
    trecho = m.group(1)
    total = re.search(r"(\d+)\s*\(", trecho)
    if not total: return None, "sem total de presentes"
    pos = trecho.find("ausen")
    fora = trecho[pos:] if pos >= 0 else ""
    primeiros = [sem(n).split()[0] for n in membros.values()]
    ausentes = []
    for i, n in membros.items():
        p = sem(n).split()
        chave = p[0] if primeiros.count(p[0]) == 1 else " ".join(p[:2])
        if re.search(rf"\b{chave}\b", fora): ausentes.append(i)
    # conferência: a conta precisa fechar com o total escrito na ata
    if len(membros) - len(ausentes) != int(total.group(1)):
        return None, f"conta não fecha: ata diz {total.group(1)}, achei {len(membros) - len(ausentes)}"
    return ausentes, None

def principal():
    nome = {p["id"]: p["nome_completo"] for p in L("parlamentares")}
    mandatos = [m for m in L("mandatos") if m["legislatura"] == 28]
    saida = {}
    for s in sorted(L("sessoes"), key=lambda s: s["data_inicio"]):
        d, url = s["data_inicio"], s["upload_ata"]
        r = saida[s["id"]] = {"data": d}
        if not url: r["erro"] = "sem ata"; continue
        url = url.replace("http://", "https://")
        baixa = subprocess.run(["curl", "-sSfL", "--max-time", "90", url, "-o", "ata.pdf"])
        if baixa.returncode: r["erro"] = "não baixou"; continue
        texto = subprocess.run(["pdftotext", "ata.pdf", "-"], capture_output=True, text=True).stdout
        membros = {m["parlamentar"]: nome[m["parlamentar"]] for m in mandatos
                   if m["data_inicio_mandato"] <= d <= m["data_fim_mandato"]}
        ausentes, erro = chamada(texto, membros)
        if erro: r["erro"] = erro
        else: r.update(ausentes=ausentes, presentes=[i for i in membros if i not in ausentes])
        print(d, erro or "ok")
    with open("dados/presenca_atas.json", "w", encoding="utf-8") as f:
        json.dump(saida, f, ensure_ascii=False, indent=1)

if __name__ == "__main__":
    principal()
