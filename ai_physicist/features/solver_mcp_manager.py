from __future__ import annotations

from dataclasses import dataclass
import json
import os
import statistics
import subprocess
from threading import RLock
from typing import Any, Protocol
import urllib.error
import urllib.request

from ai_physicist.mcp.types import McpServerConfig
from ai_physicist.shared import log

from .simulation_runner import SimulationSchema, run_simulation_schema


class SolverMcpClient(Protocol):
    def list_tools(self) -> list[dict[str, Any]]:
        ...

    def list_resources(self) -> list[dict[str, Any]]:
        ...

    def list_prompts(self) -> list[dict[str, Any]]:
        ...

    def call_tool(self, name: str, args: dict[str, Any]) -> Any:
        ...

    def read_resource(self, uri: str) -> Any:
        ...

    def get_prompt(self, name: str, args: dict[str, str]) -> Any:
        ...


@dataclass(frozen=True)
class SolverMcpClientInfo:
    server_name: str
    session_id: str
    skill_name: str | None = None


@dataclass
class SolverMcpServerContext:
    config: McpServerConfig
    skill_name: str | None = None


class BuiltinSolverMcpClient:
    def __init__(self, server_name: str, config: McpServerConfig) -> None:
        self._server_name = server_name
        self._config = config
        self._handler = str(config.get("handler", "solver_core"))

    def _supported_schemas(self) -> list[str]:
        metadata = self._config.get("metadata")
        if isinstance(metadata, dict):
            schemas = metadata.get("supported_schemas")
            if isinstance(schemas, list):
                return [str(item) for item in schemas]
        return ["harmonic_oscillator", "heat_diffusion_1d", "monte_carlo_pi"]

    def _parse_schema(self, args: dict[str, Any]) -> SimulationSchema:
        raw_schema = args.get("schema")
        if not isinstance(raw_schema, dict):
            raise ValueError('Builtin solver MCP requires arguments.schema object for tool "run_schema"')

        kind = raw_schema.get("kind")
        parameters = raw_schema.get("parameters", {})
        if not isinstance(kind, str):
            raise ValueError("schema.kind must be a string")
        if not isinstance(parameters, dict):
            raise ValueError("schema.parameters must be an object")

        if kind not in self._supported_schemas():
            raise ValueError(f'Schema "{kind}" is not supported by MCP server "{self._server_name}"')

        return SimulationSchema(kind=kind, parameters=parameters)

    def list_tools(self) -> list[dict[str, Any]]:
        tools = [
            {
                "name": "run_schema",
                "description": "Execute a numerical simulation schema and return metrics/samples.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "schema": {
                            "type": "object",
                            "properties": {
                                "kind": {"type": "string"},
                                "parameters": {"type": "object"},
                            },
                            "required": ["kind"],
                        }
                    },
                    "required": ["schema"],
                },
            },
            {
                "name": "list_supported_schemas",
                "description": "List schemas available on this solver server.",
                "input_schema": {"type": "object", "properties": {}},
            },
        ]

        if self._handler == "solver_stability":
            tools.append(
                {
                    "name": "estimate_stability_margin",
                    "description": "Estimate explicit Euler stability margin for oscillator-like dynamics.",
                    "input_schema": {
                        "type": "object",
                        "properties": {
                            "dt": {"type": "number"},
                            "omega": {"type": "number"},
                        },
                    },
                }
            )

        if self._handler == "solver_uq":
            tools.append(
                {
                    "name": "uq_summary",
                    "description": "Run repeated Monte Carlo pi estimations and summarize uncertainty.",
                    "input_schema": {
                        "type": "object",
                        "properties": {
                            "runs": {"type": "integer", "minimum": 2},
                            "samples_per_run": {"type": "integer", "minimum": 1000},
                            "seed": {"type": "integer"},
                        },
                    },
                }
            )

        return tools

    def list_resources(self) -> list[dict[str, Any]]:
        return [
            {"uri": "solver://supported_schemas", "description": "Supported schemas for this server."},
            {"uri": "solver://metadata", "description": "Server metadata."},
        ]

    def list_prompts(self) -> list[dict[str, Any]]:
        return [
            {
                "name": "run_schema_prompt",
                "description": "Prompt template for running a schema through solver MCP.",
            }
        ]

    def call_tool(self, name: str, args: dict[str, Any]) -> Any:
        if name == "list_supported_schemas":
            return {"schemas": self._supported_schemas()}

        if name == "estimate_stability_margin":
            dt = float(args.get("dt", 0.01))
            omega = abs(float(args.get("omega", 1.0)))
            criterion = omega * dt
            return {
                "criterion": criterion,
                "stable_if": "omega * dt < 2.0",
                "stability_margin": 2.0 - criterion,
                "recommended_dt_upper_bound": 2.0 / max(omega, 1e-12),
            }

        if name == "uq_summary":
            runs = max(int(args.get("runs", 5)), 2)
            samples_per_run = max(int(args.get("samples_per_run", 20000)), 1000)
            base_seed = int(args.get("seed", 7))

            estimates: list[float] = []
            for offset in range(runs):
                schema = SimulationSchema(
                    kind="monte_carlo_pi",
                    parameters={"samples": samples_per_run, "seed": base_seed + offset},
                )
                result = run_simulation_schema(schema)
                estimate = float(result.metrics.get("pi_estimate", 0.0))
                estimates.append(estimate)

            mean_estimate = statistics.fmean(estimates)
            std_estimate = statistics.stdev(estimates)
            return {
                "runs": runs,
                "samples_per_run": samples_per_run,
                "mean_pi_estimate": mean_estimate,
                "std_pi_estimate": std_estimate,
                "min_pi_estimate": min(estimates),
                "max_pi_estimate": max(estimates),
                "samples": estimates,
            }

        if name == "run_schema":
            schema = self._parse_schema(args)
            result = run_simulation_schema(schema)
            return {
                "kind": result.kind,
                "summary": result.summary,
                "metrics": result.metrics,
                "samples": result.samples,
                "server": self._server_name,
            }

        raise ValueError(f'Unknown MCP tool "{name}" for server "{self._server_name}"')

    def read_resource(self, uri: str) -> Any:
        if uri == "solver://supported_schemas":
            return {"schemas": self._supported_schemas()}

        if uri == "solver://metadata":
            return {
                "server": self._server_name,
                "handler": self._handler,
                "metadata": self._config.get("metadata", {}),
            }

        raise ValueError(f'Unknown MCP resource "{uri}" for server "{self._server_name}"')

    def get_prompt(self, name: str, args: dict[str, str]) -> Any:
        if name != "run_schema_prompt":
            raise ValueError(f'Unknown MCP prompt "{name}" for server "{self._server_name}"')

        schema_hint = args.get("schema", "{\"kind\": \"harmonic_oscillator\", \"parameters\": {}}")
        return [
            {
                "role": "system",
                "content": "Use `run_schema` with a complete schema object and validate physical plausibility.",
            },
            {
                "role": "user",
                "content": f"Execute schema: {schema_hint}",
            },
        ]


