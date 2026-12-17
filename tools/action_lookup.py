#!/usr/bin/env python3
r"""Consulta o catalogo de acoes: um arquivo por comando, versoes dentro dele.

Layout do catalogo (gerado por build_action_reference.py):

    <Pacote>/<comando>.json   todas as versoes daquele comando e as diferencas
    index.json                que pacotes e comandos existem, e em que versoes

Abrir um comando custa o tamanho daquele comando, nao do catalogo inteiro.

Uso:
    uv run python tools/action_lookup.py --list                       pacotes
    uv run python tools/action_lookup.py Excel_MS                     comandos do pacote
    uv run python tools/action_lookup.py Excel_MS OpenSpreadsheet     versao mais recente
    uv run python tools/action_lookup.py Excel_MS OpenSpreadsheet --version 6.19.1
    uv run python tools/action_lookup.py Excel_MS OpenSpreadsheet --all-versions
    uv run python tools/action_lookup.py Excel_MS OpenSpreadsheet --diffs
    uv run python tools/action_lookup.py --find spreadsheet
    uv run python tools/action_lookup.py Excel_MS OpenSpreadsheet --json

Trabalha so com arquivos locais: nao acessa o Control Room.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

PADRAO = Path(Path.home(), ".claude", "skills", "automation-anywhere-skill",
              "references", "commands", "generated")
INVALIDO = re.compile(r'[<>:"/\\|?*]')


def ordena_versao(versao: str):
    base = versao.split("-")[0]
    return ([int(p) if p.isdigit() else 0 for p in base.split(".")], versao)


def nome_arquivo(comando: str) -> str:
    return (INVALIDO.sub("_", comando).strip(" .") or "comando") + ".json"


def carrega(caminho: Path):
    if not caminho.is_file():
        raise SystemExit("ERRO: %s nao encontrado. Gere com tools/build_action_reference.py" % caminho)
    return json.loads(caminho.read_text(encoding="utf-8"))


def mostra_versao(pacote, comando, versao, dados):
    print("%s.%s  (versao %s)" % (pacote, comando, versao))
    print("-" * 70)
    print("usos observados: %d em %d bot(s) | variantes de formato: %d"
          % (dados["ocorrencias"], dados["botsDistintos"], dados["variantesDeFormato"]))
    if dados["composto"]:
        print("no composto: tem children")
    if dados["ramos"]:
        print("ramos observados: %s" % ", ".join(dados["ramos"]))
    if dados["returnTo"]:
        print("returnTo: %s" % ", ".join(dados["returnTo"]))
    if dados["returns"]:
        print("returns (saidas nomeadas): %s" % ", ".join(dados["returns"]))
    if dados["camposExtras"]:
        print("campos extras no no: %s" % ", ".join(dados["camposExtras"]))

    print("\natributos:")
    if not dados["atributos"]:
        print("  (nenhum atributo observado)")
    for nome, info in dados["atributos"].items():
        linha = "  %-34s %s" % (nome, "/".join(info["tipos"]) or "?")
        if info.get("payload"):
            linha += "  payload: %s" % ",".join(info["payload"])
        print(linha)
        if info.get("valoresObservados"):
            print("      valores: %s%s" % (
                ", ".join(info["valoresObservados"]),
                " (+%d)" % info["valoresObservadosTruncados"]
                if info.get("valoresObservadosTruncados") else ""))
        if info.get("aninhado"):
            print("      aninhado: %s" % "; ".join(info["aninhado"]))

    if dados.get("exemplo"):
        print("\nexemplo (de Actions/%s):" % dados.get("exemploArquivo"))
        print(json.dumps(dados["exemplo"], indent=1, ensure_ascii=False))


def mostra_diffs(ficha):
    mudancas = ficha.get("diferencasEntreVersoes") or []
    if not mudancas:
        print("sem diferenca registrada entre versoes de %s.%s (uma versao so, ou a forma nao mudou)"
              % (ficha["package"], ficha["command"]))
        return
    print("%s.%s — %d versao(oes): %s" % (ficha["package"], ficha["command"],
                                          len(ficha["versoes"]), ", ".join(ficha["versoes"])))
    for m in mudancas:
        print("\n  %s -> %s" % (m["de"], m["para"]))
        if m["atributosNovos"]:
            print("    atributos novos:    %s" % ", ".join(m["atributosNovos"]))
        if m["atributosAusentes"]:
            print("    atributos ausentes: %s" % ", ".join(m["atributosAusentes"]))
        for v in m["valoresNovos"]:
            print("    valores novos:      %s" % v)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pacote", nargs="?", help="Nome do pacote, ex.: Excel_MS")
    ap.add_argument("comando", nargs="?", help="Nome do comando, ex.: OpenSpreadsheet")
    ap.add_argument("--version", help="Versao exata. Sem isso, a mais recente")
    ap.add_argument("--all-versions", action="store_true", help="Mostra todas as versoes do comando")
    ap.add_argument("--list", action="store_true", help="Lista pacotes")
    ap.add_argument("--find", help="Procura pacote ou comando por pedaco do nome")
    ap.add_argument("--diffs", action="store_true", help="Diferencas entre versoes do comando")
    ap.add_argument("--json", action="store_true", help="Saida crua")
    ap.add_argument("--base", help="Pasta do catalogo gerado")
    args = ap.parse_args()

    base = Path(args.base) if args.base else PADRAO
    indice = carrega(base / "index.json")
    mapa = indice["pacotesComandos"]

    if args.list:
        print("%d pacote(s), %d versao(oes), %d comando(s), %d combinacao(oes)"
              % (indice["pacotes"], indice["versoes"], indice["comandosDistintos"],
                 indice["combinacoes"]))
        for pacote in sorted(mapa):
            versoes = {v for c in mapa[pacote].values() for v in c["versoes"]}
            print("  %-28s %2d versao(oes)  %3d comando(s)" % (pacote, len(versoes), len(mapa[pacote])))
        return 0

    if args.find:
        alvo = args.find.lower()
        achou = False
        for pacote in sorted(mapa):
            for comando, info in sorted(mapa[pacote].items()):
                if alvo in pacote.lower() or alvo in comando.lower():
                    achou = True
                    print("  %-24s %-36s %d versao(oes)%s"
                          % (pacote, comando, len(info["versoes"]),
                             "  muda entre versoes" if info["mudaEntreVersoes"] else ""))
        if not achou:
            print("nada com %r" % args.find)
        return 0

    if not args.pacote:
        ap.print_help()
        return 2

    if args.pacote not in mapa:
        parecidos = [p for p in mapa if args.pacote.lower() in p.lower()]
        print("pacote %r nao esta no catalogo.%s" % (
            args.pacote, (" Parecidos: %s" % ", ".join(parecidos[:8])) if parecidos else ""),
            file=sys.stderr)
        return 1

    if not args.comando:
        print("%s: %d comando(s)" % (args.pacote, len(mapa[args.pacote])))
        for comando, info in sorted(mapa[args.pacote].items()):
            print("  %-36s %2d versao(oes)  mais recente: %s%s"
                  % (comando, len(info["versoes"]), info["versaoMaisRecente"],
                     "  (muda entre versoes)" if info["mudaEntreVersoes"] else ""))
        return 0

    if args.comando not in mapa[args.pacote]:
        print("comando %r nao aparece em %s. Comandos: %s"
              % (args.comando, args.pacote, ", ".join(sorted(mapa[args.pacote]))), file=sys.stderr)
        return 1

    ficha = carrega(base / args.pacote / nome_arquivo(args.comando))

    if args.diffs:
        if args.json:
            print(json.dumps(ficha.get("diferencasEntreVersoes") or [], indent=1, ensure_ascii=False))
            return 0
        mostra_diffs(ficha)
        return 0

    if args.json:
        print(json.dumps(ficha, indent=1, ensure_ascii=False))
        return 0

    if args.all_versions:
        for versao in ficha["versoes"]:
            mostra_versao(args.pacote, args.comando, versao, ficha["porVersao"][versao])
            print("\n" + "=" * 70 + "\n")
        mostra_diffs(ficha)
        return 0

    versao = args.version or ficha["versaoMaisRecente"]
    if versao not in ficha["porVersao"]:
        print("versao %r nao existe para esse comando. Versoes: %s"
              % (versao, ", ".join(ficha["versoes"])), file=sys.stderr)
        return 1
    mostra_versao(args.pacote, args.comando, versao, ficha["porVersao"][versao])

    outras = [v for v in ficha["versoes"] if v != versao]
    if outras:
        print("\noutras %d versao(oes) deste comando: %s" % (
            len(outras), ", ".join(outras[:6]) + (" ..." if len(outras) > 6 else "")))
        if ficha.get("diferencasEntreVersoes"):
            print("a forma MUDA entre versoes. Veja com: --diffs")
        else:
            print("a forma nao muda entre elas.")
    print("\nFonte: uso real, nao especificacao. Atributo que nunca apareceu pode ser")
    print("opcional ou apenas nao usado; obrigatoriedade e limites nao estao nos dados.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
