# LicitaFlow 14.133 — Sistema Multiagente de Automação Integral de Licitações (Lei nº 14.133/2021)

Aplicação web full-stack com arquitetura **Multiagente de IA** para operar toda a fase preparatória e documental de um Setor de Licitações Municipal conforme a **Lei Federal nº 14.133/2021**, a **IN SEGES/ME nº 65/2021** e a **LC nº 123/2006**.

A partir de uma única entrada (**Lista de Itens** + **Cadastro Institucional da Prefeitura**), o sistema aciona uma esteira sequencial de **8 bots especialistas** que compartilham contexto, consultam preços reais na **API Pública do PNCP**, aplicam saneamento estatístico automático, baixam os comprovantes PDF e exportam todas as peças em **Microsoft Word (.docx)** padronizados para impressão **A4 / ABNT**, individualmente ou em um **Pacote Completo (.zip)**.

---

## Arquitetura e Estrutura de Pastas

```text
licitacoes-14133/
├── .env.example                       # Variáveis de ambiente (Backend, PNCP, LLM opcional e Frontend)
├── README.md                          # Este guia de instalação e operação
├── backend/                           # API FastAPI + Orquestrador Multiagente + PNCP + DOCX
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py                    # Endpoints REST, SSE em tempo real, downloads .docx/.pdf/.zip
│   │   ├── config.py                  # Leitura de variáveis de ambiente (.env)
│   │   ├── models.py                  # Esquemas Pydantic (Perfil, Itens, Cotações, Estado da Esteira)
│   │   ├── storage.py                 # Persistência de perfil padrão, brasão e processos
│   │   ├── parsers.py                 # Leitor de Lista de Itens (texto livre, .csv e .xlsx)
│   │   ├── docx_builder.py            # Motor centralizado Word (.docx) em padrão A4 ABNT
│   │   ├── pncp_client.py             # Cliente assíncrono httpx para API PNCP + saneamento estatístico
│   │   ├── llm_helper.py              # Enriquecimento opcional de redação jurídica (OpenAI/Gemini)
│   │   └── agents/
│   │       ├── base.py                # Classe base dos agentes e inferência de objeto
│   │       ├── orchestrator.py        # Pipeline encadeado (Bots 1 a 8) + SSE + empacotamento ZIP
│   │       ├── bot1_dfd.py            # Bot 1: DFD (Art. 12, VII e Art. 72, I)
│   │       ├── bot2_precos.py         # Bot 2: Pesquisa de Preços PNCP + Comprovantes PDF (Paisagem)
│   │       ├── bot3_autuacao.py       # Bot 3: Capa, Termo de Autuação, Despachos e Checklist
│   │       ├── bot4_etp.py            # Bot 4: Estudo Técnico Preliminar (Art. 18, § 1º)
│   │       ├── bot5_riscos.py         # Bot 5: Mapa de Gerenciamento de Riscos (Art. 18, X — Paisagem)
│   │       ├── bot6_tr.py             # Bot 6: Termo de Referência (Art. 6º, XXIII e Art. 40)
│   │       ├── bot7_edital.py         # Bot 7: Edital Completo (Art. 25 e LC nº 123/2006)
│   │       └── bot8_contrato.py       # Bot 8: Minuta do Contrato Administrativo (Arts. 89 a 95 / Art. 92)
│   └── tests/
│       └── test_pipeline.py           # Testes automatizados (parsers, estatística, DOCX A4 e pipeline ZIP)
└── frontend/                          # Painel Next.js (App Router) + Tailwind CSS
    └── src/
        ├── app/
        │   ├── layout.tsx
        │   ├── page.tsx               # Painel de controle principal
        │   └── globals.css
        ├── components/
        │   ├── ProfileModal.tsx       # Cadastro Institucional + Upload de Brasão PNG/JPG
        │   ├── ItemInputPanel.tsx     # Entrada Única (Tabela, Texto Livre, .xlsx/.csv e Parâmetros)
        │   ├── PipelineStepper.tsx    # Barra de progresso dos 8 bots + Log SSE em tempo real
        │   ├── ManualQuoteModal.tsx   # Fallback explícito Anti-Alucinação + Upload PDF
        │   └── DocumentPreview.tsx    # Prévia fiel em folha A4 + Aba Auditoria PNCP + Download ZIP
        └── lib/
            ├── api.ts                 # Cliente HTTP + consumidor EventSource (SSE)
            └── types.ts
```

---

## Esteira dos 8 Bots Especialistas

