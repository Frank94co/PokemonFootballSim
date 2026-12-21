"""Conversión optativa de nombres del generador antiguo, para SQLite local.

Cerrar el servidor antes de ejecutar. Sin --apply solo muestra un diagnóstico.
No altera identificadores, atributos, resultados ni snapshots de la FIFP.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
import random
import sqlite3

from legacy_player_names import M_FIRST, M_LAST, F_FIRST, F_LAST
from player_names import REGION_NAMES, generate_name

NAME_TO_CODE = {name.casefold(): code for code, name in REGION_NAMES.items()}
LEGACY = {"M": (M_FIRST, M_LAST), "F": (F_FIRST, F_LAST)}
MARKER = "fifp_player_names_migration_198"


def migration_plan(conn):
    # Solo jugadores con nacionalidad regional conocida y con ambas partes
    # exactamente iguales a una combinación que producía el generador antiguo.
    rows = conn.execute("""
        SELECT p.id, p.first_name, p.last_name, p.team_id, p.nationality, t.gender
        FROM players p LEFT JOIN teams t ON t.id = p.team_id ORDER BY p.id
    """).fetchall()
    used = defaultdict(set)
    for _, first, last, team_id, _, _ in rows:
        if team_id is not None:
            used[team_id].add((first, last))
    blocked = {g: {(first, last) for first in a for last in b}
               for g, (a, b) in LEGACY.items()}
    updates = []
    for pid, first, last, team_id, nationality, gender in rows:
        region = NAME_TO_CODE.get((nationality or "").casefold())
        if region is None:
            continue
        if gender is None:
            # Los jugadores libres no tienen género en el modelo antiguo.
            possible = [g for g, names in blocked.items() if (first, last) in names]
            if len(possible) != 1:
                continue
            gender = possible[0]
        if gender not in blocked or (first, last) not in blocked[gender]:
            continue
        # Evita colisiones internas y no deja una combinación del repertorio viejo.
        exclusions = blocked[gender] | (used[team_id] if team_id is not None else set())
        a, b = generate_name(region, gender, rng=random.Random(f"fifp-198-{pid}-{region}"), used=exclusions)
        if team_id is not None:
            used[team_id].add((a, b))
        updates.append((a, b, pid, region, gender, first, last))
    return updates


def migrate(db_path, apply=False):
    path = Path(db_path).resolve(strict=True)
    mode = "rw" if apply else "ro"
    with sqlite3.connect(path.as_uri() + "?mode=" + mode, uri=True) as conn:
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (MARKER,)).fetchone():
            print("Esta base ya pasó por la conversión voluntaria. No se aplicarán más cambios.")
            return 0, None
        updates = migration_plan(conn)
        counts = Counter((r[3], r[4]) for r in updates)
        for (region, gender), count in sorted(counts.items()):
            print(f"{REGION_NAMES[region]:8s} {gender}: {count:6d}")
        print(f"Total candidatos: {len(updates)}")
        for a,b,pid,region,gender,first,last in updates[:8]:
            print(f"  {first} {last} -> {a} {b} ({REGION_NAMES[region]})")
        if not apply or not updates:
            print("No se modificó la base de datos.")
            return len(updates), None
        # El servidor debe estar cerrado: la copia incluye el WAL si existiera.
        backup = path.with_name(path.name + ".antes_nombres_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".bak")
        with backup.open("xb"):
            pass
        with sqlite3.connect(backup) as dest:
            conn.backup(dest)
        print(f"Copia de seguridad: {backup}")
        conn.execute("BEGIN IMMEDIATE")
        conn.executemany("UPDATE players SET first_name=?, last_name=? WHERE id=?",
                         [(a,b,pid) for a,b,pid,*_ in updates])
        conn.execute(f"CREATE TABLE {MARKER} (applied_at TEXT NOT NULL, converted INTEGER NOT NULL)")
        conn.execute(f"INSERT INTO {MARKER} VALUES (?,?)", (datetime.now().isoformat(), len(updates)))
        conn.commit()
        print(f"Conversión finalizada: {len(updates)} nombres.")
        return len(updates), backup


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="football_league.db", help="Ruta a la base SQLite existente")
    parser.add_argument("--apply", action="store_true", help="Aplica cambios tras generar una copia de seguridad")
    args = parser.parse_args()
    try:
        migrate(args.db, args.apply)
    except (OSError, sqlite3.Error) as exc:
        parser.exit(1, f"No se pudo completar la operación: {exc}\n")
