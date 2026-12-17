#!/usr/bin/env python3
r"""Varre uma pasta do Control Room e extrai o JSON real de cada acao usada.

Dado o id de uma PASTA, desce por todas as subpastas, le o conteudo de cada
Task Bot e grava, por pacote e versao, o no exato de cada acao como ela aparece
no bot. O resultado vira o catalogo de evidencia do projeto: em vez de inferir
o formato de uma acao, consulta-se aqui o que o Control Room realmente guardou.

Saida:

    Actions/
      Recorder/
        5.11.0-20260916-081602/
          capture.json          <- o no, exatamente como usado
          _index.json           <- de quais bots veio, e quantas vezes
      Excel_MS/
        6.23.20/
          OpenSpreadsheet.json
          GetMultipleCells.json
          _index.json
      _catalogo.json            <- indice geral: pacote, versao, acao, ocorrencias

Um arquivo por commandName, e nao um action.json unico por versao, porque um
pacote tem varias acoes e elas se sobrescreveriam. Quando a mesma acao aparece
com formatos diferentes (atributos distintos), as demais viram capture.2.json,
capture.3.json: variante e informacao, nao duplicata.

Uso:
    uv run python tools/download_actions.py 102837113
    uv run python tools/download_actions.py 1050751 --workspace public
    uv run python tools/download_actions.py 102837113 --out Actions --max-bots 50

Credenciais de .env na raiz: AA_BASE_URL e AA_AUTH_TOKEN. So faz GET: nao cria,
nao altera e nao executa nada.

Endpoints:
    POST /v2/repository/folders/{id}/list      listar pasta   [verificado]
    GET  /v2/repository/files/{id}/content     conteudo       [verificado]
"""
from __future__ import annotations

import argparse
import datetime
import json
import queue
import re
import sys
import threading
import time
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
MAX_DEPTH = 30
PROGRESSO = "_progresso.json"


ENUM_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{0,23}$")


def parece_enum(texto) -> bool:
    """True para valor curto sem espaco, do tipo NEW_WIN, SETTEXT, Info, true."""
    return isinstance(texto, str) and bool(ENUM_RE.match(texto))


def escreve_atomico(destino: Path, conteudo: str):
    """Grava num temporario e troca: nada de arquivo pela metade.

    Importa aqui porque a varredura e longa e costuma terminar em Ctrl+C ou
    erro de rede. Um Errno 22 no _catalogo.json derrubou uma execucao real.
    """
    temporario = destino.with_name(destino.name + ".tmp")
    temporario.write_text(conteudo, encoding="utf-8")
    temporario.replace(destino)


