#!/usr/bin/env python3
"""Cria/atualiza no Control Room a arvore de Task Bots que existe localmente.

Entrada: o JSON do bot main e o id da pasta raiz no Automation Anywhere.
O script descobre os filhos recursivamente pelos nos TaskBot.runTask, espelha a
estrutura de pastas local dentro da pasta raiz informada, cria o que falta e
sobe o conteudo de cada bot.

O tenant nao e argumento: vem de AA_BASE_URL no .env. Assim o mesmo comando sobe
para dev, qa ou prod so trocando o .env.

Uso:
    uv run python tools/deploy_bots.py --main Automations/Demo/RpaChallengeDemo/MAIN_RpaChallengeDemo.json --folder 102837113

    # nada e enviado sem --apply; por padrao roda em simulacao
    uv run python tools/deploy_bots.py --main ... --folder 102837113 --apply

Credenciais:
    Lidas de .env na raiz do repositorio. Nunca passe token por argumento.
    Se a sessao expirar no meio (HTTP 401), o script para, pede um token novo
    no terminal, refaz a chamada que falhou e continua de onde estava. O valor
    digitado nao e ecoado nem gravado em disco.
        AA_BASE_URL=https://seu-tenant.my.automationanywhere.digital
        AA_AUTH_TOKEN=...
    O token e enviado no header x-authorization e nunca e impresso.

Antes de qualquer chamada HTTP, o script roda tools/validate_bot.py sobre todos os
bots do grafo e sobre o manifest. Qualquer problema aborta o deploy; nada sobe.

Depois de cada PUT o script confere duas vezes: metadados (size > 0) e o conteudo
relido do Control Room, comparado com o que foi enviado em variaveis, numero de
nos e versoes de pacote. Criar o bot e subir conteudo sao chamadas diferentes: a
criacao sempre devolve size=0, e size > 0 so prova que gravou alguma coisa -
quem mostra o que o AA realmente aceitou e a releitura do conteudo.

Placeholder de versao em packages[].version e resolvido pelo catalogo do Control
Room (POST /v3/packages/package/list) antes do envio. Versao de pacote nunca e
chutada: se o nome nao existir no catalogo, o deploy para.

O script NAO executa bot nenhum. Deploy e execucao sao operacoes separadas.

Endpoints usados (todos verificados por cURL real):
    POST /v3/packages/package/list                             catalogo de pacotes
    POST /v2/repository/folders/{parent_id}/list               listar conteudo da pasta
    POST /v2/repository/folders/{parent_id}                    criar pasta
    POST /v2/repository/files                                  criar bot
    PUT  /v2/repository/files/{id}/content?hasErrors=false     subir conteudo
    PUT  /v2/repository/files/{id}/dependencies                declarar filhos (HAR)
    POST /v2/repository/files  (metadata: true)                print do Recorder (cliente do Bot Agent)
    PUT  /v2/repository/files/{metadata_id}/content            bytes do PNG (cliente do Bot Agent)
    GET  /v2/repository/files/{id}/content                     reler conteudo
    GET  /v2/repository/files/{id}                             metadados

A listagem e a fonte de verdade do que ja existe no Control Room: pasta ou bot
encontrado pelo nome e reaproveitado em vez de recriado, mesmo sem estado local.
O .aa-deploy-state.json e so um atalho que evita listagens repetidas.
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
import re
import sys
import threading
import time
import struct
import uuid
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_bot  # noqa: E402  (mesmo diretorio deste script)

# ---------------------------------------------------------------- constantes

STATE_FILE = ".aa-deploy-state.json"
TASKBOT_CONTENT_TYPE = "application/vnd.aa.taskbot"
DEFAULT_TAGS = [{"namespace": "INTENDED_TARGET", "value": "WINDOWS"}]

# VERIFICADO por cURL: POST /v2/repository/folders/{parent_id} com {"folderName": "..."}
CREATE_FOLDER_PATH = "/v2/repository/folders/{parent_id}"
FOLDER_TYPE = "application/vnd.aa.directory"
# VERIFICADO por cURL: POST /v2/repository/folders/{parent_id}/list
LIST_FOLDER_PATH = "/v2/repository/folders/{parent_id}/list"
LIST_PAGE_SIZE = 100
# Validade assumida do token quando o Control Room nao informa (segundos).
TTL_PADRAO = 1199

# VERIFICADO por cURL: POST /v3/packages/package/list
LIST_PACKAGES_PATH = "/v3/packages/package/list"
# VERIFICADO por HAR do Bot Editor: PUT /v2/repository/files/{id}/dependencies com
# {"childFileIds": [...]}, resposta "OK". O Editor manda depois de todo save, com a
# lista COMPLETA de filhos (vazia quando nao ha runTask): o request substitui a lista.
DEPENDENCIES_PATH = "/v2/repository/files/{file_id}/dependencies"
# Print do Recorder (uiObject.capture). Rota lida do cliente do proprio Bot Agent
# (ServerRepositoryClientImpl, bot-command-recorder 5.11.0): dois passos.
#   1. POST /v2/repository/files  {"name": "<uuid>.png", "metadata": true,
#      "parentFileId": <id do bot>, "contentType": "image/png", "isExpirable": false}
#   2. PUT  /v2/repository/files/{id do arquivo criado}/content  com os bytes do PNG
# Leitura (verificada por HAR): GET /v2/repository/files/{bot}/metadata/content?path=<nome>
# O PNG fica no arquivo do bot enquanto o conteudo do bot apontar para ele.
SCREENSHOT_MAP = "elementos-mapeados.txt"   # gerado por map_*.py dentro de <modulo>/Screenshots/
# Marcadores de versao que precisam ser resolvidos no Control Room antes do PUT.
VERSION_PLACEHOLDERS = ("", "REPLACE_WITH_CONTROL_ROOM_PACKAGE_VERSION",
                        "REPLACE_WITH_CONTROL_ROOM_VERSION")

FOLDER_ID_RE = re.compile(r"/folders/(\d+)")
MAX_DEPTH = 50


class DeployError(RuntimeError):
    pass


# ---------------------------------------------------------------- .env / HTTP

def load_env(repo_root: Path) -> dict:
    """Le .env da raiz. Sem expansao de shell, sem sobrescrever o ambiente."""
    env = {}
    path = repo_root / ".env"
    if path.is_file():
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            env[key.strip()] = value.strip().strip('"').strip("'")
    for key in ("AA_BASE_URL", "AA_AUTH_TOKEN", "AA_LOGIN_MODE", "AA_USERNAME",
                "AA_PASSWORD", "AA_API_KEY", "AA_MULTIPLE_LOGIN", "AA_MAX_PARALLEL"):
        if os.environ.get(key):
            env[key] = os.environ[key]

    if not env.get("AA_BASE_URL"):
        raise DeployError("faltando AA_BASE_URL. Crie %s a partir de .env.example." % path)
    env["AA_BASE_URL"] = env["AA_BASE_URL"].rstrip("/")

    modo = (env.get("AA_LOGIN_MODE") or ("api" if env.get("AA_USERNAME") else "manual")).lower()
    if modo not in ("api", "manual"):
        raise DeployError("AA_LOGIN_MODE deve ser api ou manual, recebi %r" % modo)
    env["AA_LOGIN_MODE"] = modo

    if modo == "api":
        faltando = [k for k in ("AA_USERNAME",) if not env.get(k)]
        if not env.get("AA_API_KEY") and not env.get("AA_PASSWORD"):
            faltando.append("AA_API_KEY ou AA_PASSWORD")
        if faltando:
            raise DeployError(
                "AA_LOGIN_MODE=api exige %s em %s." % (", ".join(faltando), path))
    elif not env.get("AA_AUTH_TOKEN"):
        raise DeployError(
            "AA_LOGIN_MODE=manual exige AA_AUTH_TOKEN em %s. Para o script se autenticar "
            "sozinho, use AA_LOGIN_MODE=api com AA_USERNAME e AA_API_KEY." % path)
    return env


def credenciais_de(env: dict) -> dict:
    """Extrai do .env o que o cliente precisa para se autenticar."""
    bruto = (env.get("AA_MULTIPLE_LOGIN") or "false").strip().lower()
    return {
        "mode": env.get("AA_LOGIN_MODE", "manual"),
        "username": env.get("AA_USERNAME"),
        "password": env.get("AA_PASSWORD"),
        "api_key": env.get("AA_API_KEY"),
        "multiple_login": bruto in ("1", "true", "yes", "sim"),
    }


class ControlRoom:
    """Cliente minimo. So os verbos que o deploy precisa."""

    def __init__(self, base_url: str, token: str = None, dry_run: bool = True, credenciais=None):
        self._base = base_url
        self._token = token
        self._cred = credenciais or {"mode": "manual"}
        self._expira_em = 0.0   # epoch em que o token atual deixa de valer
        # Com leitura em paralelo, varias threads chegam no vencimento juntas.
        # O lock faz uma autenticar e as outras aproveitarem o token novo.
        self._lock_auth = threading.Lock()
        self.autenticacoes = 0
        self.dry_run = dry_run
        self.calls = []
        self._listing_cache = {}
        self._packages = None
        self.token_renovado = 0

    def autentica(self) -> bool:
        """POST /v2/authentication com as credenciais do .env.

        Prefere apiKey a password: a chave e revogavel e tem validade propria
        (o Control Room devolve apiKeyExpirationTime no login). O token vem com
        ttlSeconds (1199 no ambiente observado, ~20 min), guardado para renovar
        antes de vencer em vez de esperar o 401.
        """
        if self._cred.get("mode") != "api":
            return False
        corpo = {"username": self._cred["username"],
                 "multipleLogin": bool(self._cred.get("multiple_login"))}
        if self._cred.get("api_key"):
            corpo["apiKey"] = self._cred["api_key"]
        else:
            corpo["password"] = self._cred["password"]

        url = self._base + "/v2/authentication"
        req = urllib.request.Request(url, data=json.dumps(corpo).encode("utf-8"), method="POST")
        req.add_header("accept", "application/json")
        req.add_header("content-type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                dados = json.loads(resp.read().decode("utf-8") or "{}")
        except urllib.error.HTTPError as exc:
            detalhe = exc.read().decode("utf-8", "replace")[:300]
            raise DeployError(
                "autenticacao falhou: HTTP %s. Confira AA_USERNAME e AA_API_KEY no .env. %s"
                % (exc.code, detalhe)) from None
        except urllib.error.URLError as exc:
            raise DeployError("autenticacao falhou: rede: %s" % exc.reason) from None

        token = dados.get("token")
        if not token:
            raise DeployError("autenticacao nao devolveu token")
        self._token = token
        # Observado: com apiKey o ttlSeconds pode vir "0". Tratar como ausente,
        # senao o cliente reautentica a cada 30 segundos sem necessidade.
        try:
            ttl = int(dados.get("ttlSeconds") or 0)
        except (TypeError, ValueError):
            ttl = 0
        if ttl <= 0:
            ttl = TTL_PADRAO
        # Renova com folga: o relogio do cliente e o do servidor nao batem.
        self._expira_em = time.time() + max(ttl - 60, 30)
        self.autenticacoes += 1
        usuario = (dados.get("user") or {}).get("username", self._cred["username"])
        self._record("POST", "/v2/authentication")
        # Uma linha por autenticacao, nao por renovacao silenciosa.
        if self.autenticacoes == 1:
            print("autenticado como %s (token vale %ss)" % (usuario, ttl), file=sys.stderr)
        return True

    def _garante_token(self):
        """Autentica antes da primeira chamada e renova antes de o token vencer."""
        if self._cred.get("mode") != "api":
            return
        if self._token and time.time() < self._expira_em:
            return
        with self._lock_auth:
            # Outra thread pode ter renovado enquanto esta esperava o lock.
            if not self._token or time.time() >= self._expira_em:
                self.autentica()

    def renova_token(self, motivo: str) -> bool:
        """Pede um token novo no terminal e devolve True quando recebeu.

        So e usado em AA_LOGIN_MODE=manual. No modo api o cliente se
        reautentica sozinho e nao incomoda ninguem.
        """
        if self._cred.get("mode") == "api":
            return self.autentica()
        if not sys.stdin.isatty():
            return False
        print("\n" + "-" * 70, file=sys.stderr)
        print("SESSAO EXPIRADA: %s" % motivo, file=sys.stderr)
        print("Pegue o x-authorization atual no Control Room (F12 > Network > qualquer", file=sys.stderr)
        print("request > Headers) e cole abaixo. Enter vazio aborta.", file=sys.stderr)
        print("-" * 70, file=sys.stderr)
        try:
            novo = getpass.getpass("novo AA_AUTH_TOKEN (nao aparece na tela): ").strip()
        except (EOFError, KeyboardInterrupt):
            print("", file=sys.stderr)
            return False
        if not novo:
            return False
        self._token = novo
        self.token_renovado += 1
        print("token trocado, refazendo a chamada que falhou...\n", file=sys.stderr)
        return True

    def _request(self, method: str, path: str, body=None, content_type="application/json",
                 accept="application/json", _ja_renovou=False):
        self._garante_token()
        url = self._base + path
        data = None
        if body is not None:
            data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("accept", accept)
        req.add_header("x-authorization", self._token)
        if data is not None:
            req.add_header("content-type", content_type)
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                raw = resp.read().decode("utf-8") or "{}"
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:600]
            # 401 nao e erro de conteudo: e o token que venceu. Pede outro e
            # refaz exatamente esta chamada, uma vez.
            if exc.code == 401 and not _ja_renovou and self.renova_token(
                    "%s %s devolveu 401" % (method, path)):
                return self._request(method, path, body, content_type, accept, _ja_renovou=True)
            raise DeployError("%s %s -> HTTP %s: %s" % (method, path, exc.code, detail)) from None
        except urllib.error.URLError as exc:
            raise DeployError("%s %s -> falha de rede: %s" % (method, path, exc.reason)) from None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {"raw": raw}

    def _record(self, label: str, path: str):
        self.calls.append("%s %s" % (label, path))

    def get_file(self, file_id: str):
        self._record("GET", "/v2/repository/files/%s" % file_id)
        if self.dry_run:
            return None
        return self._request("GET", "/v2/repository/files/%s" % file_id)

    def list_folder(self, parent_id: str):
        """Conteudo direto da pasta: subpastas e arquivos. Pagina ate o total.

        Verificado por cURL. Cache por pasta: uma listagem serve para achar a
        subpasta e, depois, o bot que ja existe dentro dela.
        """
        if parent_id in self._listing_cache:
            return self._listing_cache[parent_id]

        path = LIST_FOLDER_PATH.format(parent_id=parent_id)
        self._record("POST", "%s (listagem)" % path)
        if self.dry_run:
            self._listing_cache[parent_id] = []
            return []

        items, offset = [], 0
        while True:
            body = {
                "fields": [],
                "filter": None,
                "sort": [
                    {"field": "directory", "direction": "desc"},
                    {"field": "typeLabel", "direction": "desc"},
                    {"field": "name", "direction": "asc"},
                ],
                "page": {"offset": offset, "length": LIST_PAGE_SIZE},
            }
            payload = self._request("POST", path, body)
            page = payload.get("page") or {}
            chunk = payload.get("list") or []
            items.extend(chunk)
            total = int(page.get("total") or len(items))
            offset += len(chunk)
            if not chunk or offset >= total:
                break

        self._listing_cache[parent_id] = items
        return items

    def list_packages(self):
        """Catalogo de pacotes do Control Room, paginado. Devolve {nome: versao}."""
        if self._packages is not None:
            return self._packages
        self._record("POST", "%s (catalogo de pacotes)" % LIST_PACKAGES_PATH)
        if self.dry_run:
            self._packages = {}
            return self._packages

        versions, offset = {}, 0
        while True:
            body = {
                "filterRequest": {
                    "fields": [],
                    "filter": None,
                    "sort": [{"field": "label", "direction": "asc"}],
                    "page": {"offset": offset, "length": LIST_PAGE_SIZE},
                },
                "includeDownloadUrls": False,
            }
            payload = self._request("POST", LIST_PACKAGES_PATH, body)
            chunk = payload.get("list") or []
            for item in chunk:
                name, version = item.get("name"), item.get("packageVersion")
                # DEFAULT e a versao ativa; nao deixar outra sobrescrever.
                if name and version and (name not in versions or item.get("status") == "DEFAULT"):
                    versions[name] = version
            page = payload.get("page") or {}
            total = int(page.get("total") or len(versions))
            offset += len(chunk)
            if not chunk or offset >= total:
                break

        self._packages = versions
        return versions

    def remember_child(self, parent_id: str, item: dict):
        """Mantem o cache coerente apos uma criacao, sem relistar a pasta."""
        if parent_id in self._listing_cache and isinstance(item, dict):
            self._listing_cache[parent_id].append(item)

    @staticmethod
    def find_child(listing, name: str, folder: bool):
        """Acha um filho pelo nome. folder=True para subpasta, False para bot."""
        for item in listing or []:
            if item.get("name") == name and bool(item.get("folder")) == folder:
                return item
        return None

    def create_folder(self, name: str, parent_folder_id: str):
        """POST /v2/repository/folders/{parent_id} com {"folderName": ...}. Verificado por cURL."""
        path = CREATE_FOLDER_PATH.format(parent_id=parent_folder_id)
        self._record("POST", "%s (folder %s)" % (path, name))
        if self.dry_run:
            return {"id": "DRYRUN-%s" % name, "name": name, "folder": True}
        return self._request("POST", path, {"folderName": name})

    def create_file(self, name: str, parent_folder_id: str, content_type: str, description=""):
        body = {
            "contentType": content_type,
            "name": name,
            "description": description,
            "parentFolderId": str(parent_folder_id),
            "tags": DEFAULT_TAGS,
        }
        self._record("POST", "/v2/repository/files (%s %s)" % (content_type.split(".")[-1], name))
        if self.dry_run:
            return {"id": "DRYRUN-%s" % name, "path": "<dry-run>/%s" % name, "name": name}
        return self._request("POST", "/v2/repository/files", body)

    def get_content(self, file_id: str):
        """GET /v2/repository/files/{id}/content com accept do taskbot. O que o AA guardou."""
        path = "/v2/repository/files/%s/content" % file_id
        self._record("GET", path)
        if self.dry_run:
            return None
        # Passa pelo _request para herdar a renovacao de token no 401.
        resposta = self._request("GET", path, accept=TASKBOT_CONTENT_TYPE)
        if isinstance(resposta, dict) and set(resposta) == {"raw"}:
            raise DeployError("GET %s devolveu conteudo que nao e JSON (%d bytes)" % (
                path, len(resposta["raw"])))
        return resposta

    def put_content(self, file_id: str, document: dict):
        # hasErrors=false: o parametro grava no repositorio o estado de erro do
        # bot. Com true o Control Room marca o bot como tendo erro e a marca
        # fica depois do PUT, mesmo com conteudo valido. O Bot Editor envia
        # false ao salvar um bot sao, e e isso que queremos aqui.
        path = "/v2/repository/files/%s/content?hasErrors=false" % file_id
        self._record("PUT", path)
        if self.dry_run:
            return {"id": file_id, "dryRun": True}
        payload = json.dumps(document, ensure_ascii=False).encode("utf-8")
        response = self._request("PUT", path, payload, content_type=TASKBOT_CONTENT_TYPE)
        # A API pode responder 200 e ainda assim sinalizar problema no corpo.
        if isinstance(response, dict):
            for key in ("errorCode", "errorMessage", "message", "code"):
                if response.get(key):
                    raise DeployError("PUT de conteudo respondeu com %s=%r (id=%s)" % (
                        key, response[key], file_id))
        return response

    def upload_metadata_png(self, bot_id: str, png: bytes, label: str):
        """Sobe um PNG como metadata do bot e devolve o nome que vai no capture."""
        name = "%s.png" % uuid.uuid4()
        body = {"name": name, "metadata": True, "parentFileId": str(bot_id),
                "contentType": "image/png", "isExpirable": False}
        self._record("POST", "/v2/repository/files (metadata png %s)" % label)
        self._record("PUT", "/v2/repository/files/<metadata>/content (%d bytes)" % len(png))
        if self.dry_run:
            return name
        created = self._request("POST", "/v2/repository/files", body)
        meta_id = str((created or {}).get("id") or "")
        if not meta_id:
            raise DeployError("criacao do metadata %s nao devolveu id: %r" % (label, created))
        self._request("PUT", "/v2/repository/files/%s/content" % meta_id, png, content_type="image/png")
        return (created or {}).get("name") or name

    def put_dependencies(self, file_id: str, child_ids):
        """Declara os filhos do bot, como o Bot Editor faz depois de salvar.

        child_ids precisa ser a lista completa: o request substitui a anterior.
        """
        path = DEPENDENCIES_PATH.format(file_id=file_id)
        self._record("PUT", "%s %s" % (path, list(child_ids)))
        if self.dry_run:
            return "OK"
        body = {"childFileIds": [str(c) for c in child_ids]}
        return self._request("PUT", path, body)


# ---------------------------------------------------------------- grafo local

def parse_folder_id(value: str) -> str:
    """So o id numerico da pasta. O tenant vem de AA_BASE_URL no .env."""
    value = value.strip()
    if value.isdigit():
        return value
    match = FOLDER_ID_RE.search(value)
    hint = (" O id dessa URL e %s." % match.group(1)) if match else ""
    raise DeployError(
        "--folder aceita so o id numerico da pasta, nao uma URL.%s\n"
        "O tenant vem de AA_BASE_URL no .env; no Control Room o id e o ultimo "
        "trecho de .../folders/<id>." % hint)


def iter_nodes(nodes):
    for node in nodes or []:
        if not isinstance(node, dict):
            continue
        yield node
        yield from iter_nodes(node.get("children"))
        for branch in node.get("branches") or []:
            if isinstance(branch, dict):
                yield from iter_nodes(branch.get("nodes") or branch.get("children"))


def child_references(document: dict):
    """Caminhos dos filhos LOCAIS citados em taskbotFile, na ordem em que aparecem.

    Uma referencia que ja e URI de repositorio (repository:///...) aponta para um
    bot que ja existe no Control Room (ex.: commons do framework, como o log). Ela
    nao tem .json local, nao entra no grafo de deploy e e enviada como esta.
    """
    refs = []
    for node in iter_nodes(document.get("nodes")):
        if node.get("packageName") != "TaskBot" or node.get("commandName") != "runTask":
            continue
        for attr in node.get("attributes") or []:
            if attr.get("name") != "taskbot":
                continue
            ref = ((attr.get("value") or {}).get("taskbotFile") or {}).get("string")
            if ref and not ref.startswith("repository:///"):
                refs.append(ref)
    return refs


def find_repo_root(main_path: Path, anchor: str) -> Path:
    """Sobe a partir do main ate a pasta que CONTEM o diretorio ancora (ex.: Automations)."""
    for parent in main_path.resolve().parents:
        if (parent / anchor).is_dir():
            return parent
    raise DeployError(
        "nao achei a pasta %r subindo a partir de %s. Use --repo-root." % (anchor, main_path))


def resolve_reference(ref: str, repo_root: Path) -> Path:
    """Converte 'Automations\\Commons\\X\\Bot' no .json local correspondente."""
    rel = ref.replace("\\", "/").strip("/")
    candidate = repo_root / rel
    for path in (candidate.with_suffix(".json"), candidate):
        if path.is_file():
            return path.resolve()
    raise DeployError(
        "referencia %r nao casa com nenhum arquivo sob %s (procurei %s.json)" % (ref, repo_root, candidate))


def build_graph(main_path: Path, repo_root: Path):
    """Devolve (ordem topologica folhas-primeiro, docs por caminho, arestas)."""
    docs, edges, order, state = {}, {}, [], {}

    def visit(path: Path, trail):
        key = str(path)
        if state.get(key) == "done":
            return
        if state.get(key) == "open":
            raise DeployError("ciclo de dependencia: %s" % " -> ".join(
                [Path(p).name for p in trail] + [path.name]))
        if len(trail) > MAX_DEPTH:
            raise DeployError("profundidade acima de %d em %s" % (MAX_DEPTH, path.name))
        state[key] = "open"
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise DeployError("JSON invalido em %s: %s" % (path, exc)) from None
        docs[key] = document
        children = []
        for ref in child_references(document):
            child = resolve_reference(ref, repo_root)
            children.append((ref, child))
            visit(child, trail + [key])
        edges[key] = children
        state[key] = "done"
        order.append(key)

    visit(main_path.resolve(), [])
    return order, docs, edges


# ---------------------------------------------------------------- estado local

def load_state(path: Path) -> dict:
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"folders": {}, "bots": {}}


def save_state(path: Path, state: dict, dry_run: bool):
    if dry_run:
        return
    path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- deploy

def ensure_folder(cr: ControlRoom, state: dict, root_id: str, rel_dir: Path, log) -> str:
    """Garante a cadeia de pastas sob root_id e devolve o id da ultima."""
    parent_id = root_id
    walked = []
    for part in rel_dir.parts:
        walked.append(part)
        cache_key = "%s/%s" % (root_id, "/".join(walked))
        known = state["folders"].get(cache_key)
        if known:
            parent_id = known
            continue

        existing = cr.find_child(cr.list_folder(parent_id), part, folder=True)
        if existing:
            found = str(existing.get("id"))
            log("  = pasta %-28s id=%s" % ("/".join(walked), found))
        else:
            created = cr.create_folder(part, parent_id)
            found = str(created.get("id"))
            cr.remember_child(parent_id, {"id": found, "name": part, "folder": True,
                                          "path": created.get("path")})
            log("  + pasta %-28s id=%s" % ("/".join(walked), found))

        state["folders"][cache_key] = found
        parent_id = found
    return parent_id


def needs_resolution(version) -> bool:
    """True quando a versao e placeholder ou esta vazia."""
    value = str(version or "").strip()
    return value in VERSION_PLACEHOLDERS or value.startswith("REPLACE_")


def resolve_package_versions(document: dict, cr: ControlRoom, policy: str, pins: dict, log):
    """Decide a versao de cada pacote. Devolve (documento, mudou).

    Politica:
      - sem versao / placeholder  -> sempre busca a versao atual do Control Room
        (e o caso de bot novo: nasce na ultima versao disponivel);
      - versao real ja presente   -> mantida, porque e a versao com que o robo
        esta publicado hoje. Atualizar pacote so quando pedido;
      - --packages latest         -> troca tudo pela versao atual do catalogo;
      - --package-version N=X     -> fixa X para o pacote N.
    """
    packages = document.get("packages") or []
    if not packages:
        return document, False

    def wanted(pkg):
        name = pkg.get("name")
        if name in pins:
            return "pin"
        if needs_resolution(pkg.get("version")):
            return "resolve"
        if policy == "latest":
            return "latest"
        return "keep"

    actions = {pkg.get("name"): wanted(pkg) for pkg in packages}
    if all(a == "keep" for a in actions.values()):
        return document, False

    if cr.dry_run:
        for name, action in actions.items():
            if action != "keep":
                log("    pacote %s: %s (resolvido no --apply)" % (name, action))
        return document, False

    catalog = cr.list_packages()
    patched = json.loads(json.dumps(document))
    changed = False
    for pkg in patched.get("packages") or []:
        name = pkg.get("name")
        action = actions.get(name, "keep")
        if action == "keep":
            log("    pacote %s %s (mantido)" % (name, pkg.get("version")))
            continue
        if action == "pin":
            new = pins[name]
            if new not in ("latest",) and catalog and new not in catalog.values():
                log("    aviso: versao %s de %s nao aparece no catalogo" % (new, name))
            if new == "latest":
                new = catalog.get(name)
        else:
            new = catalog.get(name)
        if not new:
            raise DeployError(
                "pacote %r nao esta no catalogo deste Control Room (%d pacotes lidos). "
                "Confira o nome exato em %s." % (name, len(catalog), LIST_PACKAGES_PATH))
        if new != pkg.get("version"):
            log("    pacote %s %s -> %s" % (name, pkg.get("version"), new))
            pkg["version"] = new
            changed = True
    return patched, changed


def parse_pins(values):
    """--package-version TaskBot=3.4.5 ou TaskBot=latest."""
    pins = {}
    for raw in values or []:
        if "=" not in raw:
            raise DeployError("--package-version espera Nome=versao, recebi %r" % raw)
        name, _, version = raw.partition("=")
        pins[name.strip()] = version.strip()
    return pins


def verify_upload(cr: ControlRoom, file_id: str, name: str, sent: dict, log, strict=True):
    """Le de volta o que o Control Room guardou e compara com o que foi enviado.

    size > 0 so prova que gravou alguma coisa. A leitura do conteudo mostra o que
    o AA realmente aceitou: variavel descartada, no sumido, versao de pacote trocada.
    """
    if cr.dry_run:
        return

    meta = cr.get_file(file_id) or {}
    size = str(meta.get("size", "0"))
    if size in ("", "0"):
        raise DeployError(
            "%s (id=%s) continua com size=0 depois do PUT: o conteudo nao foi gravado. "
            "Nada mais sera enviado." % (name, file_id))
    log("  . gravado                 size=%s version=%s" % (size, meta.get("version", "?")))
    if meta.get("hasErrors"):
        log("  ! o Control Room marcou este bot com erro (hasErrors=true). "
            "Abra no Bot Editor: provavelmente ha acao ou variavel que ele nao aceitou.")

    stored = cr.get_content(file_id)
    if not isinstance(stored, dict):
        log("  ! nao consegui reler o conteudo para conferir")
        return

    sent_vars = [v.get("name") for v in sent.get("variables") or []]
    got_vars = [v.get("name") for v in stored.get("variables") or []]
    sent_nodes = len(list(iter_nodes(sent.get("nodes"))))
    got_nodes = len(list(iter_nodes(stored.get("nodes"))))
    sent_pkgs = {p.get("name"): p.get("version") for p in sent.get("packages") or []}
    got_pkgs = {p.get("name"): p.get("version") for p in stored.get("packages") or []}

    diffs = []
    faltando = [v for v in sent_vars if v not in got_vars]
    sobrando = [v for v in got_vars if v not in sent_vars]
    if faltando:
        diffs.append("variaveis que o AA nao guardou: %s" % faltando)
    if sobrando:
        diffs.append("variaveis que o AA adicionou: %s" % sobrando)
    if sent_nodes != got_nodes:
        diffs.append("nos: enviei %d, voltaram %d" % (sent_nodes, got_nodes))
    if sent_pkgs != got_pkgs:
        diffs.append("packages: enviei %s, voltaram %s" % (sent_pkgs, got_pkgs))

    if not diffs:
        log("  . conferido               vars=%d nodes=%d (identico ao enviado)" % (
            len(got_vars), got_nodes))
        return

    for d in diffs:
        log("  ! %s" % d)
    if strict:
        raise DeployError(
            "%s (id=%s): o que o Control Room guardou nao bate com o que foi enviado. "
            "Nada mais sera enviado. Rode com --no-strict-verify para continuar mesmo assim."
            % (name, file_id))


def repository_uri(repo_path: str) -> str:
    """Caminho de repositorio -> URI que o taskbotFile exige.

    Verificado em bot real: "repository:///" + caminho em BARRAS, com cada
    segmento URL-encoded (espaco vira %20). Nao e o caminho com contrabarra que
    o /files devolve em "path"; esse formato nao amarra o filho.
    """
    if not repo_path:
        return repo_path
    if repo_path.startswith("repository:///"):
        return repo_path
    partes = [p for p in repo_path.replace("\\", "/").split("/") if p]
    return "repository:///" + "/".join(urllib.parse.quote(p, safe="") for p in partes)


def taskbot_uris(document: dict):
    """URIs de taskbotFile do documento ja reescrito, na ordem, sem repetir."""
    seen = []
    for node in iter_nodes(document.get("nodes")):
        if node.get("packageName") != "TaskBot" or node.get("commandName") != "runTask":
            continue
        for attr in node.get("attributes") or []:
            if attr.get("name") != "taskbot":
                continue
            uri = ((attr.get("value") or {}).get("taskbotFile") or {}).get("string")
            if uri and uri not in seen:
                seen.append(uri)
    return seen


def uri_segments(uri_or_path: str):
    """'repository:///A%20B/C' ou 'A B\\C' -> ['A B', 'C']."""
    value = uri_or_path or ""
    if value.startswith("repository:///"):
        value = urllib.parse.unquote(value[len("repository:///"):])
    return [p for p in value.replace("\\", "/").split("/") if p]


def root_segments_from(remote_path: str, rel: Path):
    """Caminho remoto da pasta raiz, deduzido de um bot que ja subiu.

    remote_path = <raiz>/<rel sem .json>. Devolve None se nao bater (dry-run).
    """
    remote = uri_segments(remote_path)
    local = list(rel.with_suffix("").parts)
    if len(remote) <= len(local) or [s.lower() for s in remote[-len(local):]] != [s.lower() for s in local]:
        return None
    return remote[:-len(local)]


def resolve_external_child(cr, root_id: str, root_segments, uri: str):
    """Id de um bot que ja existe no Control Room, pelo caminho, a partir da raiz.

    So resolve o que estiver DENTRO da pasta raiz do deploy, usando a listagem
    de pasta (verificada). Fora dela devolve None.
    """
    target = uri_segments(uri)
    if not root_segments or len(target) <= len(root_segments):
        return None
    if [s.lower() for s in target[:len(root_segments)]] != [s.lower() for s in root_segments]:
        return None
    rest = target[len(root_segments):]
    parent = root_id
    for folder in rest[:-1]:
        item = cr.find_child(cr.list_folder(parent), folder, folder=True)
        if not item:
            return None
        parent = str(item.get("id"))
    item = cr.find_child(cr.list_folder(parent), rest[-1], folder=False)
    return str(item.get("id")) if item else None


def child_file_ids(document: dict, uri_to_id: dict, cr, root_id: str, root_segments, log):
    """Lista completa de ids dos filhos, ou None se algum nao foi resolvido."""
    ids, missing = [], []
    for uri in taskbot_uris(document):
        file_id = uri_to_id.get(uri) or resolve_external_child(cr, root_id, root_segments, uri)
        if file_id:
            uri_to_id[uri] = file_id
            if file_id not in ids:
                ids.append(file_id)
        else:
            missing.append(uri)
    if missing:
        for uri in missing:
            log("  ! filho sem id resolvido: %s" % uri)
        return None
    return ids


def png_size(data: bytes):
    """(largura, altura) do cabecalho IHDR de um PNG."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise DeployError("arquivo nao e PNG")
    return struct.unpack(">II", data[16:24])


def load_screenshot_maps(repo_root: Path):
    """XPath -> {png, thumb, dom} de todo <modulo>/Screenshots/elementos-mapeados.txt."""
    shots = {}
    for mapa in repo_root.rglob(SCREENSHOT_MAP):
        try:
            data = json.loads(mapa.read_text(encoding="utf-8"))
        except Exception:
            continue
        for el in data.get("elements") or []:
            if el.get("matches") != 1 or not el.get("screenshot"):
                continue
            shots[el["xpath"]] = {"png": mapa.parent / el["screenshot"],
                                  "thumb": mapa.parent / el["thumbnail"], "dom": el["dom"]}
    return shots


def iter_ui_objects(nodes):
    """Todo uiObject do documento: Recorder e condicoes (Wait/If) que levam um."""
    def walk(obj):
        if isinstance(obj, dict):
            value = obj.get("value")
            if obj.get("name") == "uiObject" and isinstance(value, dict) and isinstance(value.get("uiObject"), dict):
                yield value["uiObject"]
            for v in obj.values():
                yield from walk(v)
        elif isinstance(obj, list):
            for v in obj:
                yield from walk(v)
    yield from walk(nodes)


def attach_screenshots(document: dict, file_id: str, cr, shots: dict, log):
    """Sobe o print de cada objeto sem capture e grava o capture no documento.

    Devolve quantos objetos ganharam capture. Objeto que ja tem capture e
    mantido: o PNG dele ja esta no arquivo do bot.
    """
    added = 0
    for ui in iter_ui_objects(document.get("nodes")):
        if ui.get("capture"):
            continue
        crit = (ui.get("criteria") or {}).get("DOMXPath") or {}
        xpath = (crit.get("value") or {}).get("string")
        shot = shots.get(xpath)
        if not shot or not shot["png"].is_file() or not shot["thumb"].is_file():
            continue
        png, thumb = shot["png"].read_bytes(), shot["thumb"].read_bytes()
        tw, th = png_size(thumb)
        dom = shot["dom"]
        screenshot_name = cr.upload_metadata_png(file_id, png, shot["png"].name)
        thumb_name = cr.upload_metadata_png(file_id, thumb, shot["thumb"].name)
        ui["capture"] = {
            "thumbnailMetadataPath": thumb_name,
            "screenshotMetadataPath": screenshot_name,
            "screenshotRectangle": {"x": dom["left"], "y": dom["top"], "width": dom["width"], "height": dom["height"]},
            "thumbnailRectangle": {"x": 0, "y": 0, "width": tw, "height": th},
            "securelyRecorded": False,
        }
        added += 1
        log("  ^ print anexado            %s" % shot["png"].stem)
    return added


def rewrite_references(document: dict, edges, remote_paths, log) -> dict:
    """Troca o caminho local em taskbotFile pelo caminho de repositorio do filho."""
    if not edges:
        return document
    mapping = {ref: repository_uri(remote_paths.get(str(child))) for ref, child in edges}
    patched = json.loads(json.dumps(document))
    for node in iter_nodes(patched.get("nodes")):
        if node.get("packageName") != "TaskBot" or node.get("commandName") != "runTask":
            continue
        for attr in node.get("attributes") or []:
            if attr.get("name") != "taskbot":
                continue
            taskbot_file = (attr.get("value") or {}).get("taskbotFile") or {}
            old = taskbot_file.get("string")
            new = mapping.get(old)
            if new and new != old:
                taskbot_file["string"] = new
                log("    taskbotFile %s -> %s" % (old, new))
    return patched


def deploy(args) -> int:
    main_path = Path(args.main).resolve()
    if not main_path.is_file():
        raise DeployError("main nao encontrado: %s" % main_path)

    repo_root = Path(args.repo_root).resolve() if args.repo_root else find_repo_root(main_path, args.anchor)
    env = load_env(repo_root)
    root_id = parse_folder_id(args.folder)

    # A arvore remota comeca aqui. Por padrao e repo_root/<anchor>, ou seja, a pasta
    # informada no Control Room recebe Commons/ e Demo/ direto, sem repetir Automations/.
    mirror_root = Path(args.mirror_root).resolve() if args.mirror_root else (repo_root / args.anchor)
    if not mirror_root.is_dir():
        raise DeployError("mirror-root nao existe: %s" % mirror_root)

    pins = parse_pins(args.package_version)
    dry_run = not args.apply
    cr = ControlRoom(env["AA_BASE_URL"], env.get("AA_AUTH_TOKEN"), dry_run=dry_run,
                     credenciais=credenciais_de(env))
    state_path = repo_root / (args.state or STATE_FILE)
    state = load_state(state_path)

    def log(msg):
        print(msg, flush=True)

    log("tenant   %s" % env["AA_BASE_URL"])
    log("pasta    %s" % root_id)
    log("raiz     %s" % repo_root)
    log("espelha  %s" % mirror_root)
    log("pacotes  %s%s" % (args.packages,
                           "  pinos: %s" % pins if pins else ""))
    log("modo     %s" % ("APPLY (escreve no Control Room)" if args.apply else "DRY-RUN (nada e enviado)"))
    log("")

    order, docs, edges = build_graph(main_path, repo_root)

    # Portao de qualidade: nada sobe se a validacao acusar problema.
    log("validando %d bot(s) antes de qualquer chamada..." % len(order))
    validator = validate_bot.load_validator()
    problems = validate_bot.validate_paths(
        [Path(k) for k in order], validator, log=lambda m: log("  " + m), base=repo_root)
    manifest_path = main_path.parent / "automation-manifest.json"
    if manifest_path.is_file():
        manifest_problems = validate_bot.check_manifest(
            json.loads(manifest_path.read_text(encoding="utf-8")))
        problems += len(manifest_problems)
        log("  %s  %s" % ("OK  " if not manifest_problems else "ERRO", manifest_path.name))
        for p in manifest_problems:
            log("          - %s" % p)
    if problems:
        raise DeployError(
            "%d problema(s) de validacao. Nada foi enviado ao Control Room. "
            "Corrija e rode de novo; para ver so a validacao: "
            "uv run python tools/validate_bot.py %s" % (problems, args.anchor))
    log("validacao OK\n")

    log("ordem de deploy (folhas primeiro):")
    for key in order:
        log("  %s" % Path(key).relative_to(repo_root))
    log("")
    log("pastas remotas sob %s: %s" % (root_id, ", ".join(sorted(
        {str(Path(k).relative_to(mirror_root).parent) for k in order if mirror_root in Path(k).parents}))))
    log("")

    remote_paths = {}
    shots = {} if args.no_screenshots else load_screenshot_maps(repo_root)
    uri_to_id = {}        # repository:/// -> id, dos bots deste deploy e dos externos ja achados
    root_segments = None  # caminho remoto da pasta raiz, deduzido do primeiro bot real
    for key in order:
        path = Path(key)
        try:
            rel = path.relative_to(mirror_root)
        except ValueError:
            raise DeployError(
                "%s esta fora de %s. Use --mirror-root para cobrir os dois ramos." % (path, mirror_root)) from None
        name = path.stem
        log("%s" % rel)

        folder_id = ensure_folder(cr, state, root_id, rel.parent, log)

        bot_key = str(rel).replace("\\", "/")
        entry = state["bots"].get(bot_key)
        existing = cr.find_child(cr.list_folder(folder_id), name, folder=False)

        if entry and entry.get("id"):
            file_id = entry["id"]
            remote_path = entry.get("path") or (existing or {}).get("path") or name
            log("  = bot no estado            id=%s" % file_id)
        elif existing:
            # Ja existe no Control Room sem estar no estado: adota em vez de duplicar.
            file_id = str(existing.get("id"))
            remote_path = existing.get("path") or name
            log("  = bot ja existia no AA     id=%s  (adotado)" % file_id)
        else:
            created = cr.create_file(name, folder_id, TASKBOT_CONTENT_TYPE)
            file_id = str(created.get("id"))
            remote_path = created.get("path") or name
            cr.remember_child(folder_id, {"id": file_id, "name": name, "folder": False,
                                          "path": remote_path})
            log("  + bot criado               id=%s" % file_id)

        document = rewrite_references(docs[key], edges.get(key), remote_paths, log)
        document, versions_changed = resolve_package_versions(document, cr, args.packages, pins, log)
        if versions_changed and not dry_run:
            # O JSON local e a fonte de verdade: grava a versao resolvida nele,
            # para a proxima execucao ja saber qual versao o robo usa.
            local = json.loads(path.read_text(encoding="utf-8"))
            local["packages"] = document.get("packages")
            path.write_text(json.dumps(local, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            log("  w versoes gravadas no JSON local")
        if shots and attach_screenshots(document, file_id, cr, shots, log) and not dry_run:
            # O capture aponta para PNGs que agora existem no arquivo do bot. Grava
            # no JSON local: sem ele, o proximo deploy subiria o bot sem referencia
            # e o print se perderia (ou seria enviado de novo).
            local = json.loads(path.read_text(encoding="utf-8"))
            by_xpath = {}
            for ui in iter_ui_objects(document.get("nodes")):
                x = ((ui.get("criteria") or {}).get("DOMXPath") or {}).get("value", {}).get("string")
                if ui.get("capture") and x:
                    by_xpath.setdefault(x, []).append(ui["capture"])
            for ui in iter_ui_objects(local.get("nodes")):
                x = ((ui.get("criteria") or {}).get("DOMXPath") or {}).get("value", {}).get("string")
                if not ui.get("capture") and by_xpath.get(x):
                    ui["capture"] = by_xpath[x].pop(0)
            path.write_text(json.dumps(local, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            log("  w capture gravado no JSON local")
        cr.put_content(file_id, document)
        log("  ^ conteudo enviado         nodes=%d vars=%d" % (
            len(document.get("nodes") or []), len(document.get("variables") or [])))
        verify_upload(cr, file_id, name, document, log, strict=not args.no_strict_verify)

        if root_segments is None and not dry_run:
            root_segments = root_segments_from(remote_path, rel)
        uri_to_id[repository_uri(remote_path)] = file_id
        children = child_file_ids(document, uri_to_id, cr, root_id, root_segments, log)
        if dry_run:
            cr.put_dependencies(file_id, ["<filhos>"] if taskbot_uris(document) else [])
            log("  ^ dependencias (dry-run)   %d filho(s) citado(s)" % len(taskbot_uris(document)))
        elif children is None:
            # Lista parcial apagaria filhos que o Control Room ja conhece. Melhor nao mandar.
            log("  ! dependencias NAO enviadas: filho fora da pasta raiz ou inexistente."
                " O Control Room ainda le os filhos pelo taskbotFile.")
        else:
            cr.put_dependencies(file_id, children)
            log("  ^ dependencias declaradas  %s" % (", ".join(children) or "nenhuma"))

        state["bots"][bot_key] = {"id": file_id, "path": remote_path, "folderId": folder_id}
        remote_paths[key] = remote_path
        log("")

    save_state(state_path, state, dry_run)

    log("-" * 60)
    log("%d bot(s) processado(s)." % len(order))
    if dry_run:
        log("DRY-RUN: nenhuma chamada foi feita. Chamadas que aconteceriam:")
        for call in cr.calls:
            log("  %s" % call)
        log("Rode de novo com --apply para executar.")
    else:
        log("Estado salvo em %s (nao versione: contem ids do seu workspace)." % state_path.name)
        log("Nenhum bot foi executado. Deploy e execucao sao operacoes separadas.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--main", required=True, help="JSON do bot main")
    ap.add_argument("--folder", required=True, metavar="FOLDER_ID",
                    help="Id numerico da pasta raiz no AA (o tenant vem de AA_BASE_URL no .env)")
    ap.add_argument("--repo-root", help="Raiz local. Por padrao, a pasta que contem --anchor")
    ap.add_argument("--anchor", default="Automations", help="Diretorio ancora para achar a raiz (default: Automations)")
    ap.add_argument("--mirror-root", help="Pasta local espelhada na pasta do AA (default: <raiz>/<anchor>)")
    ap.add_argument("--state", help="Arquivo de estado (default: %s na raiz)" % STATE_FILE)
    ap.add_argument("--packages", choices=("keep", "latest"), default="keep",
                    help="keep (default): mantem a versao que o bot ja usa e so resolve placeholder. "
                         "latest: atualiza todos os pacotes para a versao atual do Control Room")
    ap.add_argument("--no-screenshots", action="store_true",
                    help="Nao sobe os prints de <modulo>/Screenshots para o capture dos Recorders")
    ap.add_argument("--package-version", action="append", metavar="NOME=VERSAO", default=[],
                    help="Fixa a versao de um pacote (ex.: TaskBot=3.4.5 ou TaskBot=latest). Repetivel")
    ap.add_argument("--no-strict-verify", action="store_true",
                    help="Reporta diferenca entre enviado e guardado, mas segue o deploy")
    ap.add_argument("--apply", action="store_true", help="Executa de verdade. Sem isso roda em dry-run")
    args = ap.parse_args()
    try:
        return deploy(args)
    except DeployError as exc:
        print("ERRO: %s" % exc, file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\ninterrompido", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
