"""Accès SQLite : connexion, migrations, petites aides de requête."""
from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

MIGRATIONS = [
    # --- version 1 -------------------------------------------------------
    """
    CREATE TABLE reglages (
        cle    TEXT PRIMARY KEY,
        valeur TEXT NOT NULL
    );

    CREATE TABLE tontines (
        id           INTEGER PRIMARY KEY AUTOINCREMENT,
        nom          TEXT    NOT NULL,
        montant_main INTEGER NOT NULL CHECK (montant_main > 0),
        frequence    TEXT    NOT NULL CHECK (frequence IN ('weekly','biweekly','monthly')),
        date_debut   TEXT    NOT NULL,
        cycle        INTEGER NOT NULL DEFAULT 1,
        cree_le      TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE membres (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        tontine_id INTEGER NOT NULL REFERENCES tontines(id) ON DELETE CASCADE,
        nom        TEXT    NOT NULL,
        telephone  TEXT    NOT NULL DEFAULT '',
        mains      INTEGER NOT NULL DEFAULT 1 CHECK (mains BETWEEN 1 AND 20),
        actif      INTEGER NOT NULL DEFAULT 1
    );

    -- Une ligne par « main » : c'est l'ordre de passage du cycle en cours.
    CREATE TABLE ordre (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        tontine_id INTEGER NOT NULL REFERENCES tontines(id) ON DELETE CASCADE,
        membre_id  INTEGER NOT NULL REFERENCES membres(id)  ON DELETE CASCADE,
        position   INTEGER NOT NULL,
        recu       INTEGER NOT NULL DEFAULT 0
    );

    CREATE TABLE seances (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        tontine_id      INTEGER NOT NULL REFERENCES tontines(id) ON DELETE CASCADE,
        numero          INTEGER NOT NULL,
        date_seance     TEXT    NOT NULL,
        beneficiaire_id INTEGER REFERENCES membres(id) ON DELETE SET NULL,
        cloturee        INTEGER NOT NULL DEFAULT 0,
        UNIQUE (tontine_id, numero)
    );

    CREATE TABLE paiements (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        seance_id  INTEGER NOT NULL REFERENCES seances(id) ON DELETE CASCADE,
        membre_id  INTEGER NOT NULL REFERENCES membres(id) ON DELETE CASCADE,
        montant_du INTEGER NOT NULL,
        paye       INTEGER NOT NULL DEFAULT 0,
        UNIQUE (seance_id, membre_id)
    );

    CREATE INDEX idx_membres_tontine ON membres(tontine_id);
    CREATE INDEX idx_ordre_tontine   ON ordre(tontine_id, position);
    CREATE INDEX idx_seances_tontine ON seances(tontine_id, numero);
    """,
    # --- version 2 : solidarité, paiements partiels, caisse, amendes, prêts, aides, bureau, présences
    """
    ALTER TABLE tontines  ADD COLUMN montant_solidarite INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE tontines  ADD COLUMN amende_absence     INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE tontines  ADD COLUMN amende_retard      INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE seances   ADD COLUMN compte_rendu       TEXT    NOT NULL DEFAULT '';
    ALTER TABLE paiements ADD COLUMN solidarite_du      INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE paiements ADD COLUMN montant_paye       INTEGER NOT NULL DEFAULT 0;
    -- la colonne « paye » de la version 1 n'est plus utilisée : « payé » = montant_paye >= total dû
    UPDATE paiements SET montant_paye = montant_du WHERE paye = 1;

    -- Le bureau : un titulaire par poste (président(e), trésorier(ère)…)
    CREATE TABLE postes (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        tontine_id INTEGER NOT NULL REFERENCES tontines(id) ON DELETE CASCADE,
        code       TEXT    NOT NULL,
        membre_id  INTEGER REFERENCES membres(id) ON DELETE SET NULL,
        UNIQUE (tontine_id, code)
    );

    -- L'appel : présent / absent / excusé à chaque réunion
    CREATE TABLE presences (
        seance_id INTEGER NOT NULL REFERENCES seances(id) ON DELETE CASCADE,
        membre_id INTEGER NOT NULL REFERENCES membres(id) ON DELETE CASCADE,
        statut    TEXT    NOT NULL CHECK (statut IN ('present','absent','excuse')),
        PRIMARY KEY (seance_id, membre_id)
    );

    -- Ce qu'un membre doit à la caisse : amendes et prêts
    CREATE TABLE creances (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        tontine_id INTEGER NOT NULL REFERENCES tontines(id) ON DELETE CASCADE,
        membre_id  INTEGER NOT NULL REFERENCES membres(id)  ON DELETE CASCADE,
        type       TEXT    NOT NULL CHECK (type IN ('amende','pret')),
        motif      TEXT    NOT NULL DEFAULT 'autre',
        libelle    TEXT    NOT NULL DEFAULT '',
        montant    INTEGER NOT NULL CHECK (montant > 0),
        capital    INTEGER NOT NULL DEFAULT 0,
        paye       INTEGER NOT NULL DEFAULT 0,
        echeance   TEXT,
        seance_id  INTEGER REFERENCES seances(id) ON DELETE SET NULL,
        cree_le    TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    -- Événements de la vie du groupe (décès, mariage, naissance…) et aides versées
    CREATE TABLE evenements (
        id           INTEGER PRIMARY KEY AUTOINCREMENT,
        tontine_id   INTEGER NOT NULL REFERENCES tontines(id) ON DELETE CASCADE,
        type         TEXT    NOT NULL,
        titre        TEXT    NOT NULL DEFAULT '',
        date_evt     TEXT    NOT NULL,
        membre_id    INTEGER REFERENCES membres(id) ON DELETE SET NULL,
        montant_aide INTEGER NOT NULL DEFAULT 0,
        notes        TEXT    NOT NULL DEFAULT ''
    );

    -- Le livre de caisse : toutes les entrées et sorties d'argent
    CREATE TABLE mouvements (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        tontine_id  INTEGER NOT NULL REFERENCES tontines(id) ON DELETE CASCADE,
        date_mvt    TEXT    NOT NULL,
        sens        TEXT    NOT NULL CHECK (sens IN ('entree','sortie')),
        categorie   TEXT    NOT NULL,
        montant     INTEGER NOT NULL CHECK (montant > 0),
        membre_id   INTEGER REFERENCES membres(id)   ON DELETE SET NULL,
        libelle     TEXT    NOT NULL DEFAULT '',
        evenement_id INTEGER REFERENCES evenements(id) ON DELETE SET NULL,
        creance_id  INTEGER REFERENCES creances(id)  ON DELETE SET NULL,
        cree_le     TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    CREATE INDEX idx_mouvements_tontine ON mouvements(tontine_id, date_mvt);
    CREATE INDEX idx_creances_tontine   ON creances(tontine_id, type);
    CREATE INDEX idx_evenements_tontine ON evenements(tontine_id, date_evt);
    """,
]


