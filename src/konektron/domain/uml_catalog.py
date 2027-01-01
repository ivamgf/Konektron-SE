"""Catálogo de elementos UML 2.2 (paleta) com estilos compatíveis com o draw.io.

Todos os estilos usam nomes de forma do próprio draw.io, então um diagrama criado
no Konektron SE abre com a mesma aparência no draw.io (e vice-versa).
"""

from __future__ import annotations

from konektron.domain.catalog import (
    MEMBER_HEIGHT,
    ChildSpec,
    DiagramType,
    PaletteCategory,
    PaletteEntry,
    PalettePackage,
)
from konektron.domain.circuit_catalog import CIRCUIT_CATEGORIES, CIRCUIT_DIAGRAMS, CIRCUIT_ENTRIES
from konektron.domain.exceptions import PaletteEntryNotFoundError
from konektron.domain.floorplan_catalog import FLOORPLAN_CATEGORIES, FLOORPLAN_DIAGRAMS, FLOORPLAN_ENTRIES
from konektron.domain.layout import apply_stack_layout, is_stack_container
from konektron.domain.model import Cell, DiagramPage, Geometry
from konektron.domain.stencil import is_stencil
from konektron.domain.style import Style

# --------------------------------------------------------------------------- estilos base
CLASS_STYLE = (
    "swimlane;fontStyle=1;align=center;verticalAlign=top;childLayout=stackLayout;horizontal=1;"
    "startSize=26;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;"
    "marginBottom=0;whiteSpace=wrap;html=1;"
)
MEMBER_STYLE = (
    "text;strokeColor=none;fillColor=none;align=left;verticalAlign=top;spacingLeft=4;spacingRight=4;"
    "overflow=hidden;rotatable=0;points=[[0,0.5],[1,0.5]];portConstraint=eastwest;whiteSpace=wrap;html=1;"
)
SEPARATOR_STYLE = (
    "line;strokeWidth=1;fillColor=none;align=left;verticalAlign=middle;spacingTop=-1;spacingLeft=3;"
    "spacingRight=3;rotatable=0;labelPosition=right;points=[];portConstraint=eastwest;strokeColor=inherit;"
)
LIFELINE_STYLE = (
    "shape=umlLifeline;perimeter=lifelinePerimeter;whiteSpace=wrap;html=1;container=1;dropTarget=0;"
    "collapsible=0;recursiveResize=0;outlineConnect=0;portConstraint=eastwest;size=40;"
)
FRAME_STYLE = "shape=umlFrame;whiteSpace=wrap;html=1;pointerEvents=0;width=70;height=24;"
BPMN_EVENT = (
    "shape=mxgraph.bpmn.event;html=1;verticalLabelPosition=bottom;labelBackgroundColor=#ffffff;verticalAlign=top;"
    "align=center;perimeter=ellipsePerimeter;outlineConnect=0;aspect=fixed;"
)
BPMN_TASK = "shape=mxgraph.bpmn.task;whiteSpace=wrap;rectStyle=rounded;size=10;html=1;"
BPMN_GATEWAY = (
    "shape=mxgraph.bpmn.gateway2;html=1;verticalLabelPosition=bottom;labelBackgroundColor=#ffffff;verticalAlign=top;"
    "align=center;perimeter=rhombusPerimeter;outlineConnect=0;outline=none;symbol=none;"
)
SEPARATOR_HEIGHT = 8.0


def _members(*rows: str, separator_after: int | None = None) -> tuple[ChildSpec, ...]:
    specs: list[ChildSpec] = []
    for index, row in enumerate(rows):
        specs.append(ChildSpec(MEMBER_STYLE, row))
        if separator_after is not None and index == separator_after:
            specs.append(ChildSpec(SEPARATOR_STYLE, "", height=SEPARATOR_HEIGHT))
    return tuple(specs)


def _class_entry(key: str, title: str, header: str, style_extra: str, rows: tuple[ChildSpec, ...],
                 start: float = 26.0, category: str = "classes", keywords: str = "") -> PaletteEntry:
    style = CLASS_STYLE.replace("startSize=26;", f"startSize={start:g};") + style_extra
    return PaletteEntry(key, title, category, "vertex", style, header, 180.0, 0.0, rows, keywords)


# --------------------------------------------------------------------------- categorias
CATEGORIES: tuple[PaletteCategory, ...] = (
    PaletteCategory("classes", "Classes e Objetos"),
    PaletteCategory("pacotes", "Pacotes e Perfis"),
    PaletteCategory("relacoes", "Relacionamentos"),
    PaletteCategory("casos_uso", "Casos de Uso"),
    PaletteCategory("atividades", "Atividades"),
    PaletteCategory("estados", "Máquina de Estados"),
    PaletteCategory("fluxos", "Fluxos e Transições"),
    PaletteCategory("sequencia", "Sequência"),
    PaletteCategory("mensagens", "Mensagens"),
    PaletteCategory("comunicacao", "Comunicação"),
    PaletteCategory("temporizacao", "Temporização"),
    PaletteCategory("componentes", "Componentes"),
    PaletteCategory("estrutura", "Estrutura Composta"),
    PaletteCategory("implantacao", "Implantação"),
    PaletteCategory("anotacoes", "Anotações e Geral"),
    PaletteCategory("mer", "MER – Modelo Entidade-Relacionamento"),
    PaletteCategory("der", "DER – Diagrama ER (tabelas)"),
    PaletteCategory("bpmn", "BPMN – Processos de Negócio"),
    PaletteCategory("dfd", "DFD – Fluxo de Dados"),
    PaletteCategory("ontologia", "Ontologia"),
    *CIRCUIT_CATEGORIES,
    *FLOORPLAN_CATEGORIES,
)

