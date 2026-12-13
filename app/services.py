"""The business rules. Nothing in this file knows about HTTP."""

from datetime import datetime, timezone

from sqlalchemy import delete, or_, select
from sqlalchemy.exc import IntegrityError

from app.errors import InvalidInputError, NotFoundError
from app.graph import shortest_path
from app.models import Edge, Node, RouteQuery

# ---------------------------------------------------------------- nodes


def get_node_by_name(db, name):
    return db.scalars(select(Node).where(Node.name == name)).first()


def create_node(db, name):
    if get_node_by_name(db, name):
        raise InvalidInputError(f"Node '{name}' already exists")

    node = Node(name=name)
    db.add(node)
    try:
        db.commit()
    except IntegrityError:
        # Another request saved the same name a moment before us.
        db.rollback()
        raise InvalidInputError(f"Node '{name}' already exists")
    return node


def list_nodes(db):
    return db.scalars(select(Node).order_by(Node.id)).all()


def delete_node(db, node_id):
    node = db.get(Node, node_id)
    if node is None:
        raise NotFoundError(f"Node with id {node_id} not found")

    # Remove the edges that touch this node first, then the node itself.
    db.execute(
        delete(Edge).where(or_(Edge.source_id == node_id, Edge.destination_id == node_id))
    )
    db.delete(node)
    db.commit()


# ---------------------------------------------------------------- edges


def get_both_nodes(db, source_name, destination_name):
    """Return the two nodes, or raise if either does not exist."""
    source = get_node_by_name(db, source_name)
    destination = get_node_by_name(db, destination_name)

    missing = []
    if source is None:
        missing.append(source_name)
    if destination is None:
        missing.append(destination_name)
    if missing:
        raise InvalidInputError(f"Node(s) not found: {', '.join(missing)}")

    return source, destination


def create_edge(db, source_name, destination_name, latency):
    if source_name == destination_name:
        raise InvalidInputError("Source and destination must be different nodes")

    source, destination = get_both_nodes(db, source_name, destination_name)

    duplicate_message = f"Edge from '{source_name}' to '{destination_name}' already exists"
    existing = db.scalars(
        select(Edge).where(Edge.source_id == source.id, Edge.destination_id == destination.id)
    ).first()
    if existing:
        raise InvalidInputError(duplicate_message)

    edge = Edge(source_id=source.id, destination_id=destination.id, latency=latency)
    db.add(edge)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise InvalidInputError(duplicate_message)
    return edge


def list_edges(db):
    return db.scalars(select(Edge).order_by(Edge.id)).all()


def delete_edge(db, edge_id):
    edge = db.get(Edge, edge_id)
    if edge is None:
        raise NotFoundError(f"Edge with id {edge_id} not found")
    db.delete(edge)
    db.commit()


# ---------------------------------------------------------------- routes


def find_shortest_route(db, source_name, destination_name):
    """Return (total_latency, [node names]) and save the question in the history."""
    source, destination = get_both_nodes(db, source_name, destination_name)

    # 1. Build the map: {node id: [(neighbour id, latency), ...]}
    graph = {}
    for edge in db.scalars(select(Edge)):
        graph.setdefault(edge.source_id, []).append((edge.destination_id, edge.latency))

    # 2. Run Dijkstra on node ids.
    result = shortest_path(graph, source.id, destination.id)

    # 3. No path: save that too, then report it.
    if result is None:
        save_query(db, source_name, destination_name, None, [])
        raise NotFoundError(f"No path exists between {source_name} and {destination_name}")

    # 4. Turn ids back into names.
    total, id_path = result
    total = round(total, 6)  # hides float noise such as 23.400000000000002
    nodes_on_path = db.scalars(select(Node).where(Node.id.in_(id_path)))
    names = {node.id: node.name for node in nodes_on_path}
    path = [names[node_id] for node_id in id_path]

    save_query(db, source_name, destination_name, total, path)
    return total, path


def save_query(db, source, destination, total_latency, path):
    db.add(
        RouteQuery(source=source, destination=destination, total_latency=total_latency, path=path)
    )
    db.commit()


# ---------------------------------------------------------------- history


def list_history(db, source, destination, limit, date_from, date_to):
    """Past route questions, newest first."""
    start = parse_date(date_from, "date_from")
    end = parse_date(date_to, "date_to", end_of_day=True)
    if start and end and start > end:
        raise InvalidInputError("date_from must not be later than date_to")

    query = select(RouteQuery)
    if source:
        query = query.where(RouteQuery.source == source)
    if destination:
        query = query.where(RouteQuery.destination == destination)
    if start:
        query = query.where(RouteQuery.created_at >= start)
    if end:
        query = query.where(RouteQuery.created_at <= end)

    query = query.order_by(RouteQuery.created_at.desc(), RouteQuery.id.desc()).limit(limit)
    return db.scalars(query).all()


def parse_date(text, field_name, end_of_day=False):
    """Turn "2026-02-20" or "2026-02-20T14:30:00Z" into a UTC datetime."""
    if not text or not text.strip():
        return None
    text = text.strip()

    try:
        value = datetime.fromisoformat(text)
    except ValueError:
        raise InvalidInputError(
            f"{field_name} must be an ISO 8601 date or datetime, "
            "e.g. 2026-02-20 or 2026-02-20T14:30:00Z"
        )

    # A date with no time, used as date_to, means "up to the end of that day".
    is_date_only = len(text) == 10
    if is_date_only and end_of_day:
        value = value.replace(hour=23, minute=59, second=59, microsecond=999999)

    # Timestamps are stored in UTC, so convert other time zones to UTC.
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value
