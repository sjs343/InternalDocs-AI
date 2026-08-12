"""add users, ownership, and raw file storage

Revision ID: fa2e0e6ae3e8
Revises: 9fae2e5171cb
Create Date: 2026-08-10 09:58:11.988159

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'fa2e0e6ae3e8'
down_revision: Union[str, None] = '9fae2e5171cb'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('users',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('email', sa.String(length=255), nullable=False),
    sa.Column('hashed_password', sa.String(length=255), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('email')
    )

    # NOTE: autogenerate wanted to drop ix_chunks_content_tsv here, because
    # the ORM model doesn't declare that GIN index itself (it was added by
    # hand in the previous migration). That index is load-bearing for hybrid
    # search performance — dropping it would be a real regression, so that
    # line has been removed from this migration.

    # Existing Knowledge Bases predate user accounts entirely (this project
    # had no auth until now) — wiping them is a one-time reset agreed with
    # the user, not a general pattern. Cascades via ON DELETE CASCADE take
    # documents, document_versions, chunks, conversations, and messages
    # with it. This must run before adding a NOT NULL owner_id column below,
    # since existing rows would otherwise violate that constraint.
    op.execute("DELETE FROM knowledge_bases")

    op.add_column('document_versions', sa.Column('raw_file', sa.LargeBinary(), nullable=True))
    op.add_column('knowledge_bases', sa.Column('owner_id', sa.Integer(), nullable=False))
    op.drop_constraint(op.f('knowledge_bases_name_key'), 'knowledge_bases', type_='unique')
    op.create_unique_constraint('uq_owner_kb_name', 'knowledge_bases', ['owner_id', 'name'])
    op.create_foreign_key(None, 'knowledge_bases', 'users', ['owner_id'], ['id'], ondelete='CASCADE')


def downgrade() -> None:
    op.drop_constraint(None, 'knowledge_bases', type_='foreignkey')
    op.drop_constraint('uq_owner_kb_name', 'knowledge_bases', type_='unique')
    op.create_unique_constraint(op.f('knowledge_bases_name_key'), 'knowledge_bases', ['name'])
    op.drop_column('knowledge_bases', 'owner_id')
    op.drop_column('document_versions', 'raw_file')
    op.drop_table('users')
