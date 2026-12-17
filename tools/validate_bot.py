#!/usr/bin/env python3
"""Valida JSON de Task Bot do Automation 360, um arquivo ou uma arvore inteira.

Checagens por bot:
  SCHEMA  JSON Schema (tools/aa-taskbot.schema.json), se jsonschema estiver instalado
  ROOT    secoes de raiz presentes
  VAR     nome de variavel duplicado
  NODE    uid duplicado, inclusive entre arquivos diferentes
  EXPR    toda expressao $variavel$ resolve numa variavel declarada

Checagens no automation-manifest.json:
  MAN     buildOrder e bots batem, dependencia vem antes do dependente, sem ciclo

Uso:
    uv run python tools/validate_bot.py Automations
    uv run python tools/validate_bot.py Automations/Demo/RpaChallengeDemo/MAIN_RpaChallengeDemo.json
    uv run python tools/validate_bot.py --self-test

O deploy chama este modulo antes de subir qualquer coisa e aborta se houver erro.

Limite: o schema e permissivo e foi derivado de um unico export. Passar aqui nao
significa que o bot importa nem que roda no Control Room.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

VAR_RE = re.compile(r"\$([A-Za-z_][A-Za-z0-9_]*)\$")
ROOT_SECTIONS = ("triggers", "nodes", "variables", "packages", "properties")
MANIFEST_NAME = "automation-manifest.json"
DEFAULT_SCHEMA = Path(__file__).with_name("aa-taskbot.schema.json")
# Quando este arquivo roda de dentro da skill, o schema vive em references/schemas/.
FALLBACK_SCHEMA = Path(__file__).resolve().parent.parent / "references" / "schemas" / "aa-taskbot.schema.json"


def load_validator(schema_path=None, quiet=False):
    """Validator do jsonschema, ou None quando o pacote nao esta instalado."""
    path = Path(schema_path) if schema_path else DEFAULT_SCHEMA
    if not path.is_file() and not schema_path and FALLBACK_SCHEMA.is_file():
        path = FALLBACK_SCHEMA
    if not path.is_file():
        if not quiet:
            print("INFO  schema nao encontrado em %s; so checagem estrutural" % path)
        return None
    try:
        import jsonschema
    except ImportError:
        if not quiet:
            print("INFO  jsonschema nao instalado (uv add jsonschema); so checagem estrutural")
        return None
    return jsonschema.Draft202012Validator(json.loads(path.read_text(encoding="utf-8")))


def walk(nodes):
    for node in nodes or []:
        if not isinstance(node, dict):
            continue
        yield node
        yield from walk(node.get("children"))
        for branch in node.get("branches") or []:
            if isinstance(branch, dict):
                yield from walk(branch.get("nodes") or branch.get("children"))


def check_document(path, doc, validator=None, uid_owner=None):
    """Problemas de um documento de bot. uid_owner acumula uids entre arquivos."""
    problems = []
    uid_owner = {} if uid_owner is None else uid_owner
    label = Path(path).name

    if validator is not None:
        for err in validator.iter_errors(doc):
            problems.append("SCHEMA %s: %s" % (list(err.path), err.message))

    for section in ROOT_SECTIONS:
        if section not in doc:
            problems.append("ROOT falta a secao de raiz %r" % section)

    declared = set()
    for v in doc.get("variables") or []:
        name = v.get("name")
        if name in declared:
            problems.append("VAR variavel duplicada %r" % name)
        declared.add(name)

    for node in walk(doc.get("nodes")):
        uid = node.get("uid")
        if not uid:
            problems.append("NODE no %r sem uid" % node.get("commandName"))
            continue
        if uid in uid_owner:
            where = uid_owner[uid]
            problems.append("NODE uid %s repetido (%s)" % (
                uid, "tambem em %s" % where if where != label else "dentro deste arquivo"))
        uid_owner[uid] = label

    for ref in sorted(set(VAR_RE.findall(json.dumps(doc)))):
        if ref not in declared:
            problems.append("EXPR $%s$ sem variavel declarada" % ref)

    problems.extend(check_literal_vars(doc))
    return problems


# Atributos em que um $nome$ literal e intencional: o texto a PROCURAR. O
# Inicializar_Config do framework faz String.replace com find="$stUsername$" para
# trocar esse marcador do Config.xml pelo usuario da maquina.
LITERAL_DOLLAR_OK = {"find"}


def check_literal_vars(value, path="doc"):
    """Variavel dentro de 'string' nao referencia nada: o Editor escapa e vira $$nome$$."""
    found = []
    if isinstance(value, dict):
        if value.get("name") in LITERAL_DOLLAR_OK:
            return found
        literal = value.get("string")
        if isinstance(literal, str) and VAR_RE.search(literal):
            found.append("VARLIT %s: %r esta em \"string\"; variavel so funciona em \"expression\"" % (
                path, literal))
        for key, sub in value.items():
            if key != "string":
                found.extend(check_literal_vars(sub, "%s.%s" % (path, key)))
    elif isinstance(value, list):
        for i, sub in enumerate(value):
            found.extend(check_literal_vars(sub, "%s[%d]" % (path, i)))
    return found


def check_manifest(manifest):
    problems = []
    bots = manifest.get("bots") or {}
    order = manifest.get("buildOrder") or []

    missing = set(bots) - set(order)
    extra = set(order) - set(bots)
    if missing:
        problems.append("MAN bots fora do buildOrder: %s" % sorted(missing))
    if extra:
        problems.append("MAN nomes no buildOrder sem bot: %s" % sorted(extra))

    pos = {name: i for i, name in enumerate(order)}
    for name, contract in bots.items():
        for dep in contract.get("dependsOn") or []:
            if dep not in bots:
                problems.append("MAN %s depende de bot desconhecido %s" % (name, dep))
            elif name in pos and dep in pos and pos[dep] > pos[name]:
                problems.append("MAN %s e construido antes da dependencia %s" % (name, dep))

    state = {}

    def visit(name, trail):
        if state.get(name) == "done":
            return
        if state.get(name) == "open":
            problems.append("MAN ciclo de dependencia: %s" % " -> ".join(trail + [name]))
            return
        state[name] = "open"
        for dep in (bots.get(name) or {}).get("dependsOn") or []:
            if dep in bots:
                visit(dep, trail + [name])
        state[name] = "done"

    for name in bots:
        visit(name, [])

    if manifest.get("status") == "DESIGN_ONLY" and not manifest.get("warning"):
        problems.append("MAN status DESIGN_ONLY sem campo warning dizendo o que falta")

    return problems


def validate_paths(paths, validator=None, log=print, base=None):
    """Valida uma lista de arquivos de bot. Devolve o total de problemas."""
    uid_owner, total = {}, 0
    for path in paths:
        path = Path(path)
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            log("ERRO  %-44s JSON ilegivel: %s" % (path.name, exc))
            total += 1
            continue
        problems = check_document(path, doc, validator, uid_owner)
        total += len(problems)
        shown = path.relative_to(base) if base and base in path.parents else path.name
        log("%s  %-44s vars=%-3d nodes=%d" % (
            "OK  " if not problems else "ERRO", shown,
            len(doc.get("variables") or []), len(doc.get("nodes") or [])))
        for p in problems:
            log("        - %s" % p)
    return total


def self_test(validator):
    good = {
        "triggers": [], "variables": [{"name": "vX", "type": "STRING"}],
        "packages": [], "properties": {}, "workItemTemplateName": None,
        "nodes": [{"uid": "u1", "commandName": "runTask", "packageName": "TaskBot",
                   "attributes": [{"name": "a", "value": {"type": "STRING", "expression": "$vX$"}}]}],
    }
    cases = []

    # Estes dois so sao pegos pelo schema; sem jsonschema nao ha o que provar.
    if validator is not None:
        bad = json.loads(json.dumps(good)); bad["nodes"][0].pop("packageName")
        cases.append(("no sem packageName", bad, "SCHEMA"))
        bad = json.loads(json.dumps(good)); bad["variables"][0].pop("type")
        cases.append(("variavel sem type", bad, "SCHEMA"))

    bad = json.loads(json.dumps(good)); bad.pop("packages")
    cases.append(("secao de raiz faltando", bad, "ROOT"))
    bad = json.loads(json.dumps(good)); bad["variables"].append({"name": "vX", "type": "NUMBER"})
    cases.append(("variavel duplicada", bad, "VAR"))
    bad = json.loads(json.dumps(good)); bad["nodes"][0]["attributes"][0]["value"]["expression"] = "$vGhost$"
    cases.append(("expressao sem variavel", bad, "EXPR"))
    bad = json.loads(json.dumps(good)); bad["nodes"][0].pop("uid")
    cases.append(("no sem uid", bad, "NODE"))

    bad = json.loads(json.dumps(good))
    bad["nodes"][0]["attributes"][0]["value"] = {"type": "FILE", "string": "file://$vX$"}
    cases.append(("variavel dentro de string", bad, "VARLIT"))

    failures = 0
    if check_document("good.json", good, validator, {}):
        failures += 1
        print("FALHA documento de controle deveria passar limpo")
    else:
        print("ok    documento de controle passa limpo")

    for label, doc, expect in cases:
        found = check_document("bad.json", doc, validator, {})
        if any(p.startswith(expect) for p in found):
            print("ok    %-24s pego por %s" % (label, expect))
        else:
            failures += 1
            print("FALHA %-24s esperava %s, veio %s" % (label, expect, found))

    cyclic = {"buildOrder": ["a", "b"], "bots": {"a": {"dependsOn": ["b"]}, "b": {"dependsOn": ["a"]}}}
    if any(p.startswith("MAN ciclo") for p in check_manifest(cyclic)):
        print("ok    ciclo no manifest        pego por MAN")
    else:
        failures += 1
        print("FALHA ciclo no manifest nao foi pego")

    if validator is None:
        print("aviso  sem jsonschema: as checagens SCHEMA nao foram exercitadas")
    print("\nself-test: %s" % ("PASS" if not failures else "%d FALHA(S)" % failures))
    return 1 if failures else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("target", nargs="?", default="Automations", help="Arquivo .json ou pasta (default: Automations)")
    ap.add_argument("--schema", help="JSON Schema (default: tools/aa-taskbot.schema.json)")
    ap.add_argument("--self-test", action="store_true", help="Prova que as checagens disparam e sai")
    args = ap.parse_args()

    validator = load_validator(args.schema)
    if args.self_test:
        return self_test(validator)

    target = Path(args.target)
    if target.is_file():
        files, manifests, base = [target], [], None
    elif target.is_dir():
        every = sorted(target.rglob("*.json"))
        files = [p for p in every if p.name != MANIFEST_NAME]
        manifests = [p for p in every if p.name == MANIFEST_NAME]
        base = target.resolve()
        files = [p.resolve() for p in files]
    else:
        print("ERRO  caminho nao encontrado: %s" % target, file=sys.stderr)
        return 2

    if not files and not manifests:
        print("ERRO  nenhum JSON em %s" % target, file=sys.stderr)
        return 2

    total = validate_paths(files, validator, base=base)

    for path in manifests:
        problems = check_manifest(json.loads(path.read_text(encoding="utf-8")))
        total += len(problems)
        shown = path.resolve().relative_to(base) if base else path.name
        print("%s  %s" % ("OK  " if not problems else "ERRO", shown))
        for p in problems:
            print("        - %s" % p)

    print("\n%d problema(s). Checagem estatica: passar aqui nao garante import nem execucao." % total)
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
