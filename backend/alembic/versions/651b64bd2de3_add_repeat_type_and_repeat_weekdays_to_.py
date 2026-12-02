"""add repeat_type and repeat_weekdays to tasks

Revision ID: 651b64bd2de3
Revises: e7494a3a8940
Create Date: 2026-12-02 09:22:45.848742

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '651b64bd2de3'
down_revision: Union[str, None] = 'e7494a3a8940'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table('tasks', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                'repeat_type',
                sa.String(length=20),
                nullable=False,
                server_default='interval_days',
            )
        )
        batch_op.add_column(
            sa.Column(
                'repeat_weekdays',
                sa.String(length=32),
                nullable=True,
            )
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('tasks', schema=None) as batch_op:
        batch_op.drop_column('repeat_weekdays')
        batch_op.drop_column('repeat_type')
