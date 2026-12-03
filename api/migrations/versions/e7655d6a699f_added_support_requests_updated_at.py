"""Added support_requests.updated_at

Revision ID: e7655d6a699f
Revises: 3488cd699c69
Create Date: 2026-12-02 16:44:50.916495

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'e7655d6a699f'
down_revision = '3488cd699c69'
branch_labels = None
depends_on = None


def upgrade():
    # 1. Add the column as nullable so existing rows are allowed
    with op.batch_alter_table('support_requests', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True)
        )

    # 2. Backfill existing rows (use created_at, fall back to now)
    op.execute(
        "UPDATE support_requests "
        "SET updated_at = COALESCE(created_at, CURRENT_TIMESTAMP)"
    )

    # 3. Now make it NOT NULL (batch mode rebuilds the table for SQLite)
    with op.batch_alter_table('support_requests', schema=None) as batch_op:
        batch_op.alter_column(
            'updated_at',
            existing_type=sa.DateTime(timezone=True),
            nullable=False,
        )


def downgrade():
    with op.batch_alter_table('support_requests', schema=None) as batch_op:
        batch_op.drop_column('updated_at')