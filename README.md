# Konektron SE — Konektron software engineering

Aplicativo desktop (Python 3.12+ · PySide6 · SQLite/PostgreSQL) para **abrir, desenhar e editar diagramas do
draw.io** e **criar diagramas UML 2.2**. Ao selecionar qualquer elemento (classe, ator, caso de uso, ação,
componente…), o Konektron SE **destaca o fluxo de objetos conectados a ele** e deixa todo o resto
visualmente desabilitado. As ligações do fluxo aparecem realçadas, com animação mostrando a direção das setas.

## Recursos

- **draw.io no formato original:** abre `.drawio`, `.xml` e `.drawio.svg`, com várias páginas, páginas
  compactadas, `UserObject`/`object` e propriedades personalizadas. Salva em `.drawio` (XML) sem perder os
  atributos que não foram editados, e o arquivo continua abrindo normalmente no draw.io.
- **Vários arquivos ao mesmo tempo:** em *Abrir* (Ctrl+O) ou *Importar XML* (Ctrl+I), selecione um ou mais
  arquivos, ou arraste-os para a janela. Cada um abre em uma aba, com o próprio desfazer; Ctrl+Tab alterna
  entre elas. Se algum arquivo tiver problema, os outros abrem e o app informa qual falhou. O XML precisa ser
  do draw.io (`mxfile` ou `mxGraphModel`).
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
  temporização e visão geral de interação). Os pacotes começam fechados; clique no título para abrir. Tem busca, e você pode arrastar elementos para a área ou clicar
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
- **Circuitos por nível de projeto**, com símbolos gravados como stencils do draw.io e pinos de conexão:
  - **Esquemático:** passivos, fontes, medição, semicondutores, CIs e portas lógicas.
  - **Diagrama de blocos / arquitetura:** microprocessadores de 8, 16 e 32 bits com pinagem, encapsulamentos
    DIP, QFP e BGA, memórias, periféricos, ULA, registradores, controle e barramentos.
  - **Layout:** máscaras do CI (poços, difusão, polissilício, metais, vias), células-padrão e placa (PCB).
  - **Interior de um CI:** die, leadframe, fios de ouro e cortes (wire bond, flip-chip, TSV, MOSFET, FinFET).
  - **Porta lógica CMOS:** inversor, NAND, NOR, XOR, AOI/OAI, porta de transmissão, SRAM 6T e DRAM.
  - **Microarquitetura:** busca, decodificação, renomeação, ROB, escalonador, unidades de execução e caches.
  - **SoC** e **die shot** (vista estilizada do die, com um modelo completo e editável).
  - **Circuitos quânticos:** arquitetura (qubits, acopladores, criostato, controle) e circuitos lógicos
    (portas, controles, medição, QFT, oráculos).

  Ao ligar dois símbolos, o fio encosta no pino mais próximo do clique. **Ctrl+R** gira o símbolo 90°.
  Exemplo pronto: `samples/exemplo_circuitos.drawio`.
- **Planta baixa de imóveis**, na escala de 1 unidade = 1 cm: ambientes, paredes, pilares, escadas, rampa e
  elevador; portas, janelas e vãos, que cobrem a parede onde são colocados; móveis; cozinha, banheiro e área de
  serviço; pontos elétricos e hidráulicos com eletrodutos e tubulações; cotas, norte, escala gráfica e corte.
  As medidas dos ambientes são no eixo das paredes, e **Ctrl+R** gira portas, janelas e móveis.
