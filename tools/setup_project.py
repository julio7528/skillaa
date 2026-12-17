#!/usr/bin/env python3
r"""Monta um projeto de Task Bots do zero, pronto para validar e publicar.

Cria a arvore de pastas, copia as ferramentas com os nomes certos, grava as
regras do projeto e o CLAUDE.md, e deixa o ambiente a um `uv sync` de rodar.
Idempotente: arquivo que ja existe nao e sobrescrito sem --force.

Uso:
    python tools/setup_project.py                      monta na pasta atual
    python tools/setup_project.py --dir E:\Projetos\X  monta em outra pasta
    python tools/setup_project.py --author "Fulano" --project "Faturamento"
    python tools/setup_project.py --force              sobrescreve o que ja existe
    python tools/setup_project.py --dry-run            so lista o que faria

Depois de rodar, faca as cinco perguntas de intake (framework de main,
framework de subtask, nomenclatura de variavel, de task/subtask e de
input/output) e atualize .claude/rules/coding-standards.md com as respostas.
O script imprime as perguntas no fim.

Nao cria bot nenhum: estrutura e ferramenta e o que ele entrega.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent

# template da skill -> caminho no projeto
FERRAMENTAS = {
    "tools/deploy_repository.py": "tools/deploy_bots.py",
    "tools/validate_bot.py": "tools/validate_bot.py",
    "tools/download_actions.py": "tools/download_actions.py",
    "tools/pull_bots.py": "tools/pull_bots.py",
    "tools/apply_framework.py": "tools/apply_framework.py",
    "tools/build_action_reference.py": "tools/build_action_reference.py",
    "tools/action_lookup.py": "tools/action_lookup.py",
    "references/schemas/aa-taskbot.schema.json": "tools/aa-taskbot.schema.json",
}

PASTAS = ["Automations/Commons", "Automations/Templates", "tools", ".claude/rules"]

ENV_EXEMPLO = """# Copie para .env e preencha. O .env nunca vai para o controle de versao.

AA_BASE_URL=https://seu-tenant.my.automationanywhere.digital

# api    = os scripts se autenticam sozinhos e renovam o token quando vence.
# manual = voce cola um token pronto; quando expirar, o script pede outro no terminal.
AA_LOGIN_MODE=api

# --- AA_LOGIN_MODE=api ---------------------------------------------------
AA_USERNAME=
# Prefira a API key a senha: e revogavel e tem validade propria.
# Control Room > seu perfil > API key.
AA_API_KEY=
# So use se nao houver API key. Nunca as duas.
AA_PASSWORD=
# true permite sessao simultanea com a do navegador. false derruba a outra.
AA_MULTIPLE_LOGIN=false

# --- AA_LOGIN_MODE=manual ------------------------------------------------
# O x-authorization de uma sessao do Control Room. Dura cerca de 20 minutos.
AA_AUTH_TOKEN=

# --- geral ---------------------------------------------------------------
# Bots lidos ao mesmo tempo pelo download_actions.
AA_MAX_PARALLEL=10
"""

GITIGNORE = """# credenciais
.env

# estado de deploy: ids do workspace, especifico de cada ambiente
.aa-deploy-state.json

# conteudo baixado do Control Room
Actions/
Baixados/
Template/

# python / uv
# uv.lock e versionado de proposito; o ambiente nao
__pycache__/
*.pyc
.venv/
"""

PYPROJECT = """[project]
name = "{slug}"
version = "0.1.0"
description = "Task Bots do Automation 360 em arquitetura modular"
requires-python = ">=3.10"
# Os scripts rodam com a biblioteca padrao. jsonschema e para validar os JSON.
dependencies = [
    "jsonschema>=4.26",
]

[tool.uv]
package = false
"""

LEIAME_AUTOMATIONS = """# Automations

Os bots. Um modulo por sistema em `Commons/`, robos de processo em pasta propria,
frameworks em `Templates/`.

Regras em [../.claude/rules/architecture.md](../.claude/rules/architecture.md).
"""

LEIAME_TEMPLATES = """# Templates

Frameworks de bot capturados do Control Room, nunca escritos a mao.

Para capturar: monte o bot modelo no Bot Editor, pegue o id dele e rode

    uv run python tools/pull_bots.py <id> --out /tmp/modelo --flat

Depois mova o JSON para ca como `Subtask.framework.json` ou `Main.framework.json`
e aplique com `tools/apply_framework.py`.
"""

PERGUNTAS = """
Perguntas de intake — faca todas antes de gerar o primeiro bot:

  1. Existe framework para o bot MAIN? Se sim, peca o JSON exportado ou o id dele.
  2. Existe framework para SUBTASK? Mesma coisa.
  3. Qual a convencao de nome de VARIAVEL?        ex.: s/n/t por tipo, ou i/o por direcao
  4. Qual a convencao de nome de TASK e SUBTASK?  ex.: MAIN_<Processo>, <SISTEMA>_<Acao>
  5. Qual a convencao de INPUT e OUTPUT?          ex.: i<Nome> / o<Nome>, vConfig_, vResult_

SEMPRE pergunte, de forma interativa (AskUserQuestion), nao so liste no texto:
duas chamadas (1-4, depois 5). Toda pergunta oferece "Nao temos" e "Vou perguntar
ao cliente"; a resposta pode vir do usuario ou do cliente dele.