| Bot | Arquivo Gerado | Base Legal | Destaques |
| :-: | :--- | :--- | :--- |
| **1** | `01_DFD.docx` | Art. 12, VII e Art. 72, I | Identificação da área requisitante, justificativa, tabela de itens, PCA e equipe de planejamento |
| **2** | `02_Mapa_de_Precos_e_Relatorio_Pesquisa.docx` + `/Anexos_PNCP/` | Art. 23 e IN SEGES/ME nº 65/2021 | Consulta real à API PNCP, saneamento estatístico (IQR/±2σ, CV ≤ 25% Média / CV > 25% Mediana), download de PDFs e fallback manual anti-alucinação (A4 Paisagem) |
| **3** | `03_Autuacao_Processo_Administrativo.docx` | Art. 12, VI e Art. 18 | Capa formal, Termo de Abertura, Despachos para 5 setores (Demandante, Contabilidade, Controle Interno, Procuradoria e Licitações) e Checklist |
| **4** | `04_ETP_Estudo_Tecnico_Preliminar.docx` | Art. 18, § 1º (I a XIII) | Levantamento de mercado real do Bot 2, totais idênticos ao Mapa de Preços, parcelamento, sustentabilidade e declaração de viabilidade |
| **5** | `05_Mapa_Gerenciamento_Riscos.docx` | Art. 18, X | Matriz completa em A4 Paisagem (Planejamento, Seleção e Gestão Contratual) com probabilidade, impacto, dano, prevenção, contingência e responsável |
| **6** | `06_Termo_de_Referencia.docx` | Art. 6º, XXIII e Art. 40 | Objeto, tabela de valores do Bot 2, execução, recebimento provisório/definitivo (Art. 140), fiscalização (Art. 117), pagamento (Art. 141) e habilitação |
| **7** | `07_Edital_Licitacao.docx` | Art. 25 e LC nº 123/2006 | Preâmbulo, tratamento ME/EPP (itens exclusivos ≤ R\$ 80.000 e cota 25%), disputa, julgamento, recursos (Art. 165) e sanções (Arts. 155–156) |
| **8** | `08_Minuta_Contrato.docx` | Arts. 89 a 95 (Art. 92) | Todas as 12 cláusulas obrigatórias: objeto, vigência, dotação, pagamento, reajuste IPCA, obrigações, garantia, sanções, extinção, publicação PNCP (Art. 94) e Foro |

---

## Padrão de Formatação Word (.docx) — `docx_builder.py`

Todos os bots utilizam obrigatoriamente `OfficialDocxBuilder`:
- **Papel A4** (`21,0 cm × 29,7 cm`) em Retrato, com **quebra de seção automática para Paisagem** (`29,7 cm × 21,0 cm`) nas tabelas extensas do Mapa de Preços e do Mapa de Riscos.
- **Margens ABNT / Oficiais:** Superior `3,0 cm`, Esquerda `3,0 cm`, Inferior `2,0 cm`, Direita `2,0 cm`.
- **Cabeçalho Institucional** em todas as páginas (Brasão à esquerda + Prefeitura em negrito, Secretaria, CNPJ e endereço + linha divisória inferior).
- **Rodapé** com número do processo, data/hora de emissão e paginação automática nativa do Word (`Página X de Y` via campos XML `PAGE`/`NUMPAGES`).
- **Tipografia:** `Arial` (11pt corpo justificado, espaçamento `1,15`; 12pt negrito títulos; 9pt tabelas), cabeçalho de tabela sombreado (`#E6E6E6`), bordas finas, repetição automática do cabeçalho em quebras de página (`<w:tblHeader/>`) e bloqueio de quebra interna de linha (`<w:cantSplit/>`).
- **Blocos de Assinatura** centralizados ao final de cada peça com local, data por extenso e nome/cargo dos responsáveis.

---

## Regra Anti-Alucinação (Bot 2 — Pesquisa de Preços PNCP)

É estritamente proibido inventar preços ou fornecedores. O módulo `pncp_client.py` consulta diretamente:
- `https://pncp.gov.br/api/search/` e `https://pncp.gov.br/api/consulta/v1/contratacoes/publicacao`
- `https://pncp.gov.br/api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{sequencial}/itens` e `.../resultados`
- `https://pncp.gov.br/api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{sequencial}/arquivos` (download dos PDFs comprobatórios para `/anexos_pncp/`)
- `https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/` (quando informado código CATMAT/CATSER)

Caso a API do PNCP não retorne resultados para algum item ou esteja temporariamente indisponível, o item fica sinalizado como **`PENDENTE_COTACAO_MANUAL`** e o painel habilita o botão **Inserir Cotação Manual (Fallback)** — permitindo lançar orçamentos reais (com upload opcional do PDF comprobatório) e recalcular automaticamente as Peças 02 a 08 e o arquivo `.zip`.

---

## Instalação e Execução Local

### 1. Configurar Variáveis de Ambiente (`.env`)

```bash
cp .env.example .env
```

Principais variáveis disponíveis em `.env`:

| Variável | Padrão | Descrição |
| :--- | :--- | :--- |
| `BACKEND_PORT` | `8000` | Porta do servidor FastAPI |
| `CORS_ORIGINS` | `http://localhost:3000` | Origens autorizadas para o frontend |
| `DATA_DIR` | `./data` | Pasta local de perfis, brasões, processos e `anexos_pncp` |
| `PNCP_CONSULTA_BASE_URL` | `https://pncp.gov.br/api/consulta/v1` | Endpoint base da API de Consulta do PNCP |
| `PNCP_API_BASE_URL` | `https://pncp.gov.br/api/pncp/v1` | Endpoint base de itens, resultados e arquivos PDF no PNCP |
| `PNCP_DOWNLOAD_PDFS` | `true` | Habilita o download automático dos PDFs comprobatórios |
| `LLM_PROVIDER` | `none` | Opcional: `none` (determinístico jurídico), `openai` ou `gemini` (nunca usado para preços) |
| `OPENAI_API_KEY` / `GEMINI_API_KEY` | *(vazio)* | Chave opcional caso deseje enriquecimento de prosa via LLM |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | URL do backend consumida pelo Next.js |

### 2. Iniciar o Backend (Python / FastAPI)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Documentação interativa da API (Swagger): `http://localhost:8000/docs`

### 3. Iniciar o Frontend (Next.js)

Em outro terminal:

```bash
cd frontend
npm install
npm run dev
```

Acesse o painel em `http://localhost:3000`.

### 4. Executar Testes Automatizados do Backend

```bash
cd backend
PYTHONPATH=. .venv/bin/pytest -v tests/test_pipeline.py
```
