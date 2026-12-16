"""Radar de Editais – SENAI Inovação e Tecnologia (MG)

Dashboard em Streamlit (visual "Claro executivo").
- dados/editais.csv        → base de editais, substituída toda semana pela rotina do Claude
- dados/acompanhamento.csv → status interno da equipe, editado pelo próprio dashboard
                             (a rotina NUNCA sobrescreve este arquivo)

- dados/documentos/        → (opcional) PDFs/TXT dos editais, usados pela busca

"Buscar nos editais": busca por palavras na base e no texto dos PDFs, feita no próprio servidor.
Não usa API paga nem inteligência artificial (sem custo por consulta).

Rodar localmente:  pip install -r requirements.txt  &&  streamlit run app.py
"""
import html
import re
import unicodedata
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

PASTA = Path(__file__).parent / "dados"
ARQUIVO = PASTA / "editais.csv"
ARQ_ACOMP = PASTA / "acompanhamento.csv"
PASTA_DOCS = PASTA / "documentos"
URGENTE_DIAS = 21
HORIZONTE_BARRA = 100       # dias que correspondem a uma barra cheia em "Próximos marcos"

# Paleta do visual "Claro executivo"
AZUL, AZUL_ESC, AMBAR, LARANJA = "#1d4ed8", "#0f2a5f", "#f59e0b", "#ea580c"
CORES_NOTA = {"3 – Alta": "#16a34a", "2 – Média": "#d97706", "1 – Baixa": "#94a3b8"}
ROTULO_NOTA = {3: "3 – Alta", 2: "2 – Média", 1: "1 – Baixa"}
CHIP_NOTA = {3: ("#dcfce7", "#166534", "3 · Alta"), 2: ("#fef3c7", "#92400e", "2 · Média"),
             1: ("#f1f5f9", "#475569", "1 · Baixa")}

# Situação interna (decisão da equipe sobre cada edital)
SITUACOES = ["A avaliar", "Em negociação", "Vai submeter", "Submetido", "Descartado"]
CORES_SIT = {"A avaliar": "#94a3b8", "Em negociação": "#d97706", "Vai submeter": AZUL,
             "Submetido": "#15803d", "Descartado": "#475569"}
TEXTO_SIT = {"A avaliar": "#64748b", "Em negociação": "#b45309", "Vai submeter": AZUL,
             "Submetido": "#15803d", "Descartado": "#475569"}
EM_PREPARO = ["Em negociação", "Vai submeter"]
CAMPOS_EDIT = ["situacao", "responsavel", "anotacoes", "comentarios"]   # campos editados pela equipe
COLS_ACOMP = ["id"] + CAMPOS_EDIT + ["atualizado_em"]
# Colunas opcionais do editais.csv (incluídas em 15/12/2026). CSVs antigos sem elas continuam funcionando.
COLS_OPCIONAIS = ["marco_data", "marco_descricao", "mudanca_semana"]

st.set_page_config(page_title="Radar de Editais – ISI-MLE", page_icon="📡", layout="wide")

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap');
.stApp p, .stApp li, .stApp label, .stApp input, .stApp textarea, .stApp button p, .stMarkdown, .stApp td, .stApp th
  { font-family: Inter, system-ui, sans-serif; }
h1, h2, h3, .rd-titulo { font-family: 'Space Grotesk', Inter, sans-serif !important; letter-spacing: -.01em; }
.block-container { padding-top: 1.2rem; max-width: 1440px; }
[data-testid="stHeader"] { background: transparent; }
.rd-topo { display:flex; flex-wrap:wrap; align-items:center; gap:14px; background:#fff; border:1px solid #e3e8ef;
  border-radius:16px; padding:14px 20px; margin-bottom:18px; }
