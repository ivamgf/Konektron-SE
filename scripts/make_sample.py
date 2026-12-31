"""Gera os diagramas de exemplo (usa o próprio catálogo UML e o codec do app).

Uso:  python scripts/make_sample.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from konektron.domain.model import DiagramDocument, DiagramPage, Point  # noqa: E402
from konektron.domain.uml_catalog import MEMBER_STYLE, UmlCatalog  # noqa: E402
from konektron.domain.layout import apply_stack_layout  # noqa: E402
from konektron.domain.style import Style  # noqa: E402
from konektron.infrastructure.drawio_codec import DrawioCodec  # noqa: E402

catalog = UmlCatalog()


def klass(page: DiagramPage, name: str, x: float, y: float, attrs: list[str], ops: list[str],
          key: str = "class.class") -> str:
    cells = catalog.instantiate(key, page, x, y)
    main = cells[0]
    if key == "class.interface":
        main.label = f"«interface»<br><b>{name}</b>"
    else:
        main.label = name
    rows = [c for c in cells[1:] if c.style.shape == "text"]
    for row in rows:
        page.remove([row.id])
    for text in attrs:
        catalog.add_member(page, main.id, text, operation=False)
    for text in ops:
        catalog.add_member(page, main.id, text, operation=True)
    apply_stack_layout(page, main.id)
    return main.id


def class_page() -> DiagramPage:
    page = DiagramPage.blank("Classes – Loja")
    cliente = klass(page, "Cliente", 40, 60, ["- id: Long", "- nome: String", "- email: String"],
                    ["+ fazerPedido(): Pedido"])
    endereco = klass(page, "Endereco", 40, 330, ["- rua: String", "- cidade: String", "- cep: String"], [])
    pedido = klass(page, "Pedido", 330, 60, ["- numero: Long", "- data: LocalDate", "- status: StatusPedido"],
                   ["+ total(): BigDecimal", "+ pagar(p: Pagamento): void"])
    item = klass(page, "ItemPedido", 330, 340, ["- quantidade: int", "- precoUnitario: BigDecimal"],
                 ["+ subtotal(): BigDecimal"])
    produto = klass(page, "Produto", 640, 340, ["- sku: String", "- nome: String", "- preco: BigDecimal"], [])
    categoria = klass(page, "Categoria", 640, 560, ["- nome: String"], [])
    pagamento = klass(page, "Pagamento", 640, 40, [], ["+ autorizar(valor: BigDecimal): boolean"],
                      key="class.interface")
    cartao = klass(page, "PagamentoCartao", 560, 190, ["- bandeira: String"], [])
    pix = klass(page, "PagamentoPix", 780, 190, ["- chave: String"], [])
    status = catalog.instantiate("class.enumeration", page, 40, 520)[0]
    status.label = "«enumeration»<br><b>StatusPedido</b>"
    for row in page.children_of(status.id):
        page.remove([row.id])
    for literal in ("ABERTO", "PAGO", "ENVIADO", "CANCELADO"):
        catalog.add_member(page, status.id, literal, operation=False)
    estoque = klass(page, "Estoque", 900, 560, ["- quantidade: int"], ["+ baixar(qtd: int): void"])

    def link(key: str, a: str, b: str, label: str = "") -> None:
        edge = catalog.create_edge(key, page, a, b)
        if label:
            edge.label = label

    link("rel.directed", cliente, pedido, "faz ▸")
    link("rel.composition", cliente, endereco, "1..*")
    link("rel.composition", pedido, item, "itens")
    link("rel.directed", item, produto)
    link("rel.aggregation", categoria, produto)
    link("rel.directed", pedido, pagamento, "paga com")
    link("rel.realization", cartao, pagamento)
    link("rel.realization", pix, pagamento)
    link("rel.dependency", pedido, status.id)
    link("rel.association", produto, estoque, "controla")

    note = catalog.instantiate("gen.note", page, 900, 360)[0]
    note.label = "Clique em <b>Pedido</b> para ver<br>o fluxo de objetos conectados."
    note.geometry.width, note.geometry.height = 200, 70  # type: ignore[union-attr]
    return page


def usecase_page() -> DiagramPage:
    page = DiagramPage.blank("Casos de Uso – Loja")
    boundary = catalog.instantiate("uc.boundary", page, 200, 30)[0]
    boundary.label = "Loja Virtual"
    boundary.geometry.width, boundary.geometry.height = 420, 460  # type: ignore[union-attr]
    cliente = catalog.instantiate("uc.actor", page, 70, 170)[0]
    cliente.label = "Cliente"
    admin = catalog.instantiate("uc.actor", page, 720, 170)[0]
    admin.label = "Administrador"
    gateway = catalog.instantiate("uc.actor", page, 720, 360)[0]
    gateway.label = "Gateway de Pagamento"
    names = ["Buscar produto", "Fazer pedido", "Pagar pedido", "Autenticar", "Cadastrar produto", "Emitir nota"]
    pos = [(250, 70), (250, 170), (250, 280), (450, 120), (450, 230), (450, 380)]
    ids = {}
    for name, (x, y) in zip(names, pos):
        cell = catalog.instantiate("uc.usecase", page, x, y)[0]
        cell.label = name
        ids[name] = cell.id
    catalog.create_edge("uc.association", page, cliente.id, ids["Buscar produto"])
    catalog.create_edge("uc.association", page, cliente.id, ids["Fazer pedido"])
    catalog.create_edge("uc.include", page, ids["Fazer pedido"], ids["Autenticar"])
    catalog.create_edge("uc.extend", page, ids["Pagar pedido"], ids["Fazer pedido"])
    catalog.create_edge("uc.association", page, ids["Pagar pedido"], gateway.id)
    catalog.create_edge("uc.association", page, admin.id, ids["Cadastrar produto"])
    catalog.create_edge("uc.include", page, ids["Cadastrar produto"], ids["Autenticar"])
    catalog.create_edge("uc.association", page, ids["Emitir nota"], gateway.id)
    return page


def activity_page() -> DiagramPage:
    page = DiagramPage.blank("Atividades – Checkout")

    def node(key: str, x: float, y: float, text: str = "") -> str:
        cell = catalog.instantiate(key, page, x, y)[0]
        if text:
            cell.label = text
        return cell.id

    start = node("act.initial", 245, 20)
    carrinho = node("act.action", 200, 90, "Revisar carrinho")
    decisao = node("act.decision", 240, 170)
    login = node("act.action", 40, 250, "Fazer login")
    fork = node("act.fork", 180, 330)
    pagar = node("act.action", 110, 380, "Processar pagamento")
    reservar = node("act.action", 300, 380, "Reservar estoque")
    join = node("act.fork", 180, 470)
    confirmar = node("act.action", 200, 520, "Confirmar pedido")
    fim = node("act.final", 245, 610)
    edges = [(start, carrinho, ""), (carrinho, decisao, ""), (decisao, login, "[não autenticado]"),
             (decisao, fork, "[autenticado]"), (login, fork, ""), (fork, pagar, ""), (fork, reservar, ""),
             (pagar, join, ""), (reservar, join, ""), (join, confirmar, ""), (confirmar, fim, "")]
    for a, b, label in edges:
        edge = catalog.create_edge("flow.control", page, a, b)
        edge.label = label
    return page


def sequence_page() -> DiagramPage:
    page = DiagramPage.blank("Sequência – Pagamento")
    names = [("seq.actor", "Cliente", 60), ("seq.lifeline", ":Tela", 200), ("seq.lifeline", ":PedidoService", 380),
             ("seq.lifeline", ":Gateway", 580)]
    ids = []
    for key, name, x in names:
        cell = catalog.instantiate(key, page, x, 20)[0]
        cell.label = name
        ids.append(cell)
    messages = [(0, 1, "msg.sync", "confirmar()", 120), (1, 2, "msg.sync", "pagar(pedido)", 160),
                (2, 3, "msg.sync", "autorizar(valor)", 200), (3, 2, "msg.return", "aprovado", 240),
                (2, 1, "msg.return", "ok", 280), (1, 0, "msg.async", "exibir recibo", 320)]
    for a, b, key, text, y in messages:
        edge = catalog.create_edge(key, page, ids[a].id, ids[b].id)
        edge.label = text
        src, tgt = ids[a].geometry, ids[b].geometry
        edge.geometry.source_point = Point(src.x + src.width / 2, y)  # type: ignore[union-attr]
        edge.geometry.target_point = Point(tgt.x + tgt.width / 2, y)  # type: ignore[union-attr]
    return page


def node(page: DiagramPage, key: str, x: float, y: float, text: str | None = None) -> str:
    cell = catalog.instantiate(key, page, x, y)[0]
    if text is not None:
        cell.label = text
    return cell.id


def edge(page: DiagramPage, key: str, a: str, b: str, text: str | None = None) -> None:
    created = catalog.create_edge(key, page, a, b)
    if text is not None:
        created.label = text


def table(page: DiagramPage, name: str, x: float, y: float, rows: list[str]) -> tuple[str, dict[str, str]]:
    cells = catalog.instantiate("der.table", page, x, y)
    main = cells[0]
    main.label = name
    for row in [c for c in cells[1:] if c.style.shape == "text"]:
        page.remove([row.id])
    ids = {}
    for text in rows:
        ids[text.split(":")[0].split()[-1]] = catalog.add_member(page, main.id, text, operation=False).id
    apply_stack_layout(page, main.id)
    return main.id, ids


def der_page() -> DiagramPage:
    page = DiagramPage.blank("DER – Loja")
    cliente, _ = table(page, "cliente", 40, 60, ["PK  id: INTEGER", "nome: VARCHAR(100)", "email: VARCHAR(150)"])
    pedido, pc = table(page, "pedido", 340, 60, ["PK  id: INTEGER", "FK  cliente_id: INTEGER", "data: DATE"])
    item, ic = table(page, "item_pedido", 340, 280, ["PK,FK  pedido_id: INTEGER", "PK,FK  produto_id: INTEGER",
                                                      "quantidade: INTEGER"])
    produto, _ = table(page, "produto", 660, 280, ["PK  id: INTEGER", "nome: VARCHAR(100)", "preco: NUMERIC(10,2)"])
    edge(page, "der.zero_many", cliente, pc["cliente_id"])
    edge(page, "der.one_onemany", pedido, ic["pedido_id"])
    edge(page, "der.zero_many", produto, ic["produto_id"])
    _ = item
    return page


def mer_page() -> DiagramPage:
    page = DiagramPage.blank("MER – Loja")
    cliente = node(page, "mer.entity", 60, 160, "Cliente")
    faz = node(page, "mer.relationship", 260, 150, "Faz")
    pedido = node(page, "mer.entity", 460, 160, "Pedido")
    item = node(page, "mer.weak_entity", 460, 360, "Item")
    contem = node(page, "mer.identifying", 460, 250, "Contém")
    for key, text, x, y, owner in (("mer.key", "id", 0, 60, cliente), ("mer.attribute", "nome", 120, 60, cliente),
                                    ("mer.multivalued", "telefones", 40, 280, cliente),
                                    ("mer.key", "número", 600, 80, pedido), ("mer.derived", "total", 640, 170, pedido),
                                    ("mer.partial_key", "seq", 640, 380, item)):
        attr = node(page, key, x, y, text)
        edge(page, "mer.link", owner, attr)
    edge(page, "mer.link_1", cliente, faz)
    edge(page, "mer.total", faz, pedido)
    edge(page, "mer.link", pedido, contem)
    edge(page, "mer.total", contem, item)
    return page


def bpmn_page() -> DiagramPage:
    page = DiagramPage.blank("BPMN – Atender pedido")
    pool = catalog.instantiate("bpmn.pool", page, 20, 20)[0]
    pool.label = "Loja"
    assert pool.geometry is not None
    pool.geometry.width, pool.geometry.height = 860, 220
    start = node(page, "bpmn.start_message", 70, 100, "Pedido recebido")
    validar = node(page, "bpmn.user_task", 160, 80, "Validar pedido")
    gw = node(page, "bpmn.gw_exclusive", 320, 95, "Aprovado?")
    pagar = node(page, "bpmn.service_task", 420, 40, "Cobrar cliente")
    recusar = node(page, "bpmn.send_task", 420, 150, "Avisar recusa")
    enviar = node(page, "bpmn.task", 580, 40, "Enviar produto")
    fim_ok = node(page, "bpmn.end", 740, 60, "Concluído")
    fim_no = node(page, "bpmn.end_terminate", 600, 165, "Cancelado")
    edge(page, "bpmn.sequence", start, validar)
    edge(page, "bpmn.sequence", validar, gw)
    edge(page, "bpmn.sequence", gw, pagar, "sim")
    edge(page, "bpmn.sequence", gw, recusar, "não")
    edge(page, "bpmn.sequence", pagar, enviar)
    edge(page, "bpmn.sequence", enviar, fim_ok)
    edge(page, "bpmn.sequence", recusar, fim_no)
    return page


def main() -> None:
    codec = DrawioCodec()
    document = DiagramDocument([class_page(), usecase_page(), activity_page(), sequence_page(), mer_page(),
                                der_page(), bpmn_page()],
                               {"host": "Konektron SE"})
    text = codec.dumps(document)
    for target in (ROOT / "samples" / "exemplo_konektron.drawio",
                   ROOT / "src" / "konektron" / "assets" / "exemplo_konektron.drawio"):
        target.write_text(text, encoding="utf-8")
        print("gerado:", target)
    # Variante com uma página compactada (formato padrão do draw.io antigo).
    compressed = codec.compress(codec.page_to_xml(document.pages[2]))
    (ROOT / "samples" / "exemplo_compactado.drawio").write_text(
        f'<mxfile host="app.diagrams.net" compressed="true"><diagram id="c1" name="Compactado">{compressed}'
        "</diagram></mxfile>\n",
        encoding="utf-8",
    )
    _ = (Style, MEMBER_STYLE)


if __name__ == "__main__":
    main()
