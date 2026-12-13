"""Database tables."""

from datetime import datetime, timezone

from sqlalchemy import JSON, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utc_now():
    """Current time in UTC. All timestamps are stored in UTC."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Node(Base):
    __tablename__ = "nodes"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True)


class Edge(Base):
    """A one-way link from source to destination."""

    __tablename__ = "edges"
    # The same edge cannot exist twice, even if two requests arrive together.
    __table_args__ = (UniqueConstraint("source_id", "destination_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("nodes.id"))
    destination_id: Mapped[int] = mapped_column(ForeignKey("nodes.id"))
    latency: Mapped[float]

    source: Mapped[Node] = relationship(foreign_keys=[source_id])
    destination: Mapped[Node] = relationship(foreign_keys=[destination_id])


class RouteQuery(Base):
    """One shortest-route question and its answer.

    Node names are saved as text, not as foreign keys, so the history stays
    intact when a node is deleted.
    """

    __tablename__ = "route_queries"

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(255), index=True)
    destination: Mapped[str] = mapped_column(String(255), index=True)
    total_latency: Mapped[float | None]  # empty when no path existed
    path: Mapped[list] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(default=utc_now, index=True)