# --------------------------------------------------------------------------- elementos
_E = PaletteEntry
ENTRIES: tuple[PaletteEntry, ...] = (
    # ----------------------------------------------------------------- classes
    _class_entry(
        "class.class", "Classe", "Classe", "",
        _members("+ atributo: Tipo", "+ metodo(): Tipo", separator_after=0),
        keywords="class classe",
    ),
    _class_entry(
        "class.abstract", "Classe abstrata", "ClasseAbstrata", "fontStyle=3;",
        _members("# atributo: Tipo", "+ metodoAbstrato(): void", separator_after=0),
        keywords="abstract abstrata",
    ),
    _class_entry(
        "class.interface", "Interface", "«interface»<br><b>Interface</b>", "fontStyle=0;",
        _members("+ operacao(): Tipo"), start=40.0, keywords="interface",
    ),
    _class_entry(
        "class.enumeration", "Enumeração", "«enumeration»<br><b>Enumeracao</b>", "fontStyle=0;",
        _members("LITERAL_A", "LITERAL_B"), start=40.0, keywords="enum enumeration",
    ),
    _class_entry(
        "class.datatype", "Tipo de dado", "«dataType»<br><b>TipoDeDado</b>", "fontStyle=0;",
        _members("+ valor: Tipo"), start=40.0, keywords="datatype",
    ),
    _E("class.object", "Objeto (instância)", "classes", "vertex",
       "rounded=0;whiteSpace=wrap;html=1;fontStyle=4;", "objeto : Classe", 140, 40, keywords="object instancia"),
    _E("class.object_slots", "Objeto com slots", "classes", "vertex",
       "swimlane;fontStyle=4;align=center;verticalAlign=top;childLayout=stackLayout;horizontal=1;startSize=26;"
       "horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=0;marginBottom=0;html=1;",
       "objeto : Classe", 160, 0, _members("atributo = valor"), keywords="object slot"),
    # ----------------------------------------------------------------- pacotes
    _E("pkg.package", "Pacote", "pacotes", "vertex",
       "shape=folder;fontStyle=1;spacingTop=10;tabWidth=60;tabHeight=16;tabPosition=left;html=1;whiteSpace=wrap;",
       "pacote", 160, 100, keywords="package pacote"),
    _E("pkg.model", "Modelo", "pacotes", "vertex",
       "shape=folder;fontStyle=1;spacingTop=10;tabWidth=60;tabHeight=16;tabPosition=left;html=1;whiteSpace=wrap;",
       "«model»<br>Modelo", 160, 100, keywords="model"),
    _E("pkg.profile", "Perfil", "pacotes", "vertex",
       "shape=folder;fontStyle=1;spacingTop=10;tabWidth=60;tabHeight=16;tabPosition=left;html=1;whiteSpace=wrap;",
       "«profile»<br>Perfil", 160, 100, keywords="profile perfil"),
    _class_entry(
        "pkg.stereotype", "Estereótipo", "«stereotype»<br><b>Estereotipo</b>", "fontStyle=0;",
        _members("+ propriedade: Tipo"), start=40.0, category="pacotes", keywords="stereotype",
    ),
    _E("pkg.metaclass", "Metaclasse", "pacotes", "vertex",
       "html=1;whiteSpace=wrap;", "«metaclass»<br><b>Class</b>", 140, 50, keywords="metaclass"),
    # ----------------------------------------------------------------- relacionamentos
    _E("rel.association", "Associação", "relacoes", "edge", "endArrow=none;html=1;rounded=0;", "",
       keywords="association associacao"),
    _E("rel.directed", "Associação direcionada", "relacoes", "edge",
       "endArrow=open;endFill=0;endSize=12;html=1;rounded=0;", "", keywords="navigable"),
    _E("rel.aggregation", "Agregação", "relacoes", "edge",
       "endArrow=open;html=1;endSize=12;startArrow=diamondThin;startSize=14;startFill=0;rounded=0;", "",
       keywords="aggregation agregacao"),
    _E("rel.composition", "Composição", "relacoes", "edge",
       "endArrow=open;html=1;endSize=12;startArrow=diamondThin;startSize=14;startFill=1;rounded=0;", "",
       keywords="composition composicao"),
    _E("rel.generalization", "Generalização (herança)", "relacoes", "edge",
       "endArrow=block;endSize=16;endFill=0;html=1;rounded=0;", "", keywords="extends heranca"),
    _E("rel.realization", "Realização", "relacoes", "edge",
       "endArrow=block;dashed=1;endFill=0;endSize=12;html=1;rounded=0;", "", keywords="implements realizacao"),
    _E("rel.dependency", "Dependência", "relacoes", "edge",
       "endArrow=open;endSize=12;dashed=1;html=1;rounded=0;", "", keywords="dependency dependencia"),
    _E("rel.usage", "Uso «use»", "relacoes", "edge",
       "endArrow=open;endSize=12;dashed=1;html=1;rounded=0;", "«use»", keywords="usage uso"),
    _E("rel.import", "Importação «import»", "relacoes", "edge",
       "endArrow=open;endSize=12;dashed=1;html=1;rounded=0;", "«import»", keywords="import"),
    _E("rel.containment", "Contenção (aninhamento)", "relacoes", "edge",
       "endArrow=circlePlus;endFill=0;endSize=12;html=1;rounded=0;", "", keywords="nesting"),
    _E("rel.extension", "Extensão (perfil)", "relacoes", "edge",
       "endArrow=block;endFill=1;endSize=12;html=1;rounded=0;", "", keywords="extension profile"),
    _E("rel.note_link", "Ligação de nota", "relacoes", "edge",
       "endArrow=none;dashed=1;html=1;rounded=0;", "", keywords="anchor nota"),
    # ----------------------------------------------------------------- casos de uso
    _E("uc.actor", "Ator", "casos_uso", "vertex",
       "shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;outlineConnect=0;",
       "Ator", 30, 60, keywords="actor ator"),
    _E("uc.usecase", "Caso de uso", "casos_uso", "vertex", "ellipse;whiteSpace=wrap;html=1;",
       "Caso de uso", 140, 60, keywords="use case"),
    _E("uc.boundary", "Fronteira do sistema", "casos_uso", "vertex",
       "html=1;whiteSpace=wrap;verticalAlign=top;fontStyle=1;fillColor=none;", "Sistema", 260, 320,
       keywords="system boundary subject"),
    _E("uc.association", "Associação ator–caso", "casos_uso", "edge", "endArrow=none;html=1;rounded=0;", ""),
    _E("uc.include", "Inclusão «include»", "casos_uso", "edge",
       "endArrow=open;endSize=12;dashed=1;html=1;rounded=0;", "«include»", keywords="include"),
    _E("uc.extend", "Extensão «extend»", "casos_uso", "edge",
       "endArrow=open;endSize=12;dashed=1;html=1;rounded=0;", "«extend»", keywords="extend"),
    _E("uc.generalization", "Generalização", "casos_uso", "edge",
       "endArrow=block;endSize=16;endFill=0;html=1;rounded=0;", ""),
    # ----------------------------------------------------------------- atividades
    _E("act.initial", "Nó inicial", "atividades", "vertex",
       "ellipse;html=1;shape=startState;fillColor=#000000;strokeColor=#000000;", "", 30, 30, keywords="start"),
    _E("act.action", "Ação", "atividades", "vertex", "rounded=1;whiteSpace=wrap;html=1;arcSize=40;",
       "Ação", 120, 40, keywords="action acao"),
    _E("act.decision", "Decisão / junção", "atividades", "vertex", "rhombus;whiteSpace=wrap;html=1;",
       "", 40, 40, keywords="decision merge"),
    _E("act.fork", "Bifurcação / união", "atividades", "vertex",
       "html=1;points=[];perimeter=orthogonalPerimeter;fillColor=#000000;strokeColor=none;", "", 160, 6,
       keywords="fork join"),
    _E("act.final", "Nó final de atividade", "atividades", "vertex",
       "ellipse;html=1;shape=endState;fillColor=#000000;strokeColor=#000000;", "", 30, 30, keywords="end"),
    _E("act.flow_final", "Nó final de fluxo", "atividades", "vertex",
       "shape=sumEllipse;perimeter=ellipsePerimeter;whiteSpace=wrap;html=1;backgroundOutline=1;", "", 30, 30),
    _E("act.object", "Nó de objeto", "atividades", "vertex", "html=1;whiteSpace=wrap;", "objeto", 100, 40),
    _E("act.send", "Enviar sinal", "atividades", "vertex",
       "html=1;shape=mxgraph.sysml.sendSigAct;whiteSpace=wrap;align=center;", "Enviar sinal", 130, 40),
    _E("act.accept", "Aceitar evento", "atividades", "vertex",
       "html=1;shape=mxgraph.sysml.accEvent;flipH=1;whiteSpace=wrap;align=center;", "Aceitar evento", 130, 40),
    _E("act.partition", "Partição (raia)", "atividades", "vertex", "swimlane;html=1;startSize=24;",
       "Partição", 220, 360, keywords="swimlane raia"),
    _E("act.frame", "Moldura de atividade", "atividades", "vertex", FRAME_STYLE, "act Atividade", 400, 300),
    # ----------------------------------------------------------------- estados
    _E("st.initial", "Pseudoestado inicial", "estados", "vertex",
       "ellipse;html=1;shape=startState;fillColor=#000000;strokeColor=#000000;", "", 30, 30),
    _E("st.state", "Estado", "estados", "vertex", "rounded=1;whiteSpace=wrap;arcSize=40;html=1;",
       "Estado", 120, 40, keywords="state"),
    _E("st.composite", "Estado composto", "estados", "vertex",
       "swimlane;fontStyle=1;align=center;verticalAlign=top;horizontal=1;startSize=26;rounded=1;arcSize=12;html=1;",
       "Estado composto", 220, 140),
    _E("st.final", "Estado final", "estados", "vertex",
       "ellipse;html=1;shape=endState;fillColor=#000000;strokeColor=#000000;", "", 30, 30),
    _E("st.choice", "Escolha", "estados", "vertex", "rhombus;whiteSpace=wrap;html=1;", "", 30, 30),
    _E("st.junction", "Junção", "estados", "vertex",
       "ellipse;html=1;fillColor=#000000;strokeColor=#000000;", "", 14, 14),
    _E("st.history", "Histórico raso (H)", "estados", "vertex", "ellipse;html=1;", "H", 30, 30),
    _E("st.deep_history", "Histórico profundo (H*)", "estados", "vertex", "ellipse;html=1;", "H*", 30, 30),
    _E("st.entry", "Ponto de entrada", "estados", "vertex", "ellipse;html=1;", "", 14, 14),
    _E("st.exit", "Ponto de saída", "estados", "vertex",
       "shape=sumEllipse;perimeter=ellipsePerimeter;html=1;", "", 14, 14),
    _E("st.terminate", "Terminar", "estados", "vertex", "shape=umlDestroy;html=1;", "", 20, 20),
    # ----------------------------------------------------------------- fluxos
    _E("flow.control", "Fluxo de controle", "fluxos", "edge", "endArrow=open;endSize=10;html=1;rounded=0;", ""),
    _E("flow.object", "Fluxo de objeto", "fluxos", "edge", "endArrow=open;endSize=10;html=1;rounded=0;", ""),
    _E("flow.guard", "Fluxo com guarda", "fluxos", "edge", "endArrow=open;endSize=10;html=1;rounded=0;",
       "[condição]"),
    _E("flow.transition", "Transição de estado", "fluxos", "edge",
       "endArrow=open;endSize=10;html=1;rounded=0;", "evento [guarda] / ação"),
    # ----------------------------------------------------------------- sequência
    _E("seq.lifeline", "Linha de vida", "sequencia", "vertex", LIFELINE_STYLE, "objeto : Classe", 110, 320,
       keywords="lifeline"),
    _E("seq.actor", "Ator (linha de vida)", "sequencia", "vertex",
       LIFELINE_STYLE.replace("size=40;", "participant=umlActor;verticalAlign=top;spacingTop=36;"),
       "Ator", 20, 320),
    _E("seq.boundary", "Fronteira (linha de vida)", "sequencia", "vertex",
       LIFELINE_STYLE.replace("size=40;", "participant=umlBoundary;verticalAlign=top;spacingTop=36;"),
       "Tela", 50, 320),
    _E("seq.control", "Controle (linha de vida)", "sequencia", "vertex",
       LIFELINE_STYLE.replace("size=40;", "participant=umlControl;verticalAlign=top;spacingTop=36;"),
       "Controlador", 40, 320),
    _E("seq.entity", "Entidade (linha de vida)", "sequencia", "vertex",
       LIFELINE_STYLE.replace("size=40;", "participant=umlEntity;verticalAlign=top;spacingTop=36;"),
       "Entidade", 40, 320),
    _E("seq.activation", "Ativação", "sequencia", "vertex",
       "html=1;points=[];perimeter=orthogonalPerimeter;outlineConnect=0;targetShapes=umlLifeline;"
       "portConstraint=eastwest;", "", 10, 80, keywords="execution"),
    _E("seq.fragment", "Fragmento combinado", "sequencia", "vertex", FRAME_STYLE, "alt", 320, 200,
       keywords="alt loop opt par"),
    _E("seq.ref", "Uso de interação (ref)", "sequencia", "vertex", FRAME_STYLE, "ref", 240, 60),
    _E("seq.destroy", "Destruição", "sequencia", "vertex", "shape=umlDestroy;html=1;", "", 20, 20),
    _E("seq.frame", "Moldura sd", "sequencia", "vertex", FRAME_STYLE, "sd Interação", 480, 400),
    # ----------------------------------------------------------------- mensagens
    _E("msg.sync", "Mensagem síncrona", "mensagens", "edge",
       "html=1;verticalAlign=bottom;endArrow=block;endFill=1;endSize=8;rounded=0;", "mensagem()"),
    _E("msg.async", "Mensagem assíncrona", "mensagens", "edge",
       "html=1;verticalAlign=bottom;endArrow=open;endSize=8;rounded=0;", "sinal"),
    _E("msg.return", "Retorno", "mensagens", "edge",
       "html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=8;rounded=0;", "retorno"),
    _E("msg.create", "Criação «create»", "mensagens", "edge",
       "html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=8;rounded=0;", "«create»"),
    # ----------------------------------------------------------------- comunicação
    _E("com.object", "Objeto", "comunicacao", "vertex", "rounded=0;whiteSpace=wrap;html=1;fontStyle=4;",
       "objeto : Classe", 140, 40),
    _E("com.link", "Ligação", "comunicacao", "edge", "endArrow=none;html=1;rounded=0;", ""),
    _E("com.message", "Rótulo de mensagem", "comunicacao", "vertex",
       "text;html=1;align=center;verticalAlign=middle;whiteSpace=wrap;", "1: mensagem() →", 120, 20),
    # ----------------------------------------------------------------- temporização
    _E("tim.frame", "Moldura de temporização", "temporizacao", "vertex", FRAME_STYLE, "sd Temporização", 520, 240),
    _E("tim.lane", "Linha de tempo (estado)", "temporizacao", "vertex", "swimlane;horizontal=0;html=1;startSize=30;",
       "objeto", 460, 90),
    _E("tim.state", "Estado no tempo", "temporizacao", "vertex",
       "text;html=1;align=left;verticalAlign=middle;whiteSpace=wrap;", "estado", 80, 20),
    _E("tim.constraint", "Restrição de tempo", "temporizacao", "vertex",
       "text;html=1;align=center;verticalAlign=middle;whiteSpace=wrap;", "{t..t+3}", 80, 20),
    # ----------------------------------------------------------------- componentes
    _E("cmp.component", "Componente", "componentes", "vertex", "html=1;whiteSpace=wrap;verticalAlign=middle;",
       "«component»<br><b>Componente</b>", 180, 70,
       (ChildSpec("shape=module;jettyWidth=8;jettyHeight=4;", "", 153, 7, 20, 20),), keywords="component"),
    _E("cmp.provided", "Interface fornecida", "componentes", "vertex",
       "ellipse;whiteSpace=wrap;html=1;aspect=fixed;verticalLabelPosition=bottom;verticalAlign=top;",
       "Interface", 20, 20, keywords="lollipop"),
    _E("cmp.required", "Interface requerida", "componentes", "vertex",
       "shape=requiredInterface;html=1;verticalLabelPosition=bottom;verticalAlign=top;", "Interface", 10, 20,
       keywords="socket"),
    _E("cmp.port", "Porta", "componentes", "vertex", "html=1;rounded=0;", "", 16, 16),
    _E("cmp.artifact", "Artefato", "componentes", "vertex",
       "shape=note;size=14;whiteSpace=wrap;html=1;", "«artifact»<br>arquivo.jar", 130, 60),
    _E("cmp.delegate", "Conector de delegação", "componentes", "edge",
       "endArrow=open;endSize=10;html=1;rounded=0;", "«delegate»"),
    # ----------------------------------------------------------------- estrutura composta
    _E("cs.structured", "Classe estruturada", "estrutura", "vertex",
       "html=1;whiteSpace=wrap;verticalAlign=top;fontStyle=1;", "ClasseEstruturada", 260, 170),
    _E("cs.part", "Parte", "estrutura", "vertex", "html=1;whiteSpace=wrap;", "parte : Tipo", 110, 40),
    _E("cs.port", "Porta", "estrutura", "vertex", "html=1;rounded=0;", "", 16, 16),
    _E("cs.collaboration", "Colaboração", "estrutura", "vertex", "ellipse;dashed=1;whiteSpace=wrap;html=1;",
       "Colaboração", 170, 80),
    _E("cs.connector", "Conector", "estrutura", "edge", "endArrow=none;html=1;rounded=0;", ""),
    # ----------------------------------------------------------------- implantação
    _E("dep.node", "Nó", "implantacao", "vertex",
       "shape=cube;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;darkOpacity=0.05;darkOpacity2=0.1;"
       "verticalAlign=top;fontStyle=1;", "Nó", 170, 110, keywords="node"),
    _E("dep.device", "Dispositivo", "implantacao", "vertex",
       "shape=cube;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;darkOpacity=0.05;darkOpacity2=0.1;"
       "verticalAlign=top;", "«device»<br><b>Servidor</b>", 170, 110),
    _E("dep.environment", "Ambiente de execução", "implantacao", "vertex",
       "shape=cube;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;darkOpacity=0.05;darkOpacity2=0.1;"
       "verticalAlign=top;", "«executionEnvironment»<br><b>JVM</b>", 170, 110),
    _E("dep.database", "Banco de dados", "implantacao", "vertex",
       "shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;size=12;", "Banco", 70, 80),
    _E("dep.communication", "Caminho de comunicação", "implantacao", "edge", "endArrow=none;html=1;rounded=0;",
       ""),
    _E("dep.deploy", "Implantação «deploy»", "implantacao", "edge",
       "endArrow=open;endSize=12;dashed=1;html=1;rounded=0;", "«deploy»"),
    _E("dep.manifest", "Manifestação «manifest»", "implantacao", "edge",
       "endArrow=open;endSize=12;dashed=1;html=1;rounded=0;", "«manifest»"),
    # ----------------------------------------------------------------- anotações
    _E("gen.note", "Nota", "anotacoes", "vertex",
       "shape=note;size=15;whiteSpace=wrap;html=1;align=left;spacingLeft=6;verticalAlign=top;", "Nota", 150, 70),
    _E("gen.text", "Texto", "anotacoes", "vertex",
       "text;html=1;align=center;verticalAlign=middle;whiteSpace=wrap;", "Texto", 100, 30),
    _E("gen.constraint", "Restrição", "anotacoes", "vertex",
       "text;html=1;align=center;verticalAlign=middle;whiteSpace=wrap;", "{restrição}", 100, 30),
    _E("gen.frame", "Moldura", "anotacoes", "vertex", FRAME_STYLE, "diagrama", 400, 300),
    _E("gen.rectangle", "Retângulo", "anotacoes", "vertex", "rounded=0;whiteSpace=wrap;html=1;", "", 120, 60),
    _E("gen.rounded", "Retângulo arredondado", "anotacoes", "vertex", "rounded=1;whiteSpace=wrap;html=1;", "",
       120, 60),
    _E("gen.ellipse", "Elipse", "anotacoes", "vertex", "ellipse;whiteSpace=wrap;html=1;", "", 120, 80),
    _E("gen.line", "Ligação simples", "anotacoes", "edge", "endArrow=classic;html=1;rounded=0;", ""),
    # ----------------------------------------------------------------- MER (notação de Chen)
    _E("mer.entity", "Entidade", "mer", "vertex", "whiteSpace=wrap;html=1;align=center;", "Entidade", 120, 50,
       keywords="entity entidade"),
    _E("mer.weak_entity", "Entidade fraca", "mer", "vertex",
       "shape=ext;margin=3;double=1;whiteSpace=wrap;html=1;align=center;", "Entidade fraca", 120, 50,
       keywords="weak fraca"),
    _E("mer.relationship", "Relacionamento", "mer", "vertex",
       "shape=rhombus;perimeter=rhombusPerimeter;whiteSpace=wrap;html=1;align=center;", "Relaciona", 120, 70,
       keywords="relationship relacionamento"),
    _E("mer.identifying", "Relacionamento identificador", "mer", "vertex",
       "shape=rhombus;double=1;perimeter=rhombusPerimeter;whiteSpace=wrap;html=1;align=center;", "Possui", 120, 70,
       keywords="identifying fraco"),
    _E("mer.associative", "Entidade associativa", "mer", "vertex",
       "whiteSpace=wrap;html=1;align=center;", "", 140, 80,
       (ChildSpec("shape=rhombus;perimeter=rhombusPerimeter;whiteSpace=wrap;html=1;align=center;", "Associa",
                  10, 10, 120, 60),), keywords="agregacao associativa"),
    _E("mer.attribute", "Atributo", "mer", "vertex", "ellipse;whiteSpace=wrap;html=1;align=center;", "atributo",
       100, 40, keywords="attribute atributo"),
    _E("mer.key", "Atributo chave", "mer", "vertex", "ellipse;whiteSpace=wrap;html=1;align=center;fontStyle=4;",
       "id", 100, 40, keywords="key chave identificador"),
    _E("mer.partial_key", "Chave parcial", "mer", "vertex",
       "ellipse;whiteSpace=wrap;html=1;align=center;fontStyle=4;dashed=1;", "chave parcial", 110, 40),
    _E("mer.multivalued", "Atributo multivalorado", "mer", "vertex",
       "ellipse;shape=doubleEllipse;margin=3;whiteSpace=wrap;html=1;align=center;", "telefones", 110, 44,
       keywords="multivalued multivalorado"),
    _E("mer.derived", "Atributo derivado", "mer", "vertex",
       "ellipse;whiteSpace=wrap;html=1;align=center;dashed=1;", "idade", 100, 40, keywords="derived derivado"),
    _E("mer.isa", "Especialização (é um)", "mer", "vertex",
       "triangle;whiteSpace=wrap;html=1;direction=south;align=center;verticalAlign=top;spacingTop=2;", "é um",
       80, 50, keywords="isa generalizacao especializacao"),
    _E("mer.link", "Ligação", "mer", "edge", "endArrow=none;html=1;rounded=0;", "", keywords="link"),
    _E("mer.link_1", "Ligação com cardinalidade 1", "mer", "edge", "endArrow=none;html=1;rounded=0;", "1"),
    _E("mer.link_n", "Ligação com cardinalidade N", "mer", "edge", "endArrow=none;html=1;rounded=0;", "N"),
    _E("mer.total", "Participação total (linha dupla)", "mer", "edge",
       "shape=link;html=1;rounded=0;width=3;", "", keywords="total dupla"),
    # ----------------------------------------------------------------- DER (pé de galinha)
    _class_entry(
        "der.table", "Tabela", "tabela", "fontStyle=1;fontSize=13;",
        (ChildSpec(MEMBER_STYLE, "PK  id: INTEGER"),
         ChildSpec(SEPARATOR_STYLE, "", height=SEPARATOR_HEIGHT),
         ChildSpec(MEMBER_STYLE, "nome: VARCHAR(100)"),
         ChildSpec(MEMBER_STYLE, "FK  outra_id: INTEGER")),
        start=30.0, category="der", keywords="table tabela entidade",
    ),
    _class_entry(
        "der.join_table", "Tabela associativa", "tabela_associativa", "fontStyle=1;fontSize=13;dashed=0;",
        (ChildSpec(MEMBER_STYLE, "PK,FK  a_id: INTEGER"), ChildSpec(MEMBER_STYLE, "PK,FK  b_id: INTEGER")),
        start=30.0, category="der", keywords="join associativa n:n",
    ),
    _class_entry(
        "der.view", "Visão (view)", "«view»<br><b>vw_consulta</b>", "fontStyle=0;dashed=1;",
        (ChildSpec(MEMBER_STYLE, "coluna: TIPO"),), start=40.0, category="der", keywords="view visao",
    ),
    _E("der.one_one", "Um para um (1:1)", "der", "edge",
       "edgeStyle=entityRelationEdgeStyle;html=1;endArrow=ERmandOne;startArrow=ERmandOne;endSize=10;startSize=10;",
       "", keywords="1:1"),
    _E("der.one_many", "Um para muitos (1:N)", "der", "edge",
       "edgeStyle=entityRelationEdgeStyle;html=1;endArrow=ERmany;startArrow=ERmandOne;endSize=10;startSize=10;",
       "", keywords="1:n"),
    _E("der.one_onemany", "Um para um-ou-muitos (1:1..N)", "der", "edge",
       "edgeStyle=entityRelationEdgeStyle;html=1;endArrow=ERoneToMany;startArrow=ERmandOne;endSize=10;startSize=10;",
       "", keywords="1:1..n"),
    _E("der.zero_many", "Um para zero-ou-muitos (1:0..N)", "der", "edge",
       "edgeStyle=entityRelationEdgeStyle;html=1;endArrow=ERzeroToMany;startArrow=ERmandOne;endSize=10;startSize=10;",
       "", keywords="0..n opcional"),
    _E("der.zero_one", "Um para zero-ou-um (1:0..1)", "der", "edge",
       "edgeStyle=entityRelationEdgeStyle;html=1;endArrow=ERzeroToOne;startArrow=ERmandOne;endSize=10;startSize=10;",
       "", keywords="0..1 opcional"),
    _E("der.many_many", "Muitos para muitos (N:N)", "der", "edge",
       "edgeStyle=entityRelationEdgeStyle;html=1;endArrow=ERmany;startArrow=ERmany;endSize=10;startSize=10;",
       "", keywords="n:n"),
    # ----------------------------------------------------------------- BPMN 2.0
    _E("bpmn.start", "Evento de início", "bpmn", "vertex", BPMN_EVENT + "outline=standard;symbol=general;", "Início",
       40, 40, keywords="start inicio"),
    _E("bpmn.start_message", "Início por mensagem", "bpmn", "vertex", BPMN_EVENT + "outline=standard;symbol=message;",
       "", 40, 40),
    _E("bpmn.start_timer", "Início por tempo", "bpmn", "vertex", BPMN_EVENT + "outline=standard;symbol=timer;", "",
       40, 40, keywords="timer temporizador"),
    _E("bpmn.intermediate", "Evento intermediário", "bpmn", "vertex", BPMN_EVENT + "outline=catching;symbol=general;",
       "", 40, 40),
    _E("bpmn.int_message", "Intermediário – mensagem", "bpmn", "vertex",
       BPMN_EVENT + "outline=catching;symbol=message;", "", 40, 40),
    _E("bpmn.int_timer", "Intermediário – tempo", "bpmn", "vertex", BPMN_EVENT + "outline=catching;symbol=timer;", "",
       40, 40),
    _E("bpmn.boundary_error", "Evento de borda – erro", "bpmn", "vertex",
       BPMN_EVENT + "outline=boundInt;symbol=error;", "", 30, 30, keywords="boundary erro"),
    _E("bpmn.end", "Evento de fim", "bpmn", "vertex", BPMN_EVENT + "outline=end;symbol=general;", "Fim", 40, 40,
       keywords="end fim"),
    _E("bpmn.end_message", "Fim com mensagem", "bpmn", "vertex", BPMN_EVENT + "outline=end;symbol=message;", "",
       40, 40),
    _E("bpmn.end_terminate", "Fim terminante", "bpmn", "vertex", BPMN_EVENT + "outline=end;symbol=terminate;", "",
       40, 40, keywords="terminate"),
    _E("bpmn.end_error", "Fim com erro", "bpmn", "vertex", BPMN_EVENT + "outline=end;symbol=error;", "", 40, 40),
    _E("bpmn.task", "Tarefa", "bpmn", "vertex", BPMN_TASK + "taskMarker=abstract;", "Tarefa", 120, 80,
       keywords="task tarefa atividade"),
    _E("bpmn.user_task", "Tarefa de usuário", "bpmn", "vertex", BPMN_TASK + "taskMarker=user;", "Tarefa de usuário",
       120, 80, keywords="user"),
    _E("bpmn.service_task", "Tarefa de serviço", "bpmn", "vertex", BPMN_TASK + "taskMarker=service;",
       "Tarefa de serviço", 120, 80, keywords="service"),
    _E("bpmn.send_task", "Tarefa de envio", "bpmn", "vertex", BPMN_TASK + "taskMarker=send;", "Enviar", 120, 80),
    _E("bpmn.receive_task", "Tarefa de recebimento", "bpmn", "vertex", BPMN_TASK + "taskMarker=receive;", "Receber",
       120, 80),
    _E("bpmn.script_task", "Tarefa de script", "bpmn", "vertex", BPMN_TASK + "taskMarker=script;", "Script", 120, 80),
    _E("bpmn.manual_task", "Tarefa manual", "bpmn", "vertex", BPMN_TASK + "taskMarker=manual;", "Tarefa manual",
       120, 80),
    _E("bpmn.rule_task", "Regra de negócio", "bpmn", "vertex", BPMN_TASK + "taskMarker=businessRule;",
       "Regra de negócio", 120, 80),
    _E("bpmn.subprocess", "Subprocesso", "bpmn", "vertex", BPMN_TASK + "taskMarker=abstract;isLoopSub=1;",
       "Subprocesso", 120, 80, keywords="subprocess"),
    _E("bpmn.call", "Atividade de chamada", "bpmn", "vertex", BPMN_TASK + "taskMarker=abstract;strokeWidth=3;",
       "Chamada", 120, 80, keywords="call activity"),
    _E("bpmn.gw_exclusive", "Gateway exclusivo (XOR)", "bpmn", "vertex", BPMN_GATEWAY + "gwType=exclusive;", "",
       50, 50, keywords="gateway xor exclusivo"),
    _E("bpmn.gw_parallel", "Gateway paralelo (AND)", "bpmn", "vertex", BPMN_GATEWAY + "gwType=parallel;", "",
       50, 50, keywords="gateway and paralelo"),
    _E("bpmn.gw_inclusive", "Gateway inclusivo (OR)", "bpmn", "vertex", BPMN_GATEWAY + "gwType=inclusive;", "",
       50, 50, keywords="gateway or inclusivo"),
    _E("bpmn.gw_event", "Gateway baseado em evento", "bpmn", "vertex", BPMN_GATEWAY + "gwType=eventBased;", "",
       50, 50, keywords="gateway evento"),
    _E("bpmn.gw_complex", "Gateway complexo", "bpmn", "vertex", BPMN_GATEWAY + "gwType=complex;", "", 50, 50),
    _E("bpmn.data_object", "Objeto de dados", "bpmn", "vertex",
       "shape=mxgraph.bpmn.data;labelPosition=center;verticalLabelPosition=bottom;align=center;verticalAlign=top;"
       "size=15;html=1;whiteSpace=wrap;", "Documento", 40, 55, keywords="data object documento"),
    _E("bpmn.data_store", "Depósito de dados", "bpmn", "vertex",
       "shape=datastore;html=1;labelPosition=center;verticalLabelPosition=bottom;align=center;verticalAlign=top;",
       "Banco", 60, 60, keywords="data store banco"),
    _E("bpmn.pool", "Piscina (pool)", "bpmn", "vertex", "swimlane;html=1;horizontal=0;startSize=24;",
       "Participante", 640, 200, keywords="pool piscina participante"),
    _E("bpmn.lane", "Raia (lane)", "bpmn", "vertex", "swimlane;html=1;horizontal=0;startSize=24;swimlaneLine=1;",
       "Raia", 616, 120, keywords="lane raia"),
    _E("bpmn.annotation", "Anotação de texto", "bpmn", "vertex",
       "html=1;shape=partialRectangle;right=0;top=1;bottom=1;left=1;fillColor=none;whiteSpace=wrap;align=left;"
       "spacingLeft=6;", "Anotação", 120, 50, keywords="annotation"),
    _E("bpmn.group", "Grupo", "bpmn", "vertex",
       "rounded=1;arcSize=6;dashed=1;dashPattern=8 3 1 3;fillColor=none;html=1;verticalAlign=top;", "Grupo",
       240, 160, keywords="group"),
    _E("bpmn.sequence", "Fluxo de sequência", "bpmn", "edge",
       "endArrow=block;endFill=1;endSize=8;html=1;rounded=0;edgeStyle=orthogonalEdgeStyle;", "",
       keywords="sequence flow"),
    _E("bpmn.conditional", "Fluxo condicional", "bpmn", "edge",
       "startArrow=diamondThin;startFill=0;startSize=14;endArrow=block;endFill=1;endSize=8;html=1;rounded=0;",
       "[condição]"),
    _E("bpmn.default", "Fluxo padrão", "bpmn", "edge",
       "startArrow=dash;startSize=8;endArrow=block;endFill=1;endSize=8;html=1;rounded=0;", "", keywords="default"),
    _E("bpmn.message", "Fluxo de mensagem", "bpmn", "edge",
       "dashed=1;dashPattern=8 4;startArrow=oval;startFill=0;startSize=8;endArrow=block;endFill=0;endSize=8;"
       "html=1;rounded=0;", "", keywords="message flow"),
    _E("bpmn.association", "Associação", "bpmn", "edge", "dashed=1;dashPattern=1 4;endArrow=none;html=1;rounded=0;",
       ""),
    _E("bpmn.data_association", "Associação de dados", "bpmn", "edge",
       "dashed=1;dashPattern=1 4;endArrow=open;endSize=8;html=1;rounded=0;", ""),
    # ----------------------------------------------------------------- DFD
    _E("dfd.process", "Processo (Yourdon)", "dfd", "vertex", "ellipse;whiteSpace=wrap;html=1;aspect=fixed;",
       "<b>1.0</b><br>Processo", 100, 100, keywords="processo bolha yourdon demarco"),
    _E("dfd.process_gs", "Processo (Gane-Sarson)", "dfd", "vertex",
       "swimlane;fontStyle=1;startSize=24;rounded=1;arcSize=14;html=1;whiteSpace=wrap;swimlaneFillColor=#FFFFFF;",
       "1.0", 120, 90, (ChildSpec("text;html=1;align=center;verticalAlign=middle;whiteSpace=wrap;", "Processo",
                                  0, 24, 120, 66),), keywords="processo gane sarson"),
    _E("dfd.entity", "Entidade externa", "dfd", "vertex", "whiteSpace=wrap;html=1;fontStyle=1;strokeWidth=2;",
       "Entidade externa", 120, 60, keywords="external entidade externa terminador"),
    _E("dfd.store", "Depósito de dados (Yourdon)", "dfd", "vertex",
       "shape=partialRectangle;whiteSpace=wrap;html=1;left=0;right=0;fillColor=none;", "Depósito", 120, 40,
       keywords="store deposito arquivo"),
    _E("dfd.store_gs", "Depósito de dados (Gane-Sarson)", "dfd", "vertex",
       "shape=partialRectangle;whiteSpace=wrap;html=1;right=0;align=left;spacingLeft=36;", "Depósito", 150, 36,
       (ChildSpec("shape=partialRectangle;whiteSpace=wrap;html=1;top=0;bottom=0;left=0;fillColor=none;", "D1",
                  0, 0, 30, 36),), keywords="store gane sarson"),
    _E("dfd.boundary", "Fronteira do sistema", "dfd", "vertex",
       "rounded=1;arcSize=4;dashed=1;fillColor=none;html=1;verticalAlign=top;fontStyle=1;", "Sistema", 360, 260),
    _E("dfd.flow", "Fluxo de dados", "dfd", "edge", "endArrow=classic;html=1;rounded=0;", "dados",
       keywords="data flow fluxo"),
    _E("dfd.flow_both", "Fluxo bidirecional", "dfd", "edge",
       "startArrow=classic;endArrow=classic;html=1;rounded=0;", "dados"),
    # ----------------------------------------------------------------- Ontologia
    _E("ont.class", "Classe (conceito)", "ontologia", "vertex",
       "rounded=1;whiteSpace=wrap;html=1;arcSize=50;fillColor=#FFF2CC;strokeColor=#D6B656;", "Conceito", 130, 44,
       keywords="owl class conceito"),
    _E("ont.individual", "Indivíduo (instância)", "ontologia", "vertex",
       "ellipse;whiteSpace=wrap;html=1;fillColor=#E1D5E7;strokeColor=#9673A6;", "indivíduo", 120, 50,
       keywords="individual instancia"),
    _E("ont.literal", "Literal", "ontologia", "vertex",
       "rounded=0;whiteSpace=wrap;html=1;fillColor=#D5E8D4;strokeColor=#82B366;", "\"valor\"^^xsd:string",
       140, 36, keywords="literal valor"),
    _E("ont.datatype", "Tipo de dado", "ontologia", "vertex",
       "rounded=0;whiteSpace=wrap;html=1;dashed=1;fillColor=#F5F5F5;strokeColor=#666666;", "xsd:string", 110, 36,
       keywords="datatype xsd"),
    _E("ont.object_property", "Propriedade de objeto", "ontologia", "vertex",
       "rounded=1;whiteSpace=wrap;html=1;arcSize=50;fillColor=#DAE8FC;strokeColor=#6C8EBF;", "temParte", 120, 36,
       keywords="object property"),
    _E("ont.data_property", "Propriedade de dado", "ontologia", "vertex",
       "rounded=1;whiteSpace=wrap;html=1;arcSize=50;fillColor=#D5E8D4;strokeColor=#82B366;", "temNome", 120, 36,
       keywords="data property"),
    _E("ont.namespace", "Ontologia / namespace", "ontologia", "vertex",
       "shape=folder;fontStyle=1;spacingTop=10;tabWidth=80;tabHeight=16;tabPosition=left;html=1;whiteSpace=wrap;"
       "verticalAlign=top;", "ex: http://exemplo.org/onto#", 360, 260, keywords="namespace prefixo"),
    _E("ont.subclass", "Subclasse de (subClassOf)", "ontologia", "edge",
       "endArrow=block;endFill=0;endSize=12;html=1;rounded=0;", "subClassOf", keywords="rdfs subclassof"),
    _E("ont.type", "Instância de (rdf:type)", "ontologia", "edge",
       "endArrow=open;endSize=10;dashed=1;html=1;rounded=0;", "rdf:type", keywords="type instanceof"),
    _E("ont.relation", "Relação (propriedade)", "ontologia", "edge",
       "endArrow=classic;html=1;rounded=0;", "temParte", keywords="relation propriedade"),
    _E("ont.equivalent", "Equivalente a", "ontologia", "edge",
       "startArrow=classic;endArrow=classic;dashed=1;html=1;rounded=0;", "≡ equivalentClass"),
    _E("ont.disjoint", "Disjunto de", "ontologia", "edge", "endArrow=none;dashed=1;html=1;rounded=0;",
       "disjointWith"),
    _E("ont.domain_range", "Domínio / imagem", "ontologia", "edge",
       "endArrow=open;endSize=10;dashed=1;dashPattern=1 4;html=1;rounded=0;", "domain"),
    *CIRCUIT_ENTRIES,
    *FLOORPLAN_ENTRIES,
)

