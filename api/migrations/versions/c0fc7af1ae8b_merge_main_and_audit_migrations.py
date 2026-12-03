"""Merge main and audit migrations

Revision ID: c0fc7af1ae8b
Revises: 598fa50387dd, e7655d6a699f
Create Date: 2026-12-03 00:11:06.116660

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'c0fc7af1ae8b'
down_revision = ('598fa50387dd', 'e7655d6a699f')
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