class LocalProcessBridgeClient:
    def __init__(self, config: McpServerConfig) -> None:
        command = config.get("command")
        if not isinstance(command, list) or not command:
            raise ValueError("Local MCP config requires command list")

        self._command = [str(item) for item in command]
        self._environment = {str(key): str(value) for key, value in (config.get("environment") or {}).items()}
        self._timeout_seconds = float((config.get("metadata") or {}).get("timeout_seconds", 30))

    def _request(self, payload: dict[str, Any]) -> Any:
        env = dict(os.environ)
        env.update(self._environment)

        proc = subprocess.run(  # noqa: S603
            self._command,
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            env=env,
            timeout=self._timeout_seconds,
            check=False,
        )

        if proc.returncode != 0:
            raise RuntimeError(
                f"Local MCP bridge command failed with code {proc.returncode}: {proc.stderr.strip() or proc.stdout.strip()}"
            )

        output = proc.stdout.strip()
        if not output:
            return {}
        try:
            return json.loads(output)
        except json.JSONDecodeError:
            return {"stdout": output}

    def list_tools(self) -> list[dict[str, Any]]:
        response = self._request({"op": "list_tools"})
        tools = response.get("tools", []) if isinstance(response, dict) else []
        return tools if isinstance(tools, list) else []

    def list_resources(self) -> list[dict[str, Any]]:
        response = self._request({"op": "list_resources"})
        resources = response.get("resources", []) if isinstance(response, dict) else []
        return resources if isinstance(resources, list) else []

    def list_prompts(self) -> list[dict[str, Any]]:
        response = self._request({"op": "list_prompts"})
        prompts = response.get("prompts", []) if isinstance(response, dict) else []
        return prompts if isinstance(prompts, list) else []

    def call_tool(self, name: str, args: dict[str, Any]) -> Any:
        response = self._request({"op": "call_tool", "name": name, "arguments": args})
        if isinstance(response, dict) and "result" in response:
            return response["result"]
        return response

    def read_resource(self, uri: str) -> Any:
        response = self._request({"op": "read_resource", "uri": uri})
        if isinstance(response, dict) and "result" in response:
            return response["result"]
        return response

    def get_prompt(self, name: str, args: dict[str, str]) -> Any:
        response = self._request({"op": "get_prompt", "name": name, "arguments": args})
        if isinstance(response, dict) and "result" in response:
            return response["result"]
        return response