.rd-topo .rd-nome { font-family:'Space Grotesk',sans-serif; font-weight:700; font-size:20px; color:#0f172a; line-height:1.1; }
.rd-topo .rd-sub { font-size:12px; color:#64748b; }
.rd-topo .rd-data { margin-left:auto; font-size:13px; color:#475569; background:#f1f5f9; padding:8px 12px; border-radius:10px; }
.rd-saud h1 { margin:0; font-size:28px; }
.rd-saud p { margin:4px 0 16px; color:#475569; font-size:15px; }
.rd-kpis { display:grid; grid-template-columns:repeat(auto-fit, minmax(170px, 1fr)); gap:14px; margin-bottom:16px; }
.rd-kpi { background:#fff; border:1px solid #e3e8ef; border-radius:14px; padding:16px 18px; }
.rd-kpi .r { font-size:13px; color:#64748b; }
.rd-kpi .v { font-family:'Space Grotesk',sans-serif; font-size:28px; white-space:nowrap; font-weight:700; color:#0f172a; margin-top:4px; line-height:1.1; }
.rd-kpi .d { font-size:12px; color:#64748b; margin-top:4px; }
.rd-kpi.alerta { background:#fff7ed; border-color:#fed7aa; }
.rd-kpi.alerta .r, .rd-kpi.alerta .v, .rd-kpi.alerta .d { color:#9a3412; }
.rd-card { background:#fff; border:1px solid #e3e8ef; border-radius:16px; padding:20px 22px; margin-bottom:18px; }
.rd-card h2 { font-size:18px; margin:0 0 12px; padding:0; }
.rd-dest { background:#0f2a5f; color:#fff; border-radius:16px; padding:22px 24px; margin-bottom:18px;
  display:flex; flex-wrap:wrap; gap:20px; align-items:center; }
.rd-dest .txt { flex:1 1 380px; }
.rd-dest h2 { color:#fff; font-size:21px; margin:10px 0 6px; padding:0; }
.rd-dest p { color:#cbd5e1; font-size:14px; line-height:1.5; margin:0; }
.rd-dest .lado { display:flex; flex-wrap:wrap; gap:22px; align-items:center; }
.rd-dest .lado .v { white-space:nowrap; }
.rd-dest .lado .r { font-size:12px; color:#93c5fd; }
.rd-dest .lado .v { font-family:'Space Grotesk',sans-serif; font-size:26px; font-weight:700; color:#fff; }
.rd-dest .lado .d { font-size:12px; color:#cbd5e1; }
.rd-dest a.btn { background:#fff; color:#0f2a5f !important; font-weight:600; font-size:14px; padding:11px 16px;
  border-radius:10px; text-decoration:none; }
.rd-chip { display:inline-block; font-size:12px; font-weight:600; padding:3px 10px; border-radius:999px; white-space:nowrap; }
.rd-marco { display:grid; grid-template-columns:70px 1fr 90px; gap:14px; align-items:center; padding:7px 0; }
.rd-marco .dt { font-weight:700; color:#0f172a; }
.rd-marco .nm { font-size:14px; font-weight:600; color:#0f172a; }
.rd-marco .ds { font-size:12px; color:#64748b; }
.rd-marco .tr { height:6px; background:#f1f5f9; border-radius:3px; margin-top:6px; }
.rd-marco .tr div { height:6px; border-radius:3px; }
.rd-marco .fal { font-size:13px; color:#475569; text-align:right; }
.rd-marco.urg .dt, .rd-marco.urg .fal { color:#c2410c; }
.rd-mud { display:flex; gap:12px; align-items:flex-start; padding:6px 0; font-size:14px; line-height:1.45; color:#0f172a; }
.rd-mud .tag { font-size:11px; font-weight:700; border-radius:4px; padding:3px 7px; min-width:62px; text-align:center; }
.rd-tab { width:100% !important; display:table !important; table-layout:fixed; border-collapse:separate; border-spacing:0; overflow:clip; border:1px solid #e3e8ef;
  border-radius:14px; background:#fff; }
.rd-tab th { font-size:12px; font-weight:600; color:#475569; text-align:left; padding:11px 14px;
  border-bottom:1px solid #e3e8ef; background:#f8fafc; }
.rd-tab td { font-size:14px; color:#0f172a; padding:12px 14px; border-bottom:1px solid #eef2f6; vertical-align:middle; }
.rd-tab tbody tr:last-child td { border-bottom:none; }
.rd-tab th, .rd-tab td { border-left:none !important; border-right:none !important; border-top:none !important; }
.rd-tab .sub { font-size:12px; color:#64748b; }
.rd-tab a { color:#0f172a; text-decoration:none; font-weight:600; }
.rd-tab a:hover { color:#1d4ed8; text-decoration:underline; }
.rd-vazio { color:#64748b; font-size:14px; }
.stTabs [data-baseweb="tab-list"] { gap:4px; }
.stTabs [data-baseweb="tab"] { border-radius:8px; padding:8px 14px; }
.stTabs [aria-selected="true"] { background:#eff4ff; }
</style>
"""

LOGO = ("<svg width='36' height='36' viewBox='0 0 34 34' aria-hidden='true'>"
        "<circle cx='17' cy='17' r='15' fill='none' stroke='#1d4ed8' stroke-width='2'/>"
        "<circle cx='17' cy='17' r='9' fill='none' stroke='#93c5fd' stroke-width='2'/>"
        "<path d='M17 17 L28 9' stroke='#1d4ed8' stroke-width='2.5' stroke-linecap='round'/>"
        "<circle cx='23' cy='12' r='2.5' fill='#f59e0b'/></svg>")


def esc(v) -> str:
    """Escapa texto vindo do CSV antes de entrar em HTML."""
    return html.escape("" if v is None or (isinstance(v, float) and pd.isna(v)) else str(v))


def _limpar(chave: str):
    """Callback dos botões ✕: apaga o texto do campo de busca."""
    st.session_state[chave] = ""


def campo_busca(rotulo: str, chave: str, **kw) -> str:
    """Campo de texto com um botão ✕ ao lado para limpar."""
    c1, c2 = st.columns([6, 1], vertical_alignment="bottom", gap="small")
    valor = c1.text_input(rotulo, key=chave, **kw)
    c2.button("", icon=":material/close:", key=f"limpar_{chave}", on_click=_limpar, args=(chave,), help="Limpar busca",
              disabled=not st.session_state.get(chave), width="stretch")
    return valor


def html_bloco(conteudo: str):
    st.markdown(conteudo, unsafe_allow_html=True)


# ---------------------------------------------------------------- dados
@st.cache_data(ttl=600)
def carregar(caminho: Path, hoje: date) -> pd.DataFrame:
    df = pd.read_csv(caminho, dtype=str).fillna("")
    for c in COLS_OPCIONAIS:
        if c not in df.columns:
            df[c] = ""
    for c in ["abertura_prevista", "prazo_submissao", "visto_em", "atualizado_em", "marco_data"]:
        df[c] = pd.to_datetime(df[c], errors="coerce")
    for c in ["valor_global", "valor_min_projeto", "valor_max_projeto"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["area"] = df["area"].replace({"Núcleo": "Materiais"})   # nome antigo da área (até 16/12/2026)
    df["nota"] = pd.to_numeric(df["nota"], errors="coerce").fillna(0).astype(int)
    df["nota_txt"] = df["nota"].map(ROTULO_NOTA).fillna("0")

    hoje_ts = pd.Timestamp(hoje)
    df["dias"] = (df["prazo_submissao"] - hoje_ts).dt.days
    # Edital marcado como aberto mas com prazo vencido passa a contar como encerrado
    vencido = (df["status"] == "aberto") & (df["dias"] < 0)
    df.loc[vencido, "status"] = "encerrado"

    # Próximo marco: etapa intermediária (proposta prévia, Etapa 1…) se ainda não passou; senão, o prazo final
    usa_marco = df["marco_data"].notna() & (df["marco_data"] >= hoje_ts)
    df["marco"] = df["marco_data"].where(usa_marco, df["prazo_submissao"])
    # marco_descricao sem marco_data descreve o próprio prazo final (ex.: "Etapa 1", "Pré-propostas")
    tem_desc = df["marco_descricao"] != ""
    desc_vale = tem_desc & (usa_marco | df["marco_data"].isna())
    df["marco_txt"] = df["marco_descricao"].where(desc_vale, "Prazo de submissão")
    df["dias_marco"] = (df["marco"] - hoje_ts).dt.days

    ativo = df["status"].isin(["aberto", "fluxo contínuo", "anunciado"])
    df["urgente"] = ativo & df["dias_marco"].between(0, URGENTE_DIAS)
    ultima = df["visto_em"].max()
    df["novo"] = df["visto_em"] == ultima
    df["mudou"] = (~df["novo"]) & (df["atualizado_em"] == df["atualizado_em"].max())
    return df


def ler_acompanhamento() -> pd.DataFrame:
    """Lê o status interno. Sem cache: precisa refletir na hora o que a equipe salvou.
    Arquivos antigos sem a coluna 'comentarios' são lidos normalmente (coluna fica vazia)."""
    if ARQ_ACOMP.exists():
        a = pd.read_csv(ARQ_ACOMP, dtype=str).fillna("")
        for c in COLS_ACOMP:
            if c not in a.columns:
                a[c] = ""
        a = a[COLS_ACOMP].drop_duplicates("id", keep="last")
    else:
        a = pd.DataFrame(columns=COLS_ACOMP)
    a.loc[~a["situacao"].isin(SITUACOES), "situacao"] = "A avaliar"
    return a


def salvar_acompanhamento(novo: pd.DataFrame, antigo: pd.DataFrame) -> int:
    """Grava acompanhamento.csv, carimbando a data só nas linhas que mudaram.
    Mantém linhas de editais que não estão na tela (ex.: encerrados)."""
    agora = datetime.now().strftime("%Y-%m-%d %H:%M")
    novo = novo[["id"] + CAMPOS_EDIT].copy().fillna("")
    ant = antigo.set_index("id")
    alteradas = 0
    carimbos = []
    for _, r in novo.iterrows():
        if r["id"] in ant.index:
            a = ant.loc[r["id"]]
            igual = all(a[c] == r[c] for c in CAMPOS_EDIT)
            carimbos.append(a["atualizado_em"] if igual else agora)
            alteradas += 0 if igual else 1
        else:
            vazio = r["situacao"] == "A avaliar" and not any(r[c] for c in CAMPOS_EDIT[1:])
            carimbos.append("" if vazio else agora)
            alteradas += 0 if vazio else 1
    novo["atualizado_em"] = carimbos
    resto = antigo[~antigo["id"].isin(novo["id"])]
    final = pd.concat([resto, novo], ignore_index=True)
    # não guarda linhas que continuam no padrão e nunca foram editadas
    sem_texto = (final[CAMPOS_EDIT[1:]] == "").all(axis=1)
    final = final[~((final["situacao"] == "A avaliar") & sem_texto & (final["atualizado_em"] == ""))]
    PASTA.mkdir(exist_ok=True)
    tmp = ARQ_ACOMP.with_suffix(".tmp")
    final[COLS_ACOMP].sort_values("id").to_csv(tmp, index=False)
    tmp.replace(ARQ_ACOMP)  # troca atômica: evita arquivo corrompido se duas pessoas salvarem juntas
    return alteradas


def brl(v) -> str:
    if pd.isna(v):
        return "verificar"
    if v >= 1e6:
        txt = f"{v/1e6:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")
        if v >= 1e8:
            txt = f"{v/1e6:,.0f}".replace(",", ".")
        return f"R$ {txt.removesuffix(',0')} mi"
    return f"R$ {v/1e3:,.0f} mil".replace(",", ".")


def faixa(r) -> str:
    a, b = r["valor_min_projeto"], r["valor_max_projeto"]
    if pd.isna(a) and pd.isna(b):
        return "verificar"
    if pd.isna(a):
        return f"até {brl(b)}"
    if pd.isna(b):
        return f"a partir de {brl(a)}"
    return f"{brl(a)} – {brl(b)}"


def quando(dias) -> str:
    if pd.isna(dias):
        return "sem data"
    d = int(dias)
    return "hoje" if d == 0 else ("amanhã" if d == 1 else f"{d} dias")


# ---------------------------------------------------------------- peças visuais (HTML)
def chip_nota(n: int) -> str:
    fundo, cor, txt = CHIP_NOTA.get(n, ("#f1f5f9", "#475569", str(n)))
    return f"<span class='rd-chip' style='background:{fundo};color:{cor}'>{txt}</span>"


def chip_situacao(s: str) -> str:
    cor = TEXTO_SIT.get(s, "#64748b")
    marca = "○" if s == "A avaliar" else "●"
    return f"<span style='color:{cor};font-weight:600;font-size:13px;white-space:nowrap'>{marca} {esc(s)}</span>"


def topo(ultima: pd.Timestamp):
    data = f"{ultima:%d/%m/%Y}" if pd.notna(ultima) else "—"
    html_bloco(f"""<div class='rd-topo'>{LOGO}<div><div class='rd-nome'>Radar de Editais</div>
<div class='rd-sub'>SENAI Inovação e Tecnologia (MG)</div></div>
<div class='rd-data'>Base atualizada em {data}</div></div>""")


def saudacao(f: pd.DataFrame):
    hora = datetime.now().hour
    oi = "Bom dia" if hora < 12 else ("Boa tarde" if hora < 18 else "Boa noite")
    n_novos = int(f["novo"].sum())
    n_7 = int((f["dias_marco"].between(0, 7) & f["status"].isin(["aberto", "fluxo contínuo", "anunciado"])).sum())
    partes = [f"{n_novos} edital(is) novo(s) nesta rodada" if n_novos else "Nenhum edital novo nesta rodada",
              f"{n_7} marco(s) nos próximos 7 dias" if n_7 else "nenhum marco nos próximos 7 dias"]
    html_bloco(f"<div class='rd-saud'><h1>{oi}, equipe!</h1><p>{' · '.join(partes)}</p></div>")


def kpis(f: pd.DataFrame):
    abertos = f[f["status"] == "aberto"]
    vivos = f[f["status"].isin(["aberto", "fluxo contínuo"])]
    urg = f[f["urgente"]].sort_values("dias_marco")
    n3 = vivos[vivos["nota"] == 3]
    prep = vivos[vivos["situacao"].isin(EM_PREPARO)]
    com_valor = abertos["valor_global"].notna().sum()
    valor = brl(abertos["valor_global"].sum()) if com_valor else "—"
    novos_abertos = int((abertos["novo"]).sum())

    if urg.empty:
        urg_det = f"nada em {URGENTE_DIAS} dias"
    else:
        r = urg.iloc[0]
        curto = r["nome"].split(" – ")[0]
        urg_det = f"{esc(curto)} · {esc(r['marco_txt'].lower())} {r['marco']:%d/%m}"
    nomes_prep = ", ".join(esc(n.split(" – ")[0]) for n in prep["nome"].head(2)) or "nenhum ainda"
    cards = [
        ("", "Abertos com prazo", len(abertos), f"+{novos_abertos} novo(s) na rodada" if novos_abertos else "sem novos"),
        ("alerta" if len(urg) else "", f"Marcos em {URGENTE_DIAS} dias", len(urg), urg_det),
        ("", "Nota 3 ativos", len(n3), f"{int((n3['area'] == 'Materiais').sum())} em Materiais"),
        ("", "Em preparo (equipe)", len(prep), nomes_prep),
        ("", "Valor global aberto", valor, f"{com_valor} edital(is) com valor"),
    ]
    corpo = "".join(f"<div class='rd-kpi {c}'><div class='r'>{r}</div><div class='v'>{v}</div><div class='d'>{d}</div></div>"
                    for c, r, v, d in cards)
    html_bloco(f"<div class='rd-kpis'>{corpo}</div>")


def escolher_destaque(f: pd.DataFrame):
    """Edital de destaque: novo e nota 3 (área Materiais primeiro); senão, o nota 3 ativo com marco mais próximo."""
    ativos = f[f["status"].isin(["aberto", "fluxo contínuo", "anunciado"]) & (f["nota"] == 3)].copy()
    if ativos.empty:
        return None
    ativos["_nucleo"] = ativos["area"] != "Materiais"
    novos = ativos[ativos["novo"]]
    base = novos if not novos.empty else ativos
    return base.sort_values(["_nucleo", "dias_marco"], na_position="last").iloc[0]


def destaque(f: pd.DataFrame):
    r = escolher_destaque(f)
    if r is None:
        return
    selo = "NOVO · DESTAQUE DA SEMANA" if r["novo"] else "DESTAQUE"
    cit = "<span class='rd-chip' style='background:rgba(255,255,255,.14);color:#fff'>Conjunto CIT</span>" \
        if "CONJUNTO CIT" in r["observacoes"].upper() else ""
    texto = r["mudanca_semana"] or r["proxima_acao"]
    valor = brl(r["valor_global"]) if pd.notna(r["valor_global"]) else "verificar"
    data = f"{r['marco']:%d/%m}" if pd.notna(r["marco"]) else "—"
    html_bloco(f"""<div class='rd-dest'><div class='txt'>
<span class='rd-chip' style='background:{AMBAR};color:#1c1917'>{selo}</span> {cit}
<h2>{esc(r['nome'])}</h2><p>{esc(texto)}</p></div>
<div class='lado'><div><div class='r'>Valor</div>
<div class='v'>{valor}</div><div class='d'>{esc(r['orgao'])}</div></div><div><div class='r'>{esc(r['marco_txt'])}</div><div class='v'>{data}</div>
<div class='d'>em {quando(r['dias_marco'])}</div></div>
<a class='btn' href='{esc(r['link'])}' target='_blank'>Abrir edital</a></div></div>""")


def proximos_marcos(f: pd.DataFrame, n: int = 7):
    m = f[f["status"].isin(["aberto", "fluxo contínuo", "anunciado"]) & f["dias_marco"].ge(0)]
    m = m.sort_values("dias_marco").head(n)
    if m.empty:
        corpo = "<div class='rd-vazio'>Nenhum marco com data nos filtros atuais.</div>"
    else:
        linhas = []
        for _, r in m.iterrows():
            urg = r["dias_marco"] <= URGENTE_DIAS
            larg = max(3, min(100, round(100 * r["dias_marco"] / HORIZONTE_BARRA)))
            cor = LARANJA if urg else AZUL
            linhas.append(
                f"<div class='rd-marco{' urg' if urg else ''}'><div class='dt'>{r['marco']:%d/%m}</div>"
                f"<div><div class='nm'>{esc(r['nome'])}</div><div class='ds'>{esc(r['marco_txt'])}</div>"
                f"<div class='tr'><div style='width:{larg}%;background:{cor}'></div></div></div>"
                f"<div class='fal'>{quando(r['dias_marco'])}</div></div>")
        corpo = "".join(linhas)
    html_bloco(f"<div class='rd-card'><h2>Próximos marcos</h2>{corpo}</div>")


def o_que_mudou(df: pd.DataFrame):
    """Mudanças da última rodada: novos, alterados e encerrados (texto da coluna mudanca_semana)."""
    ultima = df["atualizado_em"].max()
    rodada = df[df["atualizado_em"] == ultima]
    itens = []
    for _, r in rodada.sort_values("nota", ascending=False).iterrows():
        if r["novo"]:
            tag, fundo, cor = "NOVO", AMBAR, "#1c1917"
        elif r["status"] == "encerrado":
            tag, fundo, cor = "FIM", "#e2e8f0", "#334155"
        else:
            tag, fundo, cor = "MUDOU", "#dbeafe", "#1e3a8a"
        texto = r["mudanca_semana"] or ("encerrado" if tag == "FIM" else "")
        sep = f" — {esc(texto)}" if texto else ""
        itens.append(f"<div class='rd-mud'><span class='tag' style='background:{fundo};color:{cor}'>{tag}</span>"
                     f"<span><b>{esc(r['nome'])}</b>{sep}</span></div>")
    data = f" ({ultima:%d/%m})" if pd.notna(ultima) else ""
    corpo = "".join(itens) or "<div class='rd-vazio'>Nada mudou na última rodada.</div>"
    html_bloco(f"<div class='rd-card'><h2>O que mudou nesta rodada{data}</h2>{corpo}</div>")


def tabela_ativos(f: pd.DataFrame, n: int = 12):
    t = f[f["status"].isin(["aberto", "fluxo contínuo"])].sort_values(
        ["nota", "dias_marco"], ascending=[False, True], na_position="last").head(n)
    if t.empty:
        html_bloco("<div class='rd-card'><div class='rd-vazio'>Nenhum edital ativo nos filtros atuais.</div></div>")
        return
    linhas = []
    for _, r in t.iterrows():
        marca = ""
        if r["novo"]:
            marca = " · <span style='color:#b45309;font-weight:600'>novo</span>"
        elif r["mudou"]:
            marca = " · <span style='color:#1d4ed8;font-weight:600'>mudou</span>"
        valor = brl(r["valor_global"]) if pd.notna(r["valor_global"]) else "valor a verificar"
        prazo = f"{r['marco']:%d/%m/%Y}" if pd.notna(r["marco"]) else r["status"]
        sub_prazo = f"<div class='sub'>{esc(r['marco_txt'])}</div>" if pd.notna(r["marco"]) else ""
        resp = esc(r["responsavel"]) or "<span style='color:#94a3b8'>—</span>"
        linhas.append(
            f"<tr><td><a href='{esc(r['link'])}' target='_blank'>{esc(r['nome'])}</a>"
            f"<div class='sub'>{esc(r['orgao'])} · {valor}{marca}</div></td>"
            f"<td>{prazo}{sub_prazo}</td><td>{chip_nota(r['nota'])}</td>"
            f"<td>{chip_situacao(r['situacao'])}</td><td>{resp}</td></tr>")
    html_bloco(
        "<div style='overflow-x:auto;margin-bottom:18px'><table class='rd-tab'><thead><tr>"
        "<th style='width:38%'>Edital</th><th style='width:16%'>Próximo marco</th><th style='width:12%'>Nota</th>"
        "<th style='width:19%'>Situação</th><th style='width:15%'>Responsável</th></tr></thead>"
        f"<tbody>{''.join(linhas)}</tbody></table></div>")


def estilo_grafico(fig, altura):
    fig.update_layout(height=altura, margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", font=dict(family="Inter, sans-serif", color="#334155", size=13))
    fig.update_xaxes(gridcolor="#eef2f6")
    fig.update_yaxes(gridcolor="#eef2f6")
    return fig


# ---------------------------------------------------------------- busca local (sem IA, sem custo)
def _normalizar(txt: str) -> str:
    txt = unicodedata.normalize("NFKD", txt.lower())
    return "".join(c for c in txt if not unicodedata.combining(c))


def _termos(pergunta: str) -> set:
    return {t for t in re.findall(r"[a-z0-9&]+", _normalizar(pergunta)) if len(t) > 2}


@st.cache_data(ttl=600)
def ler_documentos(assinatura: tuple) -> list:
    """Lê PDFs, TXT e MD de dados/documentos e corta em trechos de ~3.000 caracteres.
    Os arquivos levam o id do edital no nome (ex.: embrapii-giz-03-2026.pdf), como o baixar_pdfs.py salva."""
    trechos = []
    for caminho_txt, _ in assinatura:
        p = Path(caminho_txt)
        try:
            if p.suffix.lower() == ".pdf":
                from pypdf import PdfReader
                texto = "\n".join((pg.extract_text() or "") for pg in PdfReader(p).pages)
            else:
                texto = p.read_text(encoding="utf-8", errors="ignore")
        except Exception as e:  # PDF protegido, corrompido etc.
            texto = f"[não foi possível ler este arquivo: {e}]"
        texto = re.sub(r"\s+", " ", texto)
        for i in range(0, max(len(texto), 1), 3000):
            trechos.append({"arquivo": p.name, "texto": texto[i:i + 3200]})
    return trechos


def _assinatura_docs() -> tuple:
    if not PASTA_DOCS.exists():
        return ()
    arqs = [p for p in PASTA_DOCS.rglob("*") if p.suffix.lower() in (".pdf", ".txt", ".md")
            and not p.name.startswith("_")]
    return tuple(sorted((str(p), p.stat().st_mtime) for p in arqs))


def _id_do_arquivo(nome: str) -> str:
    """embrapii-giz-03-2026__faq.pdf → embrapii-giz-03-2026 (padrão do baixar_pdfs.py)."""
    return Path(nome).stem.split("__")[0]


def _recorte(texto: str, termos: set, tam: int = 320) -> str:
    """Trecho de ~tam caracteres em volta da primeira palavra encontrada, com as palavras em negrito."""
    norm = _normalizar(texto)
    pos = min((norm.find(t) for t in termos if t in norm), default=0)
    ini = max(0, pos - tam // 3)
    pedaco = texto[ini:ini + tam].strip()
    norm_p = _normalizar(pedaco)
    marcas = [False] * len(pedaco)
    if len(norm_p) == len(pedaco):   # acentos removidos sem mudar o tamanho: dá para marcar as posições
        for t in termos:
            for m in re.finditer(re.escape(t), norm_p):
                for i in range(m.start(), m.end()):
                    marcas[i] = True
    saida, aberto = [], False
    for ch, marca in zip(pedaco, marcas):
        if marca != aberto:
            saida.append("<b>" if marca else "</b>")
            aberto = marca
        saida.append(html.escape(ch))
    if aberto:
        saida.append("</b>")
    return ("…" if ini else "") + "".join(saida) + "…"


def buscar_editais(consulta: str, dados: pd.DataFrame, n: int = 6) -> pd.DataFrame:
    termos = _termos(consulta)
    if not termos:
        return dados.iloc[0:0]
    campos = ["nome", "orgao", "fonte", "area", "formato", "papel_isi", "proxima_acao", "observacoes",
              "mudanca_semana", "anotacoes", "comentarios"]
    alvo = dados[[c for c in campos if c in dados.columns]].astype(str).agg(" ".join, axis=1).map(_normalizar)
    nota = alvo.map(lambda s: sum(s.count(t) for t in termos))
    return dados[nota > 0].assign(_n=nota[nota > 0]).sort_values("_n", ascending=False).head(n)


def buscar_pdfs(consulta: str, dados: pd.DataFrame, n: int = 5) -> list:
    """Trechos dos PDFs com mais ocorrências das palavras buscadas. O nome do edital também conta."""
    trechos = ler_documentos(_assinatura_docs())
    termos = _termos(consulta)
    if not trechos or not termos:
        return []
    nomes = dict(zip(dados["id"], dados["nome"]))
    pontuados = []
    for t in trechos:
        id_ = _id_do_arquivo(t["arquivo"])
        cabeca = _normalizar(f"{id_.replace('-', ' ')} {nomes.get(id_, '')}")
        corpo = _normalizar(t["texto"])
        no_corpo = sum(corpo.count(x) for x in termos)
        if no_corpo:
            pontuados.append((no_corpo + 5 * sum(x in cabeca for x in termos), t, nomes.get(id_, id_)))
    pontuados.sort(key=lambda x: -x[0])
    return [{"arquivo": t["arquivo"], "edital": nome, "recorte": _recorte(t["texto"], termos)}
            for _, t, nome in pontuados[:n]]


def painel_busca(dados: pd.DataFrame):
    st.markdown("#### 🔎 Buscar nos editais")
    consulta = campo_busca("Palavras-chave", "busca_docs", placeholder="ex.: hidrogênio, ICT proponente, contrapartida",
                           help="Procura na base de editais e no texto dos PDFs baixados. "
                             "Busca por palavras, sem inteligência artificial e sem custo.")
    if consulta:
        achados = buscar_editais(consulta, dados)
        if achados.empty:
            st.caption("Nenhum edital da base com essas palavras.")
        else:
            linhas = []
            for _, r in achados.iterrows():
                data = f"{esc(r['marco_txt'])}: {r['marco']:%d/%m/%Y}" if pd.notna(r["marco"]) else esc(r["status"])
                linhas.append(f"<div style='padding:6px 0;border-bottom:1px solid #eef2f6'>"
                              f"<a href='{esc(r['link'])}' target='_blank' style='font-weight:600;color:#0f172a;"
                              f"text-decoration:none'>{esc(r['nome'])}</a><div style='font-size:12px;color:#64748b'>"
                              f"{chip_nota(r['nota'])} · {data}</div></div>")
            html_bloco("<div style='font-size:13px;font-weight:600;margin:4px 0'>Na base</div>" + "".join(linhas))
        pdfs = buscar_pdfs(consulta, dados)
        if pdfs:
            itens = "".join(
                f"<div style='padding:8px 0;border-bottom:1px solid #eef2f6;font-size:13px;line-height:1.45'>"
                f"<div style='font-weight:600'>{esc(p['edital'])}</div>"
                f"<div style='font-size:11px;color:#64748b'>{esc(p['arquivo'])}</div>"
                f"<div style='color:#334155;margin-top:3px'>{p['recorte']}</div></div>" for p in pdfs)
            html_bloco("<div style='font-size:13px;font-weight:600;margin:12px 0 4px'>Nos PDFs</div>" + itens)
        elif _assinatura_docs():
            st.caption("Nenhum trecho dos PDFs com essas palavras.")
    else:
        st.caption("Exemplos: *hidrogênio* · *ICT proponente* · *credenciamento ANP* · *contrapartida*")

    n_pdfs = len([p for p in PASTA_DOCS.glob("*.pdf")]) if PASTA_DOCS.exists() else 0
    st.caption(f"📄 {n_pdfs} PDF(s) de editais disponíveis para busca.")
    if st.button("📥 Atualizar PDFs dos editais", key="baixar_pdfs",
                 help="Baixa os PDFs da coluna link_pdf de editais.csv para dados/documentos/, "
                      "com o id de cada edital no nome do arquivo."):
        try:
            from baixar_pdfs import baixar
            linhas = []
            with st.spinner("Baixando PDFs…"):
                r = baixar(log=linhas.append)
            ler_documentos.clear()
            st.success(f"{r['baixados']} baixado(s), {r['mantidos']} já estavam em dia, {r['erros']} erro(s).")
            erros = [l for l in linhas if l.startswith("ERRO")]
            if erros:
                with st.expander("Ver erros"):
                    st.code("\n".join(erros))
        except Exception as e:
            st.error(f"Não foi possível baixar os PDFs: {e}")



if not ARQUIVO.exists():
    st.error(f"Arquivo não encontrado: {ARQUIVO}")
    st.stop()

html_bloco(CSS)

# ---------------------------------------------------------------- textos de ajuda (ícone ? dos filtros)
AJUDA = {
    "data": (
        "Data usada para calcular os **dias até cada marco**, os **urgentes** (marco em até "
        f"{URGENTE_DIAS} dias) e a linha \"hoje\" no gráfico.\n\n"
        "Edital marcado como *aberto* com prazo anterior a esta data passa a contar como **encerrado**.\n\n"
        "Mude a data para simular uma semana futura ou passada."),
    "nota": (
        "Nota de aderência dada pela rotina semanal:\n\n"
        "- **3 – Alta:** tema dentro das áreas **e** o ISI-MLE (ICT, Instituto SENAI ou Unidade EMBRAPII), "
        "sozinho ou com os ISIs do CIT, pode ser proponente, coexecutor ou parceiro obrigatório.\n"
        "- **2 – Média:** tema aderente, mas quem propõe é a empresa (o ISI entra como ICT parceira) "
        "ou o edital exige consórcio internacional.\n"
        "- **1 – Baixa:** tema tangente ou elegibilidade incerta; só radar.\n"
        "- **0 – Descartado:** não entra na base (bolsas individuais, eventos, prêmios estudantis, "
        "editais sem PD&I, restritos a outros estados).\n\n"
        "Editais da área **Materiais** (metalurgia, ligas, aços especiais, siderurgia, fundição, minerais "
        "críticos, reciclagem de metais, manufatura aditiva metálica) ganham **+1** (máx. 3). "
        "Quando a lista de desafios não pôde ser lida, a nota é **provisória** (ver observações)."),
    "status": (
        "Situação do edital no órgão financiador:\n\n"
        "- **aberto:** recebendo propostas, com prazo definido.\n"
        "- **fluxo contínuo:** recebe propostas sem prazo fixo (enquanto houver recursos).\n"
        "- **anunciado:** previsto ou a reabrir, ainda sem edital publicado.\n"
        "- **encerrado:** prazo vencido. Fica na base por até 60 dias.\n\n"
        "Por padrão, os encerrados ficam ocultos."),
    "situacao": (
        "Decisão interna da equipe, registrada na aba **Acompanhamento da equipe**:\n\n"
        "- **A avaliar:** ninguém analisou ainda (padrão).\n"
        "- **Em negociação:** conversando com empresas ou parceiros.\n"
        "- **Vai submeter:** decidido; proposta em preparo.\n"
        "- **Submetido:** proposta enviada.\n"
        "- **Descartado:** a equipe decidiu não participar.\n\n"
        "\"Em negociação\" e \"Vai submeter\" somam no indicador **Em preparo**."),
    "responsavel": (
        "Pessoa da equipe que cuida do edital, preenchida na aba **Acompanhamento da equipe**.\n\n"
        "Deixe vazio para ver todos. Só aparecem nomes já cadastrados em algum edital."),
    "area": (
        "Área tecnológica do edital:\n\n"
        "- **Materiais:** metalurgia, ligas e aços especiais, superligas, siderurgia, fundição, tratamento "
        "térmico, caracterização de materiais, minerais críticos (nióbio, terras raras, ímãs), mineração "
        "urbana, reciclagem de metais, manufatura aditiva metálica.\n"
        "- **Manufatura 4.0:** manufatura avançada, Indústria 4.0/5.0, transformação digital, IoT, "
        "automação, robótica (grupos D1–D3, D6–D8).\n"
        "- **TIC/IA:** inteligência artificial, dados, gêmeos digitais, nuvem, cibersegurança, simulação "
        "de materiais (grupos D4–D5).\n"
        "- **Energia:** transição energética, descarbonização, hidrogênio, baterias, PD&I ANEEL.\n"
        "- **Transversal:** chamadas amplas (vários temas, internacionalização, programas do Sistema Indústria).\n"
        "- **Outra:** temas fora das áreas, mantidos só como radar."),
    "fonte": (
        "Origem do recurso ou programa: Finep, BNDES, CNPq/EMBRAPII, FAPEMIG/SEDE-MG, Sistema Indústria "
        "(SENAI, SESI, FIEMG), concessionárias de energia (PD&I ANEEL), ANEEL/ANP, Horizon Europe e "
        "empresas com chamadas de inovação aberta."),
    "busca": (
        "Filtra as tabelas e os gráficos pelos editais que contêm a palavra no **nome**, **órgão**, "
        "**próxima ação**, **anotações** ou **comentários** da equipe. Não diferencia maiúsculas.\n\n"
        "Para procurar também dentro do texto dos PDFs, use **Buscar nos editais**, na aba Visão geral."),
}

# ---------------------------------------------------------------- filtros
with st.sidebar:
    st.header("Filtros")
    hoje = st.date_input("Data de referência", value=date.today(), format="DD/MM/YYYY", help=AJUDA["data"])
    df = carregar(ARQUIVO, hoje)
    acomp = ler_acompanhamento()
    df = df.merge(acomp, on="id", how="left", suffixes=("", "_int"))
    df["situacao"] = df["situacao"].fillna("A avaliar")
    df[CAMPOS_EDIT[1:]] = df[CAMPOS_EDIT[1:]].fillna("")
    df["sit_txt"] = df["situacao"]

    busca = campo_busca("Buscar edital", "busca_txt", placeholder="nome, órgão, ação ou anotação…",
                          help=AJUDA["busca"])
    notas = st.multiselect("Nota de aderência", [3, 2, 1], default=[3, 2, 1],
                           format_func=lambda n: ROTULO_NOTA[n], help=AJUDA["nota"])
    status = st.multiselect("Status do edital", ["aberto", "fluxo contínuo", "anunciado", "encerrado"],
                            default=["aberto", "fluxo contínuo", "anunciado"], help=AJUDA["status"])
    situacoes = st.multiselect("Situação interna", SITUACOES, default=SITUACOES, help=AJUDA["situacao"])
    resp_opcoes = sorted(r for r in df["responsavel"].unique() if r)
    responsaveis = st.multiselect("Responsável", resp_opcoes, placeholder="Todos", help=AJUDA["responsavel"])
    areas = st.multiselect("Área", sorted(df["area"].unique()), default=sorted(df["area"].unique()),
                           help=AJUDA["area"])
    fontes = st.multiselect("Fonte", sorted(df["fonte"].unique()), default=sorted(df["fonte"].unique()),
                            help=AJUDA["fonte"])
    st.caption(f"Base: {ARQUIVO.name} · última atualização "
               f"{df['atualizado_em'].max():%d/%m/%Y}")

f = df[df["nota"].isin(notas) & df["status"].isin(status) & df["area"].isin(areas)
       & df["fonte"].isin(fontes) & df["situacao"].isin(situacoes)]
if responsaveis:
    f = f[f["responsavel"].isin(responsaveis)]
if busca:
    alvo = (f["nome"] + " " + f["orgao"] + " " + f["proxima_acao"] + " " + f["anotacoes"]
            + " " + f["comentarios"]).str.lower()
    f = f[alvo.str.contains(busca.lower(), regex=False)]

# ---------------------------------------------------------------- cabeçalho e KPIs
topo(df["atualizado_em"].max())
saudacao(f)
kpis(f)

# alerta: urgentes ainda sem decisão
sem_decisao = f[f["urgente"] & (f["situacao"] == "A avaliar")]
if not sem_decisao.empty:
    nomes = "; ".join(f"{r['nome']} – {r['marco_txt'].lower()} em {quando(r['dias_marco'])}"
                      for _, r in sem_decisao.sort_values("dias_marco").iterrows())
    st.warning(f"**{len(sem_decisao)} edital(is) com marco próximo ainda sem decisão da equipe:** {nomes}")

aba1, aba2, aba3, aba4 = st.tabs(["Visão geral", "Acompanhamento da equipe", "Todos os editais",
                                  "Radar e encerrados"])

# ---------------------------------------------------------------- aba 1
with aba1:
    esq, dir_ = st.columns([2.6, 1], gap="large")
    with esq:
        destaque(f)
        proximos_marcos(f)
        o_que_mudou(df)
        html_bloco("<h2 style='font-size:18px;margin:4px 0 10px'>Editais ativos</h2>")
        tabela_ativos(f)
    with dir_:
        with st.container(border=True):
            painel_busca(df)

    with st.expander("📊 Gráficos: linha do tempo, fontes, valores e funil da equipe", expanded=False):
        cor_por = st.radio("Colorir a linha do tempo por", ["Nota", "Situação interna"], horizontal=True,
                           key="cor_tl")
        tl = f[f["prazo_submissao"].notna() & (f["status"] != "encerrado")].copy()
        if tl.empty:
            st.info("Nenhum edital com prazo definido nos filtros atuais.")
        else:
            tl["inicio"] = tl["abertura_prevista"].fillna(tl["visto_em"])
            tl["inicio"] = tl[["inicio", "prazo_submissao"]].min(axis=1)
            tl = tl.sort_values("prazo_submissao", ascending=False)
            tl["rotulo"] = tl["nome"].map(lambda n: n if len(n) <= 48 else n[:46].rstrip() + "…")
            if cor_por == "Nota":
                cor, mapa, leg = "nota_txt", CORES_NOTA, "Nota"
            else:
                cor, mapa, leg = "situacao", CORES_SIT, "Situação"
            fig = px.timeline(tl, x_start="inicio", x_end="prazo_submissao", y="rotulo", color=cor,
                              color_discrete_map=mapa,
                              hover_data={"nome": True, "rotulo": False, "orgao": True, "formato": True, "dias": True,
                                          "responsavel": True, "nota_txt": False, "situacao": cor != "situacao"})
            fig.add_vline(x=pd.Timestamp(hoje), line_dash="dash", line_color=LARANJA)
            fig.add_annotation(x=pd.Timestamp(hoje), y=1.02, yref="paper", text="hoje", showarrow=False,
                               font_color=LARANJA)
            for _, r in tl[tl["marco_data"].notna()].iterrows():   # marcos intermediários
                fig.add_scatter(x=[r["marco_data"]], y=[r["rotulo"]], mode="markers", showlegend=False,
                                marker=dict(symbol="diamond", size=11, color=AMBAR, line=dict(color="#fff", width=1)),
                                hovertext=f"{r['marco_descricao']}: {r['marco_data']:%d/%m/%Y}", hoverinfo="text")
            estilo_grafico(fig, 80 + 42 * len(tl))
            fig.update_layout(yaxis_title=None, xaxis_title=None, legend_title=leg,
                              legend=dict(orientation="h", y=-0.08, traceorder="reversed"))
            st.plotly_chart(fig, width="stretch")
            st.caption("◆ = marco intermediário (proposta prévia, Etapa 1…).")

        c1, c2, c3 = st.columns(3)
        abertos = f[f["status"] == "aberto"]
        vivos = f[f["status"].isin(["aberto", "fluxo contínuo"])]
        with c1:
            st.markdown("#### Editais por fonte")
            g = f.groupby(["fonte", "nota_txt"]).size().reset_index(name="qtd")
            fig2 = px.bar(g, x="qtd", y="fonte", color="nota_txt", orientation="h",
                          color_discrete_map=CORES_NOTA, labels={"qtd": "Nº de editais", "fonte": ""})
            estilo_grafico(fig2, 320).update_layout(legend_title="Nota")
            st.plotly_chart(fig2, width="stretch")
        with c2:
            st.markdown("#### Valor global por área (abertos)")
            v = abertos.dropna(subset=["valor_global"]).groupby("area")["valor_global"].sum().reset_index()
            if v.empty:
                st.info("Sem valores informados.")
            else:
                v["R$ mi"] = v["valor_global"] / 1e6
                fig3 = px.bar(v.sort_values("R$ mi"), x="R$ mi", y="area", orientation="h",
                              labels={"area": ""}, color_discrete_sequence=[AZUL])
                st.plotly_chart(estilo_grafico(fig3, 320), width="stretch")
        with c3:
            st.markdown("#### Funil da equipe")
            s = vivos["situacao"].value_counts().reindex(SITUACOES, fill_value=0).reset_index()
            s.columns = ["situacao", "qtd"]
            fig4 = px.bar(s, x="qtd", y="situacao", orientation="h", color="situacao",
                          color_discrete_map=CORES_SIT, labels={"qtd": "Nº de editais", "situacao": ""})
            estilo_grafico(fig4, 320).update_layout(
                showlegend=False, yaxis=dict(categoryorder="array", categoryarray=SITUACOES[::-1]))
            st.plotly_chart(fig4, width="stretch")

# ---------------------------------------------------------------- aba 2: acompanhamento
with aba2:
    st.markdown("### 👥 Acompanhamento da equipe")
    st.caption("Edite a situação, o responsável, as anotações e os comentários direto na tabela e clique em "
               "**Salvar**. Estas informações ficam em `dados/acompanhamento.csv` e não são apagadas "
               "quando a rotina semanal atualiza a lista de editais.")
    mostrar_enc = st.toggle("Incluir encerrados", value=False, key="acomp_enc")
    base = df if mostrar_enc else df[df["status"] != "encerrado"]
    ed = base.sort_values(["marco", "nota"], ascending=[True, False], na_position="last")[
        ["id", "nome", "marco", "dias_marco", "nota", "status", "situacao", "responsavel", "anotacoes",
         "comentarios", "atualizado_em_int"]].copy()
    ed = ed.rename(columns={"atualizado_em_int": "editado_em"})
    ed["editado_em"] = ed["editado_em"].fillna("")
    editado = st.data_editor(
        ed, hide_index=True, width="stretch", key="editor_acomp",
        disabled=["id", "nome", "marco", "dias_marco", "nota", "status", "editado_em"],
        column_order=["nome", "marco", "dias_marco", "nota", "status", "situacao", "responsavel",
                      "anotacoes", "comentarios", "editado_em"],
        column_config={
            "nome": st.column_config.TextColumn("Edital", width="large"),
            "marco": st.column_config.DateColumn("Próximo marco", format="DD/MM/YYYY"),
            "dias_marco": st.column_config.NumberColumn("Dias", format="%d"),
            "nota": st.column_config.NumberColumn("Nota", format="%d"),
            "status": "Status do edital",
            "situacao": st.column_config.SelectboxColumn("Situação interna", options=SITUACOES,
                                                         required=True, width="medium"),
            "responsavel": st.column_config.TextColumn("Responsável", width="medium"),
            "anotacoes": st.column_config.TextColumn("Anotações da equipe", width="large"),
            "comentarios": st.column_config.TextColumn("Comentários", width="large"),
            "editado_em": st.column_config.TextColumn("Editado em"),
        },
    )
    b1, b2 = st.columns([1, 5])
    if b1.button("💾 Salvar", type="primary"):
        n = salvar_acompanhamento(editado, ler_acompanhamento())
        st.toast(f"Salvo: {n} linha(s) alterada(s)." if n else "Nada mudou.")
        st.rerun()
    b2.caption("Situações: A avaliar · Em negociação · Vai submeter · Submetido · Descartado")


# ---------------------------------------------------------------- tabela somente leitura
def tabela(d: pd.DataFrame):
    t = d.copy()
    t["marca"] = t.apply(lambda r: "novo" if r["novo"] else ("mudou" if r["mudou"] else ""), axis=1)
    t["valor"] = t["valor_global"].map(brl)
    t["por projeto"] = t.apply(faixa, axis=1)
    t = t.sort_values(["marco", "nota"], ascending=[True, False], na_position="last")
    st.dataframe(
        t[["marca", "nome", "orgao", "status", "sit_txt", "responsavel", "marco", "marco_txt", "prazo_submissao",
           "dias", "abertura_prevista", "valor", "por projeto", "tipo_recurso", "formato", "papel_isi", "nota",
           "proxima_acao", "mudanca_semana", "anotacoes", "comentarios", "observacoes", "link"]],
        hide_index=True, width="stretch",
        column_config={
            "marca": st.column_config.TextColumn("", width="small"),
            "nome": st.column_config.TextColumn("Edital", width="large"),
            "orgao": "Órgão", "status": "Status",
            "sit_txt": "Situação interna", "responsavel": "Responsável",
            "marco": st.column_config.DateColumn("Próximo marco", format="DD/MM/YYYY"),
            "marco_txt": "Qual marco",
            "prazo_submissao": st.column_config.DateColumn("Prazo final", format="DD/MM/YYYY"),
            "abertura_prevista": st.column_config.DateColumn("Abertura", format="DD/MM/YYYY"),
            "dias": st.column_config.NumberColumn("Dias até o prazo", format="%d"),
            "valor": "Valor global", "tipo_recurso": "Recurso", "formato": "Formato",
            "papel_isi": "Papel do ISI-MLE",
            "nota": st.column_config.ProgressColumn("Nota", min_value=0, max_value=3, format="%d"),
            "proxima_acao": st.column_config.TextColumn("Próxima ação (rotina)", width="large"),
            "mudanca_semana": st.column_config.TextColumn("Mudança da semana", width="medium"),
            "anotacoes": st.column_config.TextColumn("Anotações da equipe", width="large"),
            "comentarios": st.column_config.TextColumn("Comentários", width="large"),
            "observacoes": "Obs.",
            "link": st.column_config.LinkColumn("Link", display_text="abrir"),
        },
    )


with aba3:
    tabela(f)
    st.download_button("Baixar CSV filtrado",
                       f.drop(columns=["nota_txt", "sit_txt"]).to_csv(index=False).encode("utf-8"),
                       "editais_filtrados.csv", "text/csv")

with aba4:
    st.markdown("### 🔭 Anunciados / a reabrir")
    tabela(df[(df["status"] == "anunciado") & df["nota"].isin(notas)])
    st.markdown("### Encerrados recentemente")
    tabela(df[df["status"] == "encerrado"])
