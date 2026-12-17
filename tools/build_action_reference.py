#!/usr/bin/env python3
r"""Destila a arvore Actions/ num catalogo tecnico para a skill.

Entrada: Actions/<Pacote>/<versao>/<comando>.<carimbo>.json, os nos exatamente
como usados, baixados por download_actions.py. Sao dezenas de milhares de
arquivos e centenas de MB: grandes demais para viver dentro da skill.

Saida: um catalogo estrutural por (pacote, versao, comando) com o que de fato
da para afirmar a partir dos usos reais —

    atributos e o tipo de cada valor, valores de enum observados,
    forma do retorno (returnTo / returns), se o no e composto,
    ramos observados, quantas vezes apareceu, em quantos bots,
    e um exemplo representativo, com UIOBJECT encolhido.

Mais um indice de diferencas entre versoes do mesmo comando, que e o que
permite a um agente nao assumir que versao nova tem a mesma assinatura.

O que NAO sai daqui, porque nao esta nos dados: proposito da acao, texto de
documentacao oficial, obrigatoriedade de parametro, limites e restricoes. Uso
nao e especificacao: um atributo ausente em todos os usos pode ser opcional ou
so nao ter sido usado. O relatorio de cobertura diz isso explicitamente.

Uso:
    uv run python tools/build_action_reference.py
    uv run python tools/build_action_reference.py --actions Actions --out <skill>/references/commands/generated
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

IGNORAR = {"_index.json", "_catalogo.json", "_progresso.json"}
ENUM_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{0,23}$")
MAX_ENUM = 24          # valores distintos guardados por atributo
MAX_EXEMPLO = 6000     # bytes do exemplo representativo


def parece_enum(texto) -> bool:
    return isinstance(texto, str) and bool(ENUM_RE.match(texto))


def encolhe(valor, profundidade=0):
    """Reduz UIOBJECT e blobs: o que importa e a forma, nao o blob gravado."""
    if isinstance(valor, dict):
        if valor.get("type") == "UIOBJECT":
            ui = valor.get("uiObject") or {}
            criterios = sorted((ui.get("criteria") or {}).keys())
            resumo = {"type": "UIOBJECT",
                      "uiObject": {"controlType": ui.get("controlType"),
                                   "technologyType": ui.get("technologyType"),
                                   "browserType": ui.get("browserType"),
                                   "criteria": criterios[:12] or "(vazio)"}}
            if valor.get("uiObjectWindow"):
                resumo["uiObjectWindow"] = valor["uiObjectWindow"]
            return resumo
        saida = {}
        for k, v in valor.items():
            if k == "blob" and isinstance(v, str) and len(v) > 80:
                saida[k] = "<blob de %d bytes>" % len(v)
            elif profundidade > 6:
                saida[k] = "..."
            else:
                saida[k] = encolhe(v, profundidade + 1)
        return saida
    if isinstance(valor, list):
        return [encolhe(v, profundidade + 1) for v in valor[:8]]
    if isinstance(valor, str) and len(valor) > 300:
        return valor[:300] + "...(%d bytes)" % len(valor)
    return valor


def coleta_atributos(atributos, destino, prefixo=""):
    """Registra nome, tipos e valores de enum de cada atributo, recursivamente."""
    for a in atributos or []:
        nome = prefixo + (a.get("name") or "?")
        valor = a.get("value") or {}
        registro = destino.setdefault(nome, {"tipos": set(), "enums": set(),
                                             "chaves": set(), "aninhado": set()})
        tipo = valor.get("type")
        if tipo:
            registro["tipos"].add(tipo)
        for chave in valor:
            if chave != "type":
                registro["chaves"].add(chave)
        if tipo == "STRING" and parece_enum(valor.get("string")):
            registro["enums"].add(valor["string"])
        for campo in ("conditionalName", "iteratorName", "exceptionName"):
            if valor.get(campo):
                registro["aninhado"].add("%s=%s:%s" % (campo, valor.get("packageName"), valor[campo]))
        if a.get("attributes"):
            coleta_atributos(a["attributes"], destino, nome + ".")
        if a.get("returnTo"):
            registro["chaves"].add("returnTo:%s" % (a["returnTo"] or {}).get("type"))


def analisa(no, dados):
    """Acumula a forma de um no no registro do comando."""
    coleta_atributos(no.get("attributes"), dados["atributos"])
    retorno = no.get("returnTo")
    if isinstance(retorno, dict):
        dados["returnTo"].add(retorno.get("type") or "?")
    if isinstance(no.get("returns"), dict):
        for chave in no["returns"]:
            dados["returns"].add(chave)
    if no.get("children") is not None:
        dados["composto"] = True
    for ramo in no.get("branches") or []:
        if isinstance(ramo, dict):
            dados["ramos"].add("%s.%s" % (ramo.get("packageName"), ramo.get("commandName")))
    for campo in no:
        if campo not in ("uid", "packageName", "commandName", "attributes",
                         "children", "branches", "returnTo", "returns", "disabled"):
            dados["campos_extras"].add(campo)


def varre(raiz: Path, log=print):
    """Percorre Actions/ e devolve o catalogo cru por (pacote, versao, comando)."""
    catalogo = {}
    lidos = ilegiveis = 0
    for pasta_pacote in sorted(p for p in raiz.iterdir() if p.is_dir()):
        pacote = pasta_pacote.name
        for pasta_versao in sorted(p for p in pasta_pacote.iterdir() if p.is_dir()):
            versao = pasta_versao.name
            indice = {}
            caminho_indice = pasta_versao / "_index.json"
            if caminho_indice.is_file():
                try:
                    for a in json.loads(caminho_indice.read_text(encoding="utf-8")).get("acoes") or []:
                        indice[a.get("arquivo")] = a
                except json.JSONDecodeError:
                    pass
            for arquivo in sorted(pasta_versao.glob("*.json")):
                if arquivo.name in IGNORAR:
                    continue
                try:
                    no = json.loads(arquivo.read_text(encoding="utf-8"))
                except (json.JSONDecodeError, OSError):
                    ilegiveis += 1
                    continue
                if not isinstance(no, dict):
                    ilegiveis += 1
                    continue
                comando = no.get("commandName") or indice.get(arquivo.name, {}).get("command") \
                    or arquivo.name.split(".")[0]
                chave = (pacote, versao, comando)
                dados = catalogo.setdefault(chave, {
                    "atributos": {}, "returnTo": set(), "returns": set(), "ramos": set(),
                    "campos_extras": set(), "composto": False, "variantes": 0,
                    "ocorrencias": 0, "bots": set(), "exemplo": None, "exemplo_arquivo": None,
                })
                analisa(no, dados)
                dados["variantes"] += 1
                meta = indice.get(arquivo.name) or {}
                dados["ocorrencias"] += int(meta.get("ocorrencias") or 1)
                for b in meta.get("bots") or []:
                    dados["bots"].add(b)
                if dados["exemplo"] is None or (meta.get("ocorrencias") or 0) > 1:
                    texto = json.dumps(encolhe(no), indent=1, ensure_ascii=False)
                    if len(texto) <= MAX_EXEMPLO:
                        dados["exemplo"] = json.loads(texto)
                        dados["exemplo_arquivo"] = "%s/%s/%s" % (pacote, versao, arquivo.name)
                lidos += 1
        log("  %-28s %d versao(oes)" % (pacote, len([p for p in pasta_pacote.iterdir() if p.is_dir()])))
    return catalogo, lidos, ilegiveis


def ordena_versao(versao: str):
    """Ordena versoes de forma util: 4.10 depois de 4.9, sufixo de build no fim."""
    base = versao.split("-")[0]
    partes = []
    for p in base.split("."):
        partes.append(int(p) if p.isdigit() else 0)
    return (partes, versao)


def serializa(catalogo):
    """Converte os conjuntos em listas ordenadas e monta a estrutura final."""
    pacotes = defaultdict(lambda: defaultdict(dict))
    for (pacote, versao, comando), d in catalogo.items():
        atributos = {}
        for nome, reg in sorted(d["atributos"].items()):
            entrada = {"tipos": sorted(reg["tipos"]), "payload": sorted(reg["chaves"])}
            if reg["enums"]:
                valores = sorted(reg["enums"])
                entrada["valoresObservados"] = valores[:MAX_ENUM]
                if len(valores) > MAX_ENUM:
                    entrada["valoresObservadosTruncados"] = len(valores)
            if reg["aninhado"]:
                entrada["aninhado"] = sorted(reg["aninhado"])
            atributos[nome] = entrada
        pacotes[pacote][versao][comando] = {
            "atributos": atributos,
            "returnTo": sorted(d["returnTo"]),
            "returns": sorted(d["returns"]),
            "composto": d["composto"],
            "ramos": sorted(d["ramos"]),
            "camposExtras": sorted(d["campos_extras"]),
            "variantesDeFormato": d["variantes"],
            "ocorrencias": d["ocorrencias"],
            "botsDistintos": len(d["bots"]),
            "exemplo": d["exemplo"],
            "exemploArquivo": d["exemplo_arquivo"],
        }
    return {p: {v: pacotes[p][v] for v in sorted(pacotes[p], key=ordena_versao)}
            for p in sorted(pacotes)}


def diferencas(pacotes):
    """Para cada comando, o que muda de uma versao para a seguinte."""
    saida = {}
    for pacote, versoes in pacotes.items():
        por_comando = defaultdict(list)
        for versao in sorted(versoes, key=ordena_versao):
            for comando, dados in versoes[versao].items():
                por_comando[comando].append((versao, dados))
        for comando, linha in por_comando.items():
            if len(linha) < 2:
                continue
            mudancas = []
            for (v1, d1), (v2, d2) in zip(linha, linha[1:]):
                a1, a2 = set(d1["atributos"]), set(d2["atributos"])
                entrou, saiu = sorted(a2 - a1), sorted(a1 - a2)
                enums = []
                for nome in sorted(a1 & a2):
                    e1 = set(d1["atributos"][nome].get("valoresObservados") or [])
                    e2 = set(d2["atributos"][nome].get("valoresObservados") or [])
                    if e2 - e1:
                        enums.append("%s +%s" % (nome, sorted(e2 - e1)))
                if entrou or saiu or enums:
                    mudancas.append({"de": v1, "para": v2, "atributosNovos": entrou,
                                     "atributosAusentes": saiu, "valoresNovos": enums})
            if mudancas:
                saida["%s.%s" % (pacote, comando)] = {
                    "versoes": [v for v, _ in linha], "mudancas": mudancas}
    return saida


INVALIDO = re.compile(r'[<>:"/\|?*]')


def nome_arquivo(comando: str) -> str:
    """Nome de arquivo seguro para um comando. Ponto e permitido; o resto nao."""
    limpo = INVALIDO.sub("_", comando).strip(" .") or "comando"
    return limpo + ".json"


def escreve(destino: Path, pacotes, difs, lidos, ilegiveis, log=print):
    """Um arquivo por comando, com todas as versoes daquele comando dentro.

    Nada de catalogo unico gigante: para responder sobre Excel_MS.OpenSpreadsheet
    basta abrir Excel_MS/OpenSpreadsheet.json, que tem as 28 versoes dele e as
    diferencas entre elas. O index.json so lista o que existe onde.
    """
    destino.mkdir(parents=True, exist_ok=True)

    # reorganiza: pacote -> comando -> versao
    por_comando = defaultdict(lambda: defaultdict(dict))
    for pacote, versoes in pacotes.items():
        for versao, comandos in versoes.items():
            for comando, dados in comandos.items():
                por_comando[pacote][comando][versao] = dados

    indice = {}
    arquivos = 0
    for pacote in sorted(por_comando):
        pasta = destino / pacote
        pasta.mkdir(parents=True, exist_ok=True)
        indice[pacote] = {}
        for comando in sorted(por_comando[pacote]):
            versoes = por_comando[pacote][comando]
            ordem = sorted(versoes, key=ordena_versao)
            ficha = {
                "package": pacote,
                "command": comando,
                "versoes": ordem,
                "versaoMaisRecente": ordem[-1],
                "fonte": "uso real lido do Control Room; nao e especificacao",
                "porVersao": {v: versoes[v] for v in ordem},
                "diferencasEntreVersoes": difs.get("%s.%s" % (pacote, comando), {}).get("mudancas", []),
            }
            arquivo = nome_arquivo(comando)
            escreve_json(pasta / arquivo, ficha)
            arquivos += 1
            indice[pacote][comando] = {
                "arquivo": "%s/%s" % (pacote, arquivo),
                "versoes": ordem,
                "versaoMaisRecente": ordem[-1],
                "ocorrencias": sum(d["ocorrencias"] for d in versoes.values()),
                "mudaEntreVersoes": bool(ficha["diferencasEntreVersoes"]),
            }

    total_cmd = sum(len(v) for p in pacotes.values() for v in p.values())
    total_ver = sum(len(p) for p in pacotes.values())
    distintos = sum(len(c) for c in indice.values())

    escreve_json(destino / "index.json", {
        "fonte": "nos reais lidos do Control Room (Actions/), destilados",
        "evidenceTier": "verified-export",
        "layout": "<Pacote>/<comando>.json — um arquivo por comando, com todas as versoes dele dentro",
        "limites": ("Descreve uso observado, nao especificacao. Atributo ausente pode ser opcional "
                    "ou apenas nao usado. Proposito, obrigatoriedade, limites e documentacao oficial "
                    "nao estao nos dados."),
        "pacotes": len(indice), "versoes": total_ver, "combinacoes": total_cmd,
        "comandosDistintos": distintos, "arquivos": arquivos,
        "arquivosLidos": lidos, "arquivosIlegiveis": ilegiveis,
        "pacotesComandos": indice,
    })

    linhas = ["# Action catalog (generated)", "",
              "Um arquivo por comando, em `<Pacote>/<comando>.json`, com **todas as versoes daquele "
              "comando** dentro e as diferencas entre elas. Destilado de `Actions/`, os nos reais "
              "lidos do Control Room. Gerado por `tools/build_action_reference.py` — nao editar a mao.", "",
              "| | |", "|---|---:|",
              "| Pacotes | %d |" % len(indice),
              "| Arquivos de comando | %d |" % arquivos,
              "| Versoes (pacote+versao) | %d |" % total_ver,
              "| Combinacoes pacote/versao/comando | %d |" % total_cmd,
              "| Arquivos de uso lidos | %d |" % lidos,
              "| Comandos que mudam entre versoes | %d |" % len(difs), "",
              "## Como consultar", "",
              "```bash",
              "uv run python tools/action_lookup.py Excel_MS OpenSpreadsheet",
              "uv run python tools/action_lookup.py Excel_MS OpenSpreadsheet --version 6.19.1",
              "uv run python tools/action_lookup.py Excel_MS OpenSpreadsheet --diffs",
              "uv run python tools/action_lookup.py --find spreadsheet",
              "```", "",
              "Ou abra o arquivo direto: `Excel_MS/OpenSpreadsheet.json` tem `porVersao` com cada "
              "versao e `diferencasEntreVersoes` com o que entra e sai de uma para a outra. "
              "`index.json` lista pacotes, comandos e em que versoes cada um aparece.", "",
              "## Limites desta fonte", "",
              "E uso observado, nao especificacao. Um atributo que nunca apareceu pode ser opcional "
              "ou so nao ter sido usado. Proposito da acao, obrigatoriedade de cada parametro, "
              "limites e documentacao oficial nao estao nos dados e nao foram inventados. "
              "`valoresObservados` quer dizer visto, nao permitido.", "",
              "## Pacotes", "", "| Pacote | Comandos | Versoes | Usos |", "|---|---:|---:|---:|"]
    for pacote in sorted(indice):
        versoes = pacotes[pacote]
        usos = sum(d["ocorrencias"] for v in versoes.values() for d in v.values())
        linhas.append("| `%s` | %d | %d | %d |" % (pacote, len(indice[pacote]), len(versoes), usos))
    (destino / "index.md").write_text(chr(10).join(linhas) + chr(10), encoding="utf-8")

    cobertura = {
        "pacotes": len(indice), "versoes": total_ver, "combinacoes": total_cmd,
        "comandosDistintos": distintos, "arquivosDeComando": arquivos,
        "arquivosLidos": lidos, "arquivosIlegiveis": ilegiveis,
        "combinacoesComExemplo": sum(1 for p in pacotes.values() for v in p.values()
                                     for d in v.values() if d["exemplo"]),
        "combinacoesSemAtributos": sum(1 for p in pacotes.values() for v in p.values()
                                       for d in v.values() if not d["atributos"]),
        "comandosComMaisDeUmaVersao": len(difs),
    }
    escreve_json(destino / "coverage.json", cobertura)
    log("")
    for k, v in cobertura.items():
        log("  %-28s %s" % (k, v))
    return cobertura


def escreve_json(caminho: Path, dados):
    caminho.write_text(json.dumps(dados, indent=1, ensure_ascii=False) + chr(10), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--actions", default="Actions", help="Pasta com os nos baixados")
    ap.add_argument("--out", help="Destino do catalogo (default: references/commands/generated da skill)")
    args = ap.parse_args()

    raiz = Path(args.actions)
    if not raiz.is_dir():
        print("ERRO: %s nao existe" % raiz, file=sys.stderr)
        return 2
    destino = Path(args.out) if args.out else Path(
        Path.home(), ".claude", "skills", "automation-anywhere-skill",
        "references", "commands", "generated")

    print("lendo %s ..." % raiz.resolve())
    catalogo, lidos, ilegiveis = varre(raiz)
    pacotes = serializa(catalogo)
    difs = diferencas(pacotes)
    escreve(destino, pacotes, difs, lidos, ilegiveis)
    print("\ncatalogo gravado em %s" % destino)
    return 0


if __name__ == "__main__":
    sys.exit(main())