- **Pacotes em XML:** *Arquivo → Importar pacotes* (Ctrl+Shift+I) adiciona à paleta elementos criados por você
  ou por terceiros (veja [Pacotes de elementos](#pacotes-de-elementos-em-xml)).
- **Exportação** (Ctrl+E) da página atual ou de todas em **PNG, JPG, JPEG e SVG**, com resolução de 1× a 4× e
  fundo transparente em PNG e SVG.
- **Banco local:** guarda os arquivos recentes, o **histórico de versões** (uma versão é salva antes de cada
  gravação e outra a cada 2 minutos com alterações) e as preferências (tema, modo de fluxo, posição da
  janela). O backup dos dados pode ser feito no próprio app.
- **Interface no Konektron Design System:** cores, fonte Roboto e ícones do design system, tema claro e escuro, paleta à esquerda, propriedades e fluxo à direita, avisos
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

## Pacotes de elementos em XML

Em *Arquivo → Importar pacotes* (Ctrl+Shift+I), escolha um ou mais arquivos. Cada pacote vira um item na lista de
pacotes da paleta e um tipo em *Novo diagrama*, e continua disponível nas próximas vezes que o app abrir. Exemplo
pronto e comentado: `samples/pacote_jardim.xml`.

```xml
<konektron-package version="1" id="meu-pacote" title="Meu pacote" group="Grupo" description="Para que serve">
  <category id="formas" title="Minhas formas">
    <vertex id="caixa" title="Caixa" width="120" height="60" value="Texto" keywords="busca"
            style="rounded=1;html=1;fillColor=#CCEBF5;strokeColor=#019BCD;"/>
    <edge id="fluxo" title="Fluxo" style="html=1;endArrow=open;"/>
  </category>
</konektron-package>
```

- `id` e `title` são obrigatórios. Os ids aceitam letras minúsculas sem acento, números, ponto, hífen e sublinhado.
- `style` é o estilo do draw.io (lá, *Editar estilo* mostra o de qualquer forma). `badge` é um texto curto mostrado
  só no ícone da paleta.
- Um `<vertex>` pode ter um `<shape>` (stencil do draw.io, com desenho próprio) e vários `<child>` (`x`, `y`,
  `width`, `height`, `value`, `style`), que formam um elemento composto.
- Importar um pacote com o mesmo `id` substitui o anterior, depois de confirmar. Os diagramas prontos não mudam.
- As cópias ficam em `%APPDATA%\KonektronSE\packages`. Para remover um pacote, apague o arquivo dele e reabra o
  app. O backup do banco não inclui essa pasta.
- As bibliotecas do draw.io (`<mxlibrary>`) usam outro formato e não são aceitas.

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

**Programa de instalação** (Inno Setup, baixado automaticamente na primeira vez):

```powershell
.\scripts\build_installer.ps1     # gera dist\KonektronSE-Setup-<versão>.exe
```

Ele instala só para o usuário atual (sem administrador), cria os atalhos na Área de Trabalho e no menu Iniciar,
pode incluir o app em "Abrir com" dos arquivos `.drawio` e registra o desinstalador. Ao atualizar, o `.env` é
mantido. O instalador não tem assinatura digital, então o SmartScreen do Windows pode mostrar um aviso.

Para desenvolvimento, atalho na Área de Trabalho com o ícone do app (também ao fixar na barra de tarefas):
`.\scripts\create_shortcut.ps1`.

## Arquitetura (orientada a objetos, MVVM)

```
src/konektron/
  domain/          Entidades e regras: Cell/DiagramPage/DiagramDocument, Style (value object),
                   FlowAnalyzer (fluxo), stack layout de classes, catálogo UML 2.2,
                   interfaces de repositório e UnitOfWork. Não depende de UI nem de banco.
  application/     Services (casos de uso): DocumentService, HistoryService, SettingsService,
                   PackageService, BackupService.
  infrastructure/  DrawioCodec (.drawio/.xml/.svg), pacotes em XML, SQLAlchemy (SQLite/PostgreSQL), Alembic, config (.env).
  ui/              PySide6: ViewModel com desfazer (QUndoStack/memento), cena e itens do diagrama
                   (Strategy de formas), paleta, painéis, tema (design tokens + QSS único).
  assets/          Logo, ícone do app, ícones Bootstrap (MIT) e fonte Roboto (Apache 2.0).
  main.py          Composition root (injeção de dependências por construtor).
```

## Limitações conhecidas

- Imagens embutidas são mostradas como um espaço reservado, e formas muito específicas de outras bibliotecas
  do draw.io aparecem como retângulos. Em ambos os casos, os dados são preservados ao salvar.
- O roteamento ortogonal automático é simplificado (cotovelos). Os pontos definidos no draw.io são
  respeitados.
- Adicionar, renomear ou excluir páginas limpa o histórico de desfazer. O histórico de versões no banco
  continua disponível.
