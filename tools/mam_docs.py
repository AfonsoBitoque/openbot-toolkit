#!/usr/bin/env python3
"""Gerador de rascunhos de documentos oficiais da Mesa da Assembleia Magna (AAUAlg).

Apenas Python 3.11+ (stdlib).

Comandos:
  list-templates
  sample <tipo>
  render <tipo> --input <dados.json|-> [--out <ficheiro.md>]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


TEMPLATE_SPECS: dict[str, dict[str, Any]] = {
    "convocatoria": {
        "description": "Convocatória de Assembleia Magna (Ordinária ou Extraordinária).",
        "required": [
            {"name": "numero_convocatoria", "type": "string", "description": "Identificador da convocatória (ex.: 01/2026)."},
            {"name": "tipo_assembleia", "type": "string", "description": "Ordinária ou Extraordinária."},
            {"name": "data", "type": "string", "description": "Data da sessão."},
            {"name": "hora_primeira_chamada", "type": "string", "description": "Hora da 1.ª chamada."},
            {"name": "local", "type": "string", "description": "Local ou plataforma da sessão."},
            {"name": "ordem_trabalhos", "type": "list[string]", "description": "Pontos da ordem de trabalhos."},
            {"name": "presidente_mam", "type": "string", "description": "Nome do(a) Presidente da MAM."},
        ],
        "optional": [
            {"name": "mandato", "type": "string", "description": "Mandato (ex.: 2025/2026)."},
            {"name": "data_emissao", "type": "string", "description": "Data de emissão da convocatória."},
            {"name": "local_emissao", "type": "string", "description": "Local de emissão (predefinição: Faro)."},
            {"name": "hora_segunda_chamada", "type": "string", "description": "Hora da 2.ª chamada, se aplicável."},
            {"name": "regra_segunda_chamada", "type": "string", "description": "Nota regulamentar da 2.ª chamada (validar com PresiDaMAM)."},
            {"name": "fundamentacao_estatutaria", "type": "string", "description": "Referência estatutária/regulamentar."},
            {"name": "requisitos_participacao", "type": "string", "description": "Requisitos de participação e identificação."},
            {"name": "anexos", "type": "list[string]", "description": "Documentos anexos à convocatória."},
            {"name": "observacoes", "type": "string", "description": "Notas adicionais ou pontos pendentes."},
            {"name": "secretarios_mam", "type": "list[string]", "description": "Nomes dos secretários da MAM."},
            {"name": "estado", "type": "string", "description": "Estado do documento (predefinição: RASCUNHO)."},
        ],
    },
    "edital": {
        "description": "Edital oficial da Mesa da Assembleia Magna da AAUAlg.",
        "required": [
            {"name": "numero_edital", "type": "string", "description": "Identificador do edital (ex.: 02/2026)."},
            {"name": "assunto", "type": "string", "description": "Assunto ou título do edital."},
            {"name": "data_emissao", "type": "string", "description": "Data de emissão."},
            {"name": "corpo", "type": "string|list[string]", "description": "Texto principal (parágrafos) do edital."},
            {"name": "presidente_mam", "type": "string", "description": "Nome do(a) Presidente da MAM."},
        ],
        "optional": [
            {"name": "mandato", "type": "string", "description": "Mandato (ex.: 2025/2026)."},
            {"name": "local_emissao", "type": "string", "description": "Local de emissão (predefinição: Faro)."},
            {"name": "destinatarios", "type": "string", "description": "Destinatários do edital."},
            {"name": "referencias", "type": "list[string]", "description": "Atas, deliberações ou normas referenciadas."},
            {"name": "prazos", "type": "list[string|object]", "description": "Prazos relevantes ({descricao, data} ou texto)."},
            {"name": "anexos", "type": "list[string]", "description": "Lista de anexos."},
            {"name": "observacoes", "type": "string", "description": "Notas adicionais ou pendências."},
            {"name": "secretarios_mam", "type": "list[string]", "description": "Nomes dos secretários da MAM."},
            {"name": "estado", "type": "string", "description": "Estado do documento (predefinição: RASCUNHO)."},
        ],
    },
    "ata": {
        "description": "Ata estruturada de Assembleia Magna ou reunião da MAM.",
        "required": [
            {"name": "numero_ata", "type": "string", "description": "Identificador da ata (ex.: 01/2026)."},
            {"name": "tipo_sessao", "type": "string", "description": "Tipo de sessão (ex.: Assembleia Magna Ordinária)."},
            {"name": "data", "type": "string", "description": "Data da sessão."},
            {"name": "hora_inicio", "type": "string", "description": "Hora de início."},
            {"name": "local", "type": "string", "description": "Local ou plataforma da sessão."},
            {"name": "mesa", "type": "object{presidente, ...}", "description": "Composição da mesa (presidente obrigatório)."},
            {"name": "ordem_trabalhos", "type": "list[string]", "description": "Pontos da ordem de trabalhos."},
            {"name": "pontos", "type": "list[object{titulo, resumo, ...}]", "description": "Relato por ponto da ordem de trabalhos."},
        ],
        "optional": [
            {"name": "mandato", "type": "string", "description": "Mandato (ex.: 2025/2026)."},
            {"name": "hora_fim", "type": "string", "description": "Hora de encerramento."},
            {"name": "quorum", "type": "string", "description": "Indicação de quórum registado."},
            {"name": "presencas", "type": "list[string]", "description": "Lista de presenças."},
            {"name": "ausencias_justificadas", "type": "list[string]", "description": "Ausências justificadas."},
            {"name": "convocados", "type": "list[string]", "description": "Entidades ou membros convocados."},
            {"name": "deliberacoes_gerais", "type": "list[object|string]", "description": "Quadro resumo de deliberações, responsáveis e prazos."},
            {"name": "pendentes", "type": "list[string]", "description": "Informações pendentes de confirmação."},
            {"name": "anexos", "type": "list[string]", "description": "Anexos à ata."},
            {"name": "observacoes", "type": "string", "description": "Notas finais."},
            {"name": "estado", "type": "string", "description": "Estado do documento (predefinição: RASCUNHO)."},
        ],
    },
    "minuta-deliberacao": {
        "description": "Minuta de deliberação da Assembleia Magna ou da MAM.",
        "required": [
            {"name": "numero_deliberacao", "type": "string", "description": "Identificador da deliberação (ex.: 03/2026)."},
            {"name": "orgao", "type": "string", "description": "Órgão deliberativo (ex.: Assembleia Magna da AAUAlg)."},
            {"name": "data", "type": "string", "description": "Data da deliberação."},
            {"name": "assunto", "type": "string", "description": "Assunto deliberado."},
            {"name": "fundamentacao", "type": "string|list[string]", "description": "Considerandos / enquadramento factual."},
            {"name": "texto_deliberacao", "type": "string|list[string]", "description": "Texto dispositivo da deliberação."},
            {"name": "resultado_votacao", "type": "object{a_favor, contra, abstencoes}|string", "description": "Resultado da votação."},
            {"name": "presidente_mam", "type": "string", "description": "Nome do(a) Presidente da MAM."},
        ],
        "optional": [
            {"name": "mandato", "type": "string", "description": "Mandato (ex.: 2025/2026)."},
            {"name": "ata_referencia", "type": "string", "description": "Referência da ata onde consta."},
            {"name": "local_emissao", "type": "string", "description": "Local de emissão (predefinição: Faro)."},
            {"name": "responsaveis", "type": "list[string]", "description": "Responsáveis pela execução ou acompanhamento."},
            {"name": "prazo_execucao", "type": "string", "description": "Prazo de execução."},
            {"name": "efeitos_entrada_vigor", "type": "string", "description": "Data ou regra de produção de efeitos."},
            {"name": "anexos", "type": "list[string]", "description": "Anexos."},
            {"name": "secretarios_mam", "type": "list[string]", "description": "Nomes dos secretários da MAM."},
            {"name": "observacoes", "type": "string", "description": "Notas ou dúvidas jurídicas para o PresiDaMAM."},
            {"name": "estado", "type": "string", "description": "Estado do documento (predefinição: RASCUNHO)."},
        ],
    },
}


SAMPLES: dict[str, dict[str, Any]] = {
    "convocatoria": {
        "numero_convocatoria": "01/2026",
        "tipo_assembleia": "Ordinária",
        "mandato": "2025/2026",
        "data_emissao": "[PENDENTE: data de emissão]",
        "local_emissao": "Faro",
        "data": "[PENDENTE: data da sessão]",
        "hora_primeira_chamada": "18:00",
        "hora_segunda_chamada": "18:30",
        "regra_segunda_chamada": "[PENDENTE: confirmar regra estatutária com o PresiDaMAM]",
        "local": "[PENDENTE: sala/anfiteatro]",
        "fundamentacao_estatutaria": "[PENDENTE: confirmar artigo aplicável com o PresiDaMAM]",
        "ordem_trabalhos": [
            "Aprovação da ata da sessão anterior;",
            "Informações;",
            "Outros assuntos.",
        ],
        "requisitos_participacao": "Identificação válida de sócio da AAUAlg.",
        "anexos": ["Proposta de ordem de trabalhos"],
        "observacoes": "Confirmar reserva de sala e prazo de publicação antes de emitir versão final.",
        "presidente_mam": "[PENDENTE: nome do(a) Presidente da MAM]",
        "secretarios_mam": ["[PENDENTE: nome do(a) 1.º Secretário(a)]"],
        "estado": "RASCUNHO",
    },
    "edital": {
        "numero_edital": "01/2026",
        "assunto": "Divulgação de prazo para entrega de documentos",
        "mandato": "2025/2026",
        "data_emissao": "[PENDENTE: data de emissão]",
        "local_emissao": "Faro",
        "destinatarios": "Todos os sócios e órgãos sociais da AAUAlg",
        "referencias": ["[PENDENTE: ata ou deliberação de suporte]"],
        "corpo": [
            "A Mesa da Assembleia Magna da Associação Académica da Universidade do Algarve torna público o seguinte:",
            "[PENDENTE: inserir conteúdo integral do edital].",
        ],
        "prazos": [
            {"descricao": "Entrega de documentação", "data": "[PENDENTE: data limite]"}
        ],
        "anexos": [],
        "observacoes": "Rever enquadramento regulamentar com o PresiDaMAM antes da publicação.",
        "presidente_mam": "[PENDENTE: nome do(a) Presidente da MAM]",
        "secretarios_mam": [],
        "estado": "RASCUNHO",
    },
    "ata": {
        "numero_ata": "01/2026",
        "tipo_sessao": "Assembleia Magna Ordinária",
        "mandato": "2025/2026",
        "data": "[PENDENTE: data da sessão]",
        "hora_inicio": "[PENDENTE: hora de início]",
        "hora_fim": "[PENDENTE: hora de encerramento]",
        "local": "[PENDENTE: local]",
        "quorum": "[PENDENTE: confirmar quórum]",
        "mesa": {
            "presidente": "[PENDENTE: nome do(a) Presidente da MAM]",
            "vice_presidente": "",
            "secretarios": ["[PENDENTE: nome do(a) Secretário(a)]"],
        },
        "presencas": ["[PENDENTE: registar lista de presenças]"],
        "ausencias_justificadas": [],
        "ordem_trabalhos": [
            "Aprovação da ata da sessão anterior;",
            "Ponto único de deliberação.",
        ],
        "pontos": [
            {
                "titulo": "Aprovação da ata da sessão anterior",
                "resumo": "[PENDENTE: resumir discussão e eventuais retificações]",
                "votacao": "[PENDENTE: a favor / contra / abstenções]",
            },
            {
                "titulo": "Ponto único de deliberação",
                "resumo": "[PENDENTE: resumir intervenções e proposta apresentada]",
                "deliberacoes": ["[PENDENTE: transcrever deliberação aprovada ou rejeitada]"],
                "votacao": "[PENDENTE: a favor / contra / abstenções]",
            },
        ],
        "deliberacoes_gerais": [
            {
                "descricao": "[PENDENTE: deliberação]",
                "responsavel": "[PENDENTE: responsável]",
                "prazo": "[PENDENTE: prazo]",
                "estado": "Pendente",
            }
        ],
        "pendentes": ["Confirmar presenças e contagem exata de votos antes de fechar a ata."],
        "anexos": ["Lista de presenças"],
        "estado": "RASCUNHO",
    },
    "minuta-deliberacao": {
        "numero_deliberacao": "01/2026",
        "orgao": "Assembleia Magna da AAUAlg",
        "mandato": "2025/2026",
        "ata_referencia": "Ata n.º 01/2026",
        "data": "[PENDENTE: data da deliberação]",
        "local_emissao": "Faro",
        "assunto": "[PENDENTE: assunto da deliberação]",
        "fundamentacao": [
            "Considerando [PENDENTE: factualidade e documentos analisados];",
            "Atendendo a [PENDENTE: norma a confirmar com o PresiDaMAM];",
        ],
        "texto_deliberacao": [
            "Delibera-se [PENDENTE: texto dispositivo exato].",
        ],
        "resultado_votacao": {
            "a_favor": "[PENDENTE]",
            "contra": "[PENDENTE]",
            "abstencoes": "[PENDENTE]",
        },
        "responsaveis": ["[PENDENTE: responsável pela execução]"],
        "prazo_execucao": "[PENDENTE: prazo]",
        "efeitos_entrada_vigor": "[PENDENTE: confirmar com o PresiDaMAM]",
        "anexos": [],
        "observacoes": "Validar redação jurídica final com o PresiDaMAM antes de assinatura.",
        "presidente_mam": "[PENDENTE: nome do(a) Presidente da MAM]",
        "secretarios_mam": [],
        "estado": "RASCUNHO",
    },
}


def _emit_json(payload: dict[str, Any], stream: Any = sys.stdout) -> None:
    json.dump(payload, stream, ensure_ascii=False, indent=2)
    stream.write("\n")


def _is_non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_non_empty_str_list(value: Any) -> bool:
    return isinstance(value, list) and len(value) > 0 and all(_is_non_empty_str(x) for x in value)


def _as_paragraphs(value: str | list[str]) -> list[str]:
    if isinstance(value, str):
        return [p.strip() for p in value.splitlines() if p.strip()]
    return [str(p).strip() for p in value if str(p).strip()]


def validate_data(template: str, data: Any) -> tuple[list[str], list[dict[str, str]]]:
    """Valida campos obrigatórios e tipos básicos.

    Retorna (missing_fields, invalid_fields).
    """
    missing: list[str] = []
    invalid: list[dict[str, str]] = []

    if not isinstance(data, dict):
        invalid.append({"field": "<root>", "reason": "O ficheiro JSON deve conter um objeto (dicionário) na raiz."})
        return missing, invalid

    def require_str(name: str) -> None:
        if name not in data or data[name] is None:
            missing.append(name)
        elif not _is_non_empty_str(data[name]):
            invalid.append({"field": name, "reason": "Deve ser uma string não vazia."})

    def require_str_list(name: str) -> None:
        if name not in data or data[name] is None:
            missing.append(name)
        elif not isinstance(data[name], list):
            invalid.append({"field": name, "reason": "Deve ser uma lista de strings."})
        elif len(data[name]) == 0 or not all(_is_non_empty_str(item) for item in data[name]):
            invalid.append({"field": name, "reason": "Deve ser uma lista não vazia de strings não vazias."})

    def require_str_or_str_list(name: str) -> None:
        if name not in data or data[name] is None:
            missing.append(name)
        elif isinstance(data[name], str):
            if not data[name].strip():
                invalid.append({"field": name, "reason": "String não pode estar vazia."})
        elif isinstance(data[name], list):
            if not _is_non_empty_str_list(data[name]):
                invalid.append({"field": name, "reason": "Lista deve conter pelo menos uma string não vazia."})
        else:
            invalid.append({"field": name, "reason": "Deve ser uma string ou uma lista de strings."})

    if template == "convocatoria":
        for field in (
            "numero_convocatoria",
            "tipo_assembleia",
            "data",
            "hora_primeira_chamada",
            "local",
            "presidente_mam",
        ):
            require_str(field)
        require_str_list("ordem_trabalhos")

    elif template == "edital":
        for field in ("numero_edital", "assunto", "data_emissao", "presidente_mam"):
            require_str(field)
        require_str_or_str_list("corpo")

    elif template == "ata":
        for field in ("numero_ata", "tipo_sessao", "data", "hora_inicio", "local"):
            require_str(field)
        require_str_list("ordem_trabalhos")

        if "mesa" not in data or data["mesa"] is None:
            missing.append("mesa")
        elif not isinstance(data["mesa"], dict):
            invalid.append({"field": "mesa", "reason": "Deve ser um objeto com o campo 'presidente'."})
        else:
            pres = data["mesa"].get("presidente")
            if pres is None or (isinstance(pres, str) and not pres.strip()):
                missing.append("mesa.presidente")
            elif not isinstance(pres, str):
                invalid.append({"field": "mesa.presidente", "reason": "Deve ser uma string não vazia."})

        if "pontos" not in data or data["pontos"] is None:
            missing.append("pontos")
        elif not isinstance(data["pontos"], list) or len(data["pontos"]) == 0:
            invalid.append({"field": "pontos", "reason": "Deve ser uma lista não vazia de objetos com 'titulo' e 'resumo'."})
        else:
            for idx, ponto in enumerate(data["pontos"], start=1):
                if not isinstance(ponto, dict):
                    invalid.append({"field": f"pontos[{idx - 1}]", "reason": "Cada ponto deve ser um objeto."})
                    continue
                for sub in ("titulo", "resumo"):
                    val = ponto.get(sub)
                    if val is None:
                        missing.append(f"pontos[{idx - 1}].{sub}")
                    elif not _is_non_empty_str(val):
                        invalid.append({"field": f"pontos[{idx - 1}].{sub}", "reason": "Deve ser uma string não vazia."})

    elif template == "minuta-deliberacao":
        for field in ("numero_deliberacao", "orgao", "data", "assunto", "presidente_mam"):
            require_str(field)
        require_str_or_str_list("fundamentacao")
        require_str_or_str_list("texto_deliberacao")

        if "resultado_votacao" not in data or data["resultado_votacao"] is None:
            missing.append("resultado_votacao")
        elif isinstance(data["resultado_votacao"], str):
            if not data["resultado_votacao"].strip():
                invalid.append({"field": "resultado_votacao", "reason": "String não pode estar vazia."})
        elif isinstance(data["resultado_votacao"], dict):
            for sub in ("a_favor", "contra", "abstencoes"):
                if sub not in data["resultado_votacao"] or data["resultado_votacao"][sub] is None:
                    missing.append(f"resultado_votacao.{sub}")
        else:
            invalid.append({
                "field": "resultado_votacao",
                "reason": "Deve ser uma string ou um objeto com 'a_favor', 'contra' e 'abstencoes'.",
            })

    return missing, invalid


def _render_signatures(presidente: str, secretarios: list[str] | None = None) -> list[str]:
    lines = ["## Assinaturas", ""]
    lines.append(f"- **O/A Presidente da Mesa da Assembleia Magna:** {presidente.strip()}")
    if secretarios:
        for idx, sec in enumerate(secretarios, start=1):
            if _is_non_empty_str(sec):
                lines.append(f"- **{idx}.º Secretário(a) da MAM:** {sec.strip()}")
    lines.append("")
    return lines


def _render_attachments(anexos: list[str] | None) -> list[str]:
    clean = [str(a).strip() for a in (anexos or []) if str(a).strip()]
    if not clean:
        return []
    lines = ["## Anexos", ""]
    for item in clean:
        lines.append(f"- {item}")
    lines.append("")
    return lines


def render_convocatoria(data: dict[str, Any]) -> str:
    estado = (data.get("estado") or "RASCUNHO").strip()
    local_emissao = (data.get("local_emissao") or "Faro").strip()
    lines = [
        f"# CONVOCATÓRIA N.º {data['numero_convocatoria'].strip()}",
        "",
        f"**Estado:** {estado}  ",
        "**Entidade:** Mesa da Assembleia Magna da Associação Académica da Universidade do Algarve (AAUAlg)  ",
        f"**Tipo de Sessão:** Assembleia Magna {data['tipo_assembleia'].strip()}",
    ]
    if _is_non_empty_str(data.get("mandato")):
        lines.append(f"**Mandato:** {data['mandato'].strip()}")
    lines.extend(["", "---", ""])

    if _is_non_empty_str(data.get("fundamentacao_estatutaria")):
        lines.extend([
            "## Fundamentação",
            "",
            f"Nos termos de {data['fundamentacao_estatutaria'].strip()}, convoca-se a Assembleia Magna {data['tipo_assembleia'].strip()} da AAUAlg, com os seguintes dados:",
            "",
        ])
    else:
        lines.extend([
            f"Convoca-se a Assembleia Magna {data['tipo_assembleia'].strip()} da AAUAlg, com os seguintes dados:",
            "",
        ])

    lines.extend([
        "## Dados da Sessão",
        "",
        f"- **Data:** {data['data'].strip()}",
        f"- **Hora (1.ª chamada):** {data['hora_primeira_chamada'].strip()}",
    ])
    if _is_non_empty_str(data.get("hora_segunda_chamada")):
        lines.append(f"- **Hora (2.ª chamada):** {data['hora_segunda_chamada'].strip()}")
    if _is_non_empty_str(data.get("regra_segunda_chamada")):
        lines.append(f"- **Nota sobre 2.ª chamada:** {data['regra_segunda_chamada'].strip()}")
    lines.append(f"- **Local:** {data['local'].strip()}")
    if _is_non_empty_str(data.get("requisitos_participacao")):
        lines.append(f"- **Requisitos de participação:** {data['requisitos_participacao'].strip()}")
    lines.append("")

    lines.extend(["## Ordem de Trabalhos", ""])
    for idx, ponto in enumerate(data["ordem_trabalhos"], start=1):
        lines.append(f"{idx}. {ponto.strip()}")
    lines.append("")

    lines.extend(_render_attachments(data.get("anexos")))

    if _is_non_empty_str(data.get("observacoes")):
        lines.extend(["## Observações", "", data["observacoes"].strip(), ""])

    data_emissao = (data.get("data_emissao") or "[PENDENTE: data de emissão]").strip()
    lines.extend([f"{local_emissao}, {data_emissao}.", ""])
    lines.extend(_render_signatures(data["presidente_mam"], data.get("secretarios_mam")))
    return "\n".join(lines).rstrip() + "\n"


def render_edital(data: dict[str, Any]) -> str:
    estado = (data.get("estado") or "RASCUNHO").strip()
    local_emissao = (data.get("local_emissao") or "Faro").strip()
    destinatarios = (data.get("destinatarios") or "Todos os sócios e órgãos sociais da AAUAlg").strip()

    lines = [
        f"# EDITAL N.º {data['numero_edital'].strip()}",
        "",
        f"**Estado:** {estado}  ",
        "**Entidade:** Mesa da Assembleia Magna da Associação Académica da Universidade do Algarve (AAUAlg)  ",
        f"**Assunto:** {data['assunto'].strip()}  ",
        f"**Destinatários:** {destinatarios}",
    ]
    if _is_non_empty_str(data.get("mandato")):
        lines.append(f"**Mandato:** {data['mandato'].strip()}")
    lines.extend(["", "---", ""])

    refs = [str(r).strip() for r in (data.get("referencias") or []) if str(r).strip()]
    if refs:
        lines.extend(["## Referências", ""])
        for ref in refs:
            lines.append(f"- {ref}")
        lines.append("")

    lines.extend(["## Texto", ""])
    for para in _as_paragraphs(data["corpo"]):
        lines.append(para)
        lines.append("")

    prazos = data.get("prazos") or []
    if isinstance(prazos, list) and prazos:
        lines.extend(["## Prazos", "", "| Descrição | Data limite |", "| --- | --- |"])
        for item in prazos:
            if isinstance(item, dict):
                desc = str(item.get("descricao", "[PENDENTE]")).strip()
                dt = str(item.get("data", "[PENDENTE]")).strip()
                lines.append(f"| {desc} | {dt} |")
            elif _is_non_empty_str(item):
                lines.append(f"| {item.strip()} | [PENDENTE] |")
        lines.append("")

    lines.extend(_render_attachments(data.get("anexos")))

    if _is_non_empty_str(data.get("observacoes")):
        lines.extend(["## Observações", "", data["observacoes"].strip(), ""])

    lines.extend([f"{local_emissao}, {data['data_emissao'].strip()}.", ""])
    lines.extend(_render_signatures(data["presidente_mam"], data.get("secretarios_mam")))
    return "\n".join(lines).rstrip() + "\n"


def render_ata(data: dict[str, Any]) -> str:
    estado = (data.get("estado") or "RASCUNHO").strip()
    mesa = data["mesa"]

    lines = [
        f"# ATA N.º {data['numero_ata'].strip()} — {data['tipo_sessao'].strip()}",
        "",
        f"**Estado:** {estado}  ",
        "**Entidade:** Mesa da Assembleia Magna da Associação Académica da Universidade do Algarve (AAUAlg)",
    ]
    if _is_non_empty_str(data.get("mandato")):
        lines.append(f"**Mandato:** {data['mandato'].strip()}")
    lines.extend(["", "---", "", "## Identificação da Sessão", ""])
    lines.append(f"- **Data:** {data['data'].strip()}")
    lines.append(f"- **Hora de início:** {data['hora_inicio'].strip()}")
    if _is_non_empty_str(data.get("hora_fim")):
        lines.append(f"- **Hora de encerramento:** {data['hora_fim'].strip()}")
    lines.append(f"- **Local:** {data['local'].strip()}")
    if _is_non_empty_str(data.get("quorum")):
        lines.append(f"- **Quórum:** {data['quorum'].strip()}")
    lines.append("")

    lines.extend(["## Composição da Mesa", ""])
    lines.append(f"- **Presidente:** {mesa['presidente'].strip()}")
    if _is_non_empty_str(mesa.get("vice_presidente")):
        lines.append(f"- **Vice-Presidente:** {mesa['vice_presidente'].strip()}")
    secs = [s.strip() for s in (mesa.get("secretarios") or []) if _is_non_empty_str(s)]
    for idx, sec in enumerate(secs, start=1):
        lines.append(f"- **{idx}.º Secretário(a):** {sec}")
    lines.append("")

    for key, title in (
        ("convocados", "Convocados"),
        ("presencas", "Presenças"),
        ("ausencias_justificadas", "Ausências Justificadas"),
    ):
        items = [str(x).strip() for x in (data.get(key) or []) if str(x).strip()]
        if items:
            lines.extend([f"## {title}", ""])
            for item in items:
                lines.append(f"- {item}")
            lines.append("")

    lines.extend(["## Ordem de Trabalhos", ""])
    for idx, ponto in enumerate(data["ordem_trabalhos"], start=1):
        lines.append(f"{idx}. {ponto.strip()}")
    lines.append("")

    lines.extend(["## Relato da Sessão", ""])
    for idx, ponto in enumerate(data["pontos"], start=1):
        lines.append(f"### Ponto {idx} — {ponto['titulo'].strip()}")
        lines.append("")
        lines.append(ponto["resumo"].strip())
        lines.append("")
        delibs = [str(d).strip() for d in (ponto.get("deliberacoes") or []) if str(d).strip()]
        if delibs:
            lines.append("**Deliberações:**")
            for d in delibs:
                lines.append(f"- {d}")
            lines.append("")
        if _is_non_empty_str(ponto.get("votacao")):
            lines.append(f"**Votação:** {ponto['votacao'].strip()}")
            lines.append("")

    dg = data.get("deliberacoes_gerais") or []
    if isinstance(dg, list) and dg:
        lines.extend([
            "## Quadro Resumo de Deliberações e Prazos",
            "",
            "| Deliberação | Responsável | Prazo | Estado |",
            "| --- | --- | --- | --- |",
        ])
        for item in dg:
            if isinstance(item, dict):
                desc = str(item.get("descricao", "[PENDENTE]")).strip()
                resp = str(item.get("responsavel", "[PENDENTE]")).strip()
                prazo = str(item.get("prazo", "[PENDENTE]")).strip()
                est = str(item.get("estado", "Pendente")).strip()
                lines.append(f"| {desc} | {resp} | {prazo} | {est} |")
            elif _is_non_empty_str(item):
                lines.append(f"| {item.strip()} | [PENDENTE] | [PENDENTE] | Pendente |")
        lines.append("")

    pendentes = [str(p).strip() for p in (data.get("pendentes") or []) if str(p).strip()]
    if pendentes:
        lines.extend(["## Pendências de Confirmação", ""])
        for p in pendentes:
            lines.append(f"- [ ] {p}")
        lines.append("")

    lines.extend(_render_attachments(data.get("anexos")))

    if _is_non_empty_str(data.get("observacoes")):
        lines.extend(["## Observações", "", data["observacoes"].strip(), ""])

    lines.extend(_render_signatures(mesa["presidente"], secs))
    return "\n".join(lines).rstrip() + "\n"


def render_minuta_deliberacao(data: dict[str, Any]) -> str:
    estado = (data.get("estado") or "RASCUNHO").strip()
    local_emissao = (data.get("local_emissao") or "Faro").strip()

    lines = [
        f"# MINUTA DE DELIBERAÇÃO N.º {data['numero_deliberacao'].strip()}",
        "",
        f"**Estado:** {estado}  ",
        f"**Órgão:** {data['orgao'].strip()}  ",
        f"**Assunto:** {data['assunto'].strip()}  ",
        f"**Data:** {data['data'].strip()}",
    ]
    if _is_non_empty_str(data.get("mandato")):
        lines.append(f"**Mandato:** {data['mandato'].strip()}")
    if _is_non_empty_str(data.get("ata_referencia")):
        lines.append(f"**Ata de Referência:** {data['ata_referencia'].strip()}")
    lines.extend(["", "---", "", "## Fundamentação", ""])
    for para in _as_paragraphs(data["fundamentacao"]):
        lines.append(para)
        lines.append("")

    lines.extend(["## Deliberação", ""])
    for para in _as_paragraphs(data["texto_deliberacao"]):
        lines.append(para)
        lines.append("")

    lines.extend(["## Resultado da Votação", ""])
    vot = data["resultado_votacao"]
    if isinstance(vot, dict):
        lines.append(f"- **A favor:** {vot['a_favor']}")
        lines.append(f"- **Contra:** {vot['contra']}")
        lines.append(f"- **Abstenções:** {vot['abstencoes']}")
    else:
        lines.append(vot.strip())
    lines.append("")

    has_exec = False
    exec_lines = ["## Execução e Acompanhamento", ""]
    responsaveis = [str(r).strip() for r in (data.get("responsaveis") or []) if str(r).strip()]
    if responsaveis:
        has_exec = True
        exec_lines.append(f"- **Responsáveis:** {', '.join(responsaveis)}")
    if _is_non_empty_str(data.get("prazo_execucao")):
        has_exec = True
        exec_lines.append(f"- **Prazo de execução:** {data['prazo_execucao'].strip()}")
    if _is_non_empty_str(data.get("efeitos_entrada_vigor")):
        has_exec = True
        exec_lines.append(f"- **Produção de efeitos:** {data['efeitos_entrada_vigor'].strip()}")
    if has_exec:
        exec_lines.append("")
        lines.extend(exec_lines)

    lines.extend(_render_attachments(data.get("anexos")))

    if _is_non_empty_str(data.get("observacoes")):
        lines.extend(["## Observações", "", data["observacoes"].strip(), ""])

    lines.extend([f"{local_emissao}, {data['data'].strip()}.", ""])
    lines.extend(_render_signatures(data["presidente_mam"], data.get("secretarios_mam")))
    return "\n".join(lines).rstrip() + "\n"


RENDERERS = {
    "convocatoria": render_convocatoria,
    "edital": render_edital,
    "ata": render_ata,
    "minuta-deliberacao": render_minuta_deliberacao,
}


def cmd_list_templates(_args: argparse.Namespace) -> int:
    _emit_json({"ok": True, "templates": TEMPLATE_SPECS})
    return 0


def cmd_sample(args: argparse.Namespace) -> int:
    tpl = args.tipo
    if tpl not in SAMPLES:
        _emit_json(
            {
                "ok": False,
                "error": "unknown_template",
                "template": tpl,
                "available_templates": list(TEMPLATE_SPECS.keys()),
                "message": f"Template desconhecido: {tpl}.",
            },
            stream=sys.stderr,
        )
        return 1
    _emit_json(SAMPLES[tpl])
    return 0


def cmd_render(args: argparse.Namespace) -> int:
    tpl = args.tipo
    if tpl not in RENDERERS:
        _emit_json(
            {
                "ok": False,
                "error": "unknown_template",
                "template": tpl,
                "available_templates": list(TEMPLATE_SPECS.keys()),
                "message": f"Template desconhecido: {tpl}.",
            },
            stream=sys.stderr,
        )
        return 1

    try:
        if args.input == "-":
            raw = sys.stdin.read()
        else:
            input_path = Path(args.input)
            if not input_path.is_file():
                _emit_json(
                    {
                        "ok": False,
                        "error": "input_not_found",
                        "path": str(input_path),
                        "message": f"Ficheiro de entrada não encontrado: {input_path}.",
                    },
                    stream=sys.stderr,
                )
                return 1
            raw = input_path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        _emit_json(
            {
                "ok": False,
                "error": "invalid_json",
                "line": exc.lineno,
                "column": exc.colno,
                "message": f"JSON inválido: {exc.msg}.",
            },
            stream=sys.stderr,
        )
        return 1
    except OSError as exc:
        _emit_json(
            {
                "ok": False,
                "error": "io_error",
                "message": f"Erro ao ler ficheiro de entrada: {exc}.",
            },
            stream=sys.stderr,
        )
        return 1

    missing, invalid = validate_data(tpl, data)
    if missing or invalid:
        _emit_json(
            {
                "ok": False,
                "error": "validation_failed",
                "template": tpl,
                "missing_fields": missing,
                "invalid_fields": invalid,
                "message": "Não foi possível gerar o documento: verifique os campos obrigatórios em falta ou inválidos.",
            },
            stream=sys.stderr,
        )
        return 1

    markdown = RENDERERS[tpl](data)

    if args.out:
        out_path = Path(args.out)
        try:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(markdown, encoding="utf-8")
        except OSError as exc:
            _emit_json(
                {
                    "ok": False,
                    "error": "write_error",
                    "path": str(out_path),
                    "message": f"Erro ao gravar ficheiro de saída: {exc}.",
                },
                stream=sys.stderr,
            )
            return 1
        _emit_json({"ok": True, "template": tpl, "out": str(out_path)})
    else:
        sys.stdout.write(markdown)

    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mam_docs.py",
        description="Gerador de rascunhos de documentos oficiais da MAM (AAUAlg).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list-templates", help="Lista templates e campos em JSON.")
    p_list.set_defaults(func=cmd_list_templates)

    p_sample = sub.add_parser("sample", help="Imprime um JSON exemplo para um template.")
    p_sample.add_argument("tipo", help="Tipo de documento (convocatoria, edital, ata, minuta-deliberacao).")
    p_sample.set_defaults(func=cmd_sample)

    p_render = sub.add_parser("render", help="Valida JSON e gera documento em Markdown.")
    p_render.add_argument("tipo", help="Tipo de documento (convocatoria, edital, ata, minuta-deliberacao).")
    p_render.add_argument("--input", "-i", required=True, help="Caminho para JSON de entrada (ou '-' para stdin).")
    p_render.add_argument("--out", "-o", help="Caminho para ficheiro Markdown de saída (opcional).")
    p_render.set_defaults(func=cmd_render)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