def carimbo() -> str:
    """Data e hora com milissegundos, para nome de arquivo unico."""
    agora = datetime.datetime.now()
    return agora.strftime("%Y%m%d-%H%M%S-") + "%03d" % (agora.microsecond // 1000)


def assinatura(node: dict) -> str:
    """Identifica o formato de uma acao: atributos e tipos, sem os valores.

    Serve para separar variantes de verdade (Recorder.capture clicando x
    digitando) de repeticoes da mesma coisa com texto diferente.
    """
    partes = []
    for a in node.get("attributes") or []:
        valor = a.get("value") or {}
        tipo = valor.get("type", "?")
        marca = ""
        # O discriminador de muitas acoes e o valor de um enum curto (NEW_WIN,
        # ALL_ROWS, SETTEXT). Texto livre nao e: um comentario ou um log
        # mudariam a assinatura a cada bot e criariam variante para cada frase.
        if tipo == "STRING" and parece_enum(valor.get("string")):
            marca = "=" + valor["string"]
        elif tipo in ("CONDITIONAL", "ITERATOR", "EXCEPTION"):
            marca = "=" + str(valor.get("conditionalName") or valor.get("iteratorName")
                              or valor.get("exceptionName"))
        partes.append("%s:%s%s" % (a.get("name"), tipo, marca))
    if node.get("returnTo"):
        partes.append("returnTo:%s" % (node["returnTo"] or {}).get("type"))
    if node.get("children") is not None:
        partes.append("children")
    if node.get("branches"):
        partes.append("branches[%s]" % ",".join(
            sorted({b.get("commandName", "?") for b in node["branches"]})))
    return ";".join(partes)


class Coletor:
    def __init__(self, cr: ControlRoom, log, destino: Path, paralelo: int = 10):
        self.cr = cr
        self.log = log
        self.destino = destino
        self.bots_lidos = 0
        self.falhas = []
        # (pacote, versao, comando) -> {assinatura: {"node":..., "count":n, "bots":set}}
        self.acoes = {}
        # chaves alteradas desde a ultima gravacao: so elas sao reescritas
        self.pendentes = set()
        self.arquivos = 0
        self.enfileirados = 0
        self.processados = 0
        self.paralelo = paralelo
        self._lock = threading.Lock()
        # Assinaturas ja gravadas em execucoes anteriores, lidas dos _index.json:
        # evita o catalogo crescer com copias do mesmo uso a cada varredura.
        self.conhecidas = self._carrega_conhecidas()
        self.feitos = self._carrega_progresso()
        self.pulados = 0
        self.nomes_usados = set(self.conhecidas.values())

    def versoes(self, documento):
        return {p.get("name"): p.get("version") for p in documento.get("packages") or []}

    def _carrega_progresso(self):
        """Bots ja processados, para a proxima execucao pular um a um.

        Le _progresso.json e, na falta dele, reconstroi a lista de bots a
        partir dos _index.json ja gravados: cada uso registra de quais bots
        veio, no formato "Nome (id)". Assim uma varredura que caiu no meio nao
        precisa refazer o que ja tinha lido. Para comecar do zero, apague o
        _progresso.json (ou a pasta inteira).
        """
        feitos = {"bots": set()}
        registro = self.destino / PROGRESSO
        if registro.is_file():
            try:
                dados = json.loads(registro.read_text(encoding="utf-8"))
                feitos["bots"] = set(dados.get("bots") or [])
                return feitos
            except json.JSONDecodeError:
                pass
        if self.destino.exists():
            for indice in self.destino.rglob("_index.json"):
                try:
                    dados = json.loads(indice.read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    continue
                for acao in dados.get("acoes") or []:
                    for origem in acao.get("bots") or []:
                        if origem.endswith(")") and "(" in origem:
                            feitos["bots"].add(origem.rsplit("(", 1)[1][:-1])
        return feitos

    def _grava_progresso(self):
        """Escreve o registro de forma atomica: um Ctrl+C no meio nao corrompe."""
        registro = self.destino / PROGRESSO
        temporario = registro.with_suffix(".tmp")
        escreve_atomico(registro, json.dumps({"bots": sorted(self.feitos["bots"])}, indent=1) + chr(10))

    def _carrega_conhecidas(self):
        """Usos ja catalogados: (pacote, versao, comando, assinatura) -> arquivo.

        Guarda o nome do arquivo, e nao so a existencia, para que uma segunda
        varredura reescreva o mesmo arquivo em vez de criar outro com carimbo
        novo. Sem isso o catalogo dobraria de tamanho a cada execucao.
        """
        conhecidas = {}
        if not self.destino.exists():
            return conhecidas
        for indice in self.destino.rglob("_index.json"):
            try:
                dados = json.loads(indice.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            for acao in dados.get("acoes") or []:
                chave = (dados.get("package"), dados.get("version"),
                         acao.get("command"), acao.get("assinatura"))
                if acao.get("arquivo"):
                    conhecidas[chave] = acao["arquivo"]
        return conhecidas

    def coleta(self, documento, bot_nome, bot_id):
        mapa = self.versoes(documento)
        for node in iter_nodes(documento.get("nodes")):
            pacote, comando = node.get("packageName"), node.get("commandName")
            if not pacote or not comando:
                continue
            versao = mapa.get(pacote) or "sem-versao-declarada"
            chave = (pacote, versao, comando)
            sig = assinatura(node)
            with self._lock:
                balde = self.acoes.setdefault(chave, {})
                novo = sig not in balde
                registro = balde.setdefault(sig, {
                    "node": node, "count": 0, "bots": set(),
                    # Uso ja visto antes mantem o nome de arquivo dele.
                    "arquivo": self.conhecidas.get((pacote, versao, comando, sig))})
                registro["count"] += 1
                registro["bots"].add("%s (%s)" % (bot_nome, bot_id))
                if novo and not registro["arquivo"]:
                    self.pendentes.add(chave)

    def mapeia(self, folder_id: str, fila):
        """Desce a arvore com pilha propria e vai jogando cada bot na fila.

        Iterativo de proposito: a versao recursiva estourou a pilha do Python
        numa arvore real de centenas de pastas, derrubando a varredura inteira
        depois de 624 bots lidos. Com pilha explicita a profundidade da arvore
        nao e mais um limite do interpretador.

        Pasta ja concluida numa execucao anterior e pulada inteira.
        """
        pilha = [(str(folder_id), 0, "")]
        while pilha:
            atual, profundidade, prefixo = pilha.pop()
            if profundidade > MAX_DEPTH:
                self.log("%s! profundidade acima de %d, ramo ignorado" % (
                    "  " * profundidade, MAX_DEPTH))
                continue
            try:
                itens = self.cr.list_folder(atual)
            except DeployError as exc:
                with self._lock:
                    self.falhas.append(("pasta %s" % atual, str(exc)))
                self.log("%s! nao li a pasta %s: %s" % ("  " * profundidade, atual, exc))
                continue
            except Exception as exc:   # noqa: BLE001 - um ramo quebrado nao derruba a varredura
                with self._lock:
                    self.falhas.append(("pasta %s" % atual, repr(exc)))
                self.log("%s! erro inesperado na pasta %s: %r" % ("  " * profundidade, atual, exc))
                continue

            subpastas = []
            for item in itens or []:
                nome, item_id = item.get("name"), str(item.get("id"))
                if item.get("folder"):
                    subpastas.append((item_id, profundidade + 1, prefixo + nome + "/"))
                    self.log("%s[%s]" % ("  " * profundidade, nome))
                    continue
                if item.get("type") and item["type"] != TASKBOT_TYPE:
                    continue
                if item_id in self.feitos["bots"]:
                    with self._lock:
                        self.pulados += 1
                        quantos = self.pulados
                    self.log("%s  [pulado %d] %-42s ja processado antes" % (
                        "  " * profundidade, quantos, nome))
                    continue
                with self._lock:
                    self.enfileirados += 1
                fila.put((prefixo, nome, item_id))

            # Reverso para a ordem visitada ficar igual a da listagem.
            pilha.extend(reversed(subpastas))

    def _le_bot(self, alvo):
        """Le um bot e grava o que ele trouxe de novo. Roda numa thread do pool."""
        prefixo, nome, item_id = alvo
        try:
            documento = self.cr.get_content(item_id)
        except DeployError as exc:
            with self._lock:
                self.falhas.append(("%s%s (%s)" % (prefixo, nome, item_id), str(exc)))
                self.processados += 1
                posicao = self.processados
            self.log("  [%d/%d] %-44s ERRO: %s" % (posicao, self.enfileirados, nome, exc))
            return
        if not isinstance(documento, dict):
            return

        antes = len(self.acoes)
        self.coleta(documento, nome, item_id)
        novas = len(self.acoes) - antes
        with self._lock:
            self.bots_lidos += 1
            self.processados += 1
            posicao = self.processados
            escritos = self.grava(apenas_pendentes=True) if self.pendentes else 0
            self.feitos["bots"].add(item_id)
            # Registro em disco a cada bot: a varredura e longa e pode cair.
            self._grava_progresso()
        self.log("  [%d/%d] %-44s +%d acao(oes)%s" % (
            posicao, self.enfileirados, nome, novas,
            ", %d arquivo(s)" % escritos if escritos else ""))

    def percorre(self, folder_id: str):
        """Fila com reposicao: N leitores fixos consomem enquanto o mapeamento anda.

        Nao espera mapear tudo para comecar: assim que uma pasta e listada, os
        bots dela entram na fila e o primeiro leitor livre pega. Quando um
        termina, pega o proximo. Em arvore grande isso tira a espera inicial e
        mantem os N leitores ocupados do comeco ao fim.
        """
        fila = queue.Queue(maxsize=self.paralelo * 4)
        parar = object()
        inicio = time.time()

        def consumidor():
            while True:
                alvo = fila.get()
                try:
                    if alvo is parar:
                        return
                    self._le_bot(alvo)
                except Exception as exc:   # noqa: BLE001
                    # Um leitor que morre nao volta. Com os dez mortos a fila
                    # enche e o mapeamento fica travado para sempre, que foi o
                    # que aconteceu numa varredura real. Erro de um bot fica
                    # registrado e o leitor segue para o proximo.
                    with self._lock:
                        self.falhas.append(("bot %s" % (alvo[1] if alvo else "?"), repr(exc)))
                    self.log("  ! erro inesperado em %s: %r" % (alvo[1] if alvo else "?", exc))
                finally:
                    fila.task_done()

        leitores = [threading.Thread(target=consumidor, daemon=True)
                    for _ in range(self.paralelo)]
        for t in leitores:
            t.start()

        if self.feitos["bots"]:
            self.log("retomando: %d bot(s) ja processados serao pulados (apague %s/%s para refazer tudo)"
                     % (len(self.feitos["bots"]), self.destino, PROGRESSO))
        self.log("lendo com %d leitores em paralelo, enquanto mapeia" % self.paralelo)
        try:
            self.mapeia(folder_id, fila)
        finally:
            for _ in leitores:
                fila.put(parar)
            for t in leitores:
                t.join()
        self._grava_progresso()
        self.log("%d bot(s) em %.1fs%s" % (
            self.bots_lidos, time.time() - inicio,
            ", %d ja feitos em execucao anterior" % self.pulados if self.pulados else ""))

    def _nome_unico(self, pasta: Path, comando: str) -> str:
        """<comando>.<carimbo ms>.json, com desempate quando colide.

        Dois usos catalogados no mesmo milissegundo ganhariam o mesmo nome e um
        sobrescreveria o outro — aconteceu em teste com leitura paralela.
        """
        base = "%s.%s" % (comando, carimbo())
        nome = base + ".json"
        n = 1
        while nome in self.nomes_usados or (pasta / nome).exists():
            nome = "%s-%d.json" % (base, n)
            n += 1
        self.nomes_usados.add(nome)
        return nome

    def grava(self, destino: Path = None, apenas_pendentes: bool = False):
        """Escreve o catalogo. Com apenas_pendentes, so o que mudou desde a ultima vez."""
        destino = destino or self.destino
        destino.mkdir(parents=True, exist_ok=True)
        chaves = (sorted(self.pendentes) if apenas_pendentes else sorted(self.acoes))
        catalogo, arquivos = [], 0
        for chave in chaves:
            pacote, versao, comando = chave
            variantes = self.acoes[chave]
            pasta = destino / pacote / versao
            pasta.mkdir(parents=True, exist_ok=True)
            ordenadas = sorted(variantes.items(), key=lambda kv: -kv[1]["count"])
            indice = []
            for sig, dados in ordenadas:
                # O nome nao identifica nada: o que vale e o conteudo e o
                # _index.json. Carimbo com milissegundos garante unicidade sem
                # reservar numero de variante nem renomear arquivo antigo
                # quando um uso novo aparece no meio da varredura.
                if not dados.get("arquivo"):
                    dados["arquivo"] = self._nome_unico(pasta, comando)
                nome = dados["arquivo"]
                (pasta / nome).write_text(
                    json.dumps(dados["node"], indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                arquivos += 1
                indice.append({"arquivo": nome, "command": comando, "assinatura": sig,
                               "ocorrencias": dados["count"], "bots": sorted(dados["bots"])})
            antigo = {}
            caminho_indice = pasta / "_index.json"
            if caminho_indice.is_file():
                try:
                    antigo = json.loads(caminho_indice.read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    antigo = {}
            fundido = {e["arquivo"]: e for e in (antigo.get("acoes") or [])}
            for e in indice:
                fundido[e["arquivo"]] = e
            escreve_atomico(caminho_indice, json.dumps(
                {"package": pacote, "version": versao, "acoes": list(fundido.values())},
                indent=2, ensure_ascii=False) + "\n")

        # O catalogo e sempre completo, mesmo numa gravacao parcial: montar so
        # com o que mudou truncaria o indice a cada bot.
        completo = []
        for (pacote, versao, comando), variantes in sorted(self.acoes.items()):
            for sig, dados in sorted(variantes.items(), key=lambda kv: -kv[1]["count"]):
                if not dados.get("arquivo"):
                    continue  # uso ja catalogado antes, ou ainda nao gravado
                completo.append({"package": pacote, "version": versao, "command": comando,
                                 "arquivo": "%s/%s/%s" % (pacote, versao, dados["arquivo"]),
                                 "assinatura": sig, "ocorrencias": dados["count"]})
        escreve_atomico(destino / "_catalogo.json", json.dumps(
            {"evidenceTier": "verified-export",
             "fonte": "conteudo lido do Control Room, nos exatamente como usados",
             "botsLidos": self.bots_lidos,
             "acoes": sorted(completo, key=lambda e: (e["package"], e["version"], e["command"]))},
            indent=2, ensure_ascii=False) + "\n")
        self.pendentes.clear()
        self.arquivos += arquivos
        return arquivos


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder_id", help="Id da pasta raiz a varrer")
    ap.add_argument("--workspace", choices=("private", "public"), default="private",
                    help="Area do Control Room. NAO VERIFICADO para public (default: private)")
    ap.add_argument("--out", default="Actions", help="Pasta de saida (default: Actions)")
    ap.add_argument("--parallel", type=int,
                    help="Bots lidos ao mesmo tempo. Default: AA_MAX_PARALLEL do .env, ou 10")
    ap.add_argument("--repo-root", help="Raiz do repositorio (onde esta o .env)")
    args = ap.parse_args()

    try:
        root = Path(args.repo_root).resolve() if args.repo_root else find_repo_root(Path.cwd() / "x", "Automations")
        env = load_env(root)
        cr = ControlRoom(env["AA_BASE_URL"], env.get("AA_AUTH_TOKEN"), dry_run=False,
                         credenciais=credenciais_de(env))
        if args.workspace == "public":
            print("aviso: workspace public usa os mesmos endpoints; nao foi verificado por cURL")

        destino = Path(args.out)
        paralelo = int(args.parallel or env.get("AA_MAX_PARALLEL") or 10)
        coletor = Coletor(cr, print, destino, paralelo=paralelo)
        print("tenant   %s" % env["AA_BASE_URL"])
        print("pasta    %s (workspace %s)" % (args.folder_id, args.workspace))
        print("-" * 70)
        coletor.percorre(str(args.folder_id))
    except DeployError as exc:
        print("ERRO: %s" % exc, file=sys.stderr)
        return 2

    arquivos = coletor.grava()  # fecha o que sobrou de pendente

    pacotes = sorted({p for p, _, _ in coletor.acoes})
    print("-" * 70)
    print("%d bot(s) lido(s), %d acao(oes) distinta(s), %d arquivo(s) gravado(s) em %s"
          % (coletor.bots_lidos, len(coletor.acoes), coletor.arquivos, destino.resolve()))
    print("pacotes: %s" % ", ".join(pacotes) if pacotes else "nenhum")
    if coletor.falhas:
        print("\n%d falha(s):" % len(coletor.falhas))
        for onde, erro in coletor.falhas:
            print("  %s: %s" % (onde, erro))
    return 1 if coletor.falhas else 0


if __name__ == "__main__":
    sys.exit(main())
