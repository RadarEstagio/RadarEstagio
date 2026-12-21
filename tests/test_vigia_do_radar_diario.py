from datetime import UTC, date, datetime
from pathlib import Path

from scripts.vigiar_radar_diario import FUSO_DE_BRASILIA, TITULO_DO_DIARIO, conferir, dia_a_conferir

PASTA_DOS_WORKFLOWS = Path(__file__).parent.parent / ".github/workflows"
HOJE = date(2026, 10, 21)


def execucao(numero, titulo, criada_em, status="completed", conclusao="success"):
    return {
        "run_number": numero,
        "display_title": titulo,
        "created_at": criada_em,
        "status": status,
        "conclusion": conclusao,
    }


def test_dia_sem_execucao_do_diario_avisa_que_o_disparo_nao_chegou():
    execucoes = [execucao(76, TITULO_DO_DIARIO, "2026-10-20T10:23:03Z")]

    em_ordem, situacao = conferir(execucoes, HOJE)

    assert not em_ordem
    assert "nenhum run do diário foi criado em 21/10" in situacao


def test_diario_que_terminou_bem_hoje_deixa_o_vigia_quieto():
    execucoes = [execucao(77, TITULO_DO_DIARIO, "2026-10-21T10:23:03Z")]

    em_ordem, situacao = conferir(execucoes, HOJE)

    assert em_ordem
    assert "#77" in situacao


def test_entrega_imediata_nao_conta_como_o_diario():
    execucoes = [
        execucao(77, "Entrega imediata", "2026-10-21T13:40:00Z"),
        execucao(76, TITULO_DO_DIARIO, "2026-10-20T10:23:03Z"),
    ]

    em_ordem, situacao = conferir(execucoes, HOJE)

    assert not em_ordem
    assert "nenhum run do diário" in situacao


def test_diario_parado_na_fila_avisa_com_o_estado_do_run():
    execucoes = [execucao(77, TITULO_DO_DIARIO, "2026-10-21T10:23:03Z", "queued", None)]

    em_ordem, situacao = conferir(execucoes, HOJE)

    assert not em_ordem
    assert "#77" in situacao
    assert "queued" in situacao


def test_diario_que_falhou_avisa_com_a_conclusao_do_run():
    execucoes = [execucao(77, TITULO_DO_DIARIO, "2026-10-21T10:23:03Z", conclusao="failure")]

    em_ordem, situacao = conferir(execucoes, HOJE)

    assert not em_ordem
    assert "#77" in situacao
    assert "failure" in situacao


def test_falha_do_diario_e_avisada_mesmo_quando_um_run_seguinte_termina_bem():
    execucoes = [
        execucao(78, TITULO_DO_DIARIO, "2026-10-21T10:58:00Z"),
        execucao(77, TITULO_DO_DIARIO, "2026-10-21T10:23:03Z", conclusao="failure"),
    ]

    em_ordem, situacao = conferir(execucoes, HOJE)

    assert not em_ordem
    assert "o run #77 do diário terminou com failure" in situacao
    assert "o run #78 terminou bem depois" in situacao


def test_diario_cancelado_por_estourar_o_tempo_tambem_e_avisado():
    execucoes = [
        execucao(78, TITULO_DO_DIARIO, "2026-10-21T10:58:00Z"),
        execucao(77, TITULO_DO_DIARIO, "2026-10-21T10:23:03Z", conclusao="cancelled"),
    ]

    em_ordem, situacao = conferir(execucoes, HOJE)

    assert not em_ordem
    assert "#77" in situacao
    assert "cancelled" in situacao


def test_dois_diarios_que_terminam_bem_no_mesmo_dia_deixam_o_vigia_quieto():
    execucoes = [
        execucao(78, TITULO_DO_DIARIO, "2026-10-21T10:58:00Z"),
        execucao(77, TITULO_DO_DIARIO, "2026-10-21T10:23:03Z"),
    ]

    em_ordem, _ = conferir(execucoes, HOJE)

    assert em_ordem


def test_falha_de_ontem_nao_conta_para_hoje():
    execucoes = [
        execucao(77, TITULO_DO_DIARIO, "2026-10-21T10:23:03Z"),
        execucao(76, TITULO_DO_DIARIO, "2026-10-20T10:23:03Z", conclusao="failure"),
    ]

    em_ordem, _ = conferir(execucoes, HOJE)

    assert em_ordem


def test_o_dia_do_run_e_o_de_brasilia_e_nao_o_de_utc():
    execucoes = [execucao(76, TITULO_DO_DIARIO, "2026-10-21T02:30:00Z")]

    em_ordem, situacao = conferir(execucoes, HOJE)

    assert not em_ordem
    assert "nenhum run do diário foi criado em 21/10" in situacao


def test_vigia_atrasado_para_a_madrugada_confere_o_diario_da_vespera():
    agora = datetime(2026, 12, 16, 5, 55, tzinfo=UTC)

    assert dia_a_conferir(agora) == date(2026, 12, 15)


def test_vigia_atrasado_para_a_madrugada_nao_avisa_que_o_disparo_nao_chegou():
    execucoes = [
        execucao(131, TITULO_DO_DIARIO, "2026-12-15T10:58:00Z"),
        execucao(130, TITULO_DO_DIARIO, "2026-12-15T10:23:03Z"),
    ]

    em_ordem, _ = conferir(execucoes, dia_a_conferir(datetime(2026, 12, 16, 5, 55, tzinfo=UTC)))

    assert em_ordem


def test_vigia_um_minuto_antes_do_corte_confere_a_vespera():
    agora = datetime(2026, 12, 16, 8, 59, tzinfo=FUSO_DE_BRASILIA)

    assert dia_a_conferir(agora) == date(2026, 12, 15)


def test_vigia_na_hora_do_corte_confere_o_proprio_dia():
    agora = datetime(2026, 12, 16, 9, 0, tzinfo=FUSO_DE_BRASILIA)

    assert dia_a_conferir(agora) == date(2026, 12, 16)


def test_vigia_no_fim_do_dia_confere_o_proprio_dia():
    agora = datetime(2026, 12, 16, 23, 59, tzinfo=FUSO_DE_BRASILIA)

    assert dia_a_conferir(agora) == date(2026, 12, 16)


def test_o_dia_a_conferir_e_o_de_brasilia_e_nao_o_de_utc():
    agora = datetime(2026, 12, 17, 1, 30, tzinfo=UTC)

    assert dia_a_conferir(agora) == date(2026, 12, 16)


def test_o_diario_se_nomeia_com_o_titulo_que_o_vigia_procura():
    diario = (PASTA_DOS_WORKFLOWS / "radar-diario.yml").read_text().splitlines()
    nome_do_run = next(linha for linha in diario if linha.startswith("run-name:"))

    assert nome_do_run == (
        f"run-name: ${{{{ inputs.perfil && 'Entrega imediata' || '{TITULO_DO_DIARIO}' }}}}"
    )


def test_o_vigia_roda_por_agendamento_e_confere_com_o_script():
    vigia = (PASTA_DOS_WORKFLOWS / "vigia-do-radar-diario.yml").read_text()

    assert "schedule:" in vigia
    assert "python3 scripts/vigiar_radar_diario.py" in vigia
    assert "actions: read" in vigia
