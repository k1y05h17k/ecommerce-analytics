"""Validate Gate 2 in an isolated Compose project with synthetic credentials."""

import hashlib
import http.cookiejar
import json
import os
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

LAB_URL = "http://127.0.0.1:8888"
CONTENTS = "/api/contents/gate2-synthetic.ipynb"
NOTEBOOK_TEST = r"""
import nbformat
from nbclient import NotebookClient

notebook = nbformat.v4.new_notebook(cells=[nbformat.v4.new_code_cell(
    "import sys, pandas, pyarrow, plotly, streamlit\n"
    "assert sys.version_info[:2] == (3, 12)\n"
    "print('gate2-synthetic')"
)])
NotebookClient(notebook, kernel_name="python3", timeout=60).execute()
nbformat.write(notebook, "/notebooks/gate2-synthetic.ipynb")
"""


def check(condition, description):
    if not condition:
        raise SystemExit(f"FAIL {description}")
    print(f"PASS {description}", flush=True)


def request(client, path, data=None, follow=True):
    req = urllib.request.Request(LAB_URL + path, data=data)
    if not follow:
        req.add_header("X-Gate2-No-Redirect", "1")
    try:
        with client.open(req, timeout=5) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as response:
        with response:
            return response.code, response.headers, response.read()


class RedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if req.has_header("X-gate2-no-redirect"):
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def session():
    cookies = http.cookiejar.CookieJar()
    client = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        RedirectHandler(),
        urllib.request.HTTPCookieProcessor(cookies),
    )
    return client, cookies


def wait_for_lab():
    client, _ = session()
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        try:
            if request(client, "/login")[0] == 200:
                return
        except (OSError, urllib.error.URLError):
            pass
        time.sleep(1)
    raise SystemExit("FAIL servidor do Lab indisponível")


def check_login(password, expected):
    client, cookies = session()
    request(client, "/login")
    xsrf = next(cookie.value for cookie in cookies if cookie.name == "_xsrf")
    data = urllib.parse.urlencode({"_xsrf": xsrf, "password": password}).encode()
    login_status, _, _ = request(client, "/login", data, follow=False)
    status, _, body = request(client, "/api/contents", follow=False)
    if expected:
        check(status == 200 and json.loads(body)["type"] == "directory", "senha correta")
    else:
        check(login_status == 401 and status in (401, 403), "senha incorreta")
    return client


def check_runtime(compose, service, port):
    container = compose("ps", "-q", service).stdout.strip()
    fmt = (
        "{{json .HostConfig.ReadonlyRootfs}} {{json .HostConfig.CapDrop}} "
        "{{json .HostConfig.SecurityOpt}} {{json .HostConfig.PortBindings}}"
    )
    inspect = subprocess.check_output(
        ["docker", "inspect", "--format", fmt, container], text=True
    ).strip()
    if not inspect.startswith('true ["ALL"] ["no-new-privileges:true"] '):
        raise SystemExit(f"FAIL restrições do contêiner {service}")
    ports = json.loads(inspect.split(" ", 3)[3])
    check(
        ports == {f"{port}/tcp": [{"HostIp": "127.0.0.1", "HostPort": str(port)}]},
        f"{service} rootfs somente leitura, cap_drop, no-new-privileges e loopback",
    )
    identity = compose(
        "exec", "-T", service, "python", "-c", "import os; print(os.getuid(), os.getgid())"
    )
    check(identity.stdout.strip() == "10001 10001", f"{service} UID/GID")
    process = compose("exec", "-T", service, "cat", "/proc/1/status").stdout
    fields = dict(line.split(":", 1) for line in process.splitlines() if ":" in line)
    check(
        int(fields["CapEff"].strip(), 16) == 0 and fields["NoNewPrivs"].strip() == "1",
        f"{service} capabilities efetivas e no-new-privileges",
    )


def notebook_volume(container):
    return subprocess.check_output(
        [
            "docker",
            "inspect",
            "--format",
            '{{range .Mounts}}{{if eq .Destination "/notebooks"}}{{.Name}}{{end}}{{end}}',
            container,
        ],
        text=True,
    ).strip()


