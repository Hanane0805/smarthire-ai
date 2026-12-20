"""Ajouter les tables quiz et simulation d'entretien."""

from alembic import op
import sqlalchemy as sa


revision = "0003_quiz_and_interview"
down_revision = "0002_offre_visibility"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if not {"utilisateurs", "cvs", "offres"}.issubset(tables):
        raise RuntimeError(
            "Les tables 'utilisateurs', 'cvs' et 'offres' sont requises avant "
            "d'appliquer la migration quiz et entretien."
        )

    op.create_table(
        "quiz_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "utilisateur_id",
            sa.Integer(),
            sa.ForeignKey("utilisateurs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "cv_id",
            sa.Integer(),
            sa.ForeignKey("cvs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "offre_id",
            sa.Integer(),
            sa.ForeignKey("offres.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("titre", sa.String(length=300), nullable=False),
        sa.Column("difficulte", sa.String(length=30), nullable=False),
        sa.Column("nb_questions", sa.Integer(), nullable=False),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("nb_bonnes_reponses", sa.Integer(), nullable=False),
        sa.Column("statut", sa.String(length=20), nullable=False),
        sa.Column("resume_feedback", sa.Text(), nullable=True),
        sa.Column("date_creation", sa.DateTime(), nullable=True),
        sa.Column("date_completion", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_quiz_sessions_id", "quiz_sessions", ["id"])
    op.create_index(
        "ix_quiz_sessions_utilisateur_id",
        "quiz_sessions",
        ["utilisateur_id"],
    )
    op.create_index("ix_quiz_sessions_cv_id", "quiz_sessions", ["cv_id"])
    op.create_index("ix_quiz_sessions_offre_id", "quiz_sessions", ["offre_id"])

    op.create_table(
        "quiz_questions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "quiz_id",
            sa.Integer(),
            sa.ForeignKey("quiz_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("ordre", sa.Integer(), nullable=False),
        sa.Column("competence_nom", sa.String(length=200), nullable=True),
        sa.Column("statut_cv", sa.String(length=30), nullable=True),
        sa.Column("categorie", sa.String(length=40), nullable=False),
        sa.Column("difficulte", sa.String(length=20), nullable=False),
        sa.Column("enonce", sa.Text(), nullable=False),
        sa.Column("options", sa.JSON(), nullable=False),
        sa.Column("bonne_reponse_index", sa.Integer(), nullable=False),
        sa.Column("reponse_utilisateur_index", sa.Integer(), nullable=True),
        sa.Column("est_correcte", sa.Boolean(), nullable=True),
        sa.Column("explication", sa.Text(), nullable=False),
    )
    op.create_index("ix_quiz_questions_id", "quiz_questions", ["id"])
    op.create_index("ix_quiz_questions_quiz_id", "quiz_questions", ["quiz_id"])

    op.create_table(
        "interview_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "utilisateur_id",
            sa.Integer(),
            sa.ForeignKey("utilisateurs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "cv_id",
            sa.Integer(),
            sa.ForeignKey("cvs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "offre_id",
            sa.Integer(),
            sa.ForeignKey("offres.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("titre", sa.String(length=300), nullable=False),
        sa.Column("type_entretien", sa.String(length=30), nullable=False),
        sa.Column("nb_questions", sa.Integer(), nullable=False),
        sa.Column("question_courante_index", sa.Integer(), nullable=False),
        sa.Column("statut", sa.String(length=20), nullable=False),
        sa.Column("score_global", sa.Float(), nullable=True),
        sa.Column("plan_questions", sa.JSON(), nullable=False),
        sa.Column("bilan_final", sa.Text(), nullable=True),
        sa.Column("date_creation", sa.DateTime(), nullable=True),
        sa.Column("date_fin", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_interview_sessions_id", "interview_sessions", ["id"])
    op.create_index(
        "ix_interview_sessions_utilisateur_id",
        "interview_sessions",
        ["utilisateur_id"],
    )
    op.create_index("ix_interview_sessions_cv_id", "interview_sessions", ["cv_id"])
    op.create_index(
        "ix_interview_sessions_offre_id",
        "interview_sessions",
        ["offre_id"],
    )

    op.create_table(
        "interview_messages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "session_id",
            sa.Integer(),
            sa.ForeignKey("interview_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("ordre", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("contenu", sa.Text(), nullable=False),
        sa.Column("question_index", sa.Integer(), nullable=True),
        sa.Column("note", sa.Float(), nullable=True),
        sa.Column("date_creation", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_interview_messages_id", "interview_messages", ["id"])
    op.create_index(
        "ix_interview_messages_session_id",
        "interview_messages",
        ["session_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_interview_messages_session_id", table_name="interview_messages")
    op.drop_index("ix_interview_messages_id", table_name="interview_messages")
    op.drop_table("interview_messages")

    op.drop_index("ix_interview_sessions_offre_id", table_name="interview_sessions")
    op.drop_index("ix_interview_sessions_cv_id", table_name="interview_sessions")
    op.drop_index(
        "ix_interview_sessions_utilisateur_id", table_name="interview_sessions"
    )
    op.drop_index("ix_interview_sessions_id", table_name="interview_sessions")
    op.drop_table("interview_sessions")

    op.drop_index("ix_quiz_questions_quiz_id", table_name="quiz_questions")
    op.drop_index("ix_quiz_questions_id", table_name="quiz_questions")
    op.drop_table("quiz_questions")

    op.drop_index("ix_quiz_sessions_offre_id", table_name="quiz_sessions")
    op.drop_index("ix_quiz_sessions_cv_id", table_name="quiz_sessions")
    op.drop_index("ix_quiz_sessions_utilisateur_id", table_name="quiz_sessions")
    op.drop_index("ix_quiz_sessions_id", table_name="quiz_sessions")
    op.drop_table("quiz_sessions")
