"""PowerShell-compatible binary-safe backup/restore through the Docker CLI."""
import argparse
import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path


def command(*args, data=None):
    return subprocess.run(args, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True).stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["backup", "restore"])
    parser.add_argument("--project", required=True)
    parser.add_argument("--postgres-db", required=True)
    parser.add_argument("--mongo-db", required=True)
    parser.add_argument("--directory", type=Path, default=Path("backups"))
    args = parser.parse_args()
    if not all(re.fullmatch(r"[a-zA-Z0-9_\-]+", name) for name in [args.project, args.postgres_db, args.mongo_db]):
        parser.error("Use alphanumeric database and project names")
    pg = f"{args.project}-db-1"
    mongo = f"{args.project}-mongo-1"
    directory = args.directory
    directory.mkdir(parents=True, exist_ok=True)
    auth = '--username "$MONGO_INITDB_ROOT_USERNAME" --password "$MONGO_INITDB_ROOT_PASSWORD" --authenticationDatabase admin'
    if args.action == "backup":
        tables = command("docker", "exec", pg, "psql", "-U", "market", "-d", args.postgres_db,
                         "-Atc", "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename").decode().splitlines()
        counts = {name: int(command("docker", "exec", pg, "psql", "-U", "market", "-d", args.postgres_db,
                                   "-Atc", 'SELECT count(*) FROM "'+name.replace('"', '""')+'"')) for name in tables}
        counts["auth_session"] = 0
        # Session tokens are technical data and are omitted even for synthesized demo accounts.
        files = {
            "postgresql.dump": command("docker", "exec", pg, "pg_dump", "-U", "market", "-Fc", "--no-owner", "--exclude-table-data=auth_session", args.postgres_db),
            "mongodb.archive.gz": command("docker", "exec", mongo, "sh", "-ec", f'exec mongodump {auth} --db {args.mongo_db} --archive --gzip'),
        }
        manifest = dict(created_at=datetime.now(timezone.utc).isoformat(), dataset="group6-final-60061211", postgres_db=args.postgres_db,
                        mongo_db=args.mongo_db, counts=counts,
                        postgres_version=command("docker", "exec", pg, "postgres", "--version").decode().strip(),
                        mongo_version=command("docker", "exec", mongo, "mongod", "--version").decode().splitlines()[0], files={})
        for name, content in files.items():
            (directory / name).write_bytes(content)
            manifest["files"][name] = dict(bytes=len(content), sha256=hashlib.sha256(content).hexdigest())
        (directory / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(manifest, ensure_ascii=False))
    else:
        manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        for name, meta in manifest["files"].items():
            if hashlib.sha256((directory / name).read_bytes()).hexdigest() != meta["sha256"]:
                raise ValueError(f"Checksum mismatch: {name}")
        # createdb fails if the target exists. Never drop a pre-existing database.
        command("docker", "exec", pg, "createdb", "-U", "market", args.postgres_db)
        count = command("docker", "exec", mongo, "sh", "-ec", f"mongosh --quiet {auth} --eval 'db.getSiblingDB(\"{args.mongo_db}\").getCollectionNames().length'")
        if int(count.strip()) != 0:
            raise ValueError("MongoDB restore target must be empty")
        command("docker", "exec", "-i", pg, "pg_restore", "-U", "market", "--no-owner", "--no-privileges", "--exit-on-error", "-d", args.postgres_db,
                data=(directory / "postgresql.dump").read_bytes())
        command("docker", "exec", "-i", mongo, "sh", "-ec", f'exec mongorestore {auth} --archive --gzip --nsFrom="{manifest["mongo_db"]}.*" --nsTo="{args.mongo_db}.*"',
                data=(directory / "mongodb.archive.gz").read_bytes())
        print("Both databases restored to newly created/empty targets")


if __name__ == "__main__":
    main()
