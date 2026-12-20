"""Initial migration : créer toutes les tables."""

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

from alembic import op
import sqlalchemy as sa


def upgrade() -> None:
    op.create_table(
        "utilisateurs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nom", sa.String(150), nullable=False),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("mot_de_passe_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(20), nullable=False, default="candidat"),
        sa.Column("actif", sa.Boolean(), default=True),
        sa.Column("date_creation", sa.DateTime(), default=sa.func.now()),
    )
    # Les autres tables sont créées via app.init_db pour démarrer ;
    # Alembic sera utilisé pour les migrations ultérieures.


def downgrade() -> None:
    op.drop_table("utilisateurs")