class RemoteHttpBridgeClient:
    def __init__(self, config: McpServerConfig) -> None:
        url = config.get("url")
        if not isinstance(url, str) or not url:
            raise ValueError("Remote MCP config requires URL")

        self._url = url
        self._headers = {
            "content-type": "application/json",
            **{str(key): str(value) for key, value in (config.get("headers") or {}).items()},
        }
        self._timeout_seconds = float((config.get("metadata") or {}).get("timeout_seconds", 30))

    def _request(self, payload: dict[str, Any]) -> Any:
        request = urllib.request.Request(
            self._url,
            data=json.dumps(payload).encode("utf-8"),
            headers=self._headers,
            method="POST",
        )

        try:
            with urllib.request.urlopen(request, timeout=self._timeout_seconds) as response:  # noqa: S310
                body = response.read().decode("utf-8").strip()
        except urllib.error.URLError as error:
            raise RuntimeError(f"Remote MCP bridge call failed: {error}") from error

        if not body:
            return {}

        try:
            return json.loads(body)
        except json.JSONDecodeError:
            return {"stdout": body}

    def list_tools(self) -> list[dict[str, Any]]:
        response = self._request({"op": "list_tools"})
        tools = response.get("tools", []) if isinstance(response, dict) else []
        return tools if isinstance(tools, list) else []

    def list_resources(self) -> list[dict[str, Any]]:
        response = self._request({"op": "list_resources"})
        resources = response.get("resources", []) if isinstance(response, dict) else []
        return resources if isinstance(resources, list) else []

    def list_prompts(self) -> list[dict[str, Any]]:
        response = self._request({"op": "list_prompts"})
        prompts = response.get("prompts", []) if isinstance(response, dict) else []
        return prompts if isinstance(prompts, list) else []

    def call_tool(self, name: str, args: dict[str, Any]) -> Any:
        response = self._request({"op": "call_tool", "name": name, "arguments": args})
        if isinstance(response, dict) and "result" in response:
            return response["result"]
        return response

    def read_resource(self, uri: str) -> Any:
        response = self._request({"op": "read_resource", "uri": uri})
        if isinstance(response, dict) and "result" in response:
            return response["result"]
        return response

    def get_prompt(self, name: str, args: dict[str, str]) -> Any:
        response = self._request({"op": "get_prompt", "name": name, "arguments": args})
        if isinstance(response, dict) and "result" in response:
            return response["result"]
        return response


