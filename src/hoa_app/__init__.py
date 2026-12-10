"""The local HOAForecaster server – the API and the built front end."""

import os
from collections.abc import MutableMapping


def clear_telemetry_settings(environ: MutableMapping[str, str]) -> None:
    """Remove every OTEL_ setting. OpenTelemetry, which FastAPI imports, reads them as it is
    imported – a propagator named there that is not installed (OTEL_PROPAGATORS=b3) would stop
    the app starting – and the app sends no telemetry, so none of them applies to it."""
    for name in [n for n in environ if n.upper().startswith("OTEL_")]:
        del environ[name]


# before anything imports FastAPI; the server the launcher starts inherits the cleared settings
clear_telemetry_settings(os.environ)
