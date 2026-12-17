#!/usr/bin/env python3
r"""Baixa recursivamente o JSON de um bot e de toda a arvore de filhos.

A partir de um bot id, segue as dependencias ate o ultimo nivel (filha da filha
da filha) e grava cada bot em disco espelhando a estrutura de pastas do
repositorio. So faz GET: nao cria, nao altera e nao executa nada.

Uso:
    uv run python tools/pull_bots.py 102836347
    uv run python tools/pull_bots.py 102836347 --out Baixados
    uv run python tools/pull_bots.py 102836347 --workspace public
    uv run python tools/pull_bots.py 102836347 --flat --manifest arvore.json

Credenciais de .env na raiz: AA_BASE_URL e AA_AUTH_TOKEN.

Parametros, em detalhe
----------------------

--out PASTA   (default: Baixados)
    Onde os arquivos sao gravados no SEU disco. Nada a ver com o Control Room:
    e so o destino local. A pasta e criada se nao existir, e um arquivo com o
    mesmo nome e sobrescrito sem aviso. Util para comparar o que esta publicado
    com o que esta no repositorio:
        uv run python tools/pull_bots.py <id> --out /tmp/doAA
        diff -r /tmp/doAA/Demo Automations/Demo

--flat        (default: desligado)
    Decide o FORMATO do destino.

    Desligado (padrao): espelha a arvore de pastas do repositorio, usando o
    campo "path" que o Control Room devolve em cada bot. Assim o resultado fica
    comparavel com Automations/ arquivo por arquivo:

        Baixados/
        \-- Automation Anywhere/Bots/Sandbox/<usuario>/Demo/
            |-- MAIN_RpaChallengeDemo.json
            \-- Commons/RpaChallenge/RPA_OpenSite.json

    Ligado: joga todos os .json direto em --out, sem subpasta nenhuma:

        Baixados/
        |-- MAIN_RpaChallengeDemo.json
        \-- RPA_OpenSite.json

    Vantagem do --flat: caminho curto, bom para olhar rapido ou alimentar outro
    script. Risco: dois bots de pastas diferentes com o mesmo nome colidem, e o
    ultimo baixado sobrescreve o anterior. Em arvore grande, prefira o padrao.

--workspace private|public   (default: private)
    Qual workspace do Control Room contem o bot. "private" e a area de trabalho
    do usuario dono do token (o checkout em que voce edita); "public" e a area
    publicada, que o resto do time enxerga. Um mesmo bot costuma existir nos
    dois, com ids diferentes, em versoes diferentes: o private tem o rascunho,
    o public tem o que foi publicado.

    NAO VERIFICADO: nenhum cURL de bot publico foi capturado ate agora. O script
    chama os mesmos endpoints nos dois casos e apenas avisa quando voce escolhe
    public. Se a sua instalacao exigir outro caminho ou um parametro a mais,
    mande o cURL e o ajuste e de uma linha.

Como a arvore e descoberta, em ordem:
  1. GET /v2/repository/files/{id}/dependencies  - caminho principal
  2. os nos TaskBot.runTask do proprio conteudo  - resolvidos por caminho
     quando o passo 1 nao devolve ids

Endpoints:
    GET /v2/repository/files/{id}                 metadados      [verificado]
    GET /v2/repository/files/{id}/content         conteudo       [verificado]
    GET /v2/repository/files/{id}/dependencies    dependencias   [verificado]
    POST /v2/repository/folders/{id}/list         listar pasta   [verificado]
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
# O deployer e o mesmo modulo com dois nomes possiveis: deploy_bots.py no
# projeto, deploy_repository.py quando o arquivo vem direto do template da
# skill. Aceitar os dois evita que renomear um arquivo quebre os outros.
try:
    from deploy_bots import (ControlRoom, DeployError, credenciais_de,  # noqa: E402
                             find_repo_root, iter_nodes, load_env)
except ImportError:  # pragma: no cover
    from deploy_repository import (ControlRoom, DeployError, credenciais_de,  # noqa: E402
                                   find_repo_root, iter_nodes, load_env)

TASKBOT_TYPE = "application/vnd.aa.taskbot"
MAX_DEPTH = 50


class Puller:
    def __init__(self, cr: ControlRoom, workspace: str, log):
        self.cr = cr
        self.workspace = workspace
        self.log = log
        self.bots = {}      # file_id -> {meta, content}
        self.edges = {}     # file_id -> [file_id]
        self.falhas = []
        self.ancestrais = {}        # caminho de pasta -> file id
        self.ancestrais_por_id = {}  # file id -> caminho de pasta
        self.pai_de = {}   # file id -> id de quem o referenciou
        self.nome_de = {}  # file id -> nome vindo da dependencia

    # ------------------------------------------------------------ requests

    def dependencies(self, file_id: str):
        """Dependencias diretas. Lista vazia quando o endpoint nao devolve nada util."""
        path = "/v2/repository/files/%s/dependencies" % file_id
        self.cr._record("GET", path)
        try:
            payload = self.cr._request("GET", path)
        except DeployError as exc:
            self.log("    aviso: dependencies falhou (%s)" % exc)
            return None
        itens = payload.get("dependencies") if isinstance(payload, dict) else None
        if not isinstance(itens, list):
            return None
        filhos = []
        for item in itens:
            if str(item.get("id")) == str(file_id):
                continue  # o proprio bot vem na lista
            if item.get("type") and item["type"] != TASKBOT_TYPE:
                continue
            filhos.append({"id": str(item["id"]), "name": item.get("name"),
                           "path": item.get("path"), "type": item.get("type")})
        return filhos

    @staticmethod
    def _partes(repo_path: str):
        """Quebra um caminho de repositorio em segmentos.

        Aceita os dois formatos vistos: o "path" com contrabarra que os
        endpoints devolvem, e o URI "repository:///a%20b/c" que o taskbotFile
        usa, que vem URL-encoded e com barra.
        """
        bruto = repo_path or ""
        if bruto.startswith("repository:///"):
            bruto = urllib.parse.unquote(bruto[len("repository:///"):])
        return [p for p in bruto.replace("/", "\\").split("\\") if p]

    def mapeia_ancestrais(self, folder_id: str):
        """Sobe do pai do bot raiz ate o topo, guardando caminho -> id de cada pasta.

        Sem isso nao da para resolver um irmao: o caminho que vem no taskbotFile e
        absoluto ("Automation Anywhere\\Bots\\..."), e a unica pasta cujo id se
        conhece e a que contem o bot raiz. Subindo pelo parentId de cada pasta,
        monta-se o indice que permite descer de volta por qualquer outro ramo.
        """
        atual = str(folder_id or "")
        while atual and atual != "0" and atual not in self.ancestrais_por_id:
            try:
                meta = self.cr.get_file(atual) or {}
            except DeployError as exc:
                # Em workspace publico o pai costuma nao ser legivel por este
                # token. Sem indice de ancestrais, a resolucao por caminho fica
                # indisponivel; as dependencias diretas continuam funcionando.
                self.log("  aviso: nao li a pasta %s (%s). Resolucao por caminho desativada."
                         % (atual, str(exc).split(":")[-1].strip()[:60]))
                break
            caminho = meta.get("path")
            if not caminho:
                break
            chave = "\\".join(self._partes(caminho))
            self.ancestrais[chave] = atual
            self.ancestrais_por_id[atual] = chave
            pai = str(meta.get("parentId") or "")
            if pai in ("", "0", atual):
                break
            atual = pai

    def por_caminho(self, repo_path: str):
        """Resolve um caminho absoluto de repositorio ate um file id.

        Acha o ancestral conhecido mais profundo que e prefixo do caminho pedido
        e desce dali, listando pasta a pasta. Devolve None quando algum trecho
        nao existe ou nao esta visivel para o token.
        """
        partes = self._partes(repo_path)
        if not partes:
            return None

        base_id, base_len = None, -1
        for i in range(len(partes) - 1, 0, -1):
            chave = "\\".join(partes[:i])
            if chave in self.ancestrais:
                base_id, base_len = self.ancestrais[chave], i
                break
        if base_id is None:
            return None

        atual = base_id
        for parte in partes[base_len:-1]:
            item = self.cr.find_child(self.cr.list_folder(atual), parte, folder=True)
            if not item:
                return None
            atual = str(item["id"])
            self.ancestrais["\\".join(partes[:base_len])] = base_id
        alvo = self.cr.find_child(self.cr.list_folder(atual), partes[-1], folder=False)
        return str(alvo["id"]) if alvo else None

    # ------------------------------------------------------------ recursao

    def puxa(self, file_id: str, profundidade=0, trilha=()):
        file_id = str(file_id)
        if file_id in self.bots:
            return
        if file_id in trilha:
            self.log("  ciclo detectado em %s, parando esse ramo" % file_id)
            return
        if profundidade > MAX_DEPTH:
            raise DeployError("profundidade acima de %d" % MAX_DEPTH)

        # Um ramo quebrado nao derruba a arvore. Acontece de verdade: o
        # /dependencies devolve ids de outro ambiente, de bot ja apagado ou
        # invisivel para este token, e todos voltam 404 ou 403.
        try:
            meta = self.cr.get_file(file_id) or {}
        except DeployError as exc:
            origem = self.pai_de.get(file_id)
            self.falhas.append((file_id, self.nome_de.get(file_id, "?"), str(exc)))
            self.log("%s  ERRO no filho %s%s: %s  (ramo ignorado, o resto continua)" % (
                "  " * profundidade, file_id,
                " de %s" % origem if origem else "", exc))
            return

        nome = meta.get("name") or file_id
        caminho = meta.get("path") or nome
        self.log("%s%s  (id=%s)" % ("  " * profundidade, nome, file_id))

        if meta.get("type") and meta["type"] != TASKBOT_TYPE:
            self.log("%s  nao e task bot (%s), ignorado" % ("  " * profundidade, meta["type"]))
            return

        try:
            content = self.cr.get_content(file_id)
        except DeployError as exc:
            self.falhas.append((file_id, nome, str(exc)))
            self.log("%s  ERRO lendo conteudo: %s" % ("  " * profundidade, exc))
            return

        self.bots[file_id] = {"meta": meta, "content": content}
        if profundidade == 0:
            # Indexa as pastas acima do bot raiz: e o que permite resolver irmaos.
            self.mapeia_ancestrais(str(meta.get("parentId") or ""))

        filhos = self.dependencies(file_id)
        if filhos is None:
            filhos = []
        encontrados = {f["id"] for f in filhos}

        # Confere contra os runTask do proprio conteudo: dependencies pode vir vazio.
        referencias = []
        for nd in iter_nodes((content or {}).get("nodes")):
            if nd.get("packageName") == "TaskBot" and nd.get("commandName") == "runTask":
                for a in nd.get("attributes") or []:
                    if a.get("name") == "taskbot":
                        ref = ((a.get("value") or {}).get("taskbotFile") or {}).get("string")
                        if ref:
                            referencias.append(ref)

        if len(referencias) > len(filhos):
            for ref in referencias:
                resolvido = self.por_caminho(ref)
                if resolvido and resolvido not in encontrados:
                    filhos.append({"id": resolvido, "name": ref.rsplit("\\", 1)[-1],
                                   "path": ref, "type": TASKBOT_TYPE})
                    encontrados.add(resolvido)
                elif not resolvido:
                    self.log("%s  aviso: nao resolvi a referencia %s" % ("  " * profundidade, ref))

        self.edges[file_id] = [f["id"] for f in filhos]
        for filho in filhos:
            self.pai_de.setdefault(filho["id"], nome)
            if filho.get("name"):
                self.nome_de.setdefault(filho["id"], filho["name"])
            self.puxa(filho["id"], profundidade + 1, trilha + (file_id,))

    # ------------------------------------------------------------ gravacao

    def grava(self, destino: Path, flat: bool):
        """Grava cada bot baixado em disco.

        destino = --out, a pasta local de saida.
        flat    = --flat: True joga tudo solto em destino; False (padrao)
                  recria as pastas do repositorio a partir do campo "path"
                  de cada bot, deixando o resultado comparavel com Automations/.
        """
        destino.mkdir(parents=True, exist_ok=True)
        escritos = []
        vistos = {}
        for file_id, dados in self.bots.items():
            meta, content = dados["meta"], dados["content"]
            nome = (meta.get("name") or file_id) + ".json"
            if flat:
                # Sem subpasta: dois bots homonimos em pastas diferentes colidem.
                alvo = destino / nome
                if nome in vistos:
                    self.log("  aviso: %s sobrescreve o bot %s (--flat achata os caminhos)"
                             % (nome, vistos[nome]))
                vistos[nome] = file_id
            else:
                # "Automation Anywhere\Bots\...\Demo\MAIN" -> Baixados/Automation Anywhere/Bots/.../Demo/MAIN.json
                partes = [p for p in (meta.get("path") or "").replace("/", "\\").split("\\") if p]
                alvo = destino.joinpath(*partes[:-1]) / nome if len(partes) > 1 else destino / nome
            alvo.parent.mkdir(parents=True, exist_ok=True)
            alvo.write_text(json.dumps(content, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            escritos.append((file_id, alvo))
        return escritos


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file_id", help="Id do bot raiz")
    ap.add_argument("--workspace", choices=("private", "public"), default="private",
                    help="Workspace do Control Room onde o bot vive: private e a area de "
                         "trabalho do dono do token, public e a area publicada. NAO VERIFICADO "
                         "para public (default: private)")
    ap.add_argument("--out", default="Baixados",
                    help="Pasta LOCAL de destino. E criada se nao existir e arquivos de mesmo "
                         "nome sao sobrescritos (default: Baixados)")
    ap.add_argument("--flat", action="store_true",
                    help="Grava todos os .json direto em --out, sem recriar as pastas do "
                         "repositorio. Caminho curto, mas bots homonimos de pastas diferentes "
                         "colidem. Sem esta flag, a arvore do repositorio e espelhada")
    ap.add_argument("--manifest", help="Grava um JSON com a arvore e os ids")
    ap.add_argument("--repo-root", help="Raiz do repositorio (onde esta o .env)")
    args = ap.parse_args()

    try:
        root = Path(args.repo_root).resolve() if args.repo_root else find_repo_root(Path.cwd() / "x", "Automations")
        env = load_env(root)
        cr = ControlRoom(env["AA_BASE_URL"], env.get("AA_AUTH_TOKEN"), dry_run=False,
                         credenciais=credenciais_de(env))
        if args.workspace == "public":
            # NAO VERIFICADO: o parametro de workspace publico nao foi confirmado por cURL.
            # O id de um bot publico costuma resolver pelos mesmos endpoints; se a sua
            # instalacao exigir outro caminho, mande o cURL e eu ajusto.
            print("aviso: workspace public usa os mesmos endpoints; nao foi verificado por cURL")

        puller = Puller(cr, args.workspace, print)
        print("tenant   %s" % env["AA_BASE_URL"])
        print("raiz     %s (workspace %s)" % (args.file_id, args.workspace))
        print("-" * 70)
        puller.puxa(args.file_id)
    except DeployError as exc:
        print("ERRO: %s" % exc, file=sys.stderr)
        return 2

    destino = Path(args.out)
    escritos = puller.grava(destino, args.flat)

    print("-" * 70)
    for file_id, alvo in escritos:
        print("%-12s %s" % (file_id, alvo))
    print("\n%d bot(s) baixado(s) em %s" % (len(escritos), destino.resolve()))

    if puller.falhas:
        print("\n%d falha(s):" % len(puller.falhas))
        for file_id, nome, erro in puller.falhas:
            print("  %s %s: %s" % (file_id, nome, erro))

    if args.manifest:
        arvore = {
            "root": args.file_id,
            "workspace": args.workspace,
            "bots": {fid: {"name": d["meta"].get("name"), "path": d["meta"].get("path"),
                           "version": d["meta"].get("version"),
                           "children": puller.edges.get(fid, [])}
                     for fid, d in puller.bots.items()},
        }
        Path(args.manifest).write_text(json.dumps(arvore, indent=2, ensure_ascii=False) + "\n",
                                       encoding="utf-8")
        print("\narvore gravada em %s" % args.manifest)

    return 1 if puller.falhas else 0


if __name__ == "__main__":
    sys.exit(main())
