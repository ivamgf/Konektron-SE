# Konektron SE — Konektron software engineering

Aplicativo desktop (Python 3.12+ · PySide6 · SQLite/PostgreSQL) para **abrir, desenhar e editar diagramas do
draw.io** e **criar diagramas UML 2.2**. Ao selecionar qualquer elemento (classe, ator, caso de uso, ação,
componente…), o Konektron SE **destaca o fluxo de objetos conectados a ele** e deixa todo o resto
visualmente desabilitado. As ligações do fluxo aparecem realçadas, com animação mostrando a direção das setas.

## Recursos

- **draw.io no formato original:** abre `.drawio`, `.xml` e `.drawio.svg`, com várias páginas, páginas
  compactadas, `UserObject`/`object` e propriedades personalizadas. Salva em `.drawio` (XML) sem perder os
  atributos que não foram editados, e o arquivo continua abrindo normalmente no draw.io.
- **Desenho dinâmico:** as formas são redesenhadas pelo próprio app. Isso inclui retângulos, elipses, losangos,
  classes com compartimentos, pacotes, notas, atores, linhas de vida, molduras, componentes, nós, bancos de
  dados, estados inicial e final, entre outras. Ligações retas e ortogonais usam pontas de seta UML (herança,
  realização, agregação, composição, dependência…).
- **Edição:** mover (os filhos e as ligações acompanham), redimensionar pelos cantos (Shift mantém a
  proporção), editar texto (duplo clique ou F2), mudar cores, fonte e linha, trocar o tipo de relacionamento,
  inverter a direção, duplicar, excluir, trazer para frente ou enviar para trás, adicionar atributo e método a
  uma classe e editar o estilo do draw.io diretamente. Tudo pode ser desfeito com Ctrl+Z e refeito com Ctrl+Y.
- **Destaque de fluxo**, em 5 modos:
  - *Fluxo (direção das setas):* tudo o que sai do elemento e tudo o que chega nele, de forma encadeada.
  - *Somente saídas* e *Somente entradas*.
  - *Vizinhos diretos:* apenas as ligações diretas.
  - *Tudo que está conectado:* ignora a direção das setas.

  Atributos e métodos contam como parte da sua classe. O painel **Fluxo** lista as entradas, as saídas e o
  restante do fluxo, e um clique em um item navega até ele.
- **Paleta UML 2.2** com os **14 tipos de diagrama** (classes, objetos, pacotes, componentes, estrutura
  composta, implantação, perfil, casos de uso, atividades, máquina de estados, sequência, comunicação,
  temporização e visão geral de interação). Tem busca, e você pode arrastar elementos para a área ou clicar
  para adicionar.
- **Outras notações**, todas compatíveis com o draw.io:
  - **MER (notação de Chen):** entidade, entidade fraca, relacionamento, relacionamento identificador,
    atributos (chave, chave parcial, multivalorado, derivado), especialização e participação total
    (linha dupla).
  - **DER (pé de galinha):** tabelas com PK/FK, tabela associativa, visão e as cardinalidades 1:1, 1:N,
    1:1..N, 1:0..N, 1:0..1 e N:N.
  - **BPMN 2.0:** eventos de início, intermediários, de borda e de fim (mensagem, tempo, erro, terminante);
    tarefas de usuário, serviço, envio, recebimento, script, manual e regra de negócio; subprocesso;
    gateways exclusivo, paralelo, inclusivo, baseado em evento e complexo; objetos e depósitos de dados;
    piscinas, raias, grupos, anotações e fluxos de sequência, mensagem e associação.
  - **DFD:** processos (Yourdon e Gane-Sarson), entidade externa, depósitos de dados, fronteira e fluxos.
  - **Ontologia:** classe/conceito, indivíduo, literal, tipo de dado, propriedades, namespace e as relações
    subClassOf, rdf:type, equivalentClass, disjointWith e domínio/imagem.
- **Banco local:** guarda os arquivos recentes, o **histórico de versões** (uma versão é salva antes de cada
  gravação e outra a cada 2 minutos com alterações) e as preferências (tema, modo de fluxo, posição da
  janela). O backup dos dados pode ser feito no próprio app.
- **Interface moderna:** tema claro e escuro, paleta à esquerda, propriedades e fluxo à direita, avisos
  rápidos, telas vazias com orientação, atalhos de teclado (F1 lista todos) e tarefas pesadas em segundo
  plano, sem travar a interface.

## Pré-requisitos

| Modo | O que instalar |
|---|---|
| **SQLite (padrão)** | Somente Python 3.12+ (testado com 3.14). O banco é um arquivo criado pelo app. |
| PostgreSQL (opcional) | PostgreSQL 18 local, mais o driver: `pip install -e ".[postgres]"` |

