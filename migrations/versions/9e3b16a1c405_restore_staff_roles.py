"""Restore Penilai and Pimpinan without changing existing account roles."""
from alembic import op
import sqlalchemy as sa

revision = '9e3b16a1c405'
down_revision = '1a7d3c9b2f60'
branch_labels = None
depends_on = None

PREVIOUS = ('admin', 'user')
CURRENT = ('admin', 'user', 'penilai', 'pimpinan')


def change_roles(source, target):
    if op.get_context().dialect.name == 'sqlite':
        with op.batch_alter_table('users') as batch:
            batch.drop_constraint('user_role', type_='check')
            permitted = ', '.join(repr(role) for role in target)
            batch.create_check_constraint('user_role', f'role IN ({permitted})')
    else:
        op.alter_column(
            'users', 'role', existing_type=sa.Enum(*source, name='user_role'),
            type_=sa.Enum(*target, name='user_role'), existing_nullable=False,
        )


def upgrade():
    change_roles(PREVIOUS, CURRENT)


def downgrade():
    # Do not silently strip access or promote existing staff accounts.
    count = op.get_bind().scalar(sa.text(
        "SELECT COUNT(*) FROM users WHERE role IN ('penilai', 'pimpinan')"
    ))
    if count:
        raise RuntimeError('Reassign staff roles explicitly before downgrade.')
    change_roles(CURRENT, PREVIOUS)
