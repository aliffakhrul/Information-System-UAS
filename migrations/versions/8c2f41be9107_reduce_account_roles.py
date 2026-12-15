"""Use Admin and User accounts and preserve staff assessment provenance."""
from alembic import op
import sqlalchemy as sa


revision = '8c2f41be9107'
down_revision = '790985cbef91'
branch_labels = None
depends_on = None

OLD_ROLES = ('admin', 'penilai', 'pimpinan', 'mahasiswa')
NEW_ROLES = ('admin', 'user')


def allow_role_values(current, target, remove_check=False):
    if op.get_context().dialect.name == 'sqlite':
        constraints = sa.inspect(op.get_bind()).get_check_constraints('users')
        with op.batch_alter_table('users') as batch:
            if remove_check:
                batch.drop_constraint('user_role', type_='check')
                if not any(check['name'] == 'users_is_active_bool' for check in constraints):
                    batch.create_check_constraint('users_is_active_bool', 'is_active IN (0, 1)')
            else:
                allowed = ', '.join(repr(role) for role in target)
                batch.create_check_constraint('user_role', f'role IN ({allowed})')
    else:
        op.alter_column(
            'users', 'role', existing_type=sa.Enum(*current, name='user_role'),
            type_=sa.Enum(*target, name='user_role'), existing_nullable=False,
        )


def upgrade():
    op.add_column('penilaian', sa.Column(
        'is_staff_review', sa.Boolean(), nullable=False, server_default=sa.false(),
    ))
    op.execute(sa.text(
        "UPDATE penilaian SET is_staff_review = true WHERE id_user IN "
        "(SELECT id_user FROM users WHERE role = 'penilai')"
    ))
    combined = OLD_ROLES + ('user',)
    allow_role_values(OLD_ROLES, combined, remove_check=True)
    op.execute(sa.text("UPDATE users SET is_active = false WHERE role IN ('penilai', 'pimpinan')"))
    op.execute(sa.text("UPDATE users SET role = 'user' WHERE role IN ('penilai', 'pimpinan', 'mahasiswa')"))
    allow_role_values(combined, NEW_ROLES)


def downgrade():
    combined = OLD_ROLES + ('user',)
    allow_role_values(NEW_ROLES, combined, remove_check=True)
    op.execute(sa.text("UPDATE users SET role = 'mahasiswa' WHERE role = 'user'"))
    allow_role_values(combined, OLD_ROLES)
    with op.batch_alter_table('penilaian') as batch:
        batch.drop_column('is_staff_review')
