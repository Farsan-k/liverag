
"""split financial document processing statuses

Revision ID: a5c8ade2eee2
Revises: ec19fc131b16
Create Date: 2026-11-26 12:08:35.006075
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "a5c8ade2eee2"
down_revision: Union[str, Sequence[str], None] = "ec19fc131b16"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Preserve existing extraction status values by renaming the column.
    op.alter_column(
        "financial_documents",
        "extraction_status",
        new_column_name="metrics_extraction_status",
        existing_type=sa.String(length=30),
        existing_nullable=False,
    )

    # Add a separate status for narrative extraction and Qdrant indexing.
    op.add_column(
        "financial_documents",
        sa.Column(
            "narrative_indexing_status",
            sa.String(length=30),
            server_default="pending",
            nullable=False,
        ),
    )


def downgrade() -> None:
    # Remove narrative status before restoring the original column name.
    op.drop_column(
        "financial_documents",
        "narrative_indexing_status",
    )

    op.alter_column(
        "financial_documents",
        "metrics_extraction_status",
        new_column_name="extraction_status",
        existing_type=sa.String(length=30),
        existing_nullable=False,
    )