DIAGRAM_TYPES: tuple[DiagramType, ...] = (
    DiagramType("class", "Diagrama de Classes", "Estrutura", ("classes", "relacoes", "anotacoes"),
                "Classes, interfaces e seus relacionamentos."),
    DiagramType("object", "Diagrama de Objetos", "Estrutura", ("classes", "relacoes", "anotacoes"),
                "Instâncias e ligações em um momento do sistema."),
    DiagramType("package", "Diagrama de Pacotes", "Estrutura", ("pacotes", "relacoes", "anotacoes"),
                "Organização do modelo em pacotes e dependências."),
    DiagramType("component", "Diagrama de Componentes", "Estrutura", ("componentes", "relacoes", "anotacoes"),
                "Componentes, interfaces fornecidas e requeridas."),
    DiagramType("composite", "Diagrama de Estrutura Composta", "Estrutura", ("estrutura", "relacoes", "anotacoes"),
                "Partes internas, portas e conectores."),
    DiagramType("deployment", "Diagrama de Implantação", "Estrutura",
                ("implantacao", "componentes", "relacoes", "anotacoes"), "Nós, artefatos e comunicação."),
    DiagramType("profile", "Diagrama de Perfil", "Estrutura", ("pacotes", "classes", "relacoes", "anotacoes"),
                "Estereótipos e extensões de metaclasses."),
    DiagramType("usecase", "Diagrama de Casos de Uso", "Comportamento", ("casos_uso", "anotacoes"),
                "Atores, casos de uso e fronteira do sistema."),
    DiagramType("activity", "Diagrama de Atividades", "Comportamento", ("atividades", "fluxos", "anotacoes"),
                "Ações, decisões, paralelismo e raias."),
    DiagramType("state", "Diagrama de Máquina de Estados", "Comportamento", ("estados", "fluxos", "anotacoes"),
                "Estados, transições e pseudoestados."),
    DiagramType("sequence", "Diagrama de Sequência", "Interação", ("sequencia", "mensagens", "anotacoes"),
                "Linhas de vida e troca de mensagens no tempo."),
    DiagramType("communication", "Diagrama de Comunicação", "Interação", ("comunicacao", "anotacoes"),
                "Objetos e mensagens numeradas."),
    DiagramType("timing", "Diagrama de Temporização", "Interação", ("temporizacao", "anotacoes"),
                "Mudanças de estado ao longo do tempo."),
    DiagramType("interaction_overview", "Diagrama de Visão Geral de Interação", "Interação",
                ("atividades", "sequencia", "fluxos", "anotacoes"), "Fluxo de controle entre interações."),
    DiagramType("mer", "MER – Modelo Entidade-Relacionamento", "Dados",
                ("mer", "anotacoes"), "Modelo conceitual na notação de Chen: entidades, relacionamentos e atributos."),
    DiagramType("der", "DER – Diagrama Entidade-Relacionamento", "Dados",
                ("der", "anotacoes"), "Modelo lógico/físico: tabelas, chaves e cardinalidades (pé de galinha)."),
    DiagramType("dfd", "DFD – Diagrama de Fluxo de Dados", "Dados",
                ("dfd", "anotacoes"), "Processos, entidades externas, depósitos e fluxos de dados."),
    DiagramType("bpmn", "BPMN – Processo de Negócio", "Processos",
                ("bpmn", "anotacoes"), "Eventos, tarefas, gateways, piscinas e raias (BPMN 2.0)."),
    DiagramType("ontology", "Ontologia", "Conhecimento",
                ("ontologia", "anotacoes"), "Conceitos, indivíduos, propriedades e relações (estilo OWL/RDF)."),
    *CIRCUIT_DIAGRAMS,
    *FLOORPLAN_DIAGRAMS,
)
UML_GROUPS = frozenset({"Estrutura", "Comportamento", "Interação"})


