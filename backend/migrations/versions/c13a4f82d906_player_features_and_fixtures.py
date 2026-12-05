"""Add player assessments and tournament fixture support.

Revision ID: c13a4f82d906
Revises: 078cba1ef505
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c13a4f82d906"
down_revision: Union[str, Sequence[str], None] = "078cba1ef505"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "tournaments",
        sa.Column(
            "fixture_format",
            sa.String(length=30),
            server_default="single_elimination",
            nullable=False,
        ),
    )
    op.create_table(
        "tournament_entries",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("tournament_id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.Column("seed", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["player_id"], ["players.id"]),
        sa.ForeignKeyConstraint(["tournament_id"], ["tournaments.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tournament_id", "player_id", name="uq_tournament_entry_player"),
    )
    op.create_index("ix_tournament_entries_player_id", "tournament_entries", ["player_id"])
    op.create_index("ix_tournament_entries_tournament_id", "tournament_entries", ["tournament_id"])
    op.create_table(
        "player_self_assessments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.Column("strengths", sa.Text(), nullable=False),
        sa.Column("improvements", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["player_id"], ["players.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_player_self_assessments_player_id",
        "player_self_assessments",
        ["player_id"],
        unique=True,
    )
    op.create_table(
        "tournament_fixtures",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("tournament_id", sa.Integer(), nullable=False),
        sa.Column("round_number", sa.Integer(), nullable=False),
        sa.Column("match_number", sa.Integer(), nullable=False),
        sa.Column("player_a_id", sa.Integer(), nullable=True),
        sa.Column("player_b_id", sa.Integer(), nullable=True),
        sa.Column("source_a_fixture_id", sa.Integer(), nullable=True),
        sa.Column("source_b_fixture_id", sa.Integer(), nullable=True),
        sa.Column("winner_player_id", sa.Integer(), nullable=True),
        sa.Column("resolved", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["player_a_id"], ["players.id"]),
        sa.ForeignKeyConstraint(["player_b_id"], ["players.id"]),
        sa.ForeignKeyConstraint(["source_a_fixture_id"], ["tournament_fixtures.id"]),
        sa.ForeignKeyConstraint(["source_b_fixture_id"], ["tournament_fixtures.id"]),
        sa.ForeignKeyConstraint(["tournament_id"], ["tournaments.id"]),
        sa.ForeignKeyConstraint(["winner_player_id"], ["players.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "tournament_id",
            "round_number",
            "match_number",
            name="uq_tournament_fixture_position",
        ),
    )
    op.create_index("ix_tournament_fixtures_tournament_id", "tournament_fixtures", ["tournament_id"])
    with op.batch_alter_table("matches") as batch_op:
        batch_op.add_column(sa.Column("fixture_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_matches_fixture_id_tournament_fixtures",
            "tournament_fixtures",
            ["fixture_id"],
            ["id"],
        )
        batch_op.create_unique_constraint("uq_matches_fixture_id", ["fixture_id"])


def downgrade() -> None:
    with op.batch_alter_table("matches") as batch_op:
        batch_op.drop_constraint("uq_matches_fixture_id", type_="unique")
        batch_op.drop_constraint("fk_matches_fixture_id_tournament_fixtures", type_="foreignkey")
        batch_op.drop_column("fixture_id")
    op.drop_index("ix_tournament_fixtures_tournament_id", table_name="tournament_fixtures")
    op.drop_table("tournament_fixtures")
    op.drop_index("ix_player_self_assessments_player_id", table_name="player_self_assessments")
    op.drop_table("player_self_assessments")
    op.drop_index("ix_tournament_entries_tournament_id", table_name="tournament_entries")
    op.drop_index("ix_tournament_entries_player_id", table_name="tournament_entries")
    op.drop_table("tournament_entries")
    op.drop_column("tournaments", "fixture_format")