## Como rodar (Windows PowerShell)

```powershell
cd <pasta>\KonektronSE
.\scripts\run.ps1            # 1ª vez: cria .venv, instala dependências, cria .env e abre o app
.\scripts\run.ps1 -Test      # roda os testes
.\scripts\run.ps1 samples\exemplo_konektron.drawio   # abre um arquivo direto
```

Se o PowerShell bloquear scripts, rode uma vez:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

Sem o script:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
Copy-Item .env.example .env
.venv\Scripts\python -m konektron
```

Para experimentar, use **Abrir exemplo** na tela inicial e clique em **Pedido** no diagrama de classes.

## Banco de dados

O modo é escolhido no `.env`, em `DB_ENGINE=sqlite` ou `DB_ENGINE=postgres`. O mesmo código atende os dois
modos.

- **SQLite:** o arquivo fica em `%APPDATA%\KonektronSE\konektron.db`; para usar outro local, defina
  `DB_SQLITE_PATH`. As tabelas são criadas automaticamente pelas migrations (Alembic) na primeira execução.
  Para fazer backup, use *Arquivo → Fazer backup dos dados do app* (por `VACUUM INTO`).
- **PostgreSQL:**
  1. Uma única vez, guarde a senha do superuser no `pgpass.conf`. O comando pede a senha sem mostrá-la na
     tela:
     ```powershell
     $dir = "$env:APPDATA\postgresql"; New-Item -ItemType Directory -Force $dir | Out-Null
     $file = "$dir\pgpass.conf"
     $sec = Read-Host "Senha do usuario postgres" -AsSecureString
     $plain = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
     Add-Content -Path $file -Value "localhost:5432:*:postgres:$plain" -Encoding ascii
     Remove-Variable plain, sec
     icacls $file /inheritance:r /grant:r "$($env:USERNAME):F" | Out-Null
     ```
  2. Rode `.\scripts\setup_db.ps1`. Ele cria o `konektron_db`, o `konektron_test_db` e o usuário
     `konektron_app` com uma senha aleatória gravada no `.env`, e muda o `.env` para `DB_ENGINE=postgres`.
  3. Instale o driver: `.venv\Scripts\python -m pip install -e ".[postgres]"`.

  Para backup, use `pg_dump` (pode ser agendado no Agendador de Tarefas).

As migrations também podem ser rodadas pela linha de comando: `.venv\Scripts\alembic upgrade head`.

## Testes

```powershell
.\scripts\run.ps1 -Test
```

- Domínio (fluxo, layout de classes, catálogo UML), leitura e escrita do draw.io e services: rodam sempre.
- Repositórios SQL: rodam em SQLite (arquivo temporário). No PostgreSQL, rodam só com `KONEKTRON_TEST_PG=1`
  e o banco `konektron_test_db` disponível.
- Interface: testes de fumaça com pytest-qt, sem abrir janela (plataforma `offscreen`).

## Empacotar

```powershell
.\scripts\build.ps1     # gera dist\KonektronSE\KonektronSE.exe (pasta portátil, com ícone)
```

Atalho na Área de Trabalho, com o ícone do app (também ao fixar na barra de tarefas):
`.\scripts\create_shortcut.ps1`.

## Arquitetura (orientada a objetos, MVVM)

```
src/konektron/
  domain/          Entidades e regras: Cell/DiagramPage/DiagramDocument, Style (value object),
                   FlowAnalyzer (fluxo), stack layout de classes, catálogo UML 2.2,
                   interfaces de repositório e UnitOfWork. Não depende de UI nem de banco.
  application/     Services (casos de uso): DocumentService, HistoryService, SettingsService, BackupService.
  infrastructure/  DrawioCodec (.drawio/.xml/.svg), SQLAlchemy (SQLite/PostgreSQL), Alembic, config (.env).
  ui/              PySide6: ViewModel com desfazer (QUndoStack/memento), cena e itens do diagrama
                   (Strategy de formas), paleta, painéis, tema (design tokens + QSS único).
  main.py          Composition root (injeção de dependências por construtor).
```

## Limitações conhecidas

- Imagens embutidas são mostradas como um espaço reservado, e formas muito específicas de outras bibliotecas
  do draw.io aparecem como retângulos. Em ambos os casos, os dados são preservados ao salvar.
- O roteamento ortogonal automático é simplificado (cotovelos). Os pontos definidos no draw.io são
  respeitados.
- Adicionar, renomear ou excluir páginas limpa o histórico de desfazer. O histórico de versões no banco
  continua disponível.
