# Radar de Editais – SENAI Inovação e Tecnologia (MG) (dashboard)

Dashboard em Python (Streamlit + Plotly) com os editais monitorados pela rotina semanal, o acompanhamento interno da equipe e uma busca por palavras na base e nos PDFs oficiais.

**Sem custo de uso:** o dashboard não usa a API do Claude nem nenhum serviço pago. A busca roda no próprio servidor (removido o chatbot com IA em 16/12/2026).

## O que o dashboard mostra
Visual **"Claro executivo"** (adotado em 15/12/2026): fundo claro, azul com toque âmbar, fontes Inter e Space Grotesk.
- **Topo:** logo do radar, nome ("Radar de Editais – SENAI Inovação e Tecnologia (MG)") e data da última atualização da base, seguidos de uma saudação com o número de editais novos e de marcos nos próximos 7 dias.
- **Indicadores (5 cartões):** abertos com prazo, marcos em até 21 dias (em laranja quando houver), nota 3 ativos, em preparo pela equipe e valor global dos abertos.
- **Alerta:** lista os editais com marco próximo que ainda estão como "A avaliar".
- **Visão geral:**
  - **Destaque da semana:** cartão azul-escuro com o edital nota 3 mais estratégico. Prioriza os novos da rodada, depois os da área Materiais, depois o marco mais próximo.
  - **Próximos marcos:** os 7 marcos mais próximos, com barra de tempo restante (laranja até 21 dias).
  - **O que mudou nesta rodada:** etiquetas NOVO, MUDOU e FIM, com o texto da coluna `mudanca_semana`.
  - **Editais ativos:** tabela com chips de nota e situação interna, próximo marco e responsável. O nome do edital é link para o edital.
  - **🔎 Buscar nos editais:** na coluna da direita. Digite palavras (ex.: *hidrogênio*, *credenciamento ANP*; o botão ✕ limpa o campo) e veja os editais da base que as contêm e os trechos dos PDFs onde elas aparecem, com as palavras em negrito. Logo abaixo ficam a contagem de PDFs e o botão **📥 Atualizar PDFs dos editais**.
  - **📊 Gráficos** (recolhidos): linha do tempo dos prazos, com ◆ nos marcos intermediários; editais por fonte; valor por área; funil da equipe.
- **Acompanhamento da equipe:** tabela editável com situação interna (A avaliar, Em negociação, Vai submeter, Submetido ou Descartado), responsável, anotações e comentários. As alterações só valem depois de clicar em **Salvar**.
- **Todos os editais:** tabela completa, com download em CSV.
- **Radar e encerrados:** editais anunciados e editais que já fecharam.
- **Barra lateral:** busca por palavra (com botão ✕ para limpar) e filtros (data de referência, nota, status, situação, responsável, área e fonte).

### Próximo marco
Muitos editais têm uma etapa antes do prazo final: proposta prévia, Etapa 1, abertura da chamada. A rotina registra essa etapa nas colunas `marco_data` e `marco_descricao`:
- Com `marco_data` no futuro, o **próximo marco** é essa data, e a urgência (≤ 21 dias) é calculada sobre ela.
- Depois que a data passa, ou quando `marco_data` está vazia, o próximo marco volta a ser o `prazo_submissao`.
- `marco_descricao` sem `marco_data` só dá nome ao prazo final (ex.: "Etapa 1 (documentação)", "Pré-propostas").

### Tema
O arquivo `.streamlit/config.toml` define as cores do tema. As fontes Inter e Space Grotesk vêm do Google Fonts. Se o servidor não acessar `fonts.googleapis.com`, o navegador de quem abre o dashboard baixa as fontes; sem acesso nenhum, o visual usa a fonte padrão do sistema e continua igual no resto.

## PDFs dos editais (para a busca)
**Fluxo semanal:**
1. A rotina do Claude acha o PDF oficial de cada edital (edital, erratas, anexos e FAQ) e grava os links na coluna `link_pdf` do `editais.csv`, separados por ` | `. A rotina roda na nuvem e não consegue baixar os arquivos; ela só registra os links.
2. No servidor, o `baixar_pdfs.py` lê essa coluna e baixa os arquivos para `dados/documentos/`, com o **id do edital no nome**:
   - 1º link → `<id>.pdf` (ex.: `embrapii-giz-03-2026.pdf`)
   - demais links → `<id>__<nome-do-arquivo>.pdf` (ex.: `petrobras-embrapii-02-2026__faq-chamada-economia-circular-petrobras.pdf`)