class UmlCatalog:
    """Consulta e instancia elementos da paleta: os pacotes do app e os importados."""

    def __init__(self, entries: tuple[PaletteEntry, ...] = ENTRIES) -> None:
        self._entries = {e.key: e for e in entries}
        self._packages: dict[str, PalettePackage] = {}
        self._symbols: dict[str, str] | None = None

    # ------------------------------------------------------------------ pacotes importados
    def has_package(self, package_id: str) -> bool:
        return package_id in self._packages

    def install(self, package: PalettePackage) -> None:
        """Adiciona o pacote; se já houver um com o mesmo id, substitui."""
        previous = self._packages.get(package.id)
        for entry in previous.entries if previous else ():
            self._entries.pop(entry.key, None)
        self._packages[package.id] = package
        self._entries.update((e.key, e) for e in package.entries)
        self._symbols = None

    # ------------------------------------------------------------------ consulta
    def categories(self) -> tuple[PaletteCategory, ...]:
        return (*CATEGORIES, *(c for p in self._packages.values() for c in p.categories))

    def diagram_types(self) -> tuple[DiagramType, ...]:
        imported = sorted((p.diagram for p in self._packages.values()), key=lambda d: d.group)  # grupos juntos
        return (*DIAGRAM_TYPES, *imported)

    def diagram_type(self, key: str) -> DiagramType:
        for diagram_type in self.diagram_types():
            if diagram_type.key == key:
                return diagram_type
        raise PaletteEntryNotFoundError(key)

    def entries(self, category: str | None = None) -> list[PaletteEntry]:
        return [e for e in self._entries.values() if category is None or e.category == category]

    def get(self, key: str) -> PaletteEntry:
        try:
            return self._entries[key]
        except KeyError as exc:
            raise PaletteEntryNotFoundError(key) from exc

    def shape_name(self, style: Style) -> str:
        """Nome legível da forma: o título da paleta para os símbolos de circuito (stencils)."""
        if not is_stencil(style.shape):
            return style.shape
        if self._symbols is None:
            self._symbols = {}
            for entry in self._entries.values():
                self._symbols.setdefault(Style.parse(entry.style).shape, entry.title)
        return self._symbols.get(style.shape, "símbolo personalizado")

    def search(self, text: str) -> list[PaletteEntry]:
        needle = text.strip().lower()
        if not needle:
            return self.entries()
        return [
            e for e in self._entries.values()
            if needle in e.title.lower() or needle in e.keywords.lower() or needle in e.key
        ]

    # ------------------------------------------------------------------ instanciação
    def instantiate(
        self, key: str, page: DiagramPage, x: float, y: float, parent_id: str | None = None
    ) -> list[Cell]:
        """Cria (e adiciona à página) um vértice da paleta na posição dada."""
        entry = self.get(key)
        if entry.is_edge:
            raise PaletteEntryNotFoundError(f"{key} (é uma ligação)")
        parent = parent_id or page.default_layer_id()
        main = Cell(
            id=page.new_id(),
            parent_id=parent,
            value=entry.value,
            style=Style.parse(entry.style),
            vertex=True,
            geometry=Geometry(x, y, entry.width, entry.height),
        )
        page.add(main)
        created = [main]
        for spec in entry.children:
            child = Cell(
                id=page.new_id(),
                parent_id=main.id,
                value=spec.value,
                style=Style.parse(spec.style),
                vertex=True,
                geometry=Geometry(spec.x, spec.y, spec.width or entry.width, spec.height),
            )
            page.add(child)
            created.append(child)
        if is_stack_container(main):
            apply_stack_layout(page, main.id)
        return created

    def create_edge(
        self,
        key: str,
        page: DiagramPage,
        source_id: str | None,
        target_id: str | None,
        parent_id: str | None = None,
    ) -> Cell:
        """Cria (e adiciona à página) uma ligação da paleta entre dois elementos."""
        entry = self.get(key)
        if not entry.is_edge:
            raise PaletteEntryNotFoundError(f"{key} (não é uma ligação)")
        edge = Cell(
            id=page.new_id(),
            parent_id=parent_id or page.default_layer_id(),
            value=entry.value,
            style=Style.parse(entry.style),
            edge=True,
            source_id=source_id,
            target_id=target_id,
            geometry=Geometry(width=50, height=50, relative=True),
        )
        page.add(edge)
        return edge

    @staticmethod
    def add_member(page: DiagramPage, container_id: str, text: str, *, operation: bool) -> Cell:
        """Adiciona um atributo (antes do separador) ou método (no fim) a uma classe."""
        container = page.get(container_id)
        if not is_stack_container(container):
            raise PaletteEntryNotFoundError("O elemento selecionado não é uma classe.")
        width = container.geometry.width if container.geometry else 160.0
        row = Cell(
            id=page.new_id(),
            parent_id=container_id,
            value=text,
            style=Style.parse(MEMBER_STYLE),
            vertex=True,
            geometry=Geometry(0, 0, width, MEMBER_HEIGHT),
        )
        children = page.children_of(container_id)
        index: int | None = None
        if not operation:
            separators = [c for c in children if c.style.shape == "line"]
            if separators:
                index = page.index_of(separators[0].id)
        if index is None and children:
            index = page.index_of(children[-1].id) + 1
        page.add(row, index)
        apply_stack_layout(page, container_id)
        return row