class SolverMcpManager:
    def __init__(self) -> None:
        self._lock = RLock()
        self._clients: dict[str, SolverMcpClient] = {}

    def _client_key(self, info: SolverMcpClientInfo) -> str:
        scope = info.skill_name or "global"
        return f"{info.session_id}:{scope}:{info.server_name}"

    def _create_client(self, info: SolverMcpClientInfo, context: SolverMcpServerContext) -> SolverMcpClient:
        server_type = str(context.config.get("type", "builtin"))
        if server_type == "builtin":
            return BuiltinSolverMcpClient(info.server_name, context.config)
        if server_type == "local":
            return LocalProcessBridgeClient(context.config)
        if server_type == "remote":
            return RemoteHttpBridgeClient(context.config)
        raise ValueError(f"Unsupported MCP server type: {server_type}")

    def get_or_create_client(self, info: SolverMcpClientInfo, context: SolverMcpServerContext) -> SolverMcpClient:
        key = self._client_key(info)
        with self._lock:
            existing = self._clients.get(key)
            if existing is not None:
                return existing

            created = self._create_client(info, context)
            self._clients[key] = created
            return created

    def disconnect_session(self, session_id: str) -> None:
        with self._lock:
            to_delete = [key for key in self._clients if key.startswith(f"{session_id}:")]
            for key in to_delete:
                del self._clients[key]

    def disconnect_all(self) -> None:
        with self._lock:
            self._clients.clear()

    def _with_operation_retry(
        self,
        info: SolverMcpClientInfo,
        context: SolverMcpServerContext,
        operation: str,
        run: Any,
    ) -> Any:
        max_retries = 3
        last_error: Exception | None = None

        for attempt in range(1, max_retries + 1):
            try:
                client = self.get_or_create_client(info, context)
                return run(client)
            except Exception as error:  # noqa: BLE001
                last_error = error if isinstance(error, Exception) else Exception(str(error))
                message = str(last_error).lower()
                reconnectable = "not connected" in message or "connection reset" in message
                if attempt == max_retries or not reconnectable:
                    raise

                key = self._client_key(info)
                with self._lock:
                    self._clients.pop(key, None)
                log(
                    "[solver-mcp-manager] Retrying operation after reconnect",
                    {"operation": operation, "server": info.server_name, "attempt": attempt + 1},
                )

        if last_error is not None:
            raise last_error
        raise RuntimeError("Unknown solver MCP operation failure")

    def list_tools(self, info: SolverMcpClientInfo, context: SolverMcpServerContext) -> list[dict[str, Any]]:
        return self._with_operation_retry(info, context, "list_tools", lambda client: client.list_tools())

    def list_resources(self, info: SolverMcpClientInfo, context: SolverMcpServerContext) -> list[dict[str, Any]]:
        return self._with_operation_retry(info, context, "list_resources", lambda client: client.list_resources())

    def list_prompts(self, info: SolverMcpClientInfo, context: SolverMcpServerContext) -> list[dict[str, Any]]:
        return self._with_operation_retry(info, context, "list_prompts", lambda client: client.list_prompts())

    def call_tool(
        self,
        info: SolverMcpClientInfo,
        context: SolverMcpServerContext,
        name: str,
        args: dict[str, Any],
    ) -> Any:
        return self._with_operation_retry(info, context, "call_tool", lambda client: client.call_tool(name, args))

    def read_resource(self, info: SolverMcpClientInfo, context: SolverMcpServerContext, uri: str) -> Any:
        return self._with_operation_retry(info, context, "read_resource", lambda client: client.read_resource(uri))

    def get_prompt(
        self,
        info: SolverMcpClientInfo,
        context: SolverMcpServerContext,
        name: str,
        args: dict[str, str],
    ) -> Any:
        return self._with_operation_retry(info, context, "get_prompt", lambda client: client.get_prompt(name, args))

    def get_connected_servers(self) -> list[str]:
        with self._lock:
            return sorted(self._clients)

    def is_connected(self, info: SolverMcpClientInfo) -> bool:
        key = self._client_key(info)
        with self._lock:
            return key in self._clients