class Database:
    def __init__(self, path: str | Path = ":memory:") -> None:
        # Flet traite les touchers dans plusieurs fils : le verrou évite qu'ils se mélangent.
        self.lock = threading.RLock()
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self._migrate()

    def _migrate(self) -> None:
        version = self.conn.execute("PRAGMA user_version").fetchone()[0]
        for numero, script in enumerate(MIGRATIONS[version:], start=version + 1):
            self.conn.executescript(script)
            self.conn.execute(f"PRAGMA user_version = {numero}")
            self.conn.commit()

    def version(self) -> int:
        return self.conn.execute("PRAGMA user_version").fetchone()[0]

    @contextmanager
    def tx(self) -> Iterator[sqlite3.Connection]:
        """Transaction : tout réussit, ou rien n'est enregistré."""
        with self.lock:
            try:
                yield self.conn
                self.conn.commit()
            except Exception:
                self.conn.rollback()
                raise

    def execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        with self.tx() as c:
            return c.execute(sql, params)

    def query(self, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
        with self.lock:
            return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def one(self, sql: str, params: tuple = ()) -> dict[str, Any] | None:
        with self.lock:
            row = self.conn.execute(sql, params).fetchone()
        return dict(row) if row else None

    def close(self) -> None:
        self.conn.close()
