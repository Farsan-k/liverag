
"""add page number to document chunks

Revision ID: 3f95b933622b
Revises: a5c8ade2eee2
Create Date: 2026-11-26 12:30:15.339403

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '3f95b933622b'
down_revision: Union[str, Sequence[str], None] = 'a5c8ade2eee2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "document_chunks",
        sa.Column("page_number", sa.Integer(), nullable=True)
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("document_chunks", "page_number")