3. A busca lê o texto desses PDFs. Pelo id no nome, ela sabe a qual edital cada trecho pertence e dá mais peso aos trechos do edital cujo nome aparece nas palavras buscadas.

**Como baixar:**
- pelo dashboard: botão **📥 Atualizar PDFs dos editais**, na coluna da busca (aba Visão geral); ou
- pelo terminal: `python baixar_pdfs.py`. Use `--forcar` para baixar tudo de novo e `--arquivar` para mover para `dados/documentos/_arquivo/` os PDFs de editais que saíram da base.
- automático (opcional), na VM Ubuntu, toda segunda às 9h, depois da chegada do CSV novo:
  ```
  0 9 * * 1  cd /caminho/radar-editais && .venv/bin/python baixar_pdfs.py --arquivar >> dados/documentos/_log.txt 2>&1
  ```

**Detalhes:**
- Só baixa de novo quando o arquivo não existe ou quando o link mudou, por exemplo numa errata nova.
- Confere se o arquivo baixado é mesmo um PDF. Quando o link devolve uma página web, registra erro e não salva.
- O resultado de cada download fica em `dados/documentos/_indice.csv` (id, arquivo, url, status, tamanho e data).
- Você também pode colocar PDFs à mão em `dados/documentos/`, por exemplo quando o site bloqueia downloads (como o da Cemig). Use o mesmo padrão de nome: `<id>.pdf` ou `<id>__<descricao>.pdf`.
- PDFs escaneados, só com imagem, não têm texto e não aparecem na busca.
- A VM precisa de acesso de saída aos sites dos órgãos (gov.br, embrapii, fiemg, fapemig etc.).

## Busca "Buscar nos editais"
- Procura as palavras digitadas na base (`nome`, órgão, formato, papel do ISI, próxima ação, observações, mudança da semana, anotações e comentários da equipe) e no texto dos PDFs e TXT de `dados/documentos/`.
- Não diferencia maiúsculas nem acentos: *hidrogenio* acha *hidrogênio*. Palavras com até 2 letras são ignoradas.
- Mostra até 6 editais da base e os 5 trechos de PDF com mais ocorrências.
- Tudo roda no servidor interno. Nenhum dado sai para serviços externos, e não há chave de API nem custo por consulta.

## Por onde começar
1. **Testar no seu computador** (cerca de 10 minutos):
   ```bash
   python -m venv .venv
   .venv\Scripts\activate        # Windows  (Linux/Mac: source .venv/bin/activate)
   pip install -r requirements.txt
   python baixar_pdfs.py         # baixa os PDFs já registrados
   streamlit run app.py          # abre em http://localhost:8501
   ```
2. **Validar com a equipe:** marque situação e responsável de alguns editais, teste a busca e ajuste o que faltar.
3. **Pedir à TI um servidor interno.** Uma VM Linux ou Windows com Python 3.10 ou superior já basta. As opções estão em "Publicar na rede interna", mais abaixo.
4. **Combinar como o CSV semanal chega ao servidor.** As opções estão em "Atualizar os dados", mais abaixo.

## Estrutura
```
radar-editais/
├── app.py
├── baixar_pdfs.py           # baixa os PDFs da coluna link_pdf para dados/documentos/
├── requirements.txt
├── .streamlit/
│   └── config.toml          # tema visual (cores). Pode ir para o Git
└── dados/
    ├── editais.csv          # base de editais (1 linha por edital). A rotina semanal substitui este arquivo.
    ├── acompanhamento.csv   # status interno da equipe. É criado e editado pelo dashboard e a rotina não mexe nele.
    └── documentos/          # PDFs dos editais (<id>.pdf, <id>__anexo.pdf) + _indice.csv
```
Os arquivos `editais.csv` e `acompanhamento.csv` se ligam pela coluna `id`, que não muda entre semanas. Por isso, trocar o `editais.csv` não apaga o que a equipe registrou. O mesmo `id` dá nome aos PDFs.