"Nao temos" e resposta valida e esperada: registre como indefinido em
.claude/rules/coding-standards.md, diga qual default usou, e siga. "Vou perguntar
ao cliente" fica como pendente, com default declarado, e so aquele item e
perguntado de novo quando a resposta chegar. Nunca invente convencao em silencio.
"""

PADRAO_INDEFINIDO = ("**assumido** — nenhum padrao foi informado. Seguir para manter consistencia; "
                     "trocar sem discussao quando houver padrao, atualizando este arquivo e "
                     "renomeando o que ja foi gerado.")


def escreve(destino: Path, conteudo: str, force: bool, dry: bool, log) -> bool:
    if destino.exists() and not force:
        log("  = %-46s ja existe, mantido" % destino.name)
        return False
    if dry:
        log("  + %-46s (dry-run)" % destino.name)
        return True
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(conteudo, encoding="utf-8")
    log("  + %s" % destino.name)
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=".", help="Pasta do projeto (default: a atual)")
    ap.add_argument("--project", help="Nome do projeto (default: nome da pasta)")
    ap.add_argument("--author", default="", help="Vai no Author do framework e no CLAUDE.md")
    ap.add_argument("--force", action="store_true", help="Sobrescreve arquivos existentes")
    ap.add_argument("--dry-run", action="store_true", help="So mostra o que faria")
    args = ap.parse_args()

    raiz = Path(args.dir).resolve()
    nome = args.project or raiz.name
    autor = args.author or "<preencher>"
    slug = "".join(c if c.isalnum() or c in "-_" else "-" for c in nome.lower()) or "automation-bots"
    log = print

    log("montando projeto em %s" % raiz)
    log("")

    log("pastas:")
    for pasta in PASTAS:
        alvo = raiz / pasta
        if alvo.is_dir():
            log("  = %-46s ja existe" % pasta)
        else:
            log("  + %s" % pasta)
            if not args.dry_run:
                alvo.mkdir(parents=True, exist_ok=True)

    log("\nferramentas:")
    faltando = []
    for origem_rel, destino_rel in FERRAMENTAS.items():
        origem = SKILL / origem_rel
        if not origem.is_file():
            faltando.append(origem_rel)
            log("  ! %-46s template ausente na skill" % destino_rel)
            continue
        destino = raiz / destino_rel
        if destino.exists() and not args.force:
            log("  = %-46s ja existe, mantido" % destino_rel)
            continue
        log("  + %s" % destino_rel)
        if not args.dry_run:
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(origem, destino)

    log("\narquivos de projeto:")
    escreve(raiz / ".env.example", ENV_EXEMPLO, args.force, args.dry_run, log)
    escreve(raiz / ".gitignore", GITIGNORE, args.force, args.dry_run, log)
    escreve(raiz / "pyproject.toml", PYPROJECT.format(slug=slug), args.force, args.dry_run, log)
    escreve(raiz / "Automations" / "README.md", LEIAME_AUTOMATIONS, args.force, args.dry_run, log)
    escreve(raiz / "Automations" / "Templates" / "README.md", LEIAME_TEMPLATES, args.force, args.dry_run, log)

    modelo_claude = (SKILL / "scaffold" / "CLAUDE.md").read_text(encoding="utf-8")
    escreve(raiz / "CLAUDE.md",
            modelo_claude.replace("{{PROJECT}}", nome).replace("{{AUTHOR}}", autor)
            .replace("{{STATUS}}", "Projeto recem-estruturado. Nenhum bot criado ainda."),
            args.force, args.dry_run, log)

    log("\nregras:")
    for arquivo in sorted((SKILL / "scaffold" / "rules").glob("*.md")):
        texto = (arquivo.read_text(encoding="utf-8")
                 .replace("{{AUTHOR}}", autor)
                 .replace("{{NAMING_STATUS}}",
                          "Perguntar no intake e preencher aqui. Enquanto nao houver resposta, "
                          "as linhas abaixo sao default assumido, nao padrao da casa.")
                 .replace("{{FRAMEWORK_SUBTASK}}", "**a definir** — perguntar no intake")
                 .replace("{{FRAMEWORK_MAIN}}", "**a definir** — perguntar no intake")
                 .replace("{{NAMING_VAR_STATUS}}", "assumido")
                 .replace("{{NAMING_VAR}}", "Prefixo por papel: `i` entrada, `o` saida, `v` interna do main; PascalCase depois")
                 .replace("{{NAMING_TASK_STATUS}}", "assumido")
                 .replace("{{NAMING_TASK}}", "Main: `MAIN_<Processo>`. Child: `<PREFIXO>_<Acao>`, prefixo do modulo")
                 .replace("{{NAMING_IO_STATUS}}", "assumido")
                 .replace("{{NAMING_IO}}", "Child: `i<Nome>` / `o<Nome>`. Main: `vConfig_<Nome>`, `vResult_<Nome>`")
                 .replace("{{NAMING_LANG_STATUS}}", "assumido")
                 .replace("{{NAMING_LANG}}", "Nome de bot e variavel em ingles; descricao e comentario em portugues"))
        escreve(raiz / ".claude" / "rules" / arquivo.name, texto, args.force, args.dry_run, log)

    log("\n" + "-" * 70)
    if faltando:
        log("ATENCAO: %d template(s) ausente(s) na skill: %s" % (len(faltando), ", ".join(faltando)))
    log("proximos passos:")
    log("  1. uv sync")
    log("  2. cp .env.example .env   e preencher AA_BASE_URL, AA_USERNAME, AA_API_KEY")
    log("  3. responder o intake abaixo e atualizar .claude/rules/coding-standards.md")
    log("  4. capturar os frameworks com pull_bots.py e guardar em Automations/Templates/")
    log("  5. uv run python tools/download_actions.py <folder_id>   para o catalogo de acoes")
    log(PERGUNTAS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
