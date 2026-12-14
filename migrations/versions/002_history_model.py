import sqlalchemy as sa
from alembic import op

revision = "002"
down_revision = "001"


def upgrade() -> None:
    with op.batch_alter_table("history") as batch:
        batch.add_column(sa.Column("model", sa.String(), nullable=True))
        batch.create_check_constraint("ck_history_probability", "probability BETWEEN 0 AND 1")


def downgrade() -> None:
    with op.batch_alter_table("history") as batch:
        batch.drop_constraint("ck_history_probability", type_="check")
        batch.drop_column("model")