## Atualizar os dados
A rotina semanal salva a versão nova de `dados/editais.csv` e o relatório da semana no Projeto "Bot editais inovação" do Claude. Há duas formas de levar esses arquivos ao servidor:
- **Manual:** baixe os arquivos do Projeto e substitua o `dados/editais.csv` no servidor. Depois, clique em **Atualizar PDFs dos editais**.
- **Via Git:** se o app for implantado a partir de um repositório, faça commit do CSV novo. O `acompanhamento.csv` e a pasta `dados/documentos/` **não** devem ir para o repositório. Deixe-os só no servidor, ou em uma pasta de rede com backup.

## Publicar na rede interna
- **Servidor interno (recomendado):** rode `streamlit run app.py --server.port 8501 --server.address 0.0.0.0` como serviço (systemd ou NSSM no Windows), atrás do proxy reverso da TI. Outra opção é usar um container Docker com a pasta `dados/` montada como volume. O servidor só precisa de acesso de saída aos sites dos órgãos, para baixar os PDFs.
- **Acesso:** o Streamlit não tem login próprio. Restrinja o acesso pela rede interna ou VPN, ou pelo proxy com autenticação AD/SSO.
- **Atenção:** o Streamlit Community Cloud e serviços parecidos apagam arquivos gravados quando o app reinicia, o que faria o `acompanhamento.csv` e os PDFs se perderem. Para publicar fora do CIT, o acompanhamento precisaria ir para um banco de dados (SQLite em volume persistente, PostgreSQL ou uma planilha compartilhada).
- **Uso simultâneo:** a gravação é atômica e só altera as linhas editadas. Se duas pessoas salvarem o mesmo edital ao mesmo tempo, vale a última gravação. Isso é suficiente para uma equipe pequena.

## Colunas – editais.csv
| coluna | conteúdo |
|---|---|
| id | identificador fixo (não muda entre semanas). Também é o nome do PDF |
| nome, orgao, fonte, area | identificação. `area` é um destes valores: Materiais (antes chamada Núcleo), Manufatura 4.0, TIC/IA, Energia, Transversal ou Outra |
| status | aberto, fluxo contínuo, anunciado ou encerrado |
| abertura_prevista, prazo_submissao | datas no formato AAAA-MM-DD (vazio se não houver) |
| valor_global, valor_min_projeto, valor_max_projeto | em R$, números inteiros (vazio = "verificar") |
| tipo_recurso, formato, papel_isi | tipo de recurso, quem propõe e papel do ISI-MLE |
| nota | 1, 2 ou 3 |
| proxima_acao, link, observacoes | texto livre |
| visto_em | data do primeiro relatório em que o edital apareceu (gera a marca "novo") |
| atualizado_em | data da última mudança (gera a marca "mudou" e o quadro "O que mudou") |
| link_pdf | URLs diretas dos PDFs oficiais, separadas por ` \| `. O 1º é o edital; depois vêm erratas, anexos e FAQ (incluída em 09/12/2026) |
| marco_data | data AAAA-MM-DD de uma etapa anterior ao prazo final (proposta prévia, abertura etc.). Vazio se não houver (incluída em 15/12/2026) |
| marco_descricao | nome do marco (ex.: "Proposta prévia por e-mail"). Sem `marco_data`, dá nome ao prazo final (ex.: "Etapa 1") (incluída em 15/12/2026) |
| mudanca_semana | o que mudou na última rodada, em uma linha (ex.: "Pré-propostas 08/01 → 12/02/2027"). Vazio se nada mudou (incluída em 15/12/2026) |

Um `editais.csv` antigo, sem as três últimas colunas, continua funcionando: o próximo marco passa a ser o prazo final e o quadro "O que mudou" mostra só o nome dos editais.

## Colunas – acompanhamento.csv
| coluna | conteúdo |
|---|---|
| id | mesmo `id` do editais.csv |
| situacao | A avaliar, Em negociação, Vai submeter, Submetido ou Descartado |
| responsavel | nome de quem cuida do edital |
| anotacoes | texto livre da equipe |
| comentarios | texto livre da equipe (coluna "Comentários", incluída em 09/12/2026) |
| atualizado_em | data e hora da última alteração (preenchida automaticamente) |

Um `acompanhamento.csv` antigo, sem a coluna `comentarios`, continua funcionando: a coluna aparece vazia e passa a ser gravada no próximo **Salvar**.
