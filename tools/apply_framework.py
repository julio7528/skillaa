#!/usr/bin/env python3
r"""Envelopa os nos de um bot no framework padrao de subtask.

Framework (Automations/Templates/Subtask.framework.json), capturado de um bot
real do Control Room:

    ErrorHandler.try
      Step "Header"
        Comment  Author: <autor>
        Comment  Description: <o que a task faz>
      Step "Process"
        LogToFile.logToServer  "<Nome> Started"
        ... os nos do bot ...
        LogToFile.logToServer  "<Nome> Ended"
      branch catch (BotException)
        returns: errorMessage -> sErrorMessage, errorLineNumber -> nErrorLineNumber
        String.assign  "An error happened at line $nErrorLineNumber...$. Error: $sErrorMessage$"
        LogToFile.logToServer  nivel Error, com o mapa de variaveis

Os comentarios de lacuna do template ("Author: Xxxxx", "Here starts the subtask
steps") nao sao copiados: entram o autor e a descricao de verdade, e no lugar dos
marcadores entram os nos do proprio bot.

Idempotente: um bot que ja esta no framework e reconhecido pelo Step "Header" e
tem apenas o miolo do Process trocado.

Uso:
    uv run python tools/apply_framework.py Automations --author "Vinicius Ortiz"
    uv run python tools/apply_framework.py Automations/Commons/Excel/XLS_ReadSheetToTable.json

A descricao de cada bot vem do campo "description" do automation-manifest.json,
quando existe; senao do nome do arquivo.
"""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path

HEADER = "Header"
PROCESS = "Process"
MANIFEST = "automation-manifest.json"

# Versoes vistas no template real. Placeholder quando o deployer deve resolver.
FRAMEWORK_PACKAGES = {
    "Comment": "2.17.0",
    "ErrorHandler": "2.13.0-20241115-120032",
    "LogToFile": "3.11.1",
    "Number": "3.11.5",
    "Step": "2.7.0",
    "String": "5.12.6",
}

ERROR_VARS = [
    ("sErrorMessage", "STRING", {"type": "STRING", "string": ""}),
    ("nErrorLineNumber", "NUMBER", {"type": "NUMBER", "number": "0"}),
    ("sExceptionMessage", "STRING", {"type": "STRING", "string": ""}),
]


def uid():
    return str(uuid.uuid4())


def s(x):
    return {"type": "STRING", "string": x}


def node(package, command, attributes=None, children=None, branches=None, **extra):
    out = {"uid": uid(), "commandName": command, "packageName": package, "disabled": False}
    if children is not None:
        out["children"] = children
    if branches is not None:
        out["branches"] = branches
    out["attributes"] = attributes or []
    out.update(extra)
    return out


def comment(texto):
    return node("Comment", "Comment", [{"name": "comment", "value": s(texto)}])


def log(texto_value, nivel="Info", variaveis=None):
    attrs = [{"name": "textToLog", "value": texto_value}]
    if variaveis:
        attrs.append({"name": "variables",
                      "value": {"type": "VARIABLEMAP", "variableMapNames": variaveis}})
    attrs.append({"name": "tags", "value": s("")})
    attrs.append({"name": "logLevel", "value": s(nivel)})
    return node("LogToFile", "logToServer", attrs)


def step(titulo, filhos):
    return node("Step", "step", [{"name": "title", "value": s(titulo)}], children=filhos)


def catch_branch():
    mensagem = ("An error happened at line $nErrorLineNumber.Number:toString$. "
                "Error: $sErrorMessage$")
    return node(
        "ErrorHandler", "catch",
        [{"name": "exceptionType", "value": {"type": "EXCEPTION", "exceptionName": "BotException",
                                             "packageName": "ErrorHandler"}},
         {"name": "continueOnError", "value": {"type": "BOOLEAN", "boolean": False}}],
        children=[
            node("String", "assign",
                 [{"name": "sourceString", "value": {"type": "STRING", "expression": mensagem}}],
                 returnTo={"type": "VARIABLE", "variableName": "sExceptionMessage"}),
            log({"type": "STRING", "expression": "$sExceptionMessage$"}, "Error",
                ["nerrorlinenumber", "serrormessage", "sexceptionmessage"]),
        ],
        returns={"errorMessage": {"type": "VARIABLE", "variableName": "sErrorMessage"},
                 "errorLineNumber": {"type": "VARIABLE", "variableName": "nErrorLineNumber"}})


