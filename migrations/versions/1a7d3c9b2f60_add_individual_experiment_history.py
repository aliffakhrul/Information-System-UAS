"""Add NIM-linked personal experiment history."""
from alembic import op
import sqlalchemy as sa


revision = '1a7d3c9b2f60'
down_revision = '8c2f41be9107'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('users', sa.Column('nim', sa.String(length=12), nullable=True))
    with op.batch_alter_table('users') as batch:
        batch.create_unique_constraint('uq_users_nim', ['nim'])
    op.create_table(
        'eksperimen_individual',
        sa.Column('id_eksperimen', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), primary_key=True),
        sa.Column('id_user', sa.BigInteger().with_variant(sa.Integer(), 'sqlite'), nullable=False),
        sa.Column('nim', sa.String(length=12), nullable=False),
        sa.Column('parameter', sa.JSON(), nullable=False),
        sa.Column('hasil', sa.JSON(), nullable=False),
        sa.Column('dataset_sha256', sa.String(length=64), nullable=False),
        sa.Column('waktu_eksperimen', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['id_user'], ['users.id_user'], ondelete='RESTRICT'),
    )


def downgrade():
    op.drop_table('eksperimen_individual')
    with op.batch_alter_table('users') as batch:
        batch.drop_constraint('uq_users_nim', type_='unique')
        batch.drop_column('nim')
