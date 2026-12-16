"""Baixa os PDFs dos editais para dados/documentos/, com o nome do id de cada edital.

Lê dados/editais.csv (coluna link_pdf, preenchida pela rotina semanal; vários links separados por " | ").
- 1º link de cada edital  → dados/documentos/<id>.pdf
- links seguintes          → dados/documentos/<id>__<nome-do-arquivo-original>.pdf
- Registro em dados/documentos/_indice.csv (id, arquivo, url, status, bytes, baixado_em).
- Só baixa de novo se o arquivo não existe ou se o link mudou (use --forcar para baixar tudo).
- Com --arquivar, move para dados/documentos/_arquivo/ os PDFs de editais que saíram da base.

Uso:  python baixar_pdfs.py [--forcar] [--arquivar]
Também é chamado pelo botão "Atualizar PDFs" do dashboard.
"""
import argparse
import csv
import re
import shutil
import ssl
import sys
import unicodedata
import urllib.request
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote, urlparse

PASTA = Path(__file__).parent / "dados"
ARQUIVO = PASTA / "editais.csv"
PASTA_DOCS = PASTA / "documentos"
INDICE = PASTA_DOCS / "_indice.csv"
COLS_INDICE = ["id", "arquivo", "url", "status", "bytes", "baixado_em"]
LIMITE_BYTES = 60 * 1024 * 1024
UA = "Mozilla/5.0 (RadarEditais SENAI Inovacao e Tecnologia MG; +https://www.fiemg.com.br)"


def _slug(txt: str) -> str:
    txt = unicodedata.normalize("NFKD", txt.lower())
    txt = "".join(c for c in txt if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", txt).strip("-")[:80]


def nome_arquivo(id_: str, url: str, ordem: int) -> str:
    if ordem == 0:
        return f"{id_}.pdf"
    base = Path(unquote(urlparse(url).path)).stem
    base = re.sub(r"^[0-9a-f]{8}-", "", base)  # tira prefixos de hash (ex.: storage da EMBRAPII)
    return f"{id_}__{_slug(base) or f'anexo-{ordem + 1}'}.pdf"


def _ler_indice() -> dict:
    if not INDICE.exists():
        return {}
    with open(INDICE, encoding="utf-8", newline="") as f:
        return {r["arquivo"]: r for r in csv.DictReader(f)}


def _baixar(url: str, destino: Path) -> tuple:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/pdf,*/*"})
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=60, context=ctx) as resp:
        dados = resp.read(LIMITE_BYTES + 1)
    if len(dados) > LIMITE_BYTES:
        return "erro: arquivo maior que 60 MB", 0
    if not dados.startswith(b"%PDF"):
        return "erro: o link não devolveu um PDF (provavelmente uma página web)", 0
    tmp = destino.with_suffix(".tmp")
    tmp.write_bytes(dados)
    tmp.replace(destino)
    return "ok", len(dados)


def baixar(forcar: bool = False, arquivar: bool = False, log=print) -> dict:
    """Baixa os PDFs que faltam. Devolve um resumo {'baixados', 'mantidos', 'erros', 'arquivados'}."""
    PASTA_DOCS.mkdir(parents=True, exist_ok=True)
    with open(ARQUIVO, encoding="utf-8", newline="") as f:
        editais = list(csv.DictReader(f))
    indice = _ler_indice()
    resumo = {"baixados": 0, "mantidos": 0, "erros": 0, "arquivados": 0}
    agora = datetime.now().strftime("%Y-%m-%d %H:%M")
    esperados = set()

    for e in editais:
        links = [u.strip() for u in (e.get("link_pdf") or "").split("|") if u.strip()]
        for ordem, url in enumerate(links):
            arq = nome_arquivo(e["id"], url, ordem)
            esperados.add(arq)
            destino = PASTA_DOCS / arq
            antigo = indice.get(arq, {})
            if destino.exists() and antigo.get("url") == url and antigo.get("status") == "ok" and not forcar:
                resumo["mantidos"] += 1
                continue
            try:
                status, tam = _baixar(url, destino)
            except Exception as ex:  # rede, 404, certificado etc.
                status, tam = f"erro: {type(ex).__name__}: {ex}"[:200], 0
            if status == "ok":
                resumo["baixados"] += 1
                log(f"OK    {arq}  ({tam / 1024:.0f} KB)")
            else:
                resumo["erros"] += 1
                log(f"ERRO  {arq}  {status}  ←  {url}")
            indice[arq] = {"id": e["id"], "arquivo": arq, "url": url, "status": status,
                           "bytes": str(tam), "baixado_em": agora}

    if arquivar:
        destino_arq = PASTA_DOCS / "_arquivo"
        for p in PASTA_DOCS.glob("*.pdf"):
            if p.name not in esperados:
                destino_arq.mkdir(exist_ok=True)
                shutil.move(str(p), destino_arq / p.name)
                indice.pop(p.name, None)
                resumo["arquivados"] += 1
                log(f"ARQ   {p.name} → _arquivo/")

    tmp = INDICE.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS_INDICE)
        w.writeheader()
        for r in sorted(indice.values(), key=lambda r: r["arquivo"]):
            w.writerow({c: r.get(c, "") for c in COLS_INDICE})
    tmp.replace(INDICE)
    log(f"Resumo: {resumo}")
    return resumo


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--forcar", action="store_true", help="baixa tudo de novo")
    ap.add_argument("--arquivar", action="store_true", help="move PDFs de editais fora da base para _arquivo/")
    a = ap.parse_args()
    r = baixar(a.forcar, a.arquivar)
    sys.exit(1 if r["erros"] and not r["baixados"] and not r["mantidos"] else 0)
