"""Ajouter visibilité, propriétaire, provenance et archivage aux offres."""

from alembic import op
import sqlalchemy as sa


revision = "0002_offre_visibility"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if not {"offres", "utilisateurs"}.issubset(tables):
        raise RuntimeError(
            "Les tables 'offres' et 'utilisateurs' sont requises. La révision "
            "initiale ne crée que 'utilisateurs' : initialisez d'abord le "
            "schéma applicatif existant."
        )

    with op.batch_alter_table("offres") as batch_op:
        batch_op.add_column(sa.Column("visibilite", sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column("proprietaire_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("provenance", sa.String(length=30), nullable=True))
        batch_op.add_column(sa.Column("source_url", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("archivee_le", sa.DateTime(), nullable=True))
        batch_op.create_foreign_key(
            "fk_offres_proprietaire_id_utilisateurs",
            "utilisateurs",
            ["proprietaire_id"],
            ["id"],
        )
        batch_op.create_index("ix_offres_proprietaire_id", ["proprietaire_id"])

    op.execute(
        sa.text(
            "UPDATE offres SET visibilite = 'partagee' "
            "WHERE visibilite IS NULL"
        )
    )

    with op.batch_alter_table("offres") as batch_op:
        batch_op.alter_column(
            "visibilite",
            existing_type=sa.String(length=20),
            nullable=False,
            server_default=sa.text("'partagee'"),
        )
        batch_op.create_check_constraint(
            "ck_offres_visibilite_proprietaire",
            "(visibilite = 'partagee' AND proprietaire_id IS NULL) OR "
            "(visibilite = 'personnelle' AND proprietaire_id IS NOT NULL)",
        )
        batch_op.create_check_constraint(
            "ck_offres_provenance",
            "provenance IS NULL OR provenance IN "
            "('linkedin', 'indeed', 'site_entreprise', 'autre')",
        )


def downgrade() -> None:
    bind = op.get_bind()
    if "offres" not in sa.inspect(bind).get_table_names():
        raise RuntimeError("La table 'offres' est absente; downgrade impossible.")

    colonnes = {
        column["name"] for column in sa.inspect(bind).get_columns("offres")
    }
    if "visibilite" not in colonnes:
        return

    informations_utilisees = bind.execute(
        sa.text(
            "SELECT COUNT(*) FROM offres "
            "WHERE visibilite = 'personnelle' "
            "OR provenance IS NOT NULL "
            "OR source_url IS NOT NULL "
            "OR archivee_le IS NOT NULL"
        )
    ).scalar_one()
    if informations_utilisees:
        raise RuntimeError(
            "Downgrade refusé : des offres personnelles ou des métadonnées "
            "de provenance/archivage existent et seraient perdues."
        )

    with op.batch_alter_table("offres") as batch_op:
        batch_op.drop_constraint("ck_offres_provenance", type_="check")
        batch_op.drop_constraint(
            "ck_offres_visibilite_proprietaire",
            type_="check",
        )
        batch_op.drop_index("ix_offres_proprietaire_id")
        batch_op.drop_constraint(
            "fk_offres_proprietaire_id_utilisateurs",
            type_="foreignkey",
        )
        batch_op.drop_column("archivee_le")
        batch_op.drop_column("source_url")
        batch_op.drop_column("provenance")
        batch_op.drop_column("proprietaire_id")
        batch_op.drop_column("visibilite")
