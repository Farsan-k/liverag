
"""add document identity key

Revision ID: a8f4d1dc0823
Revises: 3f95b933622b
Create Date: 2026-11-26 16:05:05.924556

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "a8f4d1dc0823"
down_revision: Union[str, Sequence[str], None] = "3f95b933622b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """
    Add a separate identity key for documents.

    Existing documents receive content-based keys.
    Financial PDFs will later receive financial-document-specific keys.
    """

    # 1. Add the new column as nullable initially.
    op.add_column(
        "documents",
        sa.Column(
            "document_key",
            sa.String(length=128),
            nullable=True,
        ),
    )

    # 2. Backfill existing documents without changing their IDs.
    op.execute(
        """
        UPDATE documents
        SET document_key = 'content:' || content_hash
        WHERE document_key IS NULL
        """
    )

    # 3. Make document_key mandatory.
    op.alter_column(
        "documents",
        "document_key",
        existing_type=sa.String(length=128),
        nullable=False,
    )

    # 4. Add uniqueness to document identity.
    op.create_unique_constraint(
        "uq_documents_document_key",
        "documents",
        ["document_key"],
    )

    # 5. Remove global uniqueness from content_hash.
    # Identical financial PDF content must be allowed.
    op.drop_constraint(
        "uq_documents_content_hash",
        "documents",
        type_="unique",
    )


def downgrade() -> None:
    """
    Restore the old content-hash uniqueness rule.

    Downgrade is intentionally blocked if duplicate content hashes
    exist, because restoring the old constraint would otherwise fail.
    """

    # 1. Refuse downgrade if financial documents have introduced
    # duplicate content hashes.
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1
                FROM documents
                GROUP BY content_hash
                HAVING COUNT(*) > 1
            ) THEN
                RAISE EXCEPTION
                    'Cannot downgrade: duplicate document content_hash values exist.';
            END IF;
        END
        $$;
        """
    )

    # 2. Restore the original content-hash uniqueness.
    op.create_unique_constraint(
        "uq_documents_content_hash",
        "documents",
        ["content_hash"],
    )

    # 3. Remove the new identity constraint and column.
    op.drop_constraint(
        "uq_documents_document_key",
        "documents",
        type_="unique",
    )

    op.drop_column(
        "documents",
        "document_key",
    )