def ja_no_framework(nodes):
    """True quando o bot ja tem o envelope: try > Step 'Header'."""
    if len(nodes or []) != 1:
        return False
    raiz = nodes[0]
    if (raiz.get("packageName"), raiz.get("commandName")) != ("ErrorHandler", "try"):
        return False
    for filho in raiz.get("children") or []:
        if filho.get("packageName") == "Step":
            for a in filho.get("attributes") or []:
                if a.get("name") == "title" and (a.get("value") or {}).get("string") == HEADER:
                    return True
    return False


def desembrulha_try_solto(nodes):
    """Um try/catch proprio do bot vira redundante dentro do framework.

    O envelope ja traz o seu. Se o miolo for exatamente um ErrorHandler.try que
    nao e do framework, seus filhos sobem e o catch dele e descartado.
    """
    if len(nodes or []) == 1:
        raiz = nodes[0]
        if ((raiz.get("packageName"), raiz.get("commandName")) == ("ErrorHandler", "try")
                and not ja_no_framework(nodes)):
            return list(raiz.get("children") or [])
    return list(nodes or [])


def extrai_miolo(nodes):
    """Devolve os nos de negocio: fora do envelope, ou o miolo do Step 'Process'."""
    if not ja_no_framework(nodes):
        return desembrulha_try_solto(nodes)
    for filho in nodes[0].get("children") or []:
        titulo = next((a.get("value", {}).get("string") for a in filho.get("attributes") or []
                       if a.get("name") == "title"), None)
        if titulo == PROCESS:
            dentro = [n for n in (filho.get("children") or [])
                      if n.get("packageName") != "LogToFile"]  # tira log de inicio e fim
            return desembrulha_try_solto(dentro)
    return []


def envelopa(nome, autor, descricao, miolo):
    return [node("ErrorHandler", "try",
                 children=[
                     step(HEADER, [comment("Author: %s" % autor),
                                   comment("Description: %s" % descricao)]),
                     step(PROCESS, [log(s("%s Started" % nome))] + miolo +
                                   [log(s("%s Ended" % nome))]),
                 ],
                 branches=[catch_branch()])]


def garante_variaveis(variables):
    nomes = {v.get("name") for v in variables}
    for nome, tipo, padrao in ERROR_VARS:
        if nome not in nomes:
            variables.append({"name": nome, "description": "Usada pelo catch do framework.",
                              "type": tipo, "readOnly": False, "input": False, "output": False,
                              "defaultValue": padrao})
    return variables


def garante_pacotes(packages):
    por_nome = {p.get("name"): p for p in packages}
    for nome, versao in FRAMEWORK_PACKAGES.items():
        if nome not in por_nome:
            packages.append({"name": nome, "version": versao, "settingsAttributes": []})
    return sorted(packages, key=lambda p: p.get("name", ""))


def descricoes(raiz: Path):
    """Descricao por nome de bot, lida do manifest quando houver."""
    saida = {}
    for manifesto in raiz.rglob(MANIFEST) if raiz.is_dir() else []:
        dados = json.loads(manifesto.read_text(encoding="utf-8"))
        for nome, contrato in (dados.get("bots") or {}).items():
            if contrato.get("description"):
                saida[nome] = contrato["description"]
    return saida


def aplica(path: Path, autor: str, descricao: str):
    doc = json.loads(path.read_text(encoding="utf-8"))
    nome = path.stem
    miolo = extrai_miolo(doc.get("nodes"))
    doc["nodes"] = envelopa(nome, autor, descricao, miolo)
    doc["variables"] = garante_variaveis(doc.get("variables") or [])
    doc["packages"] = garante_pacotes(doc.get("packages") or [])
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return len(miolo)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("alvo", nargs="?", default="Automations", help="Arquivo .json ou pasta")
    ap.add_argument("--author", default="Vinicius Ortiz", help="Vai no comentario Author do Header")
    args = ap.parse_args()

    alvo = Path(args.alvo)
    if alvo.is_file():
        arquivos, raiz = [alvo], alvo.parent
    elif alvo.is_dir():
        raiz = alvo
        arquivos = [p for p in sorted(alvo.rglob("*.json"))
                    if p.name != MANIFEST and "Templates" not in p.parts]
    else:
        print("ERRO: caminho nao encontrado: %s" % alvo, file=sys.stderr)
        return 2

    mapa = descricoes(raiz)
    for arquivo in arquivos:
        descricao = mapa.get(arquivo.stem) or arquivo.stem
        n = aplica(arquivo, args.author, descricao)
        print("%-52s miolo=%d nos" % (arquivo.relative_to(raiz) if raiz in arquivo.parents else arquivo.name, n))
    print("\n%d bot(s) no framework de subtask." % len(arquivos))
    return 0


if __name__ == "__main__":
    sys.exit(main())
