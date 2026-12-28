#!/usr/bin/env python3
"""Calculadora estatutaria deterministica da Mesa da Assembleia Magna (AAUAlg).

Regras exclusivamente baseadas nos Estatutos vigentes da AAUAlg
(escritura de 13-09-2023; AREE/revisao-estatutaria/estatutos-atuais/estatutos-vigentes.txt).
Python 3.11+ (stdlib apenas), saida em JSON.
"""

from __future__ import annotations

import argparse
import calendar
import json
import sys
from datetime import date, timedelta
from typing import Any

FONTE_ESTATUTOS = (
    "Estatutos vigentes da AAUAlg (escritura de 13-09-2023; "
    "AREE/revisao-estatutaria/estatutos-atuais/estatutos-vigentes.txt)"
)


def out(data: dict[str, Any], code: int = 0) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))
    sys.exit(code)


def fail(message: str, base_estatutaria: str = "nao_confirmado") -> None:
    out(
        {
            "ok": False,
            "erro": message,
            "fonte": FONTE_ESTATUTOS,
            "base_estatutaria": base_estatutaria,
        },
        code=1,
    )


def ratio_ceil(base: int, numerator: int, denominator: int) -> int:
    """Calcula ceil(base * numerator / denominator) em aritmetica inteira exata."""
    if base <= 0:
        return 0
    return (base * numerator + denominator - 1) // denominator


def parse_iso_date(raw: str) -> date:
    try:
        return date.fromisoformat(raw.strip())
    except ValueError:
        fail(f"Data invalida '{raw}'. Use o formato ISO AAAA-MM-DD.")
        raise AssertionError("unreachable")


def add_months(d: date, months: int) -> date:
    idx = (d.month - 1) + months
    year = d.year + idx // 12
    month = (idx % 12) + 1
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(d.day, last_day))


def add_years(d: date, years: int) -> date:
    year = d.year + years
    last_day = calendar.monthrange(year, d.month)[1]
    return date(year, d.month, min(d.day, last_day))


def easter_sunday(year: int) -> date:
    """Domingo de Pascoa (algoritmo gregoriano anonimo)."""
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def portuguese_holidays(year: int) -> dict[date, str]:
    easter = easter_sunday(year)
    return {
        date(year, 1, 1): "Ano Novo",
        easter - timedelta(days=2): "Sexta-feira Santa",
        easter: "Pascoa",
        date(year, 4, 25): "Dia da Liberdade",
        date(year, 5, 1): "Dia do Trabalhador",
        easter + timedelta(days=60): "Corpo de Deus",
        date(year, 6, 10): "Dia de Portugal, de Camoes e das Comunidades Portuguesas",
        date(year, 8, 15): "Assuncao de Nossa Senhora",
        date(year, 10, 5): "Implantacao da Republica",
        date(year, 11, 1): "Dia de Todos os Santos",
        date(year, 12, 1): "Restauracao da Independencia",
        date(year, 12, 8): "Imaculada Conceicao",
        date(year, 12, 25): "Natal",
    }


def is_business_day(d: date) -> bool:
    if d.weekday() >= 5:
        return False
    return d not in portuguese_holidays(d.year)


def add_business_days(start: date, count: int) -> date:
    step = 1 if count >= 0 else -1
    remaining = abs(count)
    cursor = start
    while remaining > 0:
        cursor += timedelta(days=step)
        if is_business_day(cursor):
            remaining -= 1
    return cursor


def check_quorum_reached(required: int | None, present: int | None) -> dict[str, Any]:
    if required is None:
        return {"necessario": None, "verificado": None, "em_falta": None}
    if present is None:
        return {"necessario": required, "verificado": None, "em_falta": None}
    return {
        "necessario": required,
        "verificado": present >= required,
        "em_falta": max(0, required - present),
    }


