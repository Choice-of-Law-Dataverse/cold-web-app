"""Runs the backend's queries on the disposable local copy of the database that `scripts/nocodb-rehearsal/` restores."""

import json
import re
import subprocess
from typing import Any, override

from app.services.database import Database

CLIENT = "docker exec -i cold-nocodb-rehearsal-postgres-1 psql -U postgres -d cold"
CLIENT_OPTIONS = "-At -q -v ON_ERROR_STOP=1"
END_OF_RESULT = "--end of result--"
_PARAMETER = re.compile(r"(?<![:\w\\]):(\w+)(?!:)")


def _literal(value: Any) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bool | int):
        return str(value).upper()
    if isinstance(value, list):
        return f"ARRAY[{', '.join(_literal(item) for item in value)}]::text[]"
    return "'" + str(value).replace("'", "''") + "'"


class RehearsalDatabase(Database):
    """Stands in for the production database in evals. It goes through the container's own client, so it cannot reach
    any other database.
    """

    def __init__(self) -> None:
        client = subprocess.Popen(  # noqa: S603
            f"{CLIENT} {CLIENT_OPTIONS}".split(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
        )
        if client.stdin is None or client.stdout is None:
            raise RuntimeError("Could not talk to the rehearsal database")
        self._input, self._output = client.stdin, client.stdout
        self._send("SET client_min_messages = warning;")

    def _send(self, text: str) -> None:
        self._input.write(text + "\n")
        self._input.flush()

    @override
    def execute_query(self, query: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        values = params or {}
        sql = _PARAMETER.sub(lambda match: _literal(values[match.group(1)]), query)
        self._send(f"SELECT coalesce(json_agg(to_json(q)), '[]') FROM ({sql}) AS q;\n\\echo {END_OF_RESULT}")  # noqa: S608
        lines: list[str] = []
        for line in self._output:
            if line.strip() == END_OF_RESULT:
                return json.loads("".join(lines))
            lines.append(line)
        raise RuntimeError("The rehearsal database refused a query; see the error above")