def main():
    project = f"gate2-{secrets.token_hex(8)}"
    password = secrets.token_urlsafe(32)
    digest = subprocess.check_output(
        [
            sys.executable,
            "-c",
            "import sys; from jupyter_server.auth import passwd; "
            "print(passwd(sys.stdin.read(), algorithm='argon2'))",
        ],
        input=password,
        text=True,
    ).strip()
    check(digest.startswith("argon2:$argon2id$"), "credencial sintética Argon2id")
    env = os.environ.copy()
    for name in ("PYTHON_IMAGE", "UV_IMAGE", "COMPOSE_ENV_FILES"):
        env.pop(name, None)
    env["JUPYTER_PASSWORD_HASH"] = digest
    print(f"Projeto e volume temporários: {project}, {project}_notebooks", flush=True)

    def compose(*args, timeout=120):
        result = subprocess.run(
            [
                "docker",
                "compose",
                "-f",
                "compose.yaml",
                "--env-file",
                "/dev/null",
                "-p",
                project,
                "--profile",
                "lab",
                *args,
            ],
            env=env,
            text=True,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
        if result.returncode and args[0] != "run":
            raise SystemExit(f"FAIL Docker Compose {args[0]} (exit {result.returncode})")
        return result

    validated = False
    try:
        compose("build", "lab", timeout=900)
        result = compose("run", "--rm", "--no-deps", "-T", "-e", "JUPYTER_PASSWORD_HASH=", "lab")
        check(
            result.returncode != 0 and "Configure JUPYTER_PASSWORD_HASH" in result.stderr,
            "Lab recusa inicialização sem hash obrigatório",
        )
        compose("up", "-d", "--no-build", "app", "lab")
        for service, port in (("app", 8501), ("lab", 8888)):
            check_runtime(compose, service, port)
        print("IDs das imagens APP/LAB", compose("images", "-q", "app", "lab").stdout.split())
        wait_for_lab()

        anonymous, _ = session()
        status, headers, _ = request(anonymous, "/lab", follow=False)
        check(status in (302, 303) and headers["Location"].startswith("/login"), "UI sem sessão")
        check(
            request(anonymous, "/api/contents", follow=False)[0] in (401, 403),
            "API de conteúdo sem sessão",
        )
        check_login(password + "-wrong", expected=False)
        client = check_login(password, expected=True)
        compose("exec", "-T", "lab", "python", "-c", NOTEBOOK_TEST)
        status, _, body = request(client, CONTENTS)
        check(status == 200, "notebook salvo e acessível pela API")
        notebook = json.loads(body)["content"]
        check(
            notebook["cells"][0]["outputs"][0]["text"].strip() == "gate2-synthetic",
            "kernel Python 3.12 e imports do notebook sintético",
        )
        fingerprint = hashlib.sha256(json.dumps(notebook, sort_keys=True).encode()).hexdigest()
        previous = compose("ps", "-q", "lab").stdout.strip()
        check(notebook_volume(previous) == f"{project}_notebooks", "volume isolado do Lab")
        compose("up", "-d", "--no-build", "--no-deps", "--force-recreate", "lab")
        wait_for_lab()
        current = compose("ps", "-q", "lab").stdout.strip()
        check(current and current != previous, "contêiner Lab recriado")
        check(notebook_volume(current) == f"{project}_notebooks", "mesmo volume após recriação")
        client = check_login(password, expected=True)
        status, _, body = request(client, CONTENTS)
        check(status == 200 and json.loads(body)["content"] == notebook, "notebook persistente")
        print(f"SHA256 notebook sintético {fingerprint}")
        compose("exec", "-T", "lab", "rm", "/notebooks/gate2-synthetic.ipynb")
        validated = True
    finally:
        # Keep the isolated volume if validation failed before persistence.
        compose("down", "--remove-orphans")
        if validated:
            subprocess.run(["docker", "volume", "rm", f"{project}_notebooks"], check=True)


if __name__ == "__main__":
    main()