def evaluate_majority(
    rule: str,
    favor: int | None,
    contra: int | None,
    abstencoes: int | None,
    brancos: int | None,
    nulos: int | None,
    presentes: int | None,
    modo_voto: str | None,
    votos_entrados: int | None,
    membros_efetivos_are: int | None,
    quorum_destituicao_min: int | None = None,
) -> dict[str, Any] | None:
    any_vote = any(
        v is not None
        for v in (favor, contra, abstencoes, brancos, nulos, votos_entrados)
    )
    if not any_vote:
        return None

    fav = favor or 0
    con = contra or 0
    abs_ = abstencoes or 0
    bra = brancos or 0
    nul = nulos or 0

    if any(x < 0 for x in (fav, con, abs_, bra, nul)):
        fail("Os valores de votos nao podem ser negativos.")

    if rule == "maioria_absoluta_am":
        modo = modo_voto or "publica"
        expressos = fav + con + bra if modo == "secreta" else fav + con + abs_
        limiar = (expressos // 2) + 1 if expressos > 0 else 1
        empate_exato = expressos > 0 and (fav * 2 == expressos)
        aprovada = expressos > 0 and (fav * 2 > expressos)
        nota = (
            "Maioria absoluta (>50% dos votos expressos). "
            "Voto de qualidade do Presidente da Mesa na Assembleia Magna: nao_confirmado."
        )
        if empate_exato:
            nota += " Empate exato: sem voto de qualidade confirmado, a proposta nao atinge maioria absoluta."
        return {
            "regra": "maioria_absoluta",
            "modo_voto": modo,
            "votos_favor": fav,
            "base_calculo": expressos,
            "limiar_aprovacao": limiar,
            "aprovada": aprovada,
            "empate_exato": empate_exato,
            "voto_de_qualidade_presidente_mesa": "nao_confirmado",
            "base_estatutaria": "Art. 33.º, n.º 4",
            "nota": nota,
        }

    if rule == "dois_tercos_presentes":
        if presentes is not None:
            base = presentes
        else:
            base = (
                fav + con + bra + nul
                if modo_voto == "secreta"
                else fav + con + abs_
            )
        limiar = ratio_ceil(base, 2, 3) if base > 0 else 1
        aprovada = base > 0 and (fav * 3 >= base * 2)
        return {
            "regra": "dois_tercos_dos_presentes_no_momento_da_votacao",
            "votos_favor": fav,
            "base_calculo_presentes": base,
            "limiar_aprovacao": limiar,
            "aprovada": aprovada,
            "base_estatutaria": "Art. 31.º, n.º 4",
        }

    if rule == "maioria_absoluta_presentes_recurso":
        if presentes is None:
            return {
                "regra": "maioria_absoluta_socios_efetivos_presentes_identificados",
                "votos_favor": fav,
                "base_calculo_presentes": None,
                "limiar_aprovacao": None,
                "aprovada": None,
                "base_estatutaria": "Art. 25.º, n.º 5",
                "nota": "Indique --presentes (socios efetivos presentes, devidamente identificados) para apurar o resultado do recurso.",
            }
        limiar = (presentes // 2) + 1 if presentes > 0 else 1
        empate_exato = presentes > 0 and (fav * 2 == presentes)
        aprovada = presentes > 0 and (fav * 2 > presentes)
        return {
            "regra": "maioria_absoluta_socios_efetivos_presentes_identificados",
            "modo_voto": "secreta",
            "votos_favor": fav,
            "base_calculo_presentes": presentes,
            "limiar_aprovacao": limiar,
            "aprovada": aprovada,
            "empate_exato": empate_exato,
            "voto_de_qualidade_presidente_mesa": "nao_confirmado",
            "base_estatutaria": "Art. 25.º, n.º 5",
        }

    if rule == "destituicao_75":
        expressos = fav + con + bra
        limiar = ratio_ceil(expressos, 3, 4) if expressos > 0 else 1
        atinge_75 = expressos > 0 and (fav * 4 >= expressos * 3)
        quorum_ok = (
            None
            if quorum_destituicao_min is None
            else (expressos >= quorum_destituicao_min)
        )
        aprovada: bool | None
        if quorum_ok is False:
            aprovada = False
        elif quorum_ok is None:
            aprovada = None
        else:
            aprovada = atinge_75
        return {
            "regra": "75_por_cento_votos_expressos_favoraveis",
            "modo_voto": "secreta",
            "votos_favor": fav,
            "votos_validamente_expressos": expressos,
            "votos_brancos_incluidos": bra,
            "votos_nulos_excluidos": nul,
            "limiar_75_por_cento": limiar,
            "atinge_75_por_cento": atinge_75,
            "quorum_deliberativo_verificado": quorum_ok,
            "destituicao_aprovada": aprovada,
            "base_estatutaria": (
                "Art. 33.º, n.º 3, al. b); Art. 34.º, n.º 2; "
                "Art. 38.º, n.º 1, al. c); Art. 50.º, n.º 1, al. c); Art. 58.º, al. c)"
            ),
            "nota": (
                "Os votos brancos consideram-se validamente expressos (Art. 34.º, n.º 2). "
                "A destituicao exige cumulativamente quorum de votos validamente expressos e 75% favoraveis."
            ),
        }

    if rule == "dois_tercos_are":
        base = membros_efetivos_are if membros_efetivos_are is not None else 21
        limiar = ratio_ceil(base, 2, 3) if base > 0 else 1
        aprovada = base > 0 and (fav * 3 >= base * 2)
        return {
            "regra": "dois_tercos_membros_are_em_efetividade_de_funcoes",
            "votos_favor": fav,
            "membros_em_efetividade": base,
            "limiar_aprovacao": limiar,
            "aprovada": aprovada,
            "base_estatutaria": "Art. 157.º, n.º 8",
        }

    if rule == "eleicao_maioria_absoluta":
        base = votos_entrados if votos_entrados is not None else (fav + con + bra + nul)
        limiar = (base // 2) + 1 if base > 0 else 1
        eleita_1a_volta = base > 0 and (fav * 2 > base)
        return {
            "regra": "maioria_absoluta_votos_entrados_nas_urnas",
            "votos_lista": fav,
            "votos_entrados_nas_urnas": base,
            "limiar_primeira_volta": limiar,
            "eleita_em_primeira_volta": eleita_1a_volta,
            "segunda_volta_necessaria": not eleita_1a_volta if base > 0 else None,
            "regra_desempate_ou_falta_maioria_segunda_volta": "nao_confirmado",
            "base_estatutaria": "Art. 151.º, n.º 3",
            "nota": (
                "Votos brancos consideram-se validamente expressos (Art. 151.º, n.º 3). "
                "Caso nenhuma lista obtenha maioria absoluta, ha segunda volta entre as duas mais votadas; "
                "os estatutos vigentes nao definem regra para empate ou ausencia de maioria absoluta na segunda volta."
            ),
        }

    return None


def cmd_quorum(args: argparse.Namespace) -> None:
    tipo = args.tipo
    efetivos = args.socios_efetivos
    votantes = args.ultimos_votantes
    presentes = args.presentes

    for label, val in (
        ("socios-efetivos", efetivos),
        ("ultimos-votantes", votantes),
        ("presentes", presentes),
        ("membros-efetivos-are", args.membros_efetivos_are),
        ("votos-entrados", args.votos_entrados),
    ):
        if val is not None and val < 0:
            fail(f"O parametro --{label} nao pode ser negativo.")

    if tipo in ("am_ordinaria", "am_extraordinaria", "am_revogacao", "am_recurso"):
        q1 = ratio_ceil(efetivos, 30, 100) if efetivos else None
        q2 = ratio_ceil(votantes, 1, 100) if votantes else None
        assinaturas_5 = ratio_ceil(efetivos, 5, 100) if efetivos else None

        rule_map = {
            "am_ordinaria": (
                "maioria_absoluta_am",
                "Art. 33.º, n.º 4; Art. 34.º, n.º 1, als. a) e b)",
                "Maioria absoluta, salvo disposicao estatutaria especial.",
            ),
            "am_extraordinaria": (
                "maioria_absoluta_am",
                "Art. 32.º, n.º 1, al. a); Art. 33.º, n.º 4; Art. 34.º, n.º 1, als. a) e b)",
                "Maioria absoluta, salvo disposicao estatutaria especial.",
            ),
            "am_revogacao": (
                "dois_tercos_presentes",
                "Art. 31.º, n.º 4; Art. 34.º, n.º 1, als. a) e b)",
                "Maioria de 2/3 dos presentes no momento da votacao da decisao a ser revogada.",
            ),
            "am_recurso": (
                "maioria_absoluta_presentes_recurso",
                "Art. 25.º, n.º 5; Art. 34.º, n.º 1, als. a) e b)",
                "Voto secreto; maioria absoluta dos socios efetivos presentes, devidamente identificados.",
            ),
        }
        rule_key, base_art, desc_maioria = rule_map[tipo]

        votacao = evaluate_majority(
            rule=rule_key,
            favor=args.favor,
            contra=args.contra,
            abstencoes=args.abstencoes,
            brancos=args.brancos,
            nulos=args.nulos,
            presentes=presentes,
            modo_voto="secreta" if tipo == "am_recurso" else args.modo_voto,
            votos_entrados=args.votos_entrados,
            membros_efetivos_are=args.membros_efetivos_are,
        )

        result: dict[str, Any] = {
            "ok": True,
            "comando": "quorum",
            "tipo": tipo,
            "fonte": FONTE_ESTATUTOS,
            "base_estatutaria": base_art,
            "quorum": {
                "primeira_convocacao": {
                    "regra": "30% dos socios efetivos",
                    "base_estatutaria": "Art. 34.º, n.º 1, al. a)",
                    **check_quorum_reached(q1, presentes),
                },
                "segunda_convocacao": {
                    "regra": "1% do numero maximo de votantes do ultimo ato eleitoral para os corpos gerentes (ate no maximo 30 minutos apos a 1.ª convocacao)",
                    "intervalo_maximo_minutos": 30,
                    "base_estatutaria": "Art. 34.º, n.º 1, al. b)",
                    **check_quorum_reached(q2, presentes),
                },
            },
            "iniciativa_convocacao_socios": {
                "regra": "5% dos socios efetivos, devidamente identificados (alem de Direcao-Geral ou Conselho Fiscal)",
                "assinaturas_minimas": assinaturas_5,
                "base_estatutaria": "Art. 32.º, n.º 1, al. a)",
            },
            "maioria_exigida": desc_maioria,
            "votacao": votacao,
            "notas": [
                "O arredondamento de percentagens aplica teto inteiro (por excesso) para garantir o cumprimento do limiar minimo estatutario.",
                "Na Assembleia Magna, nao existe regra estatutaria expressa de voto de qualidade do Presidente da Mesa (nao_confirmado).",
            ],
        }
        out(result)

    if tipo == "am_destituicao":
        assinaturas_10 = ratio_ceil(efetivos, 10, 100) if efetivos else None
        q_dest = votantes if votantes else None
        votacao = evaluate_majority(
            rule="destituicao_75",
            favor=args.favor,
            contra=args.contra,
            abstencoes=args.abstencoes,
            brancos=args.brancos,
            nulos=args.nulos,
            presentes=presentes,
            modo_voto="secreta",
            votos_entrados=args.votos_entrados,
            membros_efetivos_are=args.membros_efetivos_are,
            quorum_destituicao_min=q_dest,
        )
        votos_expressos_ref = (
            votacao["votos_validamente_expressos"]
            if votacao is not None
            else presentes
        )
        out(
            {
                "ok": True,
                "comando": "quorum",
                "tipo": tipo,
                "fonte": FONTE_ESTATUTOS,
                "base_estatutaria": (
                    "Art. 32.º, n.º 2; Art. 33.º, n.º 3; Art. 34.º, n.º 2; "
                    "Art. 38.º, n.º 1, al. c); Art. 50.º, n.º 1, al. c); Art. 58.º, al. c)"
                ),
                "quorum": {
                    "especial_destituicao": {
                        "regra": (
                            "Numero de socios efetivos a exprimir validamente o voto igual ou superior "
                            "ao numero maximo de votantes para as ultimas eleicoes dos corpos gerentes "
                            "(votos brancos contam como validamente expressos; nao se aplica o limiar de 1%)"
                        ),
                        "base_estatutaria": "Art. 34.º, n.º 2",
                        **check_quorum_reached(q_dest, votos_expressos_ref),
                    }
                },
                "iniciativa_convocacao_socios": {
                    "regra": "10% dos socios efetivos, devidamente identificados",
                    "assinaturas_minimas": assinaturas_10,
                    "base_estatutaria": "Art. 32.º, n.º 2",
                },
                "forma_e_duracao": {
                    "forma": "Referendo, voto secreto e direto",
                    "duracao_texto_vigente": "Nao inferior a 12 horas",
                    "base_estatutaria": "Art. 33.º, n.º 3, als. b) e c)",
                },
                "maioria_exigida": "75% dos votos expressos favoraveis a destituicao",
                "votacao": votacao,
                "notas": [
                    "Atencao: o texto vigente (Art. 33.º, n.º 3, al. c)) diz 'duracao inferior a doze horas', "
                    "ponto ja sinalizado em AREE/revisao-estatutaria/trabalho/correcoes-de-sentido.md.",
                    "A Assembleia Magna de destituicao e precedida de debate publico que termina na antevespera (Art. 33.º, n.º 3, al. a)).",
                ],
            }
        )

    if tipo == "are_revisao":
        membros = args.membros_efetivos_are if args.membros_efetivos_are is not None else 21
        limiar = ratio_ceil(membros, 2, 3) if membros > 0 else 1
        votacao = evaluate_majority(
            rule="dois_tercos_are",
            favor=args.favor,
            contra=args.contra,
            abstencoes=args.abstencoes,
            brancos=args.brancos,
            nulos=args.nulos,
            presentes=presentes,
            modo_voto=args.modo_voto,
            votos_entrados=args.votos_entrados,
            membros_efetivos_are=membros,
        )
        out(
            {
                "ok": True,
                "comando": "quorum",
                "tipo": tipo,
                "fonte": FONTE_ESTATUTOS,
                "base_estatutaria": "Art. 157.º, n.os 1, 2, 6, 7 e 8",
                "composicao_estatutaria": {
                    "total_membros_com_voto": 21,
                    "eleitos_hondt": 11,
                    "designados_orgaos_e_estruturas": 10,
                    "secretarios_am_sem_voto": True,
                    "base_estatutaria": "Art. 157.º, n.os 1, 2 e 12",
                },
                "quorum_funcionamento": {
                    "regra": "nao_confirmado",
                    "base_estatutaria": "nao_confirmado",
                    "nota": "Definido no Regulamento de Funcionamento proprio da ARE (Art. 157.º, n.º 7).",
                },
                "maioria_aprovacao_final_global": {
                    "regra": "2/3 dos membros da ARE em efetividade de funcoes a data da votacao final global",
                    "membros_em_efetividade": membros,
                    "votos_favoraveis_minimos": limiar,
                    "base_estatutaria": "Art. 157.º, n.º 8",
                },
                "votacao": votacao,
            }
        )

    if tipo == "nucleo":
        q1 = ratio_ceil(efetivos, 50, 100) if efetivos else None
        q2 = ratio_ceil(votantes, 10, 100) if votantes else None
        out(
            {
                "ok": True,
                "comando": "quorum",
                "tipo": tipo,
                "fonte": FONTE_ESTATUTOS,
                "base_estatutaria": "Art. 84.º, n.os 1 e 2",
                "quorum": {
                    "primeira_convocacao": {
                        "regra": "50% dos estudantes que compoem o Nucleo de Estudantes",
                        "base_estatutaria": "Art. 84.º, n.º 1",
                        **check_quorum_reached(q1, presentes),
                    },
                    "segunda_convocacao": {
                        "regra": "10% do numero maximo de votantes no ultimo ato eleitoral para os orgaos do Nucleo",
                        "base_estatutaria": "Art. 84.º, n.º 2",
                        **check_quorum_reached(q2, presentes),
                    },
                },
                "maioria_deliberativa_geral": "nao_confirmado",
                "notas": [
                    "Os estatutos vigentes nao fixam regra geral de maioria deliberativa do Plenario de Nucleo (remetido para Regulamento Interno; para destituicao da Direcao de Nucleo, ver Art. 93.º)."
                ],
            }
        )

    if tipo == "seccao":
        q1 = ratio_ceil(efetivos, 50, 100) if efetivos else None
        q2 = ratio_ceil(votantes, 10, 100) if votantes else None
        out(
            {
                "ok": True,
                "comando": "quorum",
                "tipo": tipo,
                "fonte": FONTE_ESTATUTOS,
                "base_estatutaria": "Art. 121.º, n.os 1 e 2",
                "quorum": {
                    "primeira_convocacao": {
                        "regra": "50% dos socios com mais de 16 anos que compoem a Seccao",
                        "base_estatutaria": "Art. 121.º, n.º 1",
                        **check_quorum_reached(q1, presentes),
                    },
                    "segunda_convocacao": {
                        "regra": "10% do numero maximo de votantes registados no ultimo ato eleitoral para os orgaos da Seccao",
                        "base_estatutaria": "Art. 121.º, n.º 2",
                        **check_quorum_reached(q2, presentes),
                    },
                },
                "maioria_deliberativa_geral": "nao_confirmado",
                "notas": [
                    "Para destituicao da Direcao de Seccao, exige-se mais de 50% dos socios que compoem a Seccao com mais de 16 anos (Art. 130.º, n.º 1, al. c))."
                ],
            }
        )

    if tipo == "eleicao_maioritaria":
        votacao = evaluate_majority(
            rule="eleicao_maioria_absoluta",
            favor=args.favor,
            contra=args.contra,
            abstencoes=args.abstencoes,
            brancos=args.brancos,
            nulos=args.nulos,
            presentes=presentes,
            modo_voto="secreta",
            votos_entrados=args.votos_entrados,
            membros_efetivos_are=args.membros_efetivos_are,
        )
        out(
            {
                "ok": True,
                "comando": "quorum",
                "tipo": tipo,
                "fonte": FONTE_ESTATUTOS,
                "base_estatutaria": "Art. 151.º, n.º 3",
                "orgaos_abrangidos": [
                    "Direcao-Geral",
                    "Mesa da Assembleia Magna",
                    "Nucleos Pedagogicos",
                ],
                "quorum_eleitoral_minimo": "nao_confirmado",
                "maioria_exigida": "Maioria absoluta dos votos entrados nas urnas (votos brancos contam como validamente expressos); 2.ª volta entre as duas listas mais votadas se nenhuma atingir maioria absoluta.",
                "votacao": votacao,
            }
        )

    fail(f"Tipo de quorum desconhecido: {tipo}")


PRAZOS_EVENTOS = [
    "pedido_convocatoria_am",
    "convocatoria_am_data",
    "pedido_destituicao",
    "destituicao_data",
    "tomada_de_posse",
    "eleicoes_data",
    "escrutinio_eleitoral",
    "fim_mandato_contas",
    "parecer_cf_contas",
    "exoneracao_orgao",
    "recurso_disciplinar",
    "eleicao_are",
    "revisao_ordinaria_estatutos",
]


def cmd_prazos(args: argparse.Namespace) -> None:
    if args.listar:
        out(
            {
                "ok": True,
                "comando": "prazos",
                "fonte": FONTE_ESTATUTOS,
                "base_estatutaria": (
                    "Art. 25.º; Art. 31.º; Art. 32.º; Art. 33.º; Art. 38.º; Art. 41.º; "
                    "Art. 43.º; Art. 45.º; Art. 50.º; Art. 55.º; Art. 151.º; Art. 153.º; "
                    "Art. 155.º; Art. 156.º; Art. 157.º; Art. 158.º"
                ),
                "eventos_disponiveis": PRAZOS_EVENTOS,
            }
        )

    if not args.evento or not args.data:
        fail("Indique --evento e --data AAAA-MM-DD (ou use --listar).")

    base_date = parse_iso_date(args.data)
    evento = args.evento
    marcos: list[dict[str, Any]] = []
    validacoes: dict[str, Any] = {}
    notas: list[str] = [
        "Os estatutos vigentes nao estabelecem uma regra geral propria de contagem de prazos (regra_geral_contagem: nao_confirmado; casos omissos integrados pela Lei geral e principios gerais do Direito Portugues, Art. 159.º).",
        "Dias uteis excluem sabados, domingos e feriados nacionais portugueses; feriados municipais e ferias escolares/periodo letivo da UAlg devem ser verificados no calendario academico.",
    ]

    if evento == "pedido_convocatoria_am":
        max_reuniao = base_date + timedelta(days=7)
        marcos = [
            {
                "marco": "Data limite para realizacao da Assembleia Magna",
                "data": max_reuniao.isoformat(),
                "regra": "Prazo maximo de uma semana a contar da entrega do pedido de convocacao",
                "tipo_contagem": "dias_seguidos",
                "base_estatutaria": "Art. 32.º, n.º 4, al. a)",
            },
            {
                "marco": "Data limite de difusao da convocatoria (se a reuniao ocorrer no limite maximo)",
                "data": (max_reuniao - timedelta(days=2)).isoformat(),
                "regra": "Pelo menos 2 dias de antecedencia relativamente a data da reuniao",
                "tipo_contagem": "dias_seguidos",
                "base_estatutaria": "Art. 32.º, n.º 3, al. a)",
            },
        ]
        base_art = "Art. 32.º, n.º 3, al. a) e n.º 4, als. a) e c)"
        notas.append(
            "Reunioes ordinarias de Assembleia Magna nao podem ser convocadas fora do periodo letivo (Art. 32.º, n.º 4, al. c))."
        )

    elif evento == "convocatoria_am_data":
        aviso_min = base_date - timedelta(days=2)
        relatorio_contas = add_business_days(base_date, -2)
        marcos = [
            {
                "marco": "Data limite para difusao da convocatoria",
                "data": aviso_min.isoformat(),
                "regra": "Pelo menos 2 dias de antecedencia (meios tecnologicos, sede, todas as Unidades Organicas e Campus de Portimao)",
                "tipo_contagem": "dias_seguidos",
                "base_estatutaria": "Art. 32.º, n.º 3, al. a)",
            },
            {
                "marco": "Data limite para disponibilizacao do Relatorio de Atividades e Contas (se aplicavel)",
                "data": relatorio_contas.isoformat(),
                "regra": "Ate 2 dias uteis antes da Assembleia Magna para sua aprovacao",
                "tipo_contagem": "dias_uteis",
                "base_estatutaria": "Art. 45.º, al. c)",
            },
        ]
        base_art = "Art. 32.º, n.º 3, al. a); Art. 45.º, al. c)"

    elif evento == "pedido_destituicao":
        max_reuniao = base_date + timedelta(days=14)
        marcos = [
            {
                "marco": "Data limite para realizacao da Assembleia Magna de destituicao",
                "data": max_reuniao.isoformat(),
                "regra": "Prazo maximo de duas semanas a contar do pedido de convocacao",
                "tipo_contagem": "dias_seguidos",
                "base_estatutaria": "Art. 32.º, n.º 4, al. b)",
            },
            {
                "marco": "Data limite de difusao da convocatoria (se a reuniao ocorrer no limite maximo)",
                "data": (max_reuniao - timedelta(days=7)).isoformat(),
                "regra": "Pelo menos 7 dias de antecedencia relativamente a data da reuniao",
                "tipo_contagem": "dias_seguidos",
                "base_estatutaria": "Art. 32.º, n.º 3, al. b)",
            },
            {
                "marco": "Termo do debate publico (se a reuniao ocorrer no limite maximo)",
                "data": (max_reuniao - timedelta(days=2)).isoformat(),
                "regra": "Termina na antevespera da realizacao da Assembleia Magna",
                "tipo_contagem": "dias_seguidos",
                "base_estatutaria": "Art. 33.º, n.º 3, al. a)",
            },
        ]
        base_art = "Art. 32.º, n.º 3, al. b) e n.º 4, al. b); Art. 33.º, n.º 3, al. a)"

    elif evento == "destituicao_data":
        marcos = [
            {
                "marco": "Data limite para difusao da convocatoria",
                "data": (base_date - timedelta(days=7)).isoformat(),
                "regra": "Pelo menos 7 dias de antecedencia relativamente a data da reuniao",
                "tipo_contagem": "dias_seguidos",
                "base_estatutaria": "Art. 32.º, n.º 3, al. b)",
            },
            {
                "marco": "Data limite de conclusao do debate publico",
                "data": (base_date - timedelta(days=2)).isoformat(),
                "regra": "O debate publico termina na antevespera da realizacao da Assembleia Magna",
                "tipo_contagem": "dias_seguidos",
                "base_estatutaria": "Art. 33.º, n.º 3, al. a)",
            },
        ]
        base_art = "Art. 32.º, n.º 3, al. b); Art. 33.º, n.º 3, al. a)"

    elif evento == "tomada_de_posse":
        em_primeira_quinzena_dez = base_date.month == 12 and 1 <= base_date.day <= 15
        validacoes["na_primeira_quinzena_dezembro"] = {
            "conforme": em_primeira_quinzena_dez,
            "janela_estatutaria": f"{base_date.year}-12-01 a {base_date.year}-12-15",
            "base_estatutaria": "Art. 33.º, n.º 2, al. a); Art. 156.º",
        }
        marcos = [
            {
                "marco": "Prazo limite para RGA de eleicao dos Nucleos Pedagogicos (por cada Vice-Presidente)",
                "data": (base_date + timedelta(days=30)).isoformat(),
                "regra": "Prazo nunca superior a 30 dias apos a tomada de posse",
                "tipo_contagem": "dias_seguidos",
                "base_estatutaria": "Art. 43.º, n.º 3",
            },
            {
                "marco": "Prazo limite para apresentacao e votacao do Plano de Atividades e Orcamento em AM",
                "data": (base_date + timedelta(days=60)).isoformat(),
                "regra": "Ate 60 dias apos a tomada de posse",
                "tipo_contagem": "dias_seguidos",
                "base_estatutaria": "Art. 33.º, n.º 2, al. b); Art. 41.º, al. b)",
            },
            {
                "marco": "Regimento da Assembleia Magna pela Mesa",
                "data": None,
                "regra": "Elaborar em documento escrito e apresentar na primeira convocacao do mandato em vigor",
                "tipo_contagem": "marco_de_ato",
                "base_estatutaria": "Art. 36.º, al. e)",
            },
        ]
        base_art = "Art. 33.º, n.º 2, als. a) e b); Art. 36.º, al. e); Art. 41.º, al. b); Art. 43.º, n.º 3; Art. 156.º"
        notas.append(
            "Nota sobre o Art. 43.º, n.º 3 vs Art. 151.º, n.º 1: existe tensao nos estatutos vigentes "
            "entre eleicao dos Nucleos Pedagogicos ate 7 de novembro e RGA ate 30 dias apos tomada de posse."
        )

    elif evento == "eleicoes_data":
        ate_7_nov = base_date.month == 11 and 1 <= base_date.day <= 7
        validacoes["ate_7_de_novembro"] = {
            "conforme": ate_7_nov,
            "janela_estatutaria": f"{base_date.year}-11-01 a {base_date.year}-11-07",
            "base_estatutaria": "Art. 151.º, n.º 1",
        }
        am_reg_eleitoral = base_date - timedelta(days=35)
        marcos = [
            {
                "marco": "Data limite para difusao da convocatoria da AM de Regulamento Eleitoral",
                "data": (am_reg_eleitoral - timedelta(days=2)).isoformat(),
                "regra": "Pelo menos 2 dias antes da AM (assumindo AM no limite das 5 semanas)",
                "tipo_contagem": "dias_seguidos",
                "base_estatutaria": "Art. 32.º, n.º 3, al. a)",
            },
            {
                "marco": "Data limite para AM de aprovacao do Regulamento Eleitoral e constituicao da Comissao Eleitoral",
                "data": am_reg_eleitoral.isoformat(),
                "regra": "No minimo, 5 semanas (35 dias) antes da data prevista para as eleicoes",
                "tipo_contagem": "dias_seguidos",
                "base_estatutaria": "Art. 33.º, n.º 2, al. c); Art. 153.º, n.º 1",
            },
        ]
        base_art = "Art. 32.º, n.º 3, al. a); Art. 33.º, n.º 2, al. c); Art. 151.º, n.º 1; Art. 153.º, n.º 1"

    elif evento == "escrutinio_eleitoral":
        impugnacao = base_date + timedelta(days=2)
        decisao_impugnacao = add_business_days(impugnacao, 3)
        ata_final = add_business_days(base_date, 20)
        posse_max = ata_final + timedelta(days=20)
        marcos = [
            {
                "marco": "Prazo limite para pedido de impugnacao a Comissao Eleitoral",
                "data": impugnacao.isoformat(),
                "regra": "Ate 48 horas apos o termo do apuramento dos resultados eleitorais",
                "tipo_contagem": "horas_48",
                "base_estatutaria": "Art. 155.º, n.º 1",
            },
            {
                "marco": "Prazo limite para decisao da Comissao Eleitoral (se pedido entregue no limite)",
                "data": decisao_impugnacao.isoformat(),
                "regra": "Prazo de 3 dias uteis a contar do pedido de impugnacao",
                "tipo_contagem": "dias_uteis",
                "base_estatutaria": "Art. 155.º, n.º 2",
            },
            {
                "marco": "Prazo limite para apresentacao da ata final",
                "data": ata_final.isoformat(),
                "regra": "Ate 20 dias uteis apos o escrutinio",
                "tipo_contagem": "dias_uteis",
                "base_estatutaria": "Art. 156.º",
            },
            {
                "marco": "Prazo maximo nominal para tomada de posse (se ata publicada no limite, sem descontar ferias escolares)",
                "data": posse_max.isoformat(),
                "regra": "Ate 20 dias depois da publicacao da ata final, excluindo periodo de ferias escolares; deve ocorrer na 1.ª quinzena de dezembro",
                "tipo_contagem": "dias_seguidos_com_exclusao_ferias",
                "base_estatutaria": "Art. 156.º; Art. 33.º, n.º 2, al. a)",
            },
        ]
        validacoes["conflito_com_primeira_quinzena_dezembro"] = {
            "ata_final_ultrapassa_15_dez": ata_final > date(base_date.year, 12, 15),
            "posse_nominal_ultrapassa_15_dez": posse_max > date(base_date.year, 12, 15),
            "limite_primeira_quinzena_dez": f"{base_date.year}-12-15",
            "base_estatutaria": "Art. 33.º, n.º 2, al. a); Art. 156.º",
        }
        base_art = "Art. 33.º, n.º 2, al. a); Art. 155.º, n.os 1 e 2; Art. 156.º"
        notas.append(
            "Nota estatutaria (incoerencia A21): os prazos maximos de 20 dias uteis + 20 dias do Art. 156.º "
            "podem ultrapassar a obrigatoriedade da 1.ª quinzena de dezembro (Art. 33.º, n.º 2, al. a) e Art. 156.º)."
        )

    elif evento == "fim_mandato_contas":
        entrega_cf = add_months(base_date, 11)
        parecer_cf = entrega_cf + timedelta(days=28)
        am_aprovacao_cadeia = parecer_cf + timedelta(days=7)
        um_ano = add_years(base_date, 1)
        marcos = [
            {
                "marco": "Prazo limite para entrega do Relatorio de Atividades e Contas ao Conselho Fiscal",
                "data": entrega_cf.isoformat(),
                "regra": "Ate 11 meses apos o final do mandato",
                "tipo_contagem": "meses",
                "base_estatutaria": "Art. 41.º, al. c); Art. 45.º, al. c)",
            },
            {
                "marco": "Prazo limite para parecer do Conselho Fiscal (se entregue no limite dos 11 meses)",
                "data": parecer_cf.isoformat(),
                "regra": "Ate 4 semanas (28 dias) apos a entrega por parte da Direcao-Geral",
                "tipo_contagem": "dias_seguidos",
                "base_estatutaria": "Art. 55.º, al. c)",
            },
            {
                "marco": "Prazo limite para AM de aprovacao (via cadeia do Art. 31.º, n.º 2)",
                "data": am_aprovacao_cadeia.isoformat(),
                "regra": "Ate 1 semana apos a apresentacao de parecer pelo Conselho Fiscal",
                "tipo_contagem": "dias_seguidos",
                "base_estatutaria": "Art. 31.º, n.º 2",
            },
            {
                "marco": "Prazo limite alternativo de 1 ano (Art. 33.º, n.º 2, al. d))",
                "data": um_ano.isoformat(),
                "regra": "Ate um ano apos o final do mandato",
                "tipo_contagem": "anos",
                "base_estatutaria": "Art. 33.º, n.º 2, al. d)",
            },
        ]
        validacoes["conflito_cadeia_vs_um_ano"] = {
            "cadeia_ultrapassa_um_ano": am_aprovacao_cadeia > um_ano,
            "base_estatutaria": "Art. 31.º, n.º 2 vs Art. 33.º, n.º 2, al. d)",
        }
        base_art = "Art. 31.º, n.º 2; Art. 33.º, n.º 2, al. d); Art. 41.º, al. c); Art. 45.º, al. c); Art. 55.º, al. c)"
        notas.append(
            "Conflito conhecido nos estatutos vigentes (A8): 11 meses + 4 semanas + 1 semana excedem o limite de 1 ano do Art. 33.º, n.º 2, al. d)."
        )

    elif evento == "parecer_cf_contas":
        am_max = base_date + timedelta(days=7)
        marcos = [
            {
                "marco": "Data limite para realizacao ordinaria da AM de aprovacao de Contas",
                "data": am_max.isoformat(),
                "regra": "Ate uma semana apos a apresentacao de parecer pelo Conselho Fiscal",
                "tipo_contagem": "dias_seguidos",
                "base_estatutaria": "Art. 31.º, n.º 2",
            },
            {
                "marco": "Data limite de difusao da convocatoria (se AM no limite)",
                "data": (am_max - timedelta(days=2)).isoformat(),
                "regra": "Pelo menos 2 dias antes da reuniao",
                "tipo_contagem": "dias_seguidos",
                "base_estatutaria": "Art. 32.º, n.º 3, al. a)",
            },
            {
                "marco": "Data limite de disponibilizacao do Relatorio aos socios (se AM no limite)",
                "data": add_business_days(am_max, -2).isoformat(),
                "regra": "Ate 2 dias uteis antes da Assembleia Magna para sua aprovacao",
                "tipo_contagem": "dias_uteis",
                "base_estatutaria": "Art. 45.º, al. c)",
            },
        ]
        base_art = "Art. 31.º, n.º 2; Art. 32.º, n.º 3, al. a); Art. 45.º, al. c)"

    elif evento == "exoneracao_orgao":
        marcos = [
            {
                "marco": "Prazo limite para realizacao de novas eleicoes",
                "data": (base_date + timedelta(days=30)).isoformat(),
                "regra": "Periodo maximo de 30 dias apos a exoneracao da Mesa ou da Direcao-Geral",
                "tipo_contagem": "dias_seguidos",
                "base_estatutaria": "Art. 38.º, n.º 2; Art. 50.º, n.º 2",
            }
        ]
        base_art = "Art. 38.º, n.º 2; Art. 50.º, n.º 2"
        notas.append(
            "No caso de exoneracao da Direcao-Geral, cabe a Mesa da Assembleia Magna assegurar a gestao corrente da AAUAlg (Art. 50.º, n.º 2). "
            "Para exoneracao do Conselho Fiscal (Art. 58.º), o prazo de novas eleicoes e nao_confirmado."
        )

    elif evento == "recurso_disciplinar":
        marcos = [
            {
                "marco": "Prazo limite para convocacao da Assembleia Magna de Recurso pela Mesa",
                "data": (base_date + timedelta(days=15)).isoformat(),
                "regra": "No prazo de 15 dias a contar do pedido de recurso apresentado pelo socio junto do Conselho Fiscal",
                "tipo_contagem": "dias_seguidos",
                "base_estatutaria": "Art. 25.º, n.º 3",
            }
        ]
        base_art = "Art. 25.º, n.os 2 e 3"
        notas.append(
            "Nota: o socio dispunha de 30 dias desde o conhecimento da decisao do Conselho Fiscal para apresentar o recurso (Art. 24.º, n.º 4; Art. 25.º, n.º 2)."
        )

    elif evento == "eleicao_are":
        marcos = [
            {
                "marco": "Prazo limite para a 1.ª reuniao e tomada de posse da ARE (sem descontar ferias escolares)",
                "data": (base_date + timedelta(days=15)).isoformat(),
                "regra": "Prazo maximo de 15 dias apos publicacao da ata de eleicao, excluindo periodos de ferias escolares",
                "tipo_contagem": "dias_seguidos_com_exclusao_ferias",
                "base_estatutaria": "Art. 157.º, n.º 11",
            },
            {
                "marco": "Duracao do mandato da ARE (a contar da data efetiva da tomada de posse)",
                "data": None,
                "regra": "1 ano contado a partir da data de tomada de posse da ARE",
                "tipo_contagem": "anos",
                "base_estatutaria": "Art. 157.º, n.º 9",
            },
        ]
        base_art = "Art. 157.º, n.os 9 e 11"

    elif evento == "revisao_ordinaria_estatutos":
        marcos = [
            {
                "marco": "Data ordinaria para revisao dos Estatutos",
                "data": add_years(base_date, 5).isoformat(),
                "regra": "5 anos apos a publicacao dos Estatutos resultantes da ultima Revisao",
                "tipo_contagem": "anos",
                "base_estatutaria": "Art. 158.º, n.os 1 e 2",
            }
        ]
        base_art = "Art. 158.º, n.os 1 e 2"

    else:
        fail(f"Evento desconhecido: {evento}. Use --listar para ver os eventos disponiveis.")

    out(
        {
            "ok": True,
            "comando": "prazos",
            "evento": evento,
            "data_base": base_date.isoformat(),
            "fonte": FONTE_ESTATUTOS,
            "base_estatutaria": base_art,
            "regra_geral_contagem": "nao_confirmado",
            "validacoes": validacoes,
            "marcos": marcos,
            "notas": notas,
        }
    )


def parse_lists(args: argparse.Namespace) -> list[tuple[str, int]]:
    parsed: list[tuple[str, int]] = []
    seen: set[str] = set()

    if args.json:
        try:
            raw_obj = json.loads(args.json)
        except json.JSONDecodeError as exc:
            fail(f"JSON invalido em --json: {exc}")
        if not isinstance(raw_obj, dict):
            fail('--json deve ser um objeto {"Lista A": 120, "Lista B": 80}.')
        for k, v in raw_obj.items():
            name = str(k).strip()
            if not name:
                fail("Nome de lista vazio em --json.")
            if isinstance(v, bool) or not isinstance(v, int) or v < 0:
                fail(f"Votos invalidos para '{name}': deve ser inteiro >= 0.")
            if name in seen:
                fail(f"Lista duplicada: '{name}'.")
            seen.add(name)
            parsed.append((name, v))

    for item in args.lista or []:
        sep = "=" if "=" in item else (":" if ":" in item else None)
        if sep is None:
            fail(f"Formato invalido em --lista '{item}'. Use 'Nome=Votos' (ex.: 'Lista A=120').")
        name_raw, votes_raw = item.rsplit(sep, 1)
        name = name_raw.strip()
        if not name:
            fail(f"Nome de lista vazio em '{item}'.")
        try:
            votes = int(votes_raw.strip())
        except ValueError:
            fail(f"Numero de votos invalido em '{item}'.")
        if votes < 0:
            fail(f"Numero de votos negativo em '{item}'.")
        if name in seen:
            fail(f"Lista duplicada: '{name}'.")
        seen.add(name)
        parsed.append((name, votes))

    if not parsed:
        fail("Indique pelo menos uma lista com --lista 'Lista A=120' ou --json.")
    return parsed


def cmd_hondt(args: argparse.Namespace) -> None:
    orgao = args.orgao
    if orgao == "conselho_fiscal":
        mandates = args.lugares if args.lugares is not None else 7
        base_art = "Art. 54.º, n.os 1 e 2; Art. 151.º, n.º 4"
        if mandates != 7:
            base_art += " (numero de lugares personalizado: nao_confirmado; estatutos fixam 7 membros)"
    elif orgao == "are":
        mandates = args.lugares if args.lugares is not None else 11
        base_art = "Art. 157.º, n.º 2"
        if mandates != 11:
            base_art += " (numero de lugares personalizado: nao_confirmado; estatutos fixam 11 elementos eleitos)"
    else:
        if args.lugares is None:
            fail("Para --orgao personalizado, indique --lugares N.")
        mandates = args.lugares
        base_art = "nao_confirmado"

    if mandates <= 0:
        fail("O numero de lugares (--lugares) deve ser superior a zero.")

    lists = parse_lists(args)
    active = [(name, votes) for name, votes in lists if votes > 0]

    # Gera quocientes exatos (votos, divisor) para comparacao sem erro de virgula flutuante
    quotients: list[dict[str, Any]] = []
    for name, votes in active:
        for divisor in range(1, mandates + 1):
            quotients.append(
                {
                    "lista": name,
                    "votos": votes,
                    "divisor": divisor,
                    "quociente_exato": f"{votes}/{divisor}",
                    "quociente_decimal": round(votes / divisor, 6),
                }
            )

    from functools import cmp_to_key

    def cmp_q(a: dict[str, Any], b: dict[str, Any]) -> int:
        left = a["votos"] * b["divisor"]
        right = b["votos"] * a["divisor"]
        if left != right:
            return -1 if left > right else 1
        if a["lista"] != b["lista"]:
            return -1 if a["lista"] < b["lista"] else 1
        return a["divisor"] - b["divisor"]

    quotients.sort(key=cmp_to_key(cmp_q))

    counts: dict[str, int] = {name: 0 for name, _ in lists}
    tie = False
    tie_lists: list[str] = []
    definite_seats = 0
    contested_seats = 0
    table: list[dict[str, Any]] = []

    if quotients:
        last_rank = min(mandates, len(quotients))
        cutoff = quotients[last_rank - 1]

        def same_q(a: dict[str, Any], b: dict[str, Any]) -> bool:
            return a["votos"] * b["divisor"] == b["votos"] * a["divisor"]

        strictly_above = [
            q for q in quotients if q["votos"] * cutoff["divisor"] > cutoff["votos"] * q["divisor"]
        ]
        at_cutoff = [q for q in quotients if same_q(q, cutoff)]
        remaining = last_rank - len(strictly_above)
        tie = len(at_cutoff) > remaining

        assigned_keys: set[tuple[str, int]] = set()
        for q in strictly_above:
            assigned_keys.add((q["lista"], q["divisor"]))
        if not tie:
            for q in at_cutoff:
                assigned_keys.add((q["lista"], q["divisor"]))
        else:
            tie_lists = sorted({q["lista"] for q in at_cutoff})
            contested_seats = remaining

        definite_seats = len(assigned_keys)
        seat_no = 0
        limit_rows = min(len(quotients), max(mandates + 3, len(strictly_above) + len(at_cutoff)))
        for idx, q in enumerate(quotients[:limit_rows], start=1):
            key = (q["lista"], q["divisor"])
            if key in assigned_keys:
                seat_no += 1
                counts[q["lista"]] += 1
                status = "mandato"
                lugar = seat_no
            elif tie and same_q(q, cutoff):
                status = "empate"
                lugar = None
            else:
                status = "fora"
                lugar = None
            table.append(
                {
                    "ordem": idx,
                    "lista": q["lista"],
                    "votos": q["votos"],
                    "divisor": q["divisor"],
                    "quociente_exato": q["quociente_exato"],
                    "quociente_decimal": q["quociente_decimal"],
                    "estado": status,
                    "mandato_numero": lugar,
                }
            )

    mandatos_por_lista = [
        {"lista": name, "votos": votes, "mandatos": counts[name]}
        for name, votes in lists
    ]

    extra: dict[str, Any] = {}
    notas: list[str] = []
    if orgao == "conselho_fiscal":
        if active:
            max_votes = max(v for _, v in active)
            top_lists = [n for n, v in active if v == max_votes]
            if len(top_lists) == 1:
                extra["presidencia_conselho_fiscal"] = {
                    "lista_mais_votada": top_lists[0],
                    "regra": "O Presidente e o primeiro candidato da lista mais votada; nao ha segunda volta.",
                    "base_estatutaria": "Art. 54.º, n.º 2; Art. 151.º, n.º 4",
                }
            else:
                extra["presidencia_conselho_fiscal"] = {
                    "listas_empatadas_em_votos": top_lists,
                    "criterio_desempate": "nao_confirmado",
                    "base_estatutaria": "Art. 54.º, n.º 2",
                }
    elif orgao == "are":
        notas.append(
            "Os 11 elementos eleitos por Hondt juntam-se a 10 membros designados pelos orgaos e estruturas "
            "(total 21 membros com voto; Art. 157.º, n.os 1 e 2)."
        )

    if tie:
        notas.append(
            "Empate exato no ultimo quociente de atribuicao: os estatutos vigentes nao preveem criterio "
            "estatutario de desempate no metodo de Hondt (criterio_desempate: nao_confirmado; verificar Regulamento Eleitoral)."
        )

    out(
        {
            "ok": True,
            "comando": "hondt",
            "orgao": orgao,
            "lugares": mandates,
            "fonte": FONTE_ESTATUTOS,
            "base_estatutaria": base_art,
            "mandatos_por_lista": mandatos_por_lista,
            "lugares_atribuidos_definitivamente": definite_seats,
            "lugares_em_disputa": contested_seats,
            "empate": tie,
            "listas_empatadas": tie_lists,
            "criterio_desempate": "nao_confirmado" if tie else None,
            **extra,
            "tabela_quocientes": table,
            "notas": notas,
        }
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Calculadora estatutaria deterministica da Mesa da Assembleia Magna da AAUAlg "
            "(Python 3.11 stdlib, saida JSON)."
        )
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # Subcomando: quorum
    p_q = sub.add_parser(
        "quorum",
        help="Calcula quorum, assinaturas de iniciativa e maiorias aplicaveis.",
    )
    p_q.add_argument(
        "--tipo",
        required=True,
        choices=[
            "am_ordinaria",
            "am_extraordinaria",
            "am_revogacao",
            "am_recurso",
            "am_destituicao",
            "are_revisao",
            "nucleo",
            "seccao",
            "eleicao_maioritaria",
        ],
        help="Tipo de assembleia, plenario ou votacao.",
    )
    p_q.add_argument("--socios-efetivos", type=int, help="Total de socios efetivos (ou estudantes do nucleo / socios >16 da seccao).")
    p_q.add_argument("--ultimos-votantes", type=int, help="Numero maximo de votantes do ultimo ato eleitoral.")
    p_q.add_argument("--presentes", type=int, help="Numero de socios presentes no momento (ou identificados).")
    p_q.add_argument("--favor", type=int, help="Votos a favor (ou votos da lista em eleicao_maioritaria).")
    p_q.add_argument("--contra", type=int, help="Votos contra.")
    p_q.add_argument("--abstencoes", type=int, help="Abstencoes (votacao publica).")
    p_q.add_argument("--brancos", type=int, help="Votos em branco (votacao secreta).")
    p_q.add_argument("--nulos", type=int, help="Votos nulos (votacao secreta).")
    p_q.add_argument("--modo-voto", choices=["publica", "secreta"], help="Modo de votacao.")
    p_q.add_argument("--membros-efetivos-are", type=int, help="Membros da ARE em efetividade de funcoes (omissao: 21).")
    p_q.add_argument("--votos-entrados", type=int, help="Total de votos entrados nas urnas (eleicao_maioritaria).")
    p_q.set_defaults(func=cmd_quorum)

    # Subcomando: prazos
    p_p = sub.add_parser(
        "prazos",
        help="Calcula datas limite estatutarias a partir de uma data base.",
    )
    p_p.add_argument("--evento", choices=PRAZOS_EVENTOS, help="Evento estatutario de referencia.")
    p_p.add_argument("--data", help="Data base em formato ISO AAAA-MM-DD.")
    p_p.add_argument("--listar", action="store_true", help="Lista todos os eventos suportados.")
    p_p.set_defaults(func=cmd_prazos)

    # Subcomando: hondt
    p_h = sub.add_parser(
        "hondt",
        help="Calcula distribuicao de mandatos pelo metodo de Hondt (Conselho Fiscal, ARE ou personalizado).",
    )
    p_h.add_argument(
        "--orgao",
        default="conselho_fiscal",
        choices=["conselho_fiscal", "are", "personalizado"],
        help="Orgao alvo (omissao: conselho_fiscal = 7 lugares; are = 11 lugares).",
    )
    p_h.add_argument("--lugares", type=int, help="Numero de lugares a distribuir (sobrepoe o valor predefinido).")
    p_h.add_argument(
        "--lista",
        action="append",
        help="Par 'Nome=Votos' (repetivel, ex.: --lista 'Lista A=120' --lista 'Lista B=85').",
    )
    p_h.add_argument("--json", help='Objeto JSON com votos por lista (ex.: \'{"Lista A": 120, "Lista B": 85}\').')
    p_h.set_defaults(func=cmd_hondt)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
